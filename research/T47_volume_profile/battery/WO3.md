# WORK ORDER #3 — score T47.VP7 (balance regime: dev profile shape ≠ D) ONLY

Issued 2026-10-27 after the VP2 verdicts were written. Executor: main Claude. Score **VP7 only**; VP8/VP9/VP4/VP6/VP1
outcomes stay unseen. Return RAW numbers, no verdict. All three VP7 rows are pre-registered SIGN ROWS (≥ 50 % flagged,
PREREG §1.6 / §7) — compute everything exactly as for a cell anyway (stage 1, stage 2, cousins); the row type is
applied by me. Working folder `research/T47_volume_profile/battery/` (absolute paths; the cwd is now elsewhere).

## Step 1 — score VP7
Per market (ASIA, LONDON, NEWYORK = ny_c2, NEWYORK_noc2 report), with the unchanged `wave1/score.py`:
```
score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP7_<M>.csv \
  --cousin flags/VP7_c_<M>.csv \
  --report d=flags/VP7_d_<M>.csv --report dev4=flags/VP7_rep_dev4_<M>.csv \
  --save results/results_VP7_<M>.json
```
(`--cousin` = the 40 % band; VP7_d (directional: short in P, long in b) comes back as a report row with per-half G, p
and side split — I apply the §1.8 cousin rule to both.) Cross-check the primary's p with `scripts/sweep_tools.py
phantom-null --strata market,side,half --draws 2000 --seed 1` (±.01).

## Step 2 — descriptive rows (`results/desc_VP7.json`; outcomes read only here)
From `features_<M>.csv` joined to the OFF list on setup_dt + side, per market × half:
1. **Shape × side table:** state D / P / b (30 % band) × long / short → n, net R, R/t, WR. (This is the table that
   says whether a one-sided profile carries a DIRECTION on S6, which the primary's `both` flag cannot see.)
2. **POC-position deciles:** `vp7_pos` (POC position in the dev range, 0 = low … 1 = high) in deciles × n, R/t, WR —
   pooled sides and per side.
3. **Band sensitivity (report, no new cell):** shape at bands 20 / 30 / 40 / 50 % → flagged share and G per half
   (the 30 % primary and 40 % cousin are the registered ones; 20 / 50 are a monotonicity read only).
4. dev4 (16:00-anchored) shape agreement with dev shape: share of setups where the two shapes differ, per market.
5. Reverse-sign reading for London: G of VP7-London restricted to the trades NOT in the T45 ru20 set and to those IN
   it (join fill_dt + side with `research/T45_range_used/runs/PH_london_phantoms.csv`) — does the VP7-London sign
   live in the big-range-used trades (PREREG §7, J .337)?

## Step 3 — engine confirmation of the pre-named cell (Asia primary, identity only)
`scripts/t27_c1.py --cell T47_vp7_asia --config config/t31_asia.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T47_volume_profile/battery/flags/VP7_ASIA.csv --output runs/ENGINE_vp7_asia.json
--trades-out runs/ENGINE_vp7_asia_trades.csv --phantoms-out runs/ENGINE_vp7_asia_phantoms.csv` + engine_confirm
(anchor 8d45338). Booked = base minus flagged trade by trade; phantoms = flagged set (±0.1R); stamp stated.

## Return (raw)
VP7 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok;
kept gross/t; stage 1; p ALL/IS/HO (stratified + cross-check); reverse p; the same for VP7_c, VP7_d, dev4; the five
descriptive rows; engine confirmation line; stamp; paths. **No verdict.**
