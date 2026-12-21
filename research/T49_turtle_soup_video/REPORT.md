# T49 — 5m turtle soup + displacement, 1:1 — REPORT (2026-11-09)

Run: `python research/T49_turtle_soup_video/run.py` at code 422d803 (runner untracked), NQ 1m
2020-01-01 → 2026-10-01. Results: `results/results.json`, trade lists `results/primary_*_trades.csv`.

## Verdict: the 70% claim did NOT reproduce. Did not pass on any of 16 mechanical definitions.
- NY-AM (the author's window), all 16 cells: WR 48.3–51.9%, net −20.6R … +12.0R over ~6.7 years.
  Best cell (N10 fvg_brk, 54.3% HO) is 1 of 16 and 49.7% IS — a selection effect, not a pass.
- Primary (N5 fvg) NY-AM: 470 trades, WR 48.5% (IS 47.2 / HO 50.0), net −8.3R. Coin-flip direction
  on the SAME entries and stops: 52.8%, +17.5R — the setup does no better than a random side.
- RULE 3 (primary, all sessions): Asia 919t 49.1% −39.2R · London 996t 50.6% −10.8R ·
  New York 861t 49.6% −4.7R; both halves ~50% in every market.
- By year (primary NY-AM): 52 / 47 / 47 / 40 / 45 / **63 (2025)** / 41 (2026). The video's months
  are from 2025, the one good year in seven.
- Small samples: 14 of 81 months (17%) show ≥ 70% WR on pure ~50% behaviour; median month 50%.
  A ~15-trade month at a true 50% reaches ≥ 11/15 wins ~6% of the time — before any discretion.
- Video months, mechanically: Jun 2025 6t 50%, Aug 2025 4t 50% (he took ~15 each by hand).
- "Trail to breakeven after +0.5R" (as in the video): wins 31.9%, losses 35.1%, net −14.8R —
  raises a 'not-lost' rate, lowers expectancy.

## Why 1:1 makes this easy to judge
At a fixed symmetric 1R/1R bracket, a random entry wins ~50%. A real 70% would be a massive edge
(+0.4R/trade); every mechanical reading sits at 50%. The video's 73% comes from discretion
applied with the chart visible (faded setups, re-placed stops, SMT early closes counted as wins,
missed trades counted as wins) on ~30 trades in a strong month for longs-and-reversals.

## Not tested (pre-listed as discretionary)
SMT vs ES early-close / veto, premium/discount, "clean" vs internal level judgement, news filter,
FVG-retrace entry (changes R, not the 1:1 symmetry). The way to test the discretion is the trader's
own trade list scored against these mechanical signals.

## Addendum 2026-11-09 — the trader's 13 replay screenshots (Oct 2026, MNQ 5m, TradingView Replay)
10 W / 3 L (77%), all longs/shorts at 1R, entries 09:30-11:15 ET, R 46-145 pt (median ~65).
- 12 of 13 are on/after 2026-10-02 = the fresh reserve and beyond the data on disk; only Oct 1 is
  checkable: long 30,619.5 / stop 30,531.5 / TP 30,707.5 matches our bars (entry = close of the
  11:10 sweep candle, TP hit 13:15) — a real W.
- Sample: P(≥10/13 | 50%) = 4.6%; mechanically 17% of months show ≥70%. One month cannot separate
  skill from luck. No record of the ~9 skipped trading days, so selection is unauditable.
- 2 of 3 losses (Oct 9, Oct 23) were wicked out by the sweep itself (stop placed near the liquidity
  line, inside the wick), then ran through TP — consistent with honest blind replay.
- New mechanical variant from his entries: the sweep candle IS the displacement (`self05`, `self1`,
  `self05_or_fvg`), stop at its wick. 12 more cells, NY-AM WR 42.6-51.3%, no pass; all markets ~50%.
