# WORK ORDER #2 — score T47.VP2 (don't trade into a node) ONLY

Issued 2026-10-27 after the WO#1 gates were recorded (PREREG §7). Executor: main Claude. Score **VP2 only** (with its
cousins and report rows); every other entry's outcomes stay unseen until its own order. Return RAW numbers, no verdict.
Working folder `research/T47_volume_profile/battery/`; results → `results/`, engine runs → `runs/`.

## Step 1 — scorer (reuse, do not rewrite)
Use `research/T46_ttrades_playbook/wave1/score.py` unchanged (side-stratified trade-matched null, 2,000 draws, seed 1;
already validated against T45 and a planted effect in T46 WO#2). Sanity line (free, outcomes already seen): run it on
`wave1/flags/B2_ASIA.csv` and confirm the numbers match `wave1/results/results_B2_ASIA.json` (n_flag 124, G −5.4 IS /
+1.9 HO). Markets: ASIA / LONDON / NEWYORK (OFF_ny_c2) / NEWYORK_noc2 (report).

## Step 2 — score VP2
Per market:
```
score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP2_<M>.csv \
  --cousin flags/VP2_f_<M>.csv \
  --report h=flags/VP2_h_<M>.csv --report a=flags/VP2_a_<M>.csv --report n05=flags/VP2_n05_<M>.csv \
  --report devonly=flags/VP2_rep_devonly_<M>.csv --report x0=flags/VP2_rep_x0_<M>.csv \
  --report vp3=flags/VP3_<M>.csv --report vp3c=flags/VP3_c_<M>.csv \
  --bucket-col vp2_n_nodes_path --bucket-max 4 --features features_<M>.csv --save results/results_VP2_<M>.json
```
(`--cousin` = the fixed-point cousin VP2_f; the hlc3 cousin VP2_h and the levels cousin VP2_a come back as report rows
with the same per-half G, p and side split — I apply the PREREG §1.8 cousin rule to all three myself.) Cross-check the
primary's p with `scripts/sweep_tools.py phantom-null --trades … --flags flags/VP2_<M>.csv --strata market,side,half
--draws 2000 --seed 1` (must agree to ±.01).

Extra descriptive rows (no new flag logic; from `features_<M>.csv` joined to the OFF list on setup_dt + side, outcomes
read only here, in the scoring step): (i) first-node strength buckets (< .3 / .3-.5 / .5-.7 / ≥ .7 / prior-POC) × (n,
net R/t, WR) per market × half; (ii) node kind on the path: dev HVN only / prior POC only / both; (iii) flagged
trades' exit kind split (TP / SL / flatten) vs kept — does a node on the path change HOW trades end, not just
whether they win. Keep these in the saved JSON.

## Step 3 — engine confirmation of the pre-named cell (Asia primary)
`scripts/t27_c1.py --cell T47_vp2_asia --config config/t31_asia.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T47_volume_profile/battery/flags/VP2_ASIA.csv --output runs/ENGINE_vp2_asia.json
--trades-out runs/ENGINE_vp2_asia_trades.csv --phantoms-out runs/ENGINE_vp2_asia_phantoms.csv`, then
`wave1/engine_confirm.py` (adapt the git-diff anchor to 8d45338). Stamp expected `v0.49.1+<hash>`, clean or doc-only
dirt (state which). Check: booked = base minus flagged trade by trade; phantoms = the flagged set (count equal, net
within 0.1R). If VP2 reaches stage 2 in another market, confirm that cell too (same command, that market's cell).

## Return (raw)
Sanity line (B2 Asia reproduced yes/no); VP2 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR,
flagged/kept R/t, side split; years + years_ok; kept gross/t; stage 1; p ALL/IS/HO (stratified + phantom-null
cross-check); reverse p; the same for VP2_f, VP2_h, VP2_a, n05, devonly, x0, VP3, VP3_c (per half G, p, n, side
split); node-count buckets; the three descriptive rows; engine confirmation line; stamp; paths. **No verdict.**
