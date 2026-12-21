# T51 wave 2 — REPORT (2026-11-23)

Rules: `PREREG_W2.md`. Code: `run2.py`, `cpi_stats.py`. Same harness, friction and roll handling as wave 1.
One-year window 2025-10-01 → 2026-10-01 unless stated; leads were then checked on 2020-01 → 2025-10.

## One-year results (net R after friction, pessimistic bound)

| Strategy | Trades | Win % | Net R | Asia / London / NY |
|---|---|---|---|---|
| K core reversal, target = next untaken session level | 115 | 3.4 | −18.3 | −11.8 / +1.4 / −7.9 |
| K2 + inverse FVG | 89 | 4.5 | +3.6 | −6.6 / +13.3 / −3.1 |
| KM macro-only | 78 | 0.0 | −47.8 | all negative |
| KMB macro-only + break-even | 78 | 0.0 | −30.1 | all negative |
| K_2R (post-hoc: 2R target) | 132 | 30.6 | −11.7 | all negative |
| K2_2R (post-hoc) | 99 | 27.3 | −16.3 | all negative |
| KM_2R (post-hoc) | 91 | 17.6 | −28.3 | all negative |
| B1 15m sweep → 5m → entry, 1R | 1704 | 48.7 | −73.9 | all negative |
| B2 same, 2R | 1462 | 32.6 | −51.6 | −45.8 / −11.7 / +5.9 |
| L6 4h open 06:00 | 183 | 30.1 | −24.3 | London only |
| LA 4h opens 22/02/06/10 | 676 | 33.3 | −21.0 | −27.1 / +26.8 / −20.7 |

- **K (Dirk's core model) did not pass.** The session-level target averages ~18R away and is almost never
  reached; with a 2R target it is still negative everywhere. Macro-only is the worst version.
- **B (15m sweep, Dirk's "90-plus %" claim) did not pass:** 48.7% at 1R — a coin flip.
- **L: the 02:00 open looked strong in the year (185 trades, +56.5R gross, +0.31R/trade) while 06/10/22 were
  negative.** Checked as a new hypothesis on the unseen 2020-01 → 2025-10: **+14.1R net on 885 trades
  (+0.016R/trade)** — first half ≈ 0 (+4.1R gross, 532 trades), second half +45.3R gross (353 trades); years
  −16 / +28 / −33 / +49 / +7 / +14. **Did not pass both halves**; positive only since mid-2023. Weak lead.

## D — CPI 8:30 straddle: the one that holds (all 80 releases 2020-01 → 2026-09)
P = 08:29 close; buy stop P+30 / sell stop P−30; after the fill, win = +50 beyond the fill before price
returns to the opposite order (−60). One-minute bars resolve most releases; 15 of 70 fills are ambiguous
(both levels inside one minute) and are counted as **full losses**. Friction 2 ticks entry + 1 tick exit + commission.

| Half | Releases | Clear wins | Ambiguous (= losses) | Net points per contract |
|---|---|---|---|---|
| 2020-01 → 2023-05 | 40 | 16 of 25 decided (64%) | 6 | **+442** ($8.8k NQ / $884 MNQ) |
| 2023-06 → 2026-09 | 39 | 24 of 30 decided (80%) | 9 | **+479** ($9.6k NQ / $959 MNQ) |

- Robust to its parameters: every cell of offset {20, 25, 30, 40} × target {30, 50, 80} is positive in BOTH halves
  (+191 to +1,765 points); larger targets do better — CPI moves are big.
- 2020: 8 of 12 releases never moved 30 points (NQ was ~9,000 then); fills concentrate from 2021.
- **The risk is fill quality, which bars cannot show.** Break-even entry slippage ≈ 13–14 points per trade
  (net +816 at 2 pts, +607 at 5, +257 at 10, −94 at 15). In class Dirk's own fills were ~10 points late (740
  vs a 730 order) and one 80 points late; Moshe's were 36 points late. **Tick data on CPI mornings is the
  deciding test.**
- Dirk's "85%" is close to the recent half (80% of clear cases), not the earlier one (64%).

## Verdict
- Passed the pre-registered screen: **D (CPI straddle)** — positive both halves, every parameter cell, ambiguous
  counted as losses. Not yet confirmed: execution slippage at the release needs tick data.
- Weak lead: **L2 (02:00 4h-open wick)** — recent regime only.
- Did not pass on these definitions: K / K2 / KM / KMB (+2R variants), B1 / B2, L6 / LA.
