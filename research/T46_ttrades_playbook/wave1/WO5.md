# WORK ORDER #5 — score T46.A1 (daily bias) and T46.A2 (PD draw state), plus the deferred A3 × A1 row

Issued 2026-10-27 after the A3 verdict. Same scorer, same side-stratified null (2,000 draws, seed 1),
`phantom-null` cross-check. RAW numbers, no verdict. Score A1 first and write its results before touching A2
(two entries, one order — they share the scan; outcomes are reported separately).

1. **A1 cells.** Primary `A1_<M>` × Asia, London, NY-c2 (verdict) + NY-noc2 (report). Cousin `A1_cousin` (failure-
   to-displace states only). Report row `A1_rep_closure` (closure-only states). Descriptive per market × half:
   bias state at the setup (+1 / −1 / 0) × trade side → n, net R/t, WR (the with-bias vs counter-bias table);
   long/short split of the flagged set.
2. **A2 cells.** Primary `A2_<M>` × Asia, London, NY-c2 (verdict) + NY-noc2 (report). Cousin `A2_cousin_pw`
   (PW levels — **this is also A5's cousin: score it once here, it will be cited in WO#7**). Report row
   `A2_rep_last` (both taken → last side decides). Descriptive: draw state (+1 / −1 / 0) × side → n, R/t, WR;
   split the flagged set by branch (rejection vs acceptance) × side.
3. **Deferred A3 × A1 agreement row (report only, PREREG W1.3):** build an intersection flag file per market from
   the per-trade flags (`[S, S+1min)` rows where the A3 PACKAGE flag AND the A1 flag both hit the trade's side)
   and score it with its own stratified p and reverse p. Not a cell.
4. **Engine confirmations, pre-named London primaries:** A1 (`T46_a1_london`) and A2 (`T46_a2_london`) with
   `t27_c1.py --config config/t31_london.yaml --keep-session --set filter_action=phantom --set
   ext_flags_file=<flag file> --output runs/ENGINE_<x>.json --trades-out … --phantoms-out …`; booked = base minus
   flagged trade by trade, phantoms = flagged set (count equal, net within 0.1R); plus any cell reaching stage 2.
   Record the stamp and the engine diff.
5. **Return (raw), A1 then A2:** per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept
   R/t, side split; years + years_ok; kept gross/t; stage 1; p (stratified + cross-check); reverse p; cousin rows
   + cousin_ok; report rows with p; the state × side tables; the A3 × A1 row; engine lines; stamp; paths.
   No verdict.
