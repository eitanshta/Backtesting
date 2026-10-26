# WORK ORDER #4 — score T47.VP8 (acceptance outside prior value → don't fade it) ONLY

Issued 2026-10-27 after the VP7 sign rows were written. Executor: main Claude. Score **VP8 only**; VP9/VP4/VP6/VP1
outcomes stay unseen. Return RAW numbers, no verdict. Working folder `research/T47_volume_profile/battery/` (absolute
paths). VP8 rows are verdict cells (27-40 % flagged), underpowered by the yardstick.

## Step 1 — score VP8
Per market (ASIA, LONDON, NEWYORK = ny_c2, NEWYORK_noc2 report), unchanged `wave1/score.py`:
```
score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP8_<M>.csv \
  --cousin flags/VP8_c_<M>.csv \
  --report o=flags/VP8_o_<M>.csv --report devpoc=flags/VP8_rep_devpoc_out_<M>.csv \
  --save results/results_VP8_<M>.json
```
(`--cousin` = 30/120; VP8_o (prior-overnight VA) comes back as a report row with per-half G, p, side split — I apply
the §1.8 cousin rule to both.) Cross-check the primary's p with `phantom-null --strata market,side,half` (±.01).

## Step 2 — descriptive rows (`results/desc_VP8.json`; outcomes read only here), per market × half
1. **Acceptance state × side table:** state = above-VAH accepted (n_above ≥ 60) / below-VAL accepted / inside-or-mixed
   × long / short → n, net, R/t, WR. (The flag vetoes the fade AGAINST acceptance; the with-acceptance trades are the
   complementary keep set — report both, no new cell.)
2. **Count distribution:** share of trades with n_above (or n_below) strictly between 0 and 120, and the R/t of the
   flagged trades split at n ≥ 100 vs 60-99 (a bimodality check for the 60/120 parameter).
3. **Time in acceptance:** for flagged trades, minutes since the FIRST close outside the prior VA in the current
   Globex day (bars ≤ S; 18:00 start) in buckets < 60 / 60-180 / 180-480 / > 480 → n, R/t, WR.
4. **London split by the T45 ru20 set** (as VP7 row v): VP8-London flagged IN vs NOT IN
   `research/T45_range_used/runs/PH_london_phantoms.csv` (join fill_dt + side) → n, R/t, WR per half.
5. **VP8 ∩ VP7 split:** flagged trades that are also VP7-flagged vs VP8-only → n, R/t, WR (ALL only).

## Step 3 — engine confirmation of the pre-named cell (London primary)
`scripts/t27_c1.py --cell T47_vp8_london --config config/t31_london.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T47_volume_profile/battery/flags/VP8_LONDON.csv --output runs/ENGINE_vp8_london.json
--trades-out runs/ENGINE_vp8_london_trades.csv --phantoms-out runs/ENGINE_vp8_london_phantoms.csv` + engine_confirm
(anchor 8d45338). Booked = base minus flagged trade by trade; phantoms = flagged set (±0.1R); stamp stated. If VP8
reaches stage 2 in another market, confirm that cell too.

## Return (raw)
VP8 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok;
kept gross/t; stage 1; p ALL/IS/HO (stratified + cross-check); reverse p; the same for VP8_c, VP8_o, devpoc; the five
descriptive rows; engine confirmation line; stamp; paths. **No verdict.**
