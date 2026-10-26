# WORK ORDER #5 — score T47.VP9 (the prior POC as the compass) ONLY

Issued 2026-10-27 after the VP8 verdicts were written. Executor: main Claude. Score **VP9 only**; VP4/VP6/VP1 outcomes
stay unseen (VP4's flagged set is disjoint from VP9's, but do NOT score it here). Return RAW numbers, no verdict.
Working folder `research/T47_volume_profile/battery/` (absolute paths). VP9 rows are verdict cells (27-39 % flagged),
underpowered by the yardstick; VP9-Asia is independent of P31 (J .053).

## Step 1 — score VP9
Per market (ASIA, LONDON, NEWYORK = ny_c2, NEWYORK_noc2 report), unchanged `wave1/score.py`:
```
score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP9_<M>.csv \
  --cousin flags/VP9_w_<M>.csv \
  --report h=flags/VP9_h_<M>.csv --report prth=flags/VP9_rep_prth_only_<M>.csv \
  --save results/results_VP9_<M>.json
```
(`--cousin` = prior-WEEK POC + dev POC; VP9_h (hlc3) comes back as a report row — I apply the §1.8 cousin rule to
both: (w) G > 0 both halves, (h) agreeing in sign.) Cross-check the primary's p with `phantom-null --strata
market,side,half` (±.01).

## Step 2 — descriptive rows (`results/desc_VP9.json`; outcomes read only here), per market × half
1. **Value-side table:** line vs pRTH POC (above / below) × line vs dev POC (above / below) × side → n, net, R/t, WR.
   The four quadrants × 2 sides; the flagged cells are (below, below, long) and (above, above, short). This table
   also shows VP4's flagged cells ((below, *, short) and (above, *, long) on the dev axis) — print it but do NOT
   compute VP4's G or p (VP4 is WO#6).
2. **Distance buckets:** |line − pRTH POC| in points (0-10 / 10-25 / 25-50 / 50-100 / > 100) for the flagged trades
   → n, R/t, WR; and the same in units of the prior-RTH VA width.
3. **Agreement with the 20-day drift (T38's object, outcome-free join):** for flagged trades, the sign of
   (S.close − 20-day SMA of daily closes at the prior close) → share with-drift vs against; R/t of each (report only).
   If the SMA is not already a feature, compute it from the daily closes of the loaded bars (RTH close 15:59 bar of
   each trading day; bars ≤ S only).
4. **hlc3 disagreement:** share of trades where VP9_h ≠ VP9, and the R/t of the trades flagged by one but not the
   other (approximation-sensitive trades).

## Step 3 — engine confirmation of the pre-named cell (London primary)
`scripts/t27_c1.py --cell T47_vp9_london --config config/t31_london.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T47_volume_profile/battery/flags/VP9_LONDON.csv --output runs/ENGINE_vp9_london.json
--trades-out runs/ENGINE_vp9_london_trades.csv --phantoms-out runs/ENGINE_vp9_london_phantoms.csv` + engine_confirm
(anchor 8d45338). Booked = base minus flagged trade by trade; phantoms = flagged set (±0.1R); stamp stated. If VP9
reaches stage 2 in another market, confirm that cell too.

## Return (raw)
VP9 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok;
kept gross/t; stage 1; p ALL/IS/HO (stratified + cross-check); reverse p; the same for VP9_w, VP9_h, prth-only; the
four descriptive rows; engine confirmation line; stamp; paths. **No verdict.**
