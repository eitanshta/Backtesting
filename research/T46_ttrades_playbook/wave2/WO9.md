# WORK ORDER #9 — the B1 runs (ON `ob_open`, cousin `cisd_low`, report rows, floor-14 bound, null if needed)

Issued 2026-10-27 after the WO#8 gates (PREREG §4). v0.48.0+cc3a91c, clean tree required for every run (if the
tree is dirty from another session's doc edit, say so; engine diff must be empty). RAW numbers, no verdict.
Archive every cited JSON to `research/results/T46/wave2/` (reports/ is git-ignored).

## Runs (per cell: asia, london, ny_c2 verdict; ny_noc2 report) — `t27_c1.py --config config/t31_<m>.yaml --keep-session`
1. **ON** `--set line_mode=ob_open` → `runs/ON_<m>.{json,csv}`.
2. **Cousin** `--set line_mode=cisd_low` → `runs/CL_<m>`.
3. **Floor-14 bound (stage-2 v):** OFF and ON at `--set min_r_pts=14` → `runs/OFF14_<m>`, `runs/ON14_<m>`.
4. **Report rows:** `ob_open` + `--set stop_mode=protected_swing` → `runs/ONPS_<m>`; `ob_open` with the
   later-bar-only trigger ONLY if a one-line option already exists (if not, drop the row and say so — no new code
   in this order).
5. **Thinning null (stage-2 vi), only where installed_ON < 0.9 × installed_OFF** (installed = `setups_installed`
   in the JSON): q = 1 − installed_ON / installed_OFF, `--set skip_prob=q --set skip_seed=s`, s = 1..25, on the OFF
   cell; if the null's trade count differs from ON's by > 10 %, also the trade-matched q (q' = 1 − n_ON / n_OFF) as
   the decisive null. p = (k+1)/(26), k = seeds with net ≥ ON's, pooled and per half.

## Per run, return (raw)
n, WR, gross, net; IS / HO net; per-year net (2020-26); max drawdown per half; long / short net; installed and
rejections by reason (below_floor, no_swing …); median R, share R < 17 pt, **share R < 12 pt at fill**;
`trigger_at_setup` trades: n and net; `opened_through` count; top-5 % of trades' share of (ON − OFF) and ON − OFF
with the best ON year removed (stage-2 iii).

## Mechanism split (ON vs OFF, keyed on setup_dt + side; `features_b1_<M>.csv` gives each setup's bucket)
For OFF and ON trades: net and n per bucket in BOTH bucketings — price (`no_run / line_eq / line_above_S6 /
line_below_S6`) and depth (`no_run / line_eq / line_shallower / line_deeper`, PREREG §4). Setups present in only
one list (occupancy / replacement differences) counted separately with their net. In `no_run` and `line_eq` the
shared setups must have identical fills and outcomes — report mismatches (a mismatch = a bug).

## Stage checks to compute (report the booleans with the numbers; no verdict wording)
Stage 1 per market (net_ON ≥ net_OFF ± 3R in IS and HO, better in one; ≥ 4/7 years not worse; gross R/t ON > 0;
NY: ON > 0 both halves). Stage 2: (i) cousin sign both halves; (ii) gain by bucket; (iii) tail guard; (iv) dd ≤
2× OFF per half; (v) floor-14 sign both halves; (vi) null p if run. Paths, stamps, the archive directory.
