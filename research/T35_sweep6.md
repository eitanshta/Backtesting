# T35 — Sweep 6: the one re-test of the D4 tercile cousin lead (2026-10-03)

Written before the run. Code v0.45.0 (no code change). Window / rules as T34.

## Why only one test
The backlog (`research/BACKLOG_RESEARCH.md`) is exhausted after T34 except the items whose pre-set conditions were not
met (B10, B16 deferred) and the anti-churn re-test owed to a cousin lead: **T34.D4 tercile in London** (null p .020 /
.085 / .047 as a cousin). Re-running the same cell as a "primary" would reproduce the same numbers (a deterministic
re-score) and add no evidence, so the re-test is moved to the nearest DIFFERENT trade stream that matters:

### T35.D4t — tercile vol24 sizing on the N2c London cell (the adopt-candidate base)
- Trades: London + `setup_wick_max_pts 3.0` (593t, +62.9; `reports/grid_sweep/T33/OFF_n2c.csv`, v0.44.0, identical
  engine path in v0.45.0).
- Rule: weight 1.5 when the trade's vol24 at fill ≥ the upper tercile of the cell's IS trades' vol24, 0.5 below the
  lower tercile, 1.0 between; renormalised to mean 1. No free parameter beyond the T34 cousin definition.
- Pass (as T34.D4): weighted ≥ base in IS and HO (±3R), strictly better in one; ≥ 4/7 years not worse;
  year-stratified shuffle null p ≤ .05 ALL and ≤ .10 each half; drawdown ≤ 2× base.
- Cousin: the median split (T34's primary rule) on the same N2c trades must agree in sign in both halves.
- Honest note: N2c's trades are ~56% of London's base trades (the same setups minus long-wick ones), so this is
  NOT independent data — a pass here is "the tilt survives on the candidate base", not out-of-sample.
- Anti-churn: if this fails, no further sizing variants in this program.

Cells: 1. Program count before T35: 28 cells, 5 stage-1 passes, 0 full passes.

---

# Result (re-score of `reports/grid_sweep/T33/OFF_n2c.csv`, v0.44.0+890b7c5 trades; `research/results/T35/`)

| rule | IS | HO | ALL | dd | years ≥ base | shuffle null p (ALL / IS / HO) |
|---|---|---|---|---|---|---|
| base N2c (size 1) | +29.3 | +33.7 | +62.9 | 12.8 | – | – |
| **D4t tercile (primary)** | +28.6 | **+38.1** | +66.7 | 16.5 | 5/7 | **.098 / .484 / .039** |
| D4 median (cousin) | +33.0 | +33.8 | +66.8 | 18.1 | 4/7 | .134 / .289 / .161 |

**T35.D4t / LONDON (N2c base): passed stage 1 (IS −0.7 within tolerance, HO +4.5, 5/7 years); DID NOT PASS stage 2**
(pooled p .098 > .05, IS p .484). The cousin agrees in sign in both halves. Plain words: on the candidate base the
vol tilt adds ~+4R, all of it in the holdout, and the drawdown grows from 12.8 to 16.5; random re-weighting within
each year does as well about one time in ten. Under the anti-churn rule the sizing family is not re-opened in this
program.

## Program total (T33-T35)
**29 primary cells, 6 stage-1 passes (V2b-A, V2b-L, SMTS-NY, WT-L, D4-L, D4t-L(N2c)), 0 full passes.** By chance
alone ~1.5-2 stage-1 passes were expected (the skill's 1 per 15-20 cells); 6 is more than that, and 5 of the 6 sit
in LONDON with the same shape — better holdout, in-sample indistinguishable from random thinning. Read that as: the
2023-26 London tape rewards selectivity (short wicks, volatility) more than 2020-23 did, which a backtest cannot
separate from luck; the forward sample can.
