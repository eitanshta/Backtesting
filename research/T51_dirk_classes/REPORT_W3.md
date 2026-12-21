# T51 wave 3 — news events, remaining class ideas, combinations — REPORT (2026-11-23)

Rules: `PREREG_W3.md`; news: `news_straddle.py` + `news_dates.json` (BLS/Census archives). Pessimistic bound
(ambiguous bars = losses) is the headline throughout.

## 1. The 8:30 straddle on every release type, 2020-01 → 2026-09 (NQ, 30/50 pts)

| Event | Fills | Ambiguous | Win % (decided) | Net R | First half / second half | 90% CI mean R/trade |
|---|---|---|---|---|---|---|
| **CPI** | 70 | 15 | 73% | **+15.4** | +7.4 / +8.0 | +0.056 … +0.372 (P(≤0) 1.2%) |
| PPI | 55 | 4 | 41% | +4.9 | +0.8 / +4.1 | −0.07 … +0.24 |
| NFP | 75 | 15 | 45% | −5.5 | −2.6 / −2.8 | −0.22 … +0.08 |
| Retail sales | 49 | 3 | 7% | −12.6 | −5.7 / −6.9 | −0.39 … −0.13 |
| All 8:30 days | 238 | 36 | 45% | +6.3 | +1.3 / +5.0 | −0.05 … +0.11 |

**The edge is CPI-specific** — exactly the event Dirk named. NFP and retail sales lose; PPI is weak.

### CPI validation (beyond the two halves)
- **Second instrument (ES, never looked at before):** same rule scaled to price — +12.3R on 75 fills, first half
  +5.9R, second half +6.4R (2 ticks slippage); same event ranking as NQ (CPI > PPI > NFP > retail).
- **Walk-forward:** the best of 24 parameter cells chosen on 2020–2023-05 alone gives **+20.1R on 2023-06 → 2026-09**
  (39 releases); Dirk's own 30/50 gives +8.0R there. 21 of 24 cells are positive on the second half.
- **Parameter neighbourhood:** every fixed-point cell (offset 20–40 × target 30–80) is positive in both halves;
  larger targets pay more (CPI moves are large).
- **Execution is the open risk:** NQ break-even entry slippage ≈ 13–14 pts; ES turns flat at ~2 pts (8 ticks).
  Ambiguous minutes (both levels inside one bar) are 15 of 70 — counted as losses here. Tick data on the 80 CPI
  mornings resolves both.
- Sample: 70 trades over 6.7 years (~10 a year). Expect long flat stretches (2020: no fills; 2023: −1.7R).

## 2. Remaining class ideas (one-year screen 2025-10 → 2026-10)

| Test | Trades | Net R | Note |
|---|---|---|---|
| G  K + SD-2 target (manipulation leg = latest swing) | 132 | −14.8 | London −3.5, NY −2.0, Asia −9.3 |
| G  K2 (+IFVG) + SD-2 | 99 | −6.3 | London +2.6 only |
| N  K + SD + ES SMT divergence | 73 | +1.4 | NY +6.8 (22 trades); too thin |
| J  K + SD + 1h-FVG filter | 3 | −0.7 | filter leaves almost nothing |
| Full Dirk stack (sweep+OB+IFVG+1h FVG+SMT+SD+BE) | 2 | −0.1 | over-filtered: 2 trades a year |
| Full stack + macro | 1 | −0.0 | |
| L2X 02:00 wick + Asia sweep | 1 | −1.0 | the two conditions contradict (bullish 4h vs Asia low taken) |
| O  gold one-candle 1m / 3m | 12,626 / 3,459 | −0.16 / −0.10 R per trade | 3m better, as Dirk said, still negative |
| O  gold 15m-sweep 1m | 1,353 | −53.8 | coin flip (49%) |

