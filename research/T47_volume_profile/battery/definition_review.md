# T47 Wave L — definition review (WO#1 step 4)

**Checked by the main session on the user's behalf, by code, 2026-10-27; the TradingView visual check (TEST_IDEAS
step 1) was NOT done.** (Executed by the main session's executor agent, acting for the main session.)

Method. `scripts/definition_sample.py --features features_LONDON.csv --flag-col <flag> --n 10 --seed 1` per entry
(London had ≥ 10 flagged rows for every entry, so no Asia sample was needed). Every sampled trade's levels were then
re-derived by `rederive.py`, an INDEPENDENT brute-force leg that makes no `src.volume_profile` call. It has its own CSV
loader and its own window calendar. It shifts bars into S's contract by looping over the roll calendar (data). It
builds a per-bar uniform tick-spread histogram in exact `Fraction` arithmetic, takes POC with ties to the middle row,
grows a TradingView 70 % value area, and computes an hlc3 VWAP/sd from 18:00. The flag was re-decided from those
independent levels and printed in `note` (full log: `defsample/review.log`), and I read the PREREG §2 rule against
each printed line. The one input taken from the tool is the dev HVN peak list (VP2), because the Gaussian-smoothed
peaks are not brute-forced. pRTH/pON POCs on the VP2 path are independent.

| entry | matched | "n" on a flagged row | what the printed levels show |
|---|---|---|---|
| VP2 | 20/20 | 0 | path strictly inside (line−R, line−0.25R) / mirror; flagged rows hold ≥ 1 dev-HVN peak or prior POC on the path (e.g. 2024-06-21 short 19989, R 39.5, node 19975 s=.79); unflagged rows have none. A node exactly AT the line (2021-03-08, 12428.0) is correctly not a flag (0.25R exclusion) |
| VP7 | 20/20 | 0 | shape30 from POC position in the dev range (P > .65, b < .35); flagged rows are P/b on both sides, unflagged D (e.g. pos .367 → D) |
| VP8 | 20/20 | 0 | 120 closes (shifted) vs the pRTH VA; short needs n_above ≥ 60, long n_below ≥ 60; e.g. long with 37 below → 0, short with 80 above → 1 |
| VP9 | 20/20 | 0 | flagged only when the line is above BOTH (short) / below BOTH (long) of pRTH POC and dev POC; split rows → 0 |
| VP4 | 20/20 | 0 | sign of line − dev POC vs side (short below / long above → 1); e.g. long −1.50 → 0, long +2.50 → 1 |
| VP6 | 20/20 | 0 | z = (line − vwap)/sd; short flagged z < +1, long z > −1 |
| VP1 | 20/20 | 0 | names of the 12 levels within 2 pt (inclusive), with multiplicity (e.g. prth.poc and dev.poc both 18340.25 → n=2) |

**No definition change** was made, and no sample was regenerated.

**Independent re-derivation (step 3.3).** 140 trades × 16 levels: dev POC/VAH/VAL/high/low, pRTH/pON/pW POC/VAH/VAL,
and the hlc3 dev/pRTH POC. Every level equals the tool's value to the tick except **one profile**: the London
2025-11-04 07:59 pON, where VAH differs by 10.75 and VAL by 1.25 while POC is equal. Cause: an exact tie in the value-area
expansion (two rows of 16.571929824561… volume). The tool's cumsum-built histogram carries 8e-14 noise there, so it
grows one side instead of "tie → both" (`rederive.json`, `tie_impact.json`). Over the whole base this changes 26
setup rows (pON VAH/VAL; Asia 2, London 5, NY-c2 1, NY-noc2 18) and **no primary flag**. One cousin flag changes:
VP2_a NY-noc2, 0→1, a report row. With a 1e-9-relative tie tolerance patched in-process, the tool equals the exact
brute force on all 2,240 comparisons. VWAP max |diff| 4.4e-11 and sd 1.4e-13 (float). The sampled flagged rows are
unaffected (the 2025-11-04 row is a VP7 sample and does not use pON).

## Open for the user / Fable (not decided here)

1. **VP12 / VP14 keep sets are EMPTY in every market (0 of 49 / 38 / 92 / 331 any-touch rows; VP14 0 of 50 / 194).**
   The first-tap rule ("no earlier bar of the day had low−2 ≤ level ≤ high+2") cannot hold at S6's line. The line is
   the setup candle's low (short) / high (long), and the bars just before S trade through it: the most recent touch
   is bar S−1 in 29/49 Asia, 28/39 London and 64/94 NY-c2 hits, and within 3 bars in 46/49, 35/39 and 83/94. The
   *first* touch of the day came a median 126 (Asia) / 478 (London) / 495 (NY) bars before S
   (`vp12_diagnostic.json`). The definition was NOT widened. A wording that can be non-empty (e.g. first tap judged
   at the sweep extreme, or the touch episode ending before the setup's own swing) is a new pre-registered entry.
2. The WO literal (the NEAREST level's own first tap) and the PREREG wording (ANY level within 2 pt that is first-tapped)
   differ on 0 rows (moot while keep = 0).
3. The VP8 counts are almost always 0 or 120. Price sits wholly inside or wholly outside the pRTH VA for two hours,
   so the 60/120 vs 30/120 cousin moves few trades (Asia 286 vs 329 flagged).
4. The tool's float tie-break (above): whether to make `value_area` / `histogram` tie-exact is a tool decision (src/ was not
   edited). It is immaterial to every primary flag set on this base.
