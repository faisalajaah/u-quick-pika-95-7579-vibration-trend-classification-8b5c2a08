# Vibration Trend Classification and Onset Estimation

Python 3.13, standard library only. `main.py` reads one JSON line from
`$MAKEFUN_INPUT_DIR/<id>.in` (default `/input`) and writes one JSON line
`{"label": ..., "onset_time": ...}` to `$MAKEFUN_OUTPUT_DIR/<id>.out`
(default `/output`).

## Method

All work happens in log10 amplitude, where inactive floor readings and
active readings separate cleanly.

1. **Floor separation.** A best 1-D 2-means split of the log values
   (prefix sums, O(n)) isolates the low inactive cluster when the two
   centres differ by >= 0.35 dex, the gap at the split is >= 0.15 dex,
   and the low cluster sits at <= 0.25 amplitude. The rest are active
   readings.
2. **Rules A / B.** Fewer than 15 active readings, or an active span
   under 14 days, is `insufficient_data`. Glitches count as timestamps
   here, per the rules.
3. **Glitch removal.** An isolated reading far (> 0.35 dex) from both
   neighbours while the neighbours agree is dropped from the statistics
   (kept for the rule A/B/C time calculations).
4. **Onset search.** Candidate onsets come from jumps over a rolling
   15-reading baseline plus a coarse grid backstop (catches slow rises).
   A candidate is a departure when the medians of the next 7 and 14 days
   both clear the pre-segment median by a scale-adaptive threshold
   (`max(0.06 dex, 1.2 x pre IQR)`, so daily/weekly cycles and drift set
   their own bar), or when the next week recovers by >= 0.05 dex (spike
   shape). Onset is then walked back to the start of the elevated run
   (ramp / slow rise) and reported as the midpoint between the last
   pre-onset and first elevated active reading.
5. **Classification.** A 5-reading peak that falls back >= 50% toward
   the baseline by the end is `spike_recovery`; a still-rising late
   segment is `sustained_rise`; otherwise the plateau is `step_stable`.
6. **Rule C.** With no confirmed change, an elevated tail of 2-5
   readings inside 7 days of the end (and not a decaying transient or a
   return to an earlier high regime) is `insufficient_data`; otherwise
   `no_change`.

## Verification

Dev phase: 8/8 cases pass the kit checker (100/100 points via
`grade-local --driver process`). Synthetic edge cases (n < 15, span
< 14 d, rule-C tail, step across a gap, dense spike, restart transient,
cycles, lone end glitch) all classify correctly. Largest synthetic
case (n = 30000) runs in ~0.5 s, well under the 1.2 s cap.

## Usage

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```
