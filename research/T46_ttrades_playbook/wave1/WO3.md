# WORK ORDER #3 — score T46.C3 (gating gap CE-invalidated by an earlier candle) ONLY

Issued 2026-10-26 after the B2 verdict (VERDICTS.md). Executor: main Claude. Same scorer (`score.py`), same null
(side-stratified trade-matched, 2,000 draws, seed 1, `phantom-null` cross-check). RAW numbers, no verdict.

1. **Cells.** Primary `C3` (n_ce ≥ 1, side `both`) × Asia, London (verdict) + NY-c2, NY-noc2 (report rows).
   Cousin (a) n_ce ≥ 2 (`C3_cousin`); report row (b) n_in ≥ 1 (`C3_rep_nin`). Use the flag files in `flags/`
   under whatever names WO#1 gave them (list the exact paths in the return).
2. **Descriptive rows** (per market × half): n_ce buckets 0 / 1 / 2 / 3+ × (n, net R/t, WR); the same by gap
   kind (down / up) × trade side (the rule is side-symmetric — show whether the flagged trades split evenly);
   n_in buckets 0 / 1 / 2+.
3. **Engine confirmation, pre-named London primary:** `scripts/t27_c1.py --cell T46_c3_london --config
   config/t31_london.yaml --keep-session --set filter_action=phantom --set ext_flags_file=<C3 London flag file>
   --output runs/ENGINE_c3_london.json --trades-out runs/ENGINE_c3_london_trades.csv --phantoms-out
   runs/ENGINE_c3_london_phantoms.csv`. Try for a clean stamp (commit or stash the concurrent doc edit if it is
   yours; otherwise record the dirt and that `git diff dbf0872 HEAD -- src scripts config` is empty). Booked = base
   minus flagged trade by trade; phantoms = flagged set (count equal, net within 0.1R). Confirm any other cell
   that reaches stage 2.
4. **Return (raw):** per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side
   split; years + years_ok; kept gross/t; stage 1; p ALL/IS/HO (stratified + cross-check); reverse p; cousin (a)
   rows + cousin_ok; report row (b); descriptive buckets; engine confirmation line; stamp; paths. No verdict —
   London reverse signs, if any, are P29-family report rows (PREREG §3).
