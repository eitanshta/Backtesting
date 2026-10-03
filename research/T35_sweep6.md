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
