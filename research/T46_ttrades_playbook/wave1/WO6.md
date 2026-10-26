# WORK ORDER #6 — T46.C1 stage 0 (Silver Bullet slice) and T46.B4 (OB body quality)

Issued 2026-10-27 after the A1/A2 verdicts. RAW numbers, no verdict. C1-s0 first, reported separately from B4.

## Part A — C1 stage 0 (a slice, not a phantom; no engine run)
1. From `OFF_ny_c2.csv`: the subset `10:00 ≤ setup_dt < 11:00` AND `fill_dt < 11:00` (bar labels). Report n, WR,
   gross R, net R, per half (IS / HO), per year, long / short, bars_held median, R median — and the same for the
   complement (the rest of NY-c2) so the slice can be compared.
2. Null (report, lane C's stage-2 form): 5,000 random subsets of the NY-c2 base with the slice's trade count per
   half (seed 1); p = share of draws with net ≥ the slice's, per ALL / IS / HO; also the reverse p.
3. Report rows, same stats: neighbour slice 10:30 ≤ setup < 11:30 & fill < 11:30; the presenter's window
   2023-07-03 → 2023-08-18 (slice trades inside it, listed one per line: fill_dt, side, r, outcome, net_rr);
   London 03:00 ≤ setup < 04:00 & fill < 04:00 from `OFF_london.csv`; NY-noc2 10-11 slice from `OFF_ny_noc2.csv`.
4. Return: the slice table, the null p, the report rows, paths (`results/c1_s0.json`).

## Part B — B4 (phantom, same scorer and side-stratified null, 2,000 draws seed 1, `phantom-null` cross-check)
1. Cells: primary `B4_<M>` (no run OR body_max < 0.5) × Asia, London, NY-c2 (verdict) + NY-noc2 (report). Cousin
   `B4_cousin` (0.6). Report rows `B4_rep_norun` (no run alone) and `B4_rep_first` (first candle's body < 0.5).
2. Descriptive per market × half: body_max buckets (no run / < .3 / .3-.5 / .5-.7 / ≥ .7) × (n, net R/t, WR);
   run length (1 / 2 / 3+) × (n, R/t, WR); long/short split of the flagged set.
3. Engine confirmation, pre-named London primary (`T46_b4_london`, `config/t31_london.yaml`, `filter_action=phantom`,
   `ext_flags_file=<B4 London flag file>`); identity checks as before; plus any cell reaching stage 2; stamp + diff.
4. Return: per market × ALL/IS/HO n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years +
   years_ok; kept gross/t; stage 1; p (stratified + cross-check); reverse p; cousin + cousin_ok; report rows with
   p; buckets; engine line; stamp; paths. No verdict.
