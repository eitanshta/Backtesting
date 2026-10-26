# WORK ORDER #8 — VP12 / VP14 any-touch report rows, battery-level correction, closing inputs

Issued 2026-10-27 after the VP6 / VP1 sign rows were written. Executor: main Claude. Everything here is a report row
or a summary input; no new cell. Return RAW numbers. Working folder `research/T47_volume_profile/battery/`.

## Step 1 — VP12 / VP14 any-touch report rows (PREREG §7a: descriptive only; no "proceed" can be earned)
From `flags/VP12_any_<M>.csv` (Asia 49, London 38, NY-c2 92, noc2 331) and `flags/VP14_any_<M>.csv` (NY-c2 50,
noc2 194): the KEEP set (= the flagged setups) × half → n, WR, gross R, net R, R/t, side split, per year; vs the rest
of the market (R/t, WR). Run `wave1/score.py` on the files too (the phantom G of the keep set is just −its net; the
stratified p of the keep set's net vs random same-count sets is the number I want — report `p_reverse_posthoc` as
"keep set better than random" and `p` as "worse"). Save `results/results_VP12_<M>.json`, `results_VP14_<M>.json`.
Also: the nearest-level kind of each kept trade (pRTH / pON / pW × VAH / VAL) → n, R/t (ALL only).

## Step 2 — battery-level correction (PREREG §4)
Table of the **11 verdict cells'** stratified p_ALL (VP2 ×3, VP8 ×3, VP9 ×3, VP4 London, VP4 NY) with Holm-Bonferroni
adjusted p (m = 11), and the same table for the 10 sign rows (information only). Romano-Wolf is NOT run (no cell reached
stage 2). Save `results/holm.json`.

## Step 3 — closing inputs (`results/closing_inputs.json` + a printed table)
1. Tally per entry × market: row type (cell / sign / P31 / slice), stage 1, stage 2, cousins ok, verdict class.
2. Every engine-confirmation line (VP2 Asia, VP7 Asia, VP8 London, VP9 London, VP4 Asia, VP6 London): booked n / net,
   phantom n / net, identity TRUE/FALSE, stamp.
3. The leads/signs table, outcome numbers as already reported (no new outcome): (a) London reverse signs by wording
   (VP2 HO, VP7, VP9 IS, VP4 extremes row, VP1, + the T46 six) with reverse p; (b) NY ICT-direction rows (VP2 noc2,
   VP7_d, VP8 all wordings, VP9 IS, VP5-NY) with ON per half and p; (c) Asia P31 restatements (VP4, VP6, T26 range
   flag) with Jaccard and reverse p; (d) Asia short-side weakness rows (VP9 quadrant, VP6 z-bands, VP1 n = 1 shorts).
4. Artefact inventory: every file under `battery/` with one line each (for the T47 README / START_HERE update the
   main session will write).
5. The tool-defect note for the src fix after the battery (ruling §7b): the 26 affected pON rows from `tie_impact.json`
   as a regression list.

## Return (raw)
The VP12/VP14 keep-set rows; the Holm table; the three closing tables; the inventory; paths. **No verdict** — I write
the VP12/VP14 rows and the closing summary in `VERDICTS.md`, then the handback to the user's session.
