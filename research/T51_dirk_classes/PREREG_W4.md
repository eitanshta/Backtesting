# T51 wave 4 — Fable's plan, 15 pre-registered cells — PREREG (2026-11-23, before any run)

From the one-time Fable advisory (focus on event/time structure; no more pattern re-definitions). Budget: 15
cells. A NEW claim needs: both halves (2020-01→2023-05 / 2023-06→2026-09) positive, ES agrees, and p < 0.01
(bootstrap of mean R/trade) — "both halves positive" alone is not enough. Code: `wave4.py`.

## E1 — CPI execution realism (ticks, 21 releases, MNQ and MES) — 4 cells
CPI straddle 30/50 (MES: same as a % of price), P = last print before 08:29:50, stop at the opposite level.
Entry fill variants: (a) worst print within 1 s after the trigger second, (b) within 2 s, (c) stop-limit 10 pts
through the level (fills at the first print inside [level, level±10]; if price never prints inside, missed),
(d) stop-limit 20 pts. Headline on RAW ticks (no bad-print filter); cleaned shown beside it. Missed fills: report
whether they were winners. Pass: (b) positive on MNQ and on MES.

## E2 — post-release drift, no stop-entry (1m bars, NQ + ES, all 80 CPI; other events reported) — 4 cells
P = 08:28 close. At the close of 08:31 (variant 08:35), move = close − P. If |move| > 30 pts (ES: same %):
**continuation** = enter in the move's direction at that close (+1 tick), stop = P; **fade** = enter against it,
stop = extreme since 08:29 ± 1 tick. Exit 09:25 close. Cells: {continuation, fade} × {08:31, 08:35}.
Null: the same rule at the same times on non-event weekdays. Pass: both halves, ES, beats the null, p < 0.01.

## E3 — volatility-scaled straddle offset (bars, CPI) — 1 cell
Offset = 3 × median 1m range of the 08:00–08:28 bars; target = 5/3 × offset; stop at the opposite level.
(The price-% cell 0.12% / 0.20% already ran in wave 3: +3.9R / +5.4R by half, before the P fix — rerun shown.)

## E4 — CPI exit management (bars choose on the first half; second half + ES + ticks confirm) — 4 cells
Straddle 30 pts, stop at the opposite level, exits: (1) target +50, (2) target +80, (3) no target, exit 08:35
close, (4) half off at +50, rest trailed 40 pts behind the best price (updated after each bar is checked),
flat 08:45. Dirk's "big wick" cut (exit if price is back at P within 20 s of the fill) is reported on ticks only
(descriptive, 21 trades).

## E5 — which releases to trade, decided ex ante (bars) — 2 cells
(1) Selection rule: trade the 30/50 straddle on any release of CPI / NFP / PPI / retail / FOMC whose trailing
median first-move (|08:31 close − 08:28 close|; FOMC |14:01 close − 13:58 close|) over the previous 6 releases
of that type is ≥ X; X ∈ {20, 30, 40, 50} chosen on the first half only, applied to the second.
(2) FOMC 14:00 statement straddle alone, 30/50, P = 13:58 close, window 13:59–14:15 (53 scheduled statements).
