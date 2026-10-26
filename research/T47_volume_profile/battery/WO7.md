# WORK ORDER #7 — score T47.VP6 (VWAP band) and T47.VP1 (confluence size tilt)

Issued 2026-10-27 after the VP4 verdicts were written. Executor: main Claude. Both entries are pre-registered SIGN ROWS
(VP6 ≥ 50 % flagged everywhere; VP1 underpowered by construction) and are independent, so they go in one order.
Return RAW numbers, no verdict. Working folder `research/T47_volume_profile/battery/` (absolute paths).

## Part A — VP6
1. Per market (ASIA, LONDON, NEWYORK = ny_c2, NEWYORK_noc2 report), unchanged `wave1/score.py`:
   ```
   score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP6_<M>.csv \
     --cousin flags/VP6_c_<M>.csv --report side=flags/VP6_rep_side_<M>.csv --save results/results_VP6_<M>.json
   ```
   Cross-check the primary's p with `phantom-null --strata market,side,half` (±.01).
2. Descriptive (`results/desc_VP6.json`), per market × half: (i) `vp6_z` buckets (< −2 / −2..−1 / −1..0 / 0..1 /
   1..2 / > 2) × side → n, R/t, WR; (ii) the kept set (beyond ±1 sd on the fade side) × side → n, R/t, WR; (iii)
   Asia P31 split: VP6-Asia flagged IN vs NOT IN the A4-Asia set → n, R/t, WR per half; (iv) Jaccard of VP6 with VP4
   per market (both are dev-anchored; outcome-free).
3. Engine confirmation (London primary, identity): `scripts/t27_c1.py --cell T47_vp6_london --config
   config/t31_london.yaml --keep-session --set filter_action=phantom --set
   ext_flags_file=research/T47_volume_profile/battery/flags/VP6_LONDON.csv --output runs/ENGINE_vp6_london.json
   --trades-out runs/ENGINE_vp6_london_trades.csv --phantoms-out runs/ENGINE_vp6_london_phantoms.csv` + engine_confirm
   (anchor 8d45338).

## Part B — VP1 (size tilt, exact re-score; PREREG §2.7)
1. Write `tilt_score.py` (model: `scripts/d4_vol_sizing.py`; reuse `tilt_power.py`'s scoring function if it is the
   same rule): per market list, weight w = 0.5 / 1.0 / 1.5 for `vp1_n2` = 0 / 1 / ≥ 2 (joined from
   `features_<M>.csv` on setup_dt + side), renormalised to mean 1.0 over the market's list; net per trade from
   `net_rr`; **gain = Σ w·net − Σ net** for ALL / IS / HO and per year (2020-26); years_ok = gain_year ≥ −0.5;
   max drawdown of the tilted vs base stream per half; stage-1 (tilt) = gain_IS ≥ 0 ∧ gain_HO ≥ 0 ∧ one > 0 ∧
   years_ok ≥ 4 ∧ dd_tilt ≤ 1.5 × dd_base in each half. **Null:** the weights shuffled within (year × side) strata,
   1,000 draws, seed 7, p = (k+1)/(n+1) with k = draws whose gain ≥ the real gain, for ALL / IS / HO. Cousin: the same
   with `vp1_n4` (tol 4 pt). Report rows: prior-profiles-only n (`vp1_n2_prior`); a 2-class map (0.5 / 1.0, n = 0 vs
   n ≥ 1) — the map the data effectively has.
2. Run for ASIA, LONDON, NEWYORK (ny_c2), NEWYORK_noc2 → `results/results_VP1_<M>.json`.
3. Descriptive (`results/desc_VP1.json`): (i) n-class × side → n, net, R/t, WR per half (n = 0 / 1 / ≥ 2); (ii) for
   n ≥ 1 trades, R/t by the kind of the nearest level (dev VAH/POC/VAL vs prior-RTH vs prior-overnight vs prior-week;
   first-listed name in `vp1_levels`); (iii) the level-name frequency table among n ≥ 1 trades.

## Return (raw)
VP6 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok;
kept gross/t; stage 1; p (stratified + cross-check); reverse p; the same for VP6_c and the side row; the four
descriptive rows; engine line; stamp. VP1 per market: base net, tilt net, gain ALL/IS/HO, per year + years_ok, dd
base/tilt per half, stage 1, p ALL/IS/HO; the same for the 4-pt cousin, the prior-only row and the 2-class map; the
three descriptive rows; paths. **No verdict.**
