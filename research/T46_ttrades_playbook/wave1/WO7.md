# WORK ORDER #7 — T46.A5 (weekly bias) and T46.A4 (daily-open premium/discount) — sign rows

Issued 2026-10-27 after the C1-s0 / B4 verdicts. Same scorer and side-stratified null (2,000 draws, seed 1),
`phantom-null` cross-check. RAW numbers, no verdict. These are PREREG sign-screen rows: score them exactly like
the others (stage 1, stage 2, cousin) so the record is complete; Fable writes the sign row.

1. **A5.** Primary `A5_<M>` × Asia, London, NY-c2 + NY-noc2 (report). Cousin = `A2_cousin_pw` — already scored in
   WO#5: cite those numbers, do not re-run. Descriptive per market × half: wbias state (+1 / −1 / 0) × side → n,
   R/t, WR; the flagged set by branch (PWL-rejected / PWL-accepted / PWH-rejected / PWH-accepted) × side;
   day-of-week of the flagged setups (Tue-Fri counts only — Monday can never flag; a sanity check).
2. **A4.** Primary `A4_<M>` (Asia 18:00 open, London 00:00 open, NY 09:30 open) × Asia, London, NY-c2 + NY-noc2.
   Cousin `A4_cousin` (session open: Asia 20:00, London 02:00, NY 08:30). Descriptive per market × half:
   `a4_diff` (S.c − O) quintiles × side → n, R/t, WR (is there any premium/discount gradient at all?); the
   flagged-vs-kept gap in R/t against the power MDE gap (.234 Asia / .225 London) — PREREG W1.9 requires the gap
   ≥ the MDE gap to be called anything but uninformative.
3. **Engine confirmation:** only if a cell reaches stage 2 (none pre-named for sign rows). Record stamp + engine
   diff if run.
4. **Return (raw), A5 then A4:** per market × ALL/IS/HO n_flag, flagged net (WR), G, ON, kept WR, flagged/kept
   R/t, side split; years + years_ok; kept gross/t; stage 1; p (stratified + cross-check); reverse p; cousin +
   cousin_ok; the descriptive tables; paths. No verdict.
