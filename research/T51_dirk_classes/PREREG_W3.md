# T51 wave 3 — remaining class ideas + combinations — PREREG (2026-11-23, before any run)

Harness, friction, rolls and verdict rule as before. Code `run3.py` (extends run2.Core / FourH / OneCandle).
One-year screen 2025-10-01 → 2026-10-01; anything net-positive on the pessimistic bound and in more than one
market/month is then run on the unseen 2020-01 → 2025-10 (halves at 2023-06).

## G — standard-deviation target (cyj 03-04 20:06)
On the K sweep-reversal: manipulation leg = from the highest high of the 30 bars before the sweep extreme
(top, "0") down to the extreme ("1") for a long; target = top + 2 × leg (Dirk: "2–2.5 is a very safe target").
Short mirrors. **K_SD**; **K2_SD** = with the inverse-FVG requirement.

## J — 1h FVG filter (kzo 04-11: "if price has not hit a 1-hour FVG level, there is no trade")
The sweep extreme must lie inside a bullish (long) / bearish (short) clock-hour 1h FVG formed in the last
72 hours and not traded into before. **K_SD_J**.

## N — SMT with ES (L02, rbz)
At the NQ sweep, ES must NOT have taken its own level of the same name and side (NQ sweeps, ES holds =
smart-money divergence). **K_SD_S**. ES 1m bars aligned on timestamps (data/ES_1m_2020_2026-10.csv).

## Combined stack — Dirk's full checklist
**K_FULL** = sweep of an untaken session level in a killzone + OB close-through + inverse FVG + 1h FVG hit +
ES SMT + SD-2 target + break-even at +1R. (Macro-only was the worst filter in wave 2, so it is left out; one
extra run **K_FULLM** adds it for completeness.)

## L2X — 02:00 4h-open wick + London rule (L02: "the ideal London trade has the Asia low swept")
L2 (wave 2) but the move below the 02:00 open must also take the Asia low (long; short mirrors with the Asia
high). Checked on 2020-01 → 2025-10 regardless of the one-year result, since L2 was already a lead.

## O — gold on 3m vs 1m (gym 03-22: "for gold 3 minutes is better no matter what system")
GC 1m (2025-05-27 → 2026-05-29, the only gold on disk), A1 one-candle scalp and B1 15m-sweep, on 1m and on 3m
bars. Gold economics: $100/pt, tick 0.1, $2.86 RT, 1 tick slippage; risk bounds scaled by price (0.6–5 pts);
roll splice = jump > 0.5% in one minute.

## News portfolio
CPI alone (pre-specified by Dirk) is the candidate. CPI + PPI (the only other positive event) is reported as a
portfolio, flagged as selected after looking.
