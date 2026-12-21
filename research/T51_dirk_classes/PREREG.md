# T51 — Dirk's class methods as complete strategies (wave 1) — PREREG (2026-11-22)

Source: `Trader Classes/REVIEW.md` (tests A, C, E, F, H, I) and the session summaries it cites.
These are STANDALONE strategies taken from the classes, not changes to S6. Written before any run.

## Common harness (`research/T51_dirk_classes/sim.py`)
- Data: NQ 1m, `data/NQ_1m_10yr.csv` + `data/NQ_1m_oos.csv` stitched (bar_window.load_window).
  **Window: 2025-10-01 → 2026-10-01** (one year, user's choice; the fresh reserve after 2026-10-02 is not touched).
- Bars are ET. A Globex day runs 18:00 → 16:59; every open position is flattened at the 16:59 bar close.
- One position at a time per strategy. Orders/fills use only information from bars already closed,
  except resting orders, which fill on the bar that touches their price.
- Fills: every entry gets 1 tick (0.25) adverse slippage (Dirk enters at market after the touch).
  A resting order is cancelled if the bar that would fill it OPENS beyond its stop.
- Exits: stop and target are resting; if one bar spans both, two bounds are reported:
  **pessimistic** (stop first; also no target credit on the entry bar) = headline, and **optimistic**
  (target first) = upper bound. Gap through the stop exits at the open.
- Friction (src/perf.py, NQ full size): $20/pt, $2.86 round trip, +1 tick slippage on stop/flatten exits.
- Harness bounds (not Dirk's, documented): risk must be 4–30 points (Dirk: ~20, 30 absolute max).
- Reported per market by FILL time (src/sessions: ASIA 16:00–02:00, LONDON 02:00–09:30, NEWYORK 09:30–16:00)
  and total: trades, win rate, gross R, net R, net R/trade, max drawdown (R), by month.

## A1 — One-candle 1R scalp, Dirk's level (cyj 2026-03-04 18:18 session)
Short side (long mirrors with black candles and lows):
1. Track only white candles (close > open). A **candidate** is a white candle whose CLOSE is above the HIGH
   of the previous white candle. A newer qualifying white candle replaces the candidate (and cancels its order).
2. Level L = candidate LOW (Dirk: "we look at the wick"). Stop = candidate HIGH + 1 tick.
3. **Break**: a later black candle CLOSES below L. Then a resting sell is placed at L (the retest).
4. Entry when price trades back up to L. Target = 1R. No bias, no session or macro filter.
5. The order is cancelled if price trades above the stop first, on replacement, after 60 bars, or at 16:59.

## A2 — One-candle 1R scalp, Moshe's level (puo 2026-05-24, Hebrew)
Same as A1 except L = candidate OPEN (the origin end of the body; Moshe: "I put it at the open price").

## I — A1 inside macro windows only (the macro-filter test)
A1, but an order may only FILL in a macro minute (:50–:59 or :00–:10).

## C — "Fair-price" session lines, break and retest (tpo 2026-07-24)
1. Lines = BODY (min/max of open, close) of the 1m candles at 16:59, 19:59, 02:59, 09:29. Each becomes
   active when its candle closes and lasts until 16:59 of the Globex day (the 16:59 line serves the
   next day). A new line whose midpoint is within 5 points of an active line is dropped.
2. Long: a candle closes above a line's top → resting buy at the line top (retest). Stop = min(break
   candle low, line bottom) − 1 tick. Target = bottom of the next active line above.
   Short mirrors. No line beyond → no trade. Reward must be ≥ 2R (Dirk: needs room, level-to-level).
3. Order cancelled if the stop trades first, after 60 bars, or at 16:59.

## E — 9:30 NQ bias toward the midnight open (bap 2026-01-30, L05)
1. M = open of the 00:00 bar, P = open of the 08:30 bar, X = open of the 09:30 bar. If |M−P| > 30 pts,
   ignore P. X above all levels → shorts only; below all → longs only; otherwise no trade.
2. Entry 09:30–10:10: the first 1m FVG in the bias direction (short: high[i] < low[i−2]); market at that
   candle's close. Stop = extreme since 09:30 ± 1 tick. Target = M. Need reward ≥ 1R.
3. Time exit 11:10. One trade per day.

## F — Untaken session level at 9:30 (L03, L02)
1. Asia = 20:00–23:59 (previous evening), London = 02:00–04:59. A level is TAKEN if price traded beyond it
   after its session ended and before 09:30. If exactly one of the four is untaken: bias toward it.
2. Entry, stop, exit as E; target = the untaken level; need reward ≥ 1R.

## H — 1h sweep vs close, next-hour entry (L04)
1. At each hour close: swing low = most recent 1h fractal low among the prior 6 hours (low below both
   neighbours). Long signal if the hour's low < swing low and its close > swing low. Short mirrors.
2. Next hour, first 30 minutes: price must first trade below that hour's open (form the wick), then a 1m
   candle closes back above the open → market long at the close. Stop = the hour's low so far − 1 tick.
   Target 2R. Time exit at the end of that hour (Dirk predicts one candle). Short mirrors.

## Verdict rule
A strategy "looks alive" only if it is net positive after friction on the PESSIMISTIC bound in total
AND not carried by one market AND not by one month. One year is a screen, not proof: anything alive
goes to 2020→2026 halves (RULE 4) before any conclusion. A failure reads "did not pass on this
definition", never "the idea is dead" (several definitions are my mechanical reading of discretion).
