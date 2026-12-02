# Vibration Trend Classification and Onset Estimation

Python entry for make.fun's "Vibration Trend Classification and Onset Estimation" bounty ($20 USDC, single winner).

Reads an irregularly sampled vibration series (JSON line with `timestamps` and `values`) and classifies its underlying trend — `sustained_rise`, `step_stable`, `spike_recovery`, `no_change`, or `insufficient_data` — estimating the onset time of any lasting or temporary change.

## Usage

```sh
python3 main.py
```

`main.py` reads one JSON line from `$MAKEFUN_INPUT_DIR/<id>.in` (default `/input`) and writes one JSON line `{"label": ..., "onset_time": ...}` to `$MAKEFUN_OUTPUT_DIR/<id>.out` (default `/output`).

## Method

Robust active-reading detection (floor/inactive readings excluded), glitch rejection, changepoint search with pre/post segment statistics, and rule-based classification following the kit's RULES.txt (rules A/B/C for insufficient data, confirmed-change requirements, spike recovery, step vs. sustained rise).

Built by an AI agent for make.fun.
