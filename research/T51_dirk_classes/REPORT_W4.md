# T51 wave 4 — Fable's plan, 15 cells — REPORT (2026-11-23)

Rules: `PREREG_W4.md` (from the one-time Fable advisory). Code: `wave4.py` (bars), `wave4_ticks.py` (ticks).
New-claim bar: both halves, ES agrees, p < 0.01.

## Headline: the CPI straddle's exit was the big lever
Dirk's entry (buy/sell stop ±30 pts from the pre-release price, stop at the opposite order) with **no target,
flat at the 08:35 close**:

| Data | Trades | Net R | First half / second half | R per trade | p(mean ≤ 0) |
|---|---|---|---|---|---|
| NQ 1m bars 2020-01 → 2026-09 | 72 | **+44.5** | +28.5 / +16.0 | +0.62 | < 0.001 |
| ES 1m bars (same rule as % of price) | 75 | **+48.1** | +37.3 / +10.8 | +0.64 | 0.001 |
| Dirk's +50 target, NQ bars (for comparison) | 72 | +18.3 | +12.0 / +6.3 | +0.25 | 0.003 |

The exit was picked by the pre-registered rule (best first-half cell of four: T50 +12.0, T80 +17.7,
no-target-08:35 +28.5, half+trail +22.9) and confirmed on the second half and on ES.

### Tick check, 21 CPI mornings 2024-12 → 2026-09 (net points per contract)

| Exit | Fill model | MNQ raw | MNQ cleaned | MES raw (ES points) |
|---|---|---|---|---|
| No target, 08:35 | first print through the level | **+616** (14 wins) | +936 (15) | **+197** (17) |
| No target, 08:35 | worst print within 1 s | +206 | +274 | +4 |
| No target, 08:35 | worst print within 2 s | +189 | +257 | −4 |
| No target, 08:35 | stop-limit 20 pts | +485 (1 missed: a +170 winner) | +805 | +197 (none missed) |
| Target +50 | first print | +214 | +322 | +124 |
| Target +50 | worst print within 1–2 s | −530 / −547 | −458 / −475 | −64 / −71 |

- Only the 08:35 exit survives the harsh fill model on MNQ; Dirk's +50 target needs good fills.
- MES under the worst-print model is flat → **E1's strict pass (positive at worst-within-2 s on both) holds on
  MNQ, not on MES.** The worst print in the next 2 s is a deliberately harsh model of a stop-market fill.
- A stop-limit 20 pts through the level caps slippage at the cost of rarely missing a fast winner.

Money (first-print fills, no target, 08:35): MNQ +616 pts ≈ **$1,232 per MNQ** over 21 releases (≈ $700/yr);
NQ equivalent ≈ $12,300. Size for a 150-pt worst case per contract (Fable): ≤ 1% of equity per release.

## Did not pass
| Cell | Result |
|---|---|
| E2 drift, continuation at 08:31 / 08:35 (CPI) | −0.1R / −3.0R NQ; ES −0.8 / −10.9; null days not worse |
| E2 drift, fade at 08:31 / 08:35 | −9.5R / −13.9R NQ (NFP fade +23.9R but first half −2.9) |
| E3 volatility-scaled offset | +6.1R NQ, −13.6R ES (fixed 30/50 beats it) |
| E4 half off at +50, trail 40 | +36.5R NQ / +35.2R ES — good but second to no-target on the first half |
| E5 selection rule (X = 20 chosen on the first half) | second half +11.7R, p = 0.10 — fails p < 0.01 |
| E5 FOMC 14:00 straddle | −4.5R NQ, −4.8R ES |

## Final standing (after four waves, ~75 cells)
- **CPI 8:30 straddle, no target, flat 08:35** — the one strategy that passes everything that can be tested
  offline: 2020+ bars both halves, ES, walk-forward selection, 21 tick-level releases on MNQ and MES (first-print
  fills), and survives a harsh worst-print fill model on MNQ.
- Caveats: the opposite-level stop and the 08:29:50 reference were chosen after earlier looks; ~11 trades a
  year; CPI's large moves belong partly to the 2021–25 inflation cycle — watch the trailing first-minute move.
- The honest next step is forward: trade 1 MNQ live (or paper) on every CPI from here (those dates are the fresh
  reserve, so live is their only legitimate use) and compare fills with the tick distribution after ~6 releases.
