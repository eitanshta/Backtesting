# T51 wave 5 — Dirk-faithful core reversal model — PREREG (2026-11-23, before any run)

Why: a check of the class transcripts against our code (user question 2026-11-23) found that wave 2's core
model K matched Dirk's order-block definition but differed from his teaching in four places: the entry point,
what counts as liquidity, the trend filter, and his volume-profile rule. Wave 2 also ran on one year only.
This wave codes each of the four his way, on the full RULE 4 window. Code: `run5.py`.

Window: NQ 1m 2020-01-01 → 2026-10-01 (the fresh reserve after 2026-10-02 is untouched). Halves: 2020-01 →
2023-06 / 2023-06 → end. Report Asia / London / New York + total, pessimistic and optimistic same-bar bounds,
net of friction (src/perf: $2.86 RT, 1 tick stop slippage) + 1 tick entry slippage, per year.

## Base K0 (wave-2 K, unchanged, now on 2020+)
Killzones Asia 20:00–23:59, London 02:00–04:59, NY 09:30–11:09. Sweep of an untaken session level (prior
NY / Asia / London high-low as in wave 2) → order block = run of opposite candles into the extreme (≤10), line =
top of their bodies (Dirk L02: bodies, wicks ignored) → a 1m close beyond the line within 30 bars → resting
entry at the line. Stop = extreme ∓ 1 tick, risk 4–30 pts. Target = nearest untaken opposite session level
≥ 2R; none → no trade. Time exit at the killzone end.

## One change at a time (each vs K0)
- **W5a — entry at the FVG / IFVG retest** (Dirk L01/L02/L04: "the order block is not the entry; entry is an
  FVG or inverse FVG"; 03-22: "FVG 50% entry provided a candle closed outside the FVG once before").
  After the order-block close, the zone = the most recent 1m FVG in the trade direction formed from the extreme
  up to the confirmation bar (long: bar[k].l > bar[k-2].h), or, if none, an inverse FVG: a bearish FVG formed in
  the 30 bars before the extreme that the confirmation bar closed above. Entry = resting limit at the zone's
  50%, 1 tick slippage. The "closed outside once" condition is met by construction (the confirmation close is
  beyond the zone). Stop and target as K0; no zone → no trade.
- **W5b — liquidity = any swing, not just session levels** (03-23: "even a weak small wick high counts").
  Add, as sweepable levels, untaken 1m swing points: a 1m high above the 2 bars on each side (low mirror),
  formed in the last 120 bars and at least 5 bars before the sweep bar. Session levels still count.
- **W5c — trend filter from structure** (03-23: "take shorts only" in a downtrend; trend flips on a break of
  the prior swing). 15m fractal swings (3-bar). Trend = up after a 15m close above the latest 15m swing high,
  down after a 15m close below the latest 15m swing low. Trade only setups in the trend's direction.
- **W5d — volume-profile "must be hit" rule** (kzo_b: "a reversal that has not taken anything is random; the
  value area low of the prior main session has to be hit"; ujq: current-session profile from 18:00, ending 15
  min before the macro, updated once an hour). Profiles from 1m volume spread evenly over each bar's range, 1-pt
  rows, value area 70 % around the POC. Levels: prior NY session (09:30–16:00) VAH/VAL, and the current
  session profile 18:00 → (the hour's :45 before the bar's hour, i.e. ending 15 min before the macro at :00).
  A long setup is valid only if the sweep extreme is at or below a VAL + 2 pts (short: at or above a VAH − 2).
- **W5e — macro with Dirk's buffer** (L02: ":50 to :10, five minutes extra in my mind"): entry fills only at
  minutes :45–:15. (Wave 2's macro filter without the buffer was the worst cell.)

## Combined
- **W5_FULL** = a + b + c + d + e.   **W5_FULL_noM** = a + b + c + d.

## Pass bar (fixed now)
A cell passes only if, on the PESSIMISTIC bound, net R is positive in BOTH halves, bootstrap p(mean ≤ 0) < 0.01,
and no session that carries > 25 % of the trades is negative in both halves. A component (a–e) "helps" if it
raises net R per trade vs K0 in both halves. A passing cell is then run on ES 1m (same rules, points scaled by
price) before any claim. Seven cells; no others added after the first look without being labelled post-hoc.
