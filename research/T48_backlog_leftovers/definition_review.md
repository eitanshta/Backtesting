# T48 WO#1 — definition review (step 5)

Samples: `scripts/definition_sample.py --n 10 --seed 1` (10 flagged + 10 unflagged base trades, no outcome columns).
Reviewer: `review_defsample.py` — an independent re-derivation from the RAW bar CSVs (plain `csv` loop, first-seen
wins, bars ≥ 2026-10-02 dropped and asserted; no pandas, no `merge_asof`, no `build_calendar.py`, no t48lib bars).
`matches_idea` (y/n) and `note` are filled in each `defsample/*.csv`; numbers in `results/defsample_review.json`.

| entry | sample file | k / 20 matched | "n" on a flagged row | "n" on an unflagged row | detail |
|---|---|---|---|---|---|
| T48.1 B27 NY | `defsample/definition_sample_B27_NY.csv` | 20 / 20 | none | none | r20 recomputed from the 15:59 closes (D = latest close < sd, 20 closes back): max abs diff 0.0; D < sd and D 15:59 < setup_dt on all 20; sign → against equals `flagged` on all 20 |
| T48.1 B27 London | `defsample/definition_sample_B27_LONDON.csv` | 20 / 20 | none | none | as above, max abs diff 0.0 |
| T48.2 B29 London | `defsample/definition_sample_B29_LONDON.csv` | 20 / 20 | none | none | 3rd Friday found by scanning days 15-21 for weekday 4; window [Sun 18:00, Fri 18:00) (start is a Sunday on all 20); in-window & short equals `flagged`; days_to_opex (opex Friday − date(setup+6h)) equals the csv on all 20 |
| T48.3 B33 London | `defsample/definition_sample_B33_LONDON.csv` | 20 / 20 | none | none | cap18 = max(18, 2·vol24_csv) and r > cap18 equals `flagged` on all 20; vol24 window: variant A (1,440 TRs ending AT the fill bar) matches the csv to ±0.01 on **20/20**; variant B (ending at the bar before) 17/20 |
| T48.3 B33 Asia | `defsample/definition_sample_B33_ASIA.csv` | 20 / 20 | none | none | as above; variant A 20/20, variant B 17/20 |

- No definition bug found; nothing was regenerated.
- vol24 window (documentation of the engine's window, not a definition change): the csv `vol24` = mean of the 1,440
  true ranges ending at and including the fill bar (TR uses the previous bar's close).
- Ambiguities for the user: none new from the samples. Declared in PREREG and unchanged: 15:59 close (no roll
  adjustment); 61 RTH dates carry no 15:59 bar (US holidays / early closes, plus 2020-02-28 and 2020-06-30 which have no
  bars at all 15:30-16:30 — data gaps); those dates have no close and D skips them.
- The by-code check re-implements the same written definition; it confirms the code does what PREREG says, not that
  PREREG's definition is what the source meant (B27 / B29 / B33 definitions are the brainstorm's / guessed, PREREG §2).

**checked by the main session on the user's behalf, by code, 2026-10-27; the TradingView visual check was NOT done**
