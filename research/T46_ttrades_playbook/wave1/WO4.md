# WORK ORDER #4 — score T46.A3 (Power of 3 / AMD session state) ONLY

Issued 2026-10-26 after the C3 verdict. Same scorer, same side-stratified null (2,000 draws, seed 1), `phantom-null`
cross-check. RAW numbers, no verdict. PREREG §2 W1.3 + §7 (fallback triggered) are binding:

1. **Judged cells.** London: **C2 = directional piece** (`flags/A3_c2_LONDON.csv` or whatever WO#1 named it —
   list paths). Asia and NY-c2: the **package** (ACC `both` + directional). Cousins for every market: C1 (package on
   the alternative range), C2 (directional only; for London the cousin is the package instead). `cousin_ok` = the
   named cousin(s) G > 0 in both halves (PREREG: a package PASS needs C1 AND C2 > 0 both halves; London C2 PASS
   needs the package and C1 > 0 both halves).
2. **Report rows (score and print, not cells):** ACC-only (`A3_rep_acc`) per market — this row is the P29 family's
   reading (PREREG §3; London especially); first-excursion-only (`A3_rep_first`); NY-noc2 package. Give each row
   its own stratified p and reverse p. **Do NOT compute the "package × A1 agreement" row yet** — it would reveal
   part of A1; it is deferred to WO#5.
3. **Descriptive (per market × half):** by state at the setup (ACC / dir +1 / dir −1) × trade side: n, net R/t,
   WR — the 3 × 2 table that shows which piece carries any G; long/short split of each judged cell; share of
   flagged setups per state.
4. **Engine confirmation, pre-named: London judged cell (C2 directional)** — `t27_c1.py --cell T46_a3c2_london
   --config config/t31_london.yaml --keep-session --set filter_action=phantom --set ext_flags_file=<A3 C2 London
   flag file> --output runs/ENGINE_a3c2_london.json --trades-out … --phantoms-out …`. Booked = base minus flagged
   trade by trade; phantoms = flagged set (count equal, net within 0.1R). Plus any other cell that reaches stage 2.
   Record the stamp and the engine diff as before.
5. **Return (raw):** per judged cell and cousin, per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR,
   flagged/kept R/t, side split; years + years_ok; kept gross/t; stage 1; p (stratified + cross-check); reverse p;
   cousin_ok; the report rows with p; the state × side table; engine line; stamp; paths. No verdict.
