import json, math, os, sys


def med(a):
    s = sorted(a)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def win_med(t, y, i0, span):
    # median of y[j] for j>=i0 with t[j]<=t[i0]+span; at least 5 readings else first 7
    j = i0
    while j < len(t) and t[j] <= t[i0] + span:
        j += 1
    if j - i0 < 5:
        j = min(len(t), i0 + 7)
    return med(y[i0:j]), j - i0


def classify(t, v):
    y = [math.log10(x) for x in v]
    n = len(t)
    # --- floor separation: best 1-D 2-means split on log values (prefix sums) ---
    s = sorted(y)
    ps = [0.0]
    ps2 = [0.0]
    for z in s:
        ps.append(ps[-1] + z)
        ps2.append(ps2[-1] + z * z)
    tot = ps[-1]
    tot2 = ps2[-1]
    best_i, best_sse = -1, None
    for i in range(4, len(s) - 3):
        if i + 1 > 0.8 * len(s):
            break
        n1 = i + 1
        n2 = len(s) - n1
        sse = (ps2[n1] - ps[n1] ** 2 / n1) + ((tot2 - ps2[n1]) - (tot - ps[n1]) ** 2 / n2)
        if best_sse is None or sse < best_sse:
            best_sse, best_i = sse, i
    cut = None
    if best_i >= 0:
        c_lo = ps[best_i + 1] / (best_i + 1)
        c_hi = (tot - ps[best_i + 1]) / (len(s) - best_i - 1)
        gap = s[best_i + 1] - s[best_i]
        if c_hi - c_lo >= 0.35 and gap >= 0.15 and s[best_i] <= math.log10(0.25):
            cut = s[best_i]
    act = [(t[i], y[i]) for i in range(n) if cut is None or y[i] > cut]
    at = [a[0] for a in act]
    ay = [a[1] for a in act]
    # --- rules A / B on full active set (glitches kept as timestamps) ---
    if len(at) < 15 or at[-1] - at[0] < 14:
        return "insufficient_data", None
    # --- glitch removal: isolated point far from both neighbours ---
    keep = [True] * len(at)
    for i in range(len(at)):
        if i == 0:
            nb = [ay[1], ay[2]] if len(at) > 2 else [ay[1]]
        elif i == len(at) - 1:
            nb = [ay[-2], ay[-3]] if len(at) > 2 else [ay[-2]]
        else:
            nb = [ay[i - 1], ay[i + 1]]
        m = med(nb)
        if abs(ay[i] - m) > 0.35 and max(nb) - min(nb) < 0.15:
            keep[i] = False
    ct = [at[i] for i in range(len(at)) if keep[i]]
    cy = [ay[i] for i in range(len(at)) if keep[i]]
    m = len(ct)

    def pre_stats(k):
        # median / quartiles of cy[:k] from one subsampled sort (fast at n=30000)
        a = cy[:k]
        if len(a) > 1500:
            st = max(1, len(a) // 1500)
            a = a[::st]
        s = sorted(a)
        n = len(s)
        md = s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])
        return md, s[min(n - 1, int(0.25 * n))], s[min(n - 1, int(0.75 * n))]

    def pre_med(k):
        return pre_stats(k)[0]

    def fwd3(k):
        return med(cy[k:k + 3]) if m - k >= 3 else med(cy[k:])

    # --- candidate onsets: rolling-baseline jumps + coarse grid backstop ---
    cands = set()
    for k in range(6, m):
        lo = max(0, k - 15)
        base = med(cy[lo:k])
        if cy[k] > base + 0.06:
            nxt = cy[k:k + 3]
            if sum(1 for z in nxt if z > base + 0.04) >= 2:
                cands.add(k)
    g = max(1, m // 200)
    for k in range(6, m, g):
        if fwd3(k) - pre_med(k) >= 0.05:
            cands.add(k)
    trig = None
    for k in sorted(cands):
        if m - k < 7 or ct[-1] - ct[k] < 14:
            continue
        pspan = ct[k - 1] - ct[0]
        if pspan < 10:
            continue
        pre, q1, q3 = pre_stats(k)
        # scale-adaptive threshold: cycles/drift in the pre segment set the bar
        thr = max(0.06, 1.2 * (q3 - q1))
        j7 = k
        while j7 < m and ct[j7] <= ct[k] + 7.0:
            j7 += 1
        if j7 - k < 5:
            j7 = min(m, k + 5)
        j14 = j7
        while j14 < m and ct[j14] <= ct[k] + 14.0:
            j14 += 1
        if j14 - k < 7:
            j14 = min(m, k + 7)
        m7 = med(cy[k:j7])
        m14 = med(cy[k:j14])
        nxt = cy[j7:j14]
        m_nxt = med(nxt) if len(nxt) >= 2 else None
        # persistent step/rise, or spike (elevated then recovered next week)
        if m7 - pre >= thr and (m14 - pre >= thr or
                                 (m_nxt is not None and m_nxt <= m7 - 0.05)):
            trig = k
            break
    if trig is not None:
        k = trig
        pre = med(cy[:k])
        # walk back to the start of the elevated run (ramp / slow rise)
        steps = 0
        while k > 1 and steps < 5 and cy[k - 1] > pre + 0.06:
            k -= 1
            steps += 1
        pre = med(cy[:k])
        post = cy[k:]
        pt = ct[k:]
        wm, _ = win_med(ct, cy, k, 14.0)
        # peak: max median of any 5 consecutive post readings (overshoot-proof)
        if len(post) >= 5:
            peak = max(med(post[j:j + 5]) for j in range(len(post) - 4))
        else:
            peak = med(post)
        lt = pt[-1] - 14.0
        late = [post[j] for j in range(len(post)) if pt[j] >= lt]
        if len(late) < 7:
            late = post[-7:]
        mlate = med(late)
        onset = 0.5 * (ct[k - 1] + ct[k])
        if peak - pre >= 0.07 and (peak - mlate) >= 0.5 * (peak - pre):
            return "spike_recovery", onset
        span = pt[-1] - pt[0]
        w0 = pt[-1] - max(21.0, span / 3.0)
        seg = [(pt[j], post[j]) for j in range(len(post)) if pt[j] >= w0]
        if len(seg) < 6:
            seg = list(zip(pt[-7:], post[-7:]))
        h = len(seg) // 2
        d = med([z for _, z in seg[h:]]) - med([z for _, z in seg[:h]])
        if d >= 0.03 or (mlate - wm >= 0.10 and d >= 0.015):
            return "sustained_rise", onset
        return "step_stable", onset
    # --- rule C: elevated tail of 2-5 readings at the very end ---
    base = med(cy[:-5]) if m > 5 else med(cy)
    L = 0
    while L < m and cy[m - 1 - L] > base + 0.06:
        L += 1
    if 2 <= L <= 5:
        first = m - L
        t_first = ct[first]
        t_pre = max(x for x in at if x < t_first)
        midp = 0.5 * (t_pre + t_first)
        if at[-1] - midp < 7:
            tail = cy[first:]
            if tail[-1] < tail[0] - 0.05:
                return "no_change", None
            tm = med(tail)
            earlier = [med(cy[j:j + 5]) for j in range(0, max(0, first - 4))]
            if any(abs(e - tm) <= 0.06 for e in earlier):
                return "no_change", None
            return "insufficient_data", None
    if L >= 6 and ct[-1] - ct[m - L] < 14:
        return "insufficient_data", None
    return "no_change", None


def main():
    ind = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    outd = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    files = sorted(f for f in os.listdir(ind) if f.endswith(".in"))
    if not files:
        return
    stem = files[0][:-3]
    with open(os.path.join(ind, files[0]), encoding="utf-8") as f:
        d = json.load(f)
    t = d["timestamps"]
    v = d["values"]
    try:
        label, onset = classify(t, v)
    except Exception:
        label, onset = "no_change", None
    if onset is not None:
        onset = round(float(onset), 4)
        onset = min(max(onset, t[0]), t[-1])
    os.makedirs(outd, exist_ok=True)
    with open(os.path.join(outd, stem + ".out"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"label": label, "onset_time": onset}) + "\n")


if __name__ == "__main__":
    main()
