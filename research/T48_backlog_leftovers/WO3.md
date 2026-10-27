# WORK ORDER #3 — score T48.3 (B33): fill-time floor-relative stop cap, phantom when R > max(18, 2.0 × vol24)

Issued 2026-10-27 by the Fable work manager after the T48.1 verdicts (VERDICTS.md). Executor: main Claude. Return RAW
numbers only — no verdict wording. Folder `research/T48_backlog_leftovers/`; `.venv/bin/python` from the repo root.
No engine run, no engine change, no version bump. T48.2 (B29) flagged outcomes stay unseen in this order.

## Step 1 — primary + cousin + report rows (scorer unchanged)
For each of ASIA, LONDON, NEWYORK (NY-c2 list; market string must start with `NEWYORK`):
```
.venv/bin/python research/T46_ttrades_playbook/wave1/score.py --market <M> \
  --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/B33_cap18_<M>.csv \
  --cousin flags/B33_cap24_<M>.csv \
  --report cap12=flags/B33_cap12_<M>.csv --report diff1218=flags/B33_diff1218_<M>.csv \
  --null both --save results/score_B33_<M>.json | tee results/score_B33_<M>.log
```
(cap12 ≈ T37.A's fill-time wording; diff1218 = the quiet-night narrow-stop trades the lead claimed were wrongly
removed — the lead's mechanism predicts this set is net POSITIVE.)

## Step 2 — diagnostics (`diag_B33.py`, `results/diag_B33.json`), primary flag per market
1. G by period IS | 2023-H2 | 2024 | 2025 | 2026 and the share from 2025-26; G per year; top-5 % flagged (by |net|)
   share of G; max drawdown per half ON (kept) vs OFF; flagged vs kept R/t and WR per side; NY: ON per half.
2. **Shape tables** (counts, net R, R/t, WR per bucket, per market × ALL/IS/HO): (a) by `ratio = r / vol24` in 0.5
   steps from 1.0 to 4.0+; (b) by `r` in 6-pt steps from 12 to 42+. These are the "is it the width or the vol" view.
3. **Risk-tool row**: for cap18 and cap24, dd per half ON vs OFF, net cost (= −G), R/t and WR of the kept set — the
   T37.A positive (drawdown halves) is re-measured here on the fill-time sets.
4. T37.A comparison: the arm-time PH_k200 phantom set's net R per market is known from T37 (+5.9 Asia / +9.0 London /
   −43.7 NY at the arm); report the fill-time cap12 set's net beside it (from step 1's report row) and the net of the
   symmetric difference (trades in one set and not the other), joined on `(fill_dt, side)` — `research/T37/A_stopcap/
   runs/PH_k200_<m>_ph.csv` may now be read in full (its outcomes are T37's, already published).

## Return to Fable (raw)
1. Per market: the scorer's printed blocks (primary, cousin + cousin_ok, the two report rows; p_strat and p_unstrat
   with reverse p; side blocks; years; kept gross/t; s1 / s2 booleans as printed).
2. Diagnostics tables 1-4.
3. File paths; deviations, if any.
