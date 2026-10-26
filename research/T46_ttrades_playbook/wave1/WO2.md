# WORK ORDER #2 — generic scorer + score T46.B2 (sweep depth) ONLY

Issued 2026-10-26 after the WO#1 gates were recorded (PREREG §7). Executor: main Claude. Score **B2 only**; the
other entries' outcomes stay unseen until their own order. Return RAW numbers, no verdict.

## Step 1 — `score.py`: one generic phantom scorer for every Wave-1 cell
Inputs: `--trades OFF_<m>.csv`, `--flags flags/<cell>_<M>.csv` (per-trade flag = `ExtFlags.match(side, setup_dt)`),
optional `--cousin flags/…` and `--report flags/…` (repeatable). Compute exactly T45 `score.py` + PREREG §1:
- per market × ALL/IS/HO × side: n_flag, flagged net R, flagged WR, G = −Σ net, ON = base + G, kept WR, base WR,
  flagged and kept net R/trade; per-year G (2020-26) and years_ok (G_year ≥ −0.5); kept gross R/t (rr);
- stage 1 per PREREG §1.6 (NY: ON > 0 both halves);
- stage 2 null: **side-stratified, trade-matched** — for each (market × half × side) stratum draw the same flagged
  count from that stratum's base trades, 2,000 draws, seed 1; pooled draw = sum over strata; p = (k+1)/(D+1) for
  ALL / IS / HO. Also run `scripts/sweep_tools.py phantom-null --strata market,side,half --draws 2000 --seed 1`
  on the same flag file as the cross-check (p must agree to ~±.01);
- post-hoc reverse p (flagged BETTER than random) — report row only;
- cousin: same numbers; `cousin_ok` = cousin G > 0 in both halves; PASS = stage 2 ∧ cousin_ok; `strong` =
  p_ALL ≤ .05 / 3 (C3: / 2).
Write `results_<ENTRY>.json` + a printed table.

**Scorer validation before B2 is scored (free, no new outcome):** run the scorer on T45's flag files
(`research/T45_range_used/flags_LONDON_ru20.csv`, `flags_ASIA_ru20.csv`, cousin ru10) and reproduce
`research/T45_range_used/results.json` (n_flag, flagged net, G per half, years, kept gross/t exactly; the p within
Monte-Carlo noise — T45's null was NOT side-stratified, so report both the unstratified p (must match T45 to ±.01
with the same seed/draws) and the stratified p). Then a planted-effect check: shift the flagged trades' net by
−0.30 R on a random flag set of B2's London count and confirm the scorer's stage-1/stage-2 fire.

## Step 2 — score B2
Cells: `b2_flag` × {Asia, London, NY-c2} (verdict) + NY-noc2 (report); cousin `b2_cousin` (≤ 3 ticks).
Report rows: depth deciles / exact depth 1..8+ ticks × (n, net R/t, WR) per market × half (descriptive).

## Step 3 — engine confirmation of the pre-named cell (Asia primary)
`scripts/t27_c1.py --cell T46_b2_asia --config config/t31_asia.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T46_ttrades_playbook/wave1/flags/b2_flag_ASIA.csv --output runs/ENGINE_b2_asia.json
--trades-out runs/ENGINE_b2_asia_trades.csv --phantoms-out runs/ENGINE_b2_asia_phantoms.csv`. Clean stamp.
Check: booked = base minus flagged trade by trade; phantoms = the flagged set (count equal, net within 0.1R).
If B2 reaches stage 2 in another market, confirm that cell too.

## Return (raw)
Scorer validation (T45 reproduction table, planted-effect result); B2 per market × ALL/IS/HO: n_flag, flagged net
(WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok; kept gross/t; stage 1; p ALL/IS/HO
(stratified, and phantom-null cross-check); reverse p; cousin rows; depth table; engine confirmation line;
stamp; paths. No verdict.
