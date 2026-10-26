# T46 Wave 1 — definition review

Checked by the main session on the user's behalf, 2026-10-26 (user's instruction: they do not do the validation).

Method: `scripts/definition_sample.py --n 10 --seed 1` on `features_LONDON.csv` for every primary entry; each
sampled trade re-derived by `review_samples.py`, a SEPARATE direct scan of the raw bars (its own TD/week/range code,
not features.py's), and the printed levels read by eye against the PREREG §2 wording. `note` holds the levels.

| entry | matched | flagged "n" | notes |
|---|---|---|---|
| B2 | 20/20 | 0 | flagged = exactly 1-tick sweeps of the previous candle (side-correct) |
| C3 | 20/20 | 0 | gap / CE / closes beyond CE between candle 3 and S agree; every S closes inside its gap |
| A3 | 20/20 | 0 | Asia range 20:00-23:59 (240 bars), last-excursion state, ACC = no excursion yet |
| A1 | 20/20 | 0 | P / P2 levels, closure then sweep-fail order; bias 0 rows unflagged |
| A2 | 20/20 | 0 | PDH/PDL vs today's running H/L incl. S; both/none taken = 0 |
| B4 | 20/20 | 0 | run per `_protected_swing`; "no run" rows = neither S nor prev is up-close (short) |
| A5 | 20/20 | 0 | Monday = 0; daily-close confirmation vs PWH/PWL |
| A4 | 20/20 | 0 | London anchor = 00:00 bar open |

No definition change. Nothing genuinely ambiguous for the user. Observations (no change made): B4's "no run" is
14-17 % of setups per market (component reported separately); A3 London ACC is only 9.8 % of setups (most London
setups come after an excursion from the Asia range), so the package's 64 % flagged share is mostly the directional piece.
