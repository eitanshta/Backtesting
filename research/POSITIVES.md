# Positive signs — every result from T33 on that showed ANY positive sign

Kept so nothing promising is lost between sweeps. **Nothing here is adopted.** Base = S6/B2 per-market
cells (ASIA +72.3 = IS +32.8 / HO +39.4; LONDON +51.4 = +25.9 / +25.5; NY-C2 −38.4 = −24.6 / −13.8;
K1-NY −18.6 = −38.5 / +19.9; N2c-London +62.9 = +29.3 / +33.7). Window 2020-01-01 → 2026-10-01, IS < 2023-06-01 ≤ HO.

**Strength ratings.** *strong* = passed stage 1 and stage 2 (null + cousin). *moderate* = passed stage 1,
missed stage 2 narrowly or by one guard, cousin agrees. *weak* = a single market/half improvement, a drawdown
reduction, or a cousin that beat base, without a stage-1 pass. *likely-noise* = small trade counts, a
null that random thinning reaches easily, or a cousin that disagrees.

| # | sweep | result | per market IS / HO vs base | null / guards | strength |
|---|---|---|---|---|---|
| P1 | T33.V2b | **London TP = 1.5 × vol24** (exit) | LONDON +32.1 / +28.7 vs +25.9 / +25.5 (+60.9 vs +51.4), WR 61.0, dd 16.0 vs 22.8; cousin 1.25 +31.4 / +25.8 agrees | exits have no thinning null; P2-X: concentration FAIL (top-5% +33.1R vs +9.4 gain), without 2025 +0.8, stress pass, dd pass | **moderate-weak** — real-looking but tail-driven; anti-churn: no more vol-target variants this program |
| P2 | T33.SMTS | **NY: SMT on the hourly candle (vs ES) + 20-day SMA "with"**, on the NY-C2 cell | NY +3.4 / +18.3 vs −24.6 / −13.8 (+21.7 vs −38.4), 254t, WR 55.2, dd 8.8; 30m cousin +2.2 / +9.7 agrees | trade-matched null (q .89, 255t) p .192 / .346 / .115; installed-ratio p .115 / .346 / .077 | **weak** — first NY stack positive in both halves, but random thinning to 250 NY trades reaches it 4 times in 25 |
| P3 | T33.LOLc | London N2c + shorts only below the 20-day SMA (cousin of LOL) | LONDON +23.6 / **+35.3** vs N2c +29.3 / +33.7; dd 9.9 vs 12.8 | none (cousin; the primary LOL failed) | **likely-noise** — one half better by 1.6R, the other worse by 5.7R; drawdown lower |
| P4 | T33.K1H4 | K1 (IC-CISD) on 4h → 15m in London, standalone | LONDON +10.7 / +4.6 (+15.4, 121t, WR 58.3, dd 7.3) — positive both halves, but far below B2's +51.4 | not run (stage 1 failed vs B2) | **likely-noise** — 18 trades a year |
| P5 | T33.SMTK | NY: K1 + SMT-1h | NY −3.9 / +15.4 vs K1-NY −38.5 / +19.9 (+11.5 vs −18.6), 102t | not run (IS negative) | **likely-noise** — 15 trades a year; 30m cousin −2.1 |
| P6 | T33.LOA | Asia long-only: drawdown only | ASIA dd 14.5 vs 22.7, but +24.0 / +16.0 vs +32.8 / +39.4 | — | **likely-noise** (a drawdown cut that costs a third of the profit) |
| P7 | T33.LOAc | Asia shorts only below the 20-day SMA | ASIA **+38.3** / +27.8 vs +32.8 / +39.4 | — | **likely-noise** — IS better, HO worse |
| P8 | T33.LOA | NY long-only as a loss-cutter | NY −5.3 / −0.0 vs −24.6 / −13.8 | — | **weak** as a loss-cutter; NY still not positive |
| P9 | T34.WT | **London setup wick ≤ 0.68 × tr120** (session-only vol) | LONDON +32.2 / +37.1 vs +25.9 / +25.5 (+69.3 vs +51.4), 830t, WR 55.5, dd 15.0 vs 22.8, 6/7 yrs | installed null p .038 / .269 / .077; trade-matched .077 / .154 / .077; cousin 0.78 disagrees in IS (−2.1) | **moderate-weak** — fourth wording of the London short-wick idea (N2c passed; V3, WT fail IS) — the family is consistent in HO, never clean in IS except N2c |
| P10 | T34.D4 | **London vol24-tilted sizing** (1.5 above / 0.5 below the IS median vol24) | LONDON +27.9 / +33.8 vs +25.9 / +25.5 (+61.6), dd 24.3 vs 22.8 | shuffle null p .040 / .230 / .038 | **weak** |
| P11 | T34.D4c | London tercile tilt (cousin) | LONDON +32.3 / +30.8 (+63.1), dd 21.1 | shuffle null p .020 / .085 / .047 (meets the stage-2 numbers as a cousin) | **moderate (cousin)** → T35 re-test |
| P12 | T34.WT | Asia wick ≤ 0.68 × tr120: drawdown / in-sample | ASIA +40.9 / +33.3 vs +32.8 / +39.4; dd 12.4 vs 22.7 | — | **weak** (HO −6.1) |
| P13 | T34.K1F | K1 1h→5m with the 1m gap, London standalone | LONDON +12.2 / +20.0 (+32.3, 566t, dd 11.6); T32's 5m-gap version −0.1 | — | **weak** (below B2; a second setup source, untested as an addition) |
| P14 | T34.D4 | Asia vol tilt: drawdown | ASIA +35.9 / +43.7 vs +32.8 / +39.4, dd 15.1 vs 22.7, but 3/7 years, null p .42 | — | **likely-noise** |
| P15 | T34.AW | Asia 18:00-02:00 / 19:00-01:00: in-sample only | ASIA +39.3 / +33.6 and +42.7 / +29.2 vs +32.8 / +39.4 | — | **likely-noise** |
| P17 | T36.D3 | **Asia: skip when an opposite-side raw-sweep shadow just WON (30 min, none lost)** — shadow-ledger flow gate | ASIA +38.8 / +38.5 vs +32.8 / +39.4 (+77.4 vs +72.3), 890t, WR 55.5 vs 54.6, dd 29.2 vs 22.7 (worse) | installed null p .192 / .115 / .577; trade-matched p .038 / .038 / .269; 60-min cousin below base both halves | **likely-noise** — in-sample only, higher drawdown, point peak |
| P18 | T36.D4c | **London: skip the third same-side qualifying setup inside an hour** (same_flow k=2, cousin) | LONDON +28.6 / **+40.6** vs +25.9 / +25.5 (+69.1 vs +51.4), 1002t, WR 54.6, dd 20.7 vs 22.8; on N2c +31.4 / +34.4 vs +29.3 / +33.7 (14 trades removed) | null p .038 / IS .308 / .038; N2c re-test null p .038 / .154 / .192; k=1 neighbour fails stage 1 | **weak** — the London holdout-only shape again (sixth member of that family) |
| P19 | T36.D2 | London: skip when ≥ 2 same-side raw-sweep shadows lost in the last hour and none won | LONDON +29.8 / +24.8 vs +25.9 / +25.5 (+54.6), 890t, WR 54.2, dd 17.2 vs 22.8; NY −27.8 / **+2.1** (first NY flow cell with a positive holdout) | null p .269 / .231 / .423; cousin 120m +23.8 / +28.7 (opposite halves) | **likely-noise** (a drawdown cut; random thinning matches it 1 in 4) |
| P16 | T35.D4t | London tercile vol24 sizing on the **N2c** base (the cousin lead's one re-test) | LONDON N2c +28.6 / **+38.1** vs +29.3 / +33.7 (+66.7 vs +62.9), dd 16.5 vs 12.8, 5/7 yrs | shuffle null p .098 / .484 / .039; median cousin agrees | **weak** — holdout-only, as in T34; sizing family closed for this program |

## Reading across the ledger (T33-T36)
T36 added the shadow setup ledger (every setup of both sides resolved without the one-position constraint) and four
flow gates: 8 primary cells, 2 stage-1 passes, 0 full passes; the London cousin that passed stage 1 shows the same
holdout-only shape as P9-P11, P16. Program total T33-T36: **37 primary cells, 8 stage-1 passes, 0 full passes.**


29 primary cells, 6 stage-1 passes, 0 full passes. The recurring shape: **London selectivity (short setup wick in any
unit — points / vol24 / tr120 — and volatility-aware target/sizing) improves the 2023-26 holdout and the drawdown, while
the 2020-23 half is not separable from random thinning.** N2c (3pt wick) remains the only member that also beat the null
in-sample (T31). Nothing in New York survives a null; the best NY shape is SMT-1h + 20-day SMA (+21.7, both halves).
