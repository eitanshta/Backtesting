# T51 wave 2 — PREREG (2026-11-22, before any run)

Same harness, window, friction, roll handling, bounds and verdict rule as PREREG.md (wave 1).
Code: `run2.py` (imports the wave-1 engine; engine gained break-even, stop-entry orders and a per-order risk cap,
all off for wave-1 strategies).

## K — Dirk's core reversal model (L01, L02, L03, qpc, gdv, dck)
Session liquidity levels (ET): prior NY 09:30–16:00 H/L; Asia 20:00–24:00 H/L; London 02:00–05:00 H/L.
A level is "untaken" until price trades beyond it after its range is complete.
Killzones and the levels they hunt: **Asia 20:00–24:00** (prior NY), **London 02:00–05:00** (Asia, prior NY),
**NY 09:30–11:10** (London, Asia, prior NY). Long described; short mirrors.
1. **Sweep**: inside a killzone a 1m low trades below an untaken low level. Sweep extreme = lowest low since,
   updated on every new low.
2. **Order block (Dirk's L02 definition)**: the uninterrupted run of black candles ending at the sweep-extreme
   candle (the extreme candle included if black). OB line = top of their bodies (max open). No run → no setup.
3. **Confirmation**: a 1m candle CLOSES above the OB line within 30 bars of the extreme. A new low below the
   extreme first → back to step 1 with the new extreme.
4. **Entry**: resting buy at the OB line (the retest), 1 tick slippage. Cancelled after 30 bars, at the
   killzone end, or if price makes a new low first.
5. **Stop** = sweep extreme − 1 tick (risk 4–30 pts). **Target** = nearest untaken opposite-side level
   (session highs) ≥ 2R away; none → no trade. Time exit at the killzone end.
Variants: **K** as above; **K2** + an inverse FVG — a bearish 1m FVG inside the 30 bars before the extreme
whose top the confirmation candle closes above (Dirk: "OB + IFVG"); **KM** = K, fill only in a macro minute
(:50–:10); **KMB** = KM + stop to break-even once price runs +1R.

## B — 15m sweep → one 5m candle → entry (nyb 2026-05-07)
1. 15m swing high = a completed clock-aligned 15m candle whose high exceeds both neighbours, within the last
   16 candles, untaken. A 1m high above it = **pierce** (extreme = highest high since).
2. **Confirmation**: the first completed clock-aligned 5m candle, from the pierce's bucket on, that is bearish.
3. **Entry** (1m as a proxy for Dirk's 30s): the first bearish 1m FVG after confirmation whose candle closes
   below the swept level → market short at its close. Stop = extreme + 1 tick. A new high resets to step 2.
   Setup expires 60 min after the pierce. Long mirrors with swing lows. No session filter (Dirk: "anywhere").
Variants: **B1** target 1R (Dirk's "no-brainer"), **B2** target 2R.

## D — CPI 8:30 straddle (bkg 2026-02-12, L08)
CPI release days from the BLS archive (11 in the window: 2025-10-24, 12-18, 2026-01-13, 02-13, 03-11, 04-10,
05-12, 06-10, 07-14, 08-12, 09-11). P = close of the 08:29 bar. Buy stop at P+30, sell stop at P−30 (OCO,
first touched fills; fill at max(level, open) + 2 ticks news slippage). Stop = P (back to the reference),
target = +50 pts from the level (Dirk: "assume 50 captured"). Time exit 08:45. Risk cap raised to 35 for D.

## L — 4h-candle open wick model (L03, ujq)
4h candles open at 18, 22, 02, 06, 10, 14 ET. At an open, direction = colour of the previous 4h candle (Dirk:
not against the 4h trend; "most candles have a wick"). Bullish → in the first 30 minutes price must trade below
the 4h open, then a 1m candle closes back above it → market long at the close; stop = low since the open −
1 tick; target 2R; time exit at the end of that 4h candle. Bearish mirrors.
Variants: **L6** only the 06:00 open (Dirk: "a trade every day at 6"), **LA** the 22, 02, 06 and 10 opens.
