# T49 — "5-minute turtle soup + displacement, 1:1" (Evan Krutchik video) — PREREG

Written 2026-11-09 BEFORE the first run. Source: youtube Q2Y1osVDmO4 ("The EASIEST 70-80% Winrate
Reversal Strategy", 2026-05-12). The trader says he replicated ~70% WR on a few months.

## The claim (from the transcript)
- Two hand-replayed months on TradingView (Aug 2025, Jun 2025), NQ, NY AM from 09:30. "73% win rate",
  ~15 trades in the first month. Target 1:1 (or the first draw on liquidity), close early at SMT vs ES.
- Rules as stated: a 5m **turtle soup** = a candle WICKS through a "proper" high/low (draw on liquidity)
  but its BODY stays inside ("if the body closes above, that's a liquidity sweep, we avoid it");
  then **displacement** away from it; enter; stop beyond the manipulation wick; target 1R.
- Discretion visible in the video: setups "faded", missed trades counted as "would have worked",
  stops re-placed after the fact ("I got to set stop loss there", "go back a candle"), trailing,
  early SMT closes counted as wins (< 1R), "not my favorite" filters (premium/discount, chop, news, time).

## Mechanical translation (standalone runner, NOT the S6 engine — user-approved separate runner)
- Data: NQ 1m 2020-01-01 → latest (RULE 4), 5m bars built from 1m on the ET clock.
- Level = an unswept 5m fractal swing high/low of strength N (N bars each side, confirmed — usable
  only after its right side closed), alive for 24h.
- Turtle soup (short; mirror for long): a 5m bar with high > level and open AND close < level.
- Pending up to K=6 bars (30 min). Cancelled if any 5m close > level. Manipulation extreme = highest
  high from the TS bar to the displacement bar.
- Displacement (variants, all pre-listed): `atr1` bearish body ≥ 1.0×ATR14(prior 5m);
  `atr15` body ≥ 1.5×ATR14; `fvg` bearish candle that leaves a 5m FVG (high[j] < low[j-2]);
  `fvg_brk` fvg AND close below the TS candle's low.
- Entry at the displacement bar's close (+1 tick slippage). Stop = manipulation extreme + 1 tick.
  Target = entry ∓ 1R. Exit walked on 1m bars; a 1m bar touching both = LOSS (conservative,
  ambiguous count reported). Flat at the session end.
- One trade per session per day. Sessions (RULE 3): ASIA 18:00-02:00, LONDON 02:00-09:30,
  NEWYORK 09:30-16:00, plus the author's own window NY-AM (entries 09:30-11:30, a slice of NY).
- Costs: $2.86 RT commission (0.143 pt) + 1 tick entry slippage + 1 tick on stop exits; TP = limit.
- Grid: N ∈ {2,3,5,10} × displacement ∈ {atr1, atr15, fvg, fvg_brk}. Primary cell: N=5, fvg
  (the author's "proper high/low" + "displacement / gap"). Every cell is reported.
- Management variant (WR-inflating, as in the video): move stop to entry after +0.5R; BE counted
  as a non-loss.

## What counts as "the claim holds"
- WR ≥ 65% at 1:1 in the primary cell on NY-AM over 2020+ AND in both halves (IS 2020-01→2023-06,
  HO 2023-06→latest). Breakeven WR at 1:1 after costs ≈ 51-53%.
- Secondary: positive net R per trade in both halves. A cell that reaches 65% only in the best of
  16 grid cells is a selection effect, not a confirmation.
- Also replay the two video months (Jun 2025, Aug 2025, NY-AM) to compare with his 73%.
- Fresh reserve (from 2026-10-02) not touched: data on disk ends 2026-10-01.