## 3. Combinations — what was tried and why most stack badly
- Stacking Dirk's filters on the core reversal (K) cuts trades from ~130 to 1–3 a year without turning it
  positive; the base signal has no edge on these definitions, so filters only shrink the sample.
- SMT is the only filter that moved K toward zero (−14.8 → +1.4R), but on 73 trades it is not distinguishable
  from noise.
- Event portfolio: CPI alone is the candidate; adding PPI (post-hoc) gives +20.2R but dilutes the per-trade edge.

## Verdict after three waves
- **Candidate: CPI 8:30 straddle** — pre-specified by Dirk, positive in both halves, on a second instrument, in
  walk-forward and across the parameter neighbourhood. Blocked only by execution realism (slippage, ambiguous
  minutes) → tick data on CPI mornings is the next and deciding test.
- Weak lead: 02:00 4h-open wick (L2), recent regime only.
- Everything else did not pass on these definitions (one-candle scalp, fair-price lines, 9:30 biases,
  1h sweep, core reversal with all its filters, 15m sweep, 4h opens except 02:00, gold timeframes).

---
## Corrections after the independent code review (2026-11-23) — numbers above are superseded where listed
Review found no lookahead; fixed: second fill on a bar after an entry-bar exit (broke the CPI OCO), pessimistic
bound booking a gap past the target as a loss, rolls before mid-2023 missed (now 60 pts inside roll weeks),
K orders filling one bar after the killzone, time exits 1 minute late, last open position dropped.
**All verdicts unchanged after the full re-run** (`results/rerun_after_review.txt`).

Two labelling corrections:
- The CPI stop at the OPPOSITE order level (60-pt risk) is **post-hoc**; PREREG_W2's D used stop = P, which
  1-minute bars cannot judge (the fill bar opens at P). Dirk himself trades it with no hard stop (account drawdown),
  so the opposite level is the closer reading — but it was chosen after the bar-level look.
- **Reference price P was post-release on 13 of 80 dates** (the 08:29 bar already held the start of the burst).
  Bars now use P = 08:28 close with the window from 08:29. Corrected bar results, CPI 30/50:
  **+18.3R on 72 fills; first half +12.0R, second half +6.3R; 90% CI +0.10…+0.40 R/trade (P(≤0) 0.4%)**;
  20 of 24 parameter cells positive in both halves; walk-forward (best first-half cell) +13.6R on the second half;
  ES +4.0R / +6.6R. Other events with the fix: PPI +5.4R, NFP +4.1R (both only second-half positive),
  retail −13.3R.

## Tick-level confirmation (IBKR MNQ trade ticks, 21 CPI mornings 2024-12 → 2026-09) — `cpi_ticks_eval.py`
The burst starts at ~08:29:50–59 on both clocks, so P = last trade before **08:29:50** (Dirk: "at 8:29 with about
10 seconds left"). Stops filled at the first print through the level (real slippage), targets need a print 1 tick
through, stops exit at the first print at/through the opposite level.

| Offset / target | Net pts (bad prints removed) | Net pts (raw ticks) | Wins | Mean / max entry slippage |
|---|---|---|---|---|
| 30 / 50 (Dirk) | **+322** | +214 | 14 / 21 | 5.7 / 59 pts |
| 20 / 80 | +600 | +441 | 12 / 21 | 5.7 / 69 pts |
| 20 / 30 | +161 | +252 | 17–18 / 21 | 5.7 / 69 pts |
| 40 / 80 | +624 | +464 | 12–13 / 21 | 9.8 / 78 pts |

Every cell is positive on ticks for every P cut-off tested (08:29:30 / :50 / :58). Ticks deliver ~80% of the
1-minute estimate for 30/50. Per contract over 22 months at 30/50: ~$6.4k NQ / ~$640 MNQ.
**Status: CPI straddle = validated candidate** (bars 2020+, two halves, ES, walk-forward, ticks). Remaining
risks: live fill quality worse than historical prints (Moshe saw 36 pts late), and a small sample (~11 a year).
