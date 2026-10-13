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
| P19 | T43 | **Asia: trades within 15-60 min of a volatile 5m HMM state / a state switch earn MORE per trade** (the reverse of the tested veto) | e.g. vol15 K3: flagged +.221 / +.167 R/t vs calm +.075 / +.032 (IS / HO), flagged WR 61.3 / 58.6 % | post-hoc direction; no sizing test, no null; overlaps T34.D4 vol tilt (Asia null p .42) | **weak** — consistent sign both halves, chosen after looking |
| P20 | T43 | NY: phantom when the 5m HMM state switched in the last 60 min (K3) | NY +19.1 / +19.0 R, 66 % flagged, flagged WR 48.4 / 48.7 % | family p .135 (18 cells) | **likely-noise** — NY still negative after the gate |
| P18 | T36.D4c | **London: skip the third same-side qualifying setup inside an hour** (same_flow k=2, cousin) | LONDON +28.6 / **+40.6** vs +25.9 / +25.5 (+69.1 vs +51.4), 1002t, WR 54.6, dd 20.7 vs 22.8; on N2c +31.4 / +34.4 vs +29.3 / +33.7 (14 trades removed) | null p .038 / IS .308 / .038; N2c re-test null p .038 / .154 / .192; k=1 neighbour fails stage 1 | **weak** — the London holdout-only shape again (sixth member of that family) |
| P19 | T36.D2 | London: skip when ≥ 2 same-side raw-sweep shadows lost in the last hour and none won | LONDON +29.8 / +24.8 vs +25.9 / +25.5 (+54.6), 890t, WR 54.2, dd 17.2 vs 22.8; NY −27.8 / **+2.1** (first NY flow cell with a positive holdout) | null p .269 / .231 / .423; cousin 120m +23.8 / +28.7 (opposite halves) | **likely-noise** (a drawdown cut; random thinning matches it 1 in 4) |
| P16 | T35.D4t | London tercile vol24 sizing on the **N2c** base (the cousin lead's one re-test) | LONDON N2c +28.6 / **+38.1** vs +29.3 / +33.7 (+66.7 vs +62.9), dd 16.5 vs 12.8, 5/7 yrs | shuffle null p .098 / .484 / .039; median cousin agrees | **weak** — holdout-only, as in T34; sizing family closed for this program |

| P20 | T37.B | **Asia: PHANTOM veto of shorts on VIX9D/VIX ≥ 1.00 at the prior 16:15 ET close** (hold the slot, send no order; `filter_action phantom` + `ext_flags_file`) | ASIA +41.0 / **+58.2** vs +32.8 / +39.4 (**+99.2 vs +72.3**), 868t booked, WR 56.9 vs 54.6, dd 15.8 vs 22.7, 5/7 yrs; cousins 0.95 (+5.3 / +17.0) and VIX/VIX3M ≥ 0.95 (+7.3 / +13.6) agree; sign right in all 3 VIX terciles; beats "all shorts 0.5×" and "no shorts" | trade-matched phantom null **.0026 / .0506 / .0068**; RW over the 19 T37 primaries **adj .049**, IS single .072; **but** the pick of a ~400-cell screen on the same trades (RW .46 there); 66 % of gain 2025-26 | **moderate** — the first T33-T37 cell to pass stage 2 and the family; research candidate, confirmation only on unseen data (reserve ≥ 40 flagged Asia shorts). **2016-19 one-time look (RULE 4 exception, 2026-10-05): INCONCLUSIVE — only 5 flagged Asia shorts (S6 Asia took 28 trades in 2016-19; the 12-pt floor empties low-price years); exception spent** (`research/T37/B_vix/confirm_2016_19/RESULTS.md`) |
| P21 | T37.B | Skip form of P20 (slot freed) | ASIA +40.8 / +53.6 (+94.4); in-engine skip_prob null .038 / .077 / .038 | cousin 0.95 skip HO −1.3 → stage 2 fail; substitutes are 62-107 LONGS that fill while the vetoed short would have been open, −2.8 to −18.7R | **weak** — deploy the phantom form, never the skip form |
| P22 | T37.C4P-NY | **New York: size 1.5× with / 0.5× against the NQ 20-day drift** (re-score; post-hoc report row of the London primary) | NY **+18.4 / +33.1** normalised vs −24.6 / −13.8 (NY −6.1 / +19.3: still negative in IS), 6/7 yrs; BOCPD cousin +24.0 / +13.2 | weekly-block p **.010 / .104 / .014**, circular .007 / .093 / .007 | **moderate-weak** — post hoc, uncounted, NY rule not met; a candidate for its own pre-registered test (with-drift tilt or side filter, London + NY) |
| P23 | T37.C4P | London 20-day drift size tilt (primary) | LONDON +32.0 / **+45.5** vs +25.9 / +25.5 (+77.5), 6/7 yrs, every period positive (39 % from 2025-26) | block p .041 / **.257** / .040; BOCPD cousin IS −1.5; RW adj .34 | **moderate-weak** — the London holdout-only shape again (seventh member of that family) |
| P24 | T37.C3P | Asia longs 1.5× on low-GEX (lag 2) OR prior-week-low sweep (re-score) | ASIA +38.6 / +42.0 vs +32.8 / +39.4 (+80.6 normalised; raw +95.7), **7/7 yrs**; flagged longs +0.27 / +0.17 R/t vs +0.03 | block p .043 / .042 / **.190**; ES-20d cousin agrees; GEX leg IS-only at the live-safe lag; RW adj .24 | **weak** — the 2×2 with P20 (raw +107.6R, HO dd 12.0) is a report row |
| P25 | T37.A | Stop cap `max_r_vol_mult 2.0` as a RISK tool (not an edge) | ASIA dd 22.7 → 10.8 / 11.7, R/t +0.086 → +0.11, 2023 −10.9 → −2.1, cost −5.6 to −5.9R; LONDON dd 22.8 → 15.7, cost −7 to −9R; NY −38.4 → −4 … +5 | removed sets are net POSITIVE (+5.9 / +9.0R); phantom-null .076 / .117 (below-average, not negative); 109/340 Asia phantoms are the hidden k×vol24 < 12 vol gate | **weak** as risk control, likely-noise as an edge; lead: floor-relative cap max(12, k × vol24) |
| P26 | T37.D | **London opex-week shorts** (post-hoc component of the pooled event flag) | 124t **−9.1R (IS −5.0 / HO −4.1)**, same sign both halves; removing them: London +56.6 vs +51.4 phantom, dd 19.8 / 14.0 vs 22.8 / 14.9 | phantom-null .062 / .081 / .195; found after the pooled verdict; NY-noC2 opex shorts invert (IS +30.6 / HO −7.3) | **weak** — needs its own numbered test and the reserve |
| P27 | T37.F | Asia 1/3 runner (f = 0.6667) **on the trades it keeps** — the exit adds R; the slot costs more | runner effect on shared trades IS +18.4 (F1) / +21.6 (F2), HO −14.9 (F1) / +11.7 (F2); the open runner blocks 196 later setups worth +6.7 / +14.1R; F2 +84.7 vs +72.3 (IS +14.9 / HO −2.4) | P2-X FAIL: top-5 % +142R vs +12.4 gain, 2020 = 130 % of gain, dd HO 19.4, allow bound HO −9.8 | **weak** — lead is a runner that does not hold the slot (needs a second position slot; not built) |
| P28 | T37.E | Asia longs on yen-surge / BoJ nights are STRONG (the veto's reverse) | 79t +21.1R (IS +8.1 / HO +13.0), WR 63 %, +0.27 R/t vs +0.10; yen3 ∪ BoJ 39t +20.5R WR 77 %; BoJ alone 18t +7.7R; 5/7 yrs | post hoc (seen after the veto failed); 24 IS trades; vol24 shape not monotone | **likely-noise** alone; same "post-stress dip-buy" family as P24 — a component for a future composite long tilt, charged with this look |

## Reading across the ledger (T33-T37)
T37 (six parallel lanes on the 2026-10-05 brainstorm, code v0.47.0 with `filter_action phantom`, `ext_flags_file`,
`tp_fraction`): 19 primary cells, 25 cousins, 33 report rows; 6 primary stage-1 passes (≈ 1-1.3 expected), **1 stage-2
pass that also passes the Romano-Wolf family (P20)** — the first in the program — with the caveat that it is the pick of a
400-cell screen on the same data. Program total T33-T37: **56 primary cells, 14 stage-1 passes, 1 full pass (unconfirmed).**
Method result of T37: skip-form substitutes are almost always the opposite side filling while the vetoed trade would
have been open, and they lose (−0.05 to −0.23 R/t) — phantom is the deployable form of any veto. Full write-up:
`research/T37_sweep.md`.

## Reading across the ledger (T33-T36)
T36 added the shadow setup ledger (every setup of both sides resolved without the one-position constraint) and four
flow gates: 8 primary cells, 2 stage-1 passes, 0 full passes; the London cousin that passed stage 1 shows the same
holdout-only shape as P9-P11, P16. Program total T33-T36: **37 primary cells, 8 stage-1 passes, 0 full passes.**


29 primary cells, 6 stage-1 passes, 0 full passes. The recurring shape: **London selectivity (short setup wick in any
unit — points / vol24 / tr120 — and volatility-aware target/sizing) improves the 2023-26 holdout and the drawdown, while
the 2020-23 half is not separable from random thinning.** N2c (3pt wick) remains the only member that also beat the null
in-sample (T31). Nothing in New York survives a null; the best NY shape is SMT-1h + 20-day SMA (+21.7, both halves).
