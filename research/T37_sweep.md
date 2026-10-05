# T37 — Sweep 7: the 2026-10-05 brainstorm ideas, six parallel lanes on S6 (code v0.47.0)

Director's synthesis, 2026-10-05. Six test owners each ran one pre-registered lane in its own directory
(`research/T37/<lane>/`, no shared code edits); this file closes the sweep. Source of the ideas:
`research/brainstorm_2026-10-05/REPORT.md` (section 2 ideas 1-5, 8, 9; section 5 order; idea 6 = the protocol
upgrade, applied here: power pre-check, family-wise correction, live-safe lags, join asserts).

**Base** S6 = `config/trader_ict_asia_london.yaml` and its per-market cells (`t31_asia`, `t31_london`,
`t31_ny_c2` / `t31_ny_noc2`). **Window** 2020-01-01 → 2026-10-01, IS < 2023-06-01 ≤ HO, `same_bar_tp defer`,
bar_window friction, three market rows. **Fresh reserve (2026-10-02 →) untouched** — every run JSON carries
`last_bar 2026-10-01 19:47`. **Nothing adopted**; no S-version; `config/current.yaml` unchanged.

Base rows: ASIA 1044t, WR 54.6, **+72.3R** (IS +32.8 / HO +39.4), dd 22.7. LONDON 1053t, WR 53.6, **+51.4R**
(+25.9 / +25.5), dd 22.8. NY-C2 1772t, WR 49.7, **−38.4R** (−24.6 / −13.8). NY-noC2 6450t, WR 48.6, −261.0R.

## 0. Integrity

| lane | prereg sha256 (recorded = on disk) | runs stamped | last bar |
|---|---|---|---|
| A_stopcap | `e0ca7d67…269bf1` ✓ | 27 JSONs `v0.47.0+06ff4b3`, no -dirty | 2026-10-01 19:47 |
| B_vix | `38c5fe84…180c172e` ✓ | 23 cells + 25 null seeds, `v0.47.0+06ff4b3` | 2026-10-01 19:47 |
| C_tilts | `6e01d563…93713805` ✓ | 3 OFF runs (re-scores need no engine), `v0.47.0+06ff4b3` | 2026-10-01 19:47 |
| D_events | `a7630482…42ebba0a` ✓ | 14 JSONs `v0.47.0+06ff4b3` | 2026-10-01 19:47 |
| E_yen | `f1196439…17af8772` ✓ | 7 JSONs `v0.47.0+06ff4b3` | 2026-10-01 19:47 |
| F_runner | `0441d37f…b33e3f1b` ✓ | 19 JSONs `v0.47.0+06ff4b3` | 2026-10-01 19:47 |

All 85 run JSONs under `research/T37/` carry `code_version v0.47.0+06ff4b3` and `last_bar 2026-10-01 19:47:00`.
No mismatch. (`-dirty` appears nowhere. The tracked tree was clean at the commit; the lanes' outputs were untracked
until this commit.) OFF reproduced S6 trade-for-trade in every lane.

## 1. Summary

| lane | idea | definition tested | primaries | stage 1 | stage 2 | family-wise (§3) | verdict |
|---|---|---|---|---|---|---|---|
| **B** | 2 | Asia **short veto on VIX9D/VIX ≥ 1.00** at the prior close, phantom | 2 (phantom, skip) | pass, pass | **phantom PASS** (p .003 / .051 / .007, both cousins agree); skip fails (cousin HO −1.3) | **phantom adj p 0.049, IS single 0.072 → passes** | **PASS on 2020-26 — research candidate pending confirmation on unseen data** (the flag was the pick of a ~400-cell screen, RW p 0.46 there) |
| C | 4 | London **size tilt 1.5× with / 0.5× against the 20-day drift** (re-score) | 1 | pass (+6.1 / +20.0, 6/7 yrs) | fails IS (p .257), BOCPD cousin IS −1.5 | adj 0.34 | DID NOT PASS |
| C | 3 | Asia **long size tilt 1.5×** on low-GEX (lag 2) or prior-week-low sweep (re-score) | 1 | pass (+5.8 / +2.6, 7/7 yrs) | fails HO (p .190) | adj 0.24 | DID NOT PASS |
| A | 1 | **Stop-width cap** `max_r_vol_mult 2.0` (cousins 1.75 / 2.5), skip and phantom, 3 markets | 6 | 0/6 (IS −3.8…−7.8) | not reached | adj ≥ 0.65 | DID NOT PASS (all markets, both arms, all k) |
| D | 8 | **Pooled event calendar** (CPI/NFP/PPI/PCE/GDP/FOMC mornings in London, mega-cap earnings nights in Asia, opex-week shorts) + direction-aware earnings arm | 5 | 1/5 (Arm B, 11 trades) | Arm B fails (p .178) | adj ≥ 0.89 | DID NOT PASS |
| F | 5 | Asia **fractional runner** `tp_fraction 0.6667` (F1 to 00:00; F2 held to 09:30) | 2 | F2 passes, F1 fails (HO −28.9) | F2 fails P2-X (tail, dd, 2020 = 130 % of gain) | adj ≥ 0.93 | DID NOT PASS |
| E | 9 | Asia **long veto after a ≥ 2 % 5-day yen rise or on BoJ nights** | 2 | 0/2 (sign reversed: flagged longs +21.1R) | not reached | adj 0.99 | DID NOT PASS |

**Counts.** 19 primary cells, 25 cousins, 33 report rows (77 cells; 85 engine runs, 25 null seeds, ~40 phantom
nulls). 6 primary stage-1 passes (≈ 1-1.3 expected by chance), 1 primary stage-2 pass, **1 cell passes the
family-wise rule — the B phantom primary.** It is the first T33-T37 cell to pass stage 2 and the family at once.
It is also exactly the cell that was selected from the brainstorm's 400-cell screen on the same data, so the
2020-26 pass reproduces the selection and does not confirm it. Confirmation needs data nobody has looked at.

## 2. Per-test results

Net R after friction; "vs S6" = ON minus OFF in IS / HO; WR = wins / (wins + losses) of BOOKED trades (phantom
WR excludes the phantoms; `tp_fraction` WR is on the blended rr and is not comparable — compare net R).

### T37.A — Stop-width cap (idea 1). `research/T37/A_stopcap/RESULTS.md`

Definition: the provisional swing R at the breakout bar must not exceed k × vol24 (`max_r_vol_mult`); k = 2.0 primary,
1.75 / 2.5 cousins; arms skip (slot freed) and phantom (slot held, no P&L).

| market | cell | n | WR | net (IS / HO) | vs S6 IS / HO | yrs | dd | stage 1 | phantom-null p (pooled / IS / HO) |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | S6 | 1044 | 54.6 | +72.3 (32.8 / 39.4) | — | — | 22.7 | — | — |
| ASIA | skip 2.0 | 734 | 55.7 | +66.7 (27.9 / 38.7) | −4.9 / −0.7 | 3/7 | 10.8 | no | — |
| ASIA | phantom 2.0 | 704 | 55.9 | +66.3 (29.0 / 37.3) | −3.8 / −2.1 | 3/7 | 11.7 | no | .076 / .120 / .186 |
| ASIA | skip 1.75 / 2.5 | 605 / 885 | 55.0 / 54.5 | +46.9 / +58.3 | −15.5 −9.8 / −0.2 −13.7 | 2/7 | 16.4 / 23.5 | no | — |
| LONDON | S6 | 1053 | 53.6 | +51.4 (25.9 / 25.5) | — | — | 22.8 | — | — |
| LONDON | skip 2.0 | 505 | 55.4 | +44.2 (18.2 / 26.1) | −7.7 / +0.6 | 4/7 | 15.7 | no | — |
| LONDON | phantom 2.0 | 491 | 55.4 | +42.5 (20.3 / 22.2) | −5.6 / −3.3 | 4/7 | 15.7 | no | .117 / .177 / .212 |
| LONDON | skip 2.5 (cousin) | 697 | 55.1 | +56.0 (26.4 / 29.6) | +0.5 / +4.1 | 3/7 | 23.8 | no (yrs) | phantom .073 / .092 / .208 |
| NEWYORK (c2) | S6 | 1772 | 49.7 | −38.4 (−24.6 / −13.8) | — | — | 66.6 | — | — |
| NEWYORK | skip 2.0 / phantom 2.0 | 429 / 408 | 50.4 / 51.5 | −4.1 (6.4 / −10.5) / +5.3 (7.4 / −2.1) | — | 4/7 | 23.2 / 18.5 | no (not positive both halves) | .210 / .152 / .453 |

Skip vs phantom: substitutes are few and neutral (Asia 30 trades +0.3R, London 14 +1.8R, NY 21 −9.4R), so the two
arms agree; the arm did not change any verdict. The removed trades carry **positive** R (+5.9 Asia, +9.0 London) —
below the average trade, but not losers; the cap is a loss of R with a halved drawdown. Trap: when k × vol24 < 12
no setup can pass both the cap and the 12-pt floor, so the cap is partly a hidden vol gate (109/340 Asia and
227/562 London phantoms at 2.0). The installed-ratio skip null is degenerate for this gate (q_inst = 0: it rejects
at arm time). Not tried: a floor-relative cap max(12, k × vol24); a cap on the touch-time R; other vol measures; a
cap as a size reducer.

### T37.B — Asia short veto on VIX front-end inversion (idea 2). `research/T37/B_vix/RESULTS.md`

Definition: Asia shorts whose setup candle falls on a night after a 16:15 ET close with VIX9D/VIX ≥ 1.00 are made
phantom (primary) or skipped; cousins VIX9D/VIX ≥ 0.95 and VIX/VIX3M ≥ 0.95. Flags: `research/T37/flags/vix_flags.csv`
(calendar day D's close flags [D 18:00, D+1 18:00)).

| market | cell | n | WR | net (IS / HO) | vs S6 IS / HO | yrs | dd | stage 1 | null p (pooled / IS / HO) |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | S6 | 1044 | 54.6 | +72.3 (32.8 / 39.4) | — | — | 22.7 | — | — |
| **ASIA** | **phantom ≥ 1.00 (primary)** | 868 | 56.9 | **+99.2 (41.0 / 58.2)** | **+8.2 / +18.8** | 5/7 | 15.8 | **PASS** | **.0026 / .0506 / .0068** (trade-matched) |
| ASIA | skip ≥ 1.00 (primary) | 928 | 56.2 | +94.4 (40.8 / 53.6) | +8.0 / +14.2 | 5/7 | 14.0 | PASS | in-engine skip_prob .038 / .077 / .038; cousin 0.95 skip HO −1.3 → stage 2 fail |
| ASIA | phantom ≥ 0.95 (cousin) | 762 | 57.5 | +94.6 (38.1 / 56.4) | +5.3 / +17.0 | 6/7 | 11.7 | pass | .006 / .069 / .020 |
| ASIA | phantom VIX/VIX3M ≥ 0.95 (cousin) | 840 | 56.7 | +93.1 (40.1 / 53.0) | +7.3 / +13.6 | 5/7 | 15.8 | pass | .011 / .068 / .041 |
| ASIA | skip ≥ 0.95 / skip VIX3M (cousins) | 866 / 909 | 55.3 / 55.2 | +72.9 (34.8 / 38.1) / +74.9 (34.0 / 40.9) | +2.0 −1.3 / +1.2 +1.5 | 3/7, 5/7 | 11.5 / 16.2 | no / pass | — |
| ASIA | longs vetoed instead (report) | 881 | 53.0 | +35.8 (17.4 / 18.4) | −15.4 / −21.0 | 0/7 | 22.5 | no | .93 — the flagged LONGS earn +36.5R, positive every year |
| LONDON | S6 | 1053 | 53.6 | +51.4 (25.9 / 25.5) | — | — | 22.8 | — | — |
| LONDON | phantom ≥ 1.00 | 891 | 53.3 | +36.5 (17.2 / 19.3) | −8.7 / −6.2 | 3/7 | 21.3 | no | .75 (flagged London shorts are winners, +14.9R) |
| LONDON | skip ≥ 1.00 / cousins | 895 … | 53.1 … | +34.5 … +23.5 | all negative both halves | ≤ 4/7 | — | no | ≥ .58 |
| NEWYORK (c2) | S6 | 1772 | 49.7 | −38.4 (−24.6 / −13.8) | — | — | 66.6 | — | — |
| NEWYORK | phantom ≥ 1.00 / skip | 1502 / 1511 | 49.8 | −31.6 (−17.9 / −13.7) / −29.1 (−16.0 / −13.1) | +6.7 +0.1 / +8.6 +0.7 | 4/7 | 54.8 / 52.3 | no (NY not positive) | .51 |
| NEWYORK | phantom ≥ 0.95 (best NY row) | 1341 | 50.0 | −20.3 (−13.6 / −6.7) | +11.0 / +7.1 | 5/7 | 44.4 | no | .33 |

Flagged Asia shorts: 176t, WR 42.0 %, −0.153 R/t (IS −8.2 / HO −18.8); unflagged 348t, WR 55.5 %, +0.103 R/t.
Gain by period IS +8.2 | 2023-H2 +2.1 | 2024 −1.2 | 2025 +10.5 | 2026 +7.3 (66 % from 2025-26; +16.5R without
2025). Sign right in all three VIX terciles (the flag is not a high-VIX proxy; the separation sits in the mid
tercile, p .004). Beats both mandatory short cousins ("all Asia shorts 0.5×" +67.9; "no Asia shorts" +63.5) in both
halves. Lane-internal family (9 phantom short cells) max-z p 0.022.

### T37.C — Size tilts (ideas 3 and 4), exact re-scores. `research/T37/C_tilts/RESULTS.md`

Sizes do not change the trade sequence, so every cell is an exact re-score of the OFF runs. "norm" = sizes divided
by their mean over the tilted pool (Asia longs for C3, all London trades for C4) — the decision metric; raw R at the
prereg sizes reported beside it. Nulls: weekly-block size shuffle and circular shift (3,000 draws each).

| market | cell | flagged / pool | norm net (IS / HO) | vs S6 IS / HO | raw net (IS / HO) | yrs | dd IS / HO | stage 1 | block p (pooled / IS / HO) | stage 2 |
|---|---|---|---|---|---|---|---|---|---|---|
| ASIA | **C3P** longs 1.5× on low-GEX (lag 2) OR prior-week-low sweep | 217 / 520 | +80.6 (38.6 / 42.0) | +5.8 / +2.6 | +95.7 (45.7 / 50.0) | 7/7 | 9.1 / 15.1 | PASS | .043 / .042 / **.190** | DID NOT PASS (HO) |
| ASIA | C3C cousin: ES-20d bottom tercile OR PWL | 282 / 520 | +79.7 (34.6 / 45.1) | +1.8 / +5.7 | | 5/7 | | pass | .058 / .283 / .074 | — |
| ASIA | C3G GEX only / C3W PWL only / C3E ES only | | +7.5 +0.3 / +1.6 +4.5 / +0.2 +5.6 | | | 6/7, 7/7, 5/7 | | | .047 .013 .355 / .073 .405 .056 / .113 .459 .086 | info |
| ASIA | C3P + R1 shorts at 0 (2×2, raw, report) | | | +14.0 / +21.4 | +107.6 (46.8 / 60.8) | 6/7 | 9.0 / 12.0 | — | — | reported, not judged |
| LONDON | C3P on London (report) | 220 / 534 | +52.9 | +1.0 / +0.5 | | 6/7 | | — | .35 | — |
| NEWYORK | C3P on NY (report) | 310 / 909 | −43.9 | +0.6 / −6.0 | | 3/7 | | — | — | — |
| LONDON | **C4P** 1.5× with / 0.5× against the NQ 20-day drift | 1052 / 1053 | +77.5 (32.0 / 45.5) | +6.1 / +20.0 | +77.6 (32.0 / 45.6) | 6/7 | 19.6 / 22.2 | PASS | .041 / **.257** / .040 | DID NOT PASS (IS; cousin IS −1.5) |
| LONDON | C4C cousin: BOCPD drift-onset | 1003 / 1053 | +57.7 (24.5 / 33.2) | −1.5 / +7.7 | | 5/7 | 17.3 / 13.1 | pass | .304 / .567 / .224 | — |
| ASIA | C4P on Asia (report) | 1044 | +62.0 (27.7 / 34.3) | −5.1 / −5.1 | | 2/7 | | — | .73 | — |
| NEWYORK | **C4P on NY (report, post hoc)** | 1772 | +13.2 (−6.1 / +19.3) | **+18.4 / +33.1** | | 6/7 | 44.0 / 24.3 | NY still < 0 in IS | **.010 / .104 / .014** (circular .007 / .093 / .007); BOCPD cousin +24.0 / +13.2 | not judged (post hoc) |

C3P gain by period +5.8 | 0.0 | +1.2 | +0.7 | +0.7 (17 % from 2025-26); C4P +6.1 | +3.3 | +6.4 | +9.8 | +0.5 (39 %).
Both tests were underpowered as pre-checked (C3P HO gain 0.7 null SD; C4P IS gain 0.6 SD).

### T37.D — Pooled event calendar (idea 8). `research/T37/D_events/RESULTS.md`

Definition (Arm A): flag = London setups 07:00-09:30 ET on CPI/NFP/PPI/PCE/GDP/scheduled-FOMC days OR Asia setups on
mega-cap after-hours earnings nights (SEC EDGAR 8-K 2.02) OR opex-week shorts. Arm B: on earnings nights phantom the
side that fades a > 1 × hourly-ATR 16:00→17:59 move. Calendar: `research/T37/D_events/data/calendar_days.csv`.

| market | cell | n | WR | net (IS / HO) | vs S6 IS / HO | yrs | dd IS / HO | stage 1 | phantom-null p |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | S6 | 1044 | 54.6 | +72.3 (32.8 / 39.4) | — | — | 9.4 / 15.2 | — | — |
| ASIA | A phantom | 833 | 54.6 | +56.9 (33.0 / 23.9) | +0.1 / −15.5 | 2/7 | 11.7 / 19.2 | no (flagged trades made +15.4R) | .73 / .30 / .86 |
| ASIA | A skip | 880 | 54.2 | +53.5 (36.6 / 16.9) | +3.8 / −22.6 | 2/7 | 10.1 / 19.2 | no | — |
| ASIA | B phantom 1.00 ATR (11 trades) | 1033 | 54.7 | +74.3 (34.9 / 39.4) | +2.1 / −0.0 | 4/7 | 9.4 / 14.3 | pass (trivially) | .178 / .064 / .43 → stage 2 fail; 0.75 cousin HO −0.6 |
| LONDON | S6 | 1053 | 53.6 | +51.4 (25.9 / 25.5) | — | — | 22.8 / 14.9 | — | — |
| LONDON | A phantom | 830 | 54.6 | +56.6 (21.6 / 35.0) | −4.3 / +9.5 | 4/7 | 19.8 / 14.0 | no (IS beyond 3R) | .106 / .41 / .070 |
| LONDON | A skip | 839 | 54.4 | +53.2 (17.8 / 35.4) | −8.1 / +9.8 | 4/7 | 20.8 / 14.0 | no | — |
| LONDON | A fill-time cousin | 814 | 54.6 | +56.0 (24.8 / 31.2) | −1.1 / +5.7 | 4/7 | 19.8 / 14.0 | pass (cousin) | .108 / .26 / .14 |
| NEWYORK (noc2) | A phantom / skip | 5728 / 5928 | 48.6 | −237.7 (−102.8 / −134.9) / −245.0 | +30.6 −7.3 / +31.9 −15.9 | 5/7, 4/7 | | no | .39 / .11 / .77 |
| NEWYORK (c2) | A phantom / skip | 1574 / 1585 | 49.7 | −35.2 (−18.6 / −16.6) / −34.4 (−13.6 / −20.7) | +6.0 −2.8 / +11.0 −6.9 | 4/7, 5/7 | | no | .57 |

Components (post hoc, diagnostic): Asia earnings nights 102t **+9.9R** (the flagged trades win, HO +12.9); Asia opex
shorts +3.4R; London macro mornings +4.2R (IS +10.3 / HO −6.1); **London opex-week shorts 124t −9.1R (IS −5.0 /
HO −4.1), p .062 / .081 / .195** — the one component with a consistent sign; NY-noC2 opex shorts −23.3R but
IS +30.6 / HO −7.3 (inverts). Arm B touched 11 trades in 6.75 years: unjudgeable here. The fill-time cousin is
degenerate (= primary) in Asia and NY.

### T37.E — Yen / BoJ Asia long veto (idea 9). `research/T37/E_yen/RESULTS.md`

Definition: veto Asia longs on nights after USDJPY fell ≥ 2 % over 5 observations (FRED DEXJPUS, prior day) OR on
BoJ decision nights; cousin 3 %. Deliberately unscreened (no prior look).

| market | cell | n | WR | net (IS / HO) | vs S6 IS / HO | yrs | dd | stage 1 | phantom-null p |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | S6 | 1044 | 54.6 | +72.3 (32.8 / 39.4) | — | — | 22.7 | — | — |
| ASIA | phantom yen2 ∪ BoJ | 965 | 53.7 | +51.2 (24.7 / 26.4) | −8.1 / −13.0 | 2/7 | 22.1 | no | .93 / .83 / .87 |
| ASIA | skip yen2 ∪ BoJ | 988 | 53.3 | +45.7 (24.6 / 21.1) | −8.2 / −18.3 | 2/7 | 27.3 | no | — |
| ASIA | phantom / skip yen3 ∪ BoJ (cousin) | 1005 / 1018 | 53.6 / 53.5 | +51.8 (25.0 / 26.8) / +50.6 (23.9 / 26.7) | −7.8 −12.6 / −8.9 −12.7 | 2/7 | 21.6 / 22.7 | no | .996 |
| LONDON / NEWYORK | unchanged (Asia-only rule); label rows: flag on London longs 59t +4.2R, on NY longs 326t +7.0R | | | | | | | | .56 / .94 |

The sign is reversed: the 79 flagged Asia longs earned **+21.1R (IS +8.1 / HO +13.0), WR 63 %, +0.27 R/t** against
+0.10 for the other longs; yen3 ∪ BoJ 39t +20.5R WR 77 %; BoJ nights alone 18t +7.7R. Not a power shortfall.

### T37.F — Asia fractional runner (idea 5). `research/T37/F_runner/RESULTS.md`

Definition: `tp_fraction 0.6667` — two thirds out at 1R, the rest keeps the swing stop (no breakeven) and exits at the
stop or the window close (F1, 00:00 — the work order) or held to 09:30 / 8 h (F2, the brainstorm's re-score
definition, numbered separately); cousins f = 0.5. Both intrabar fill-bar bounds run (`defer` primary, `allow` rows).

| market | cell | n | WR* | net (IS / HO) | vs S6 IS / HO | yrs | dd IS / HO | stage 1 | P2-X | paired-night null p (diagnostic) |
|---|---|---|---|---|---|---|---|---|---|---|
| ASIA | S6 | 1044 | 54.6 | +72.3 (32.8 / 39.4) | — | — | 9.4 / 15.2 | — | — | — |
| ASIA | F1 0.6667 to 00:00 (primary) | 848 | 54.0 | +55.0 (44.5 / 10.5) | +11.7 / **−28.9** | 3/7 | 9.5 / 15.9 | no | — | .77 / .20 / .95 |
| ASIA | F1c 0.5 (cousin) | 848 | 39.8 | +56.7 (53.7 / 3.0) | +20.9 / −36.4 | 2/7 | 11.0 / 20.6 | no | — | .69 |
| ASIA | F2 0.6667 held to 09:30 | 848 | 54.1 | +84.7 (47.7 / 37.0) | +14.9 / −2.4 | 4/7 | 11.4 / 19.4 | PASS | FAIL: top-5 % +142R vs +12.4 gain; dd HO 19.4 > 19.0; 2020 = 130 % of gain (ex-2020 −3.7); allow bound HO −9.8 | .34 / .20 / .54 |
| ASIA | F2c 0.5 held to 09:30 (cousin) | 848 | 26.9 | +99.4 (57.1 / 42.3) | +24.3 / +2.9 | 5/7 | 16.6 / 28.7 | PASS | FAIL (dd ~2×, top-5 % +218R; allow HO −7.2) | .27 / .17 / .47 |
| ASIA | OFFday reference (1R, flatten day) | 1044 | 54.2 | +70.5 (35.0 / 35.5) | +2.2 / −3.9 | 4/7 | 9.6 / 17.7 | — | — | — |
| LONDON | F1L 0.6667 (report) | 967 | 54.1 | +60.9 (23.9 / 37.0) | −2.0 / +11.5 | 3/7 | 24.8 / 21.0 | no (yrs) | FAIL: 2026 = 174 % of gain; top-5 % +127R | .35 |
| NEWYORK (noc2) | F1N (report) | 4390 | 48.2 | −153.2 (−78.8 / −74.5) | +54.6 / +53.2 | 5/7 | 117 / 88 | does not count (NY negative) | — | .083 |

\*WR on the blended rr; not comparable to 1R. Where the gain goes: the runner adds +18.4 (F1) / +21.6 (F2) R IS and
−14.9 (F1) / +11.7 (F2) HO on the 848 shared trades, but the open runner blocks **196 later same-night setups worth
+6.7R IS / +14.1R HO**. The re-score (+27.8 HO) could not see that occupancy cost — "exits are judged in the engine".

## 3. Family-wise correction (task 2)

Method (`research/T37/family_wise.py`, output `family_wise.json`): for every PRIMARY cell a per-trade gain series
d = net_ON − net_OFF (ON-only trades count net_ON, OFF-only count −net_OFF; sizing cells use the normalised size),
aggregated per calendar week on one common 2020-01 → 2026-10 axis so that all 19 cells are resampled on the SAME
weeks (cross-cell dependence kept). Stationary bootstrap (Politis-Romano) over the centred weekly series, mean block
4 weeks (≈ 12-20 trades per market), 5,000 draws, seed 1; studentised t = gain / sd; **Romano-Wolf stepdown max-t**
adjusted p. Three families: pooled, IS alone, HO alone. Per-trade files existed for every primary cell, so no Holm
fallback was needed. Pass = pooled adjusted p ≤ .10 AND IS single p ≤ .10 AND the owner's stage-1 / stage-2 rule.

| cell (19 primaries) | arm | gain | sd | t | single p | **RW adj p** | IS gain | IS single p | IS RW p | HO gain | HO single p | stage 1 / 2 | family pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **B phantom VIX9D/VIX ≥ 1.00, Asia** | phantom | +27.0 | 10.0 | 2.70 | .0058 | **.049** | +8.2 | **.072** | .51 | +18.7 | .024 | PASS / PASS | **YES** |
| B skip VIX9D/VIX ≥ 1.00, Asia | skip | +22.2 | 11.2 | 1.99 | .024 | .244 | +8.0 | .136 | .73 | +14.1 | .053 | PASS / fail (cousin) | no |
| C3P Asia long tilt | size | +8.4 | 4.3 | 1.96 | .032 | .244 | +5.8 | .051 | .35 | +2.6 | .185 | PASS / fail (HO) | no |
| C4P London drift tilt | size | +26.1 | 15.1 | 1.72 | .042 | .344 | +6.1 | .286 | .88 | +20.0 | .042 | PASS / fail (IS) | no |
| A phantom 2.0 NY | phantom | +43.7 | 36.9 | 1.19 | .120 | .650 | +32.0 | .129 | .71 | +11.7 | .321 | fail | no |
| A skip 2.0 NY | skip | +34.3 | 37.4 | 0.92 | .181 | .800 | +31.0 | .135 | .73 | +3.3 | .448 | fail | no |
| D Arm B earnings fade, Asia | phantom | +2.1 | 3.5 | 0.59 | .262 | .889 | +2.1 | .199 | .85 | −0.0 | .533 | PASS / fail | no |
| D Arm A London | phantom | +5.2 | 13.7 | 0.38 | .340 | .925 | −4.3 | .676 | .99 | +9.5 | .173 | fail | no |
| F2 runner to 09:30, Asia | exit | +12.5 | 31.1 | 0.40 | .349 | .925 | +14.9 | .190 | .81 | −2.5 | .551 | PASS / P2-X fail | no |
| D Arm A London | skip | +1.8 | 13.9 | 0.13 | .432 | .964 | −8.1 | .811 | .99 | +9.8 | .167 | fail | no |
| A skip 2.0 Asia | skip | −5.6 | 18.2 | −0.31 | .630 | .989 | −4.9 | .671 | .99 | −0.7 | .539 | fail | no |
| A phantom 2.0 Asia | phantom | −5.9 | 17.4 | −0.34 | .641 | .991 | −3.8 | .639 | .99 | −2.1 | .575 | fail | no |
| A skip 2.0 London | skip | −7.2 | 21.0 | −0.34 | .621 | .991 | −7.8 | .705 | .99 | +0.6 | .484 | fail | no |
| A phantom 2.0 London | phantom | −9.0 | 21.4 | −0.42 | .653 | .991 | −5.7 | .651 | .99 | −3.3 | .574 | fail | no |
| D Arm A Asia | phantom | −15.4 | 17.1 | −0.90 | .813 | .991 | +0.2 | .489 | .96 | −15.5 | .847 | fail | no |
| D Arm A Asia | skip | −18.8 | 17.3 | −1.08 | .858 | .991 | +3.8 | .292 | .88 | −22.6 | .919 | fail | no |
| E yen/BoJ Asia | phantom | −21.1 | 11.5 | −1.84 | .957 | .991 | −8.1 | .831 | .99 | −13.0 | .942 | fail | no |
| E yen/BoJ Asia | skip | −26.6 | 13.7 | −1.93 | .967 | .991 | −8.2 | .810 | .99 | −18.4 | .953 | fail | no |
| F1 runner to 00:00, Asia | exit | −17.3 | 26.1 | −0.66 | .757 | .991 | +11.7 | .195 | .81 | −29.0 | .901 | fail | no |

Reading. One cell passes the family rule: **B phantom** (pooled adjusted .049, IS single .072). The IS-alone family
gives it adjusted .51 — the in-sample half on its own is not separable from 19-way search, which matches the owner's
power pre-check (IS ≈ 1.3 SD). The skip arm of the same flag, C3P and C4P are at .24-.34 after correction: their
pooled single p's (.02-.04) are what a 19-cell family produces by chance about once. Everything else is ≥ .65.

**The honest multiplicity cost for B is larger than this table shows.** The flag came out of a ~400-cell brainstorm
screen on the same 2020-26 trades (Romano-Wolf p 0.46 over that screen, `research/brainstorm_2026-10-05/REPORT.md`).
This sweep re-ran the same 176 trades in the engine; the family of 19 counts only what T37 ran. A 2020-26 pass is
therefore "the mechanics hold and the effect is as large in the engine as in the screen", not "the effect is real".
Deflated Sharpe with N = all S6 cells ever run (protocol item 9) was not computed — no lane keeps that N; the sweep
ledger (T33-T37: 56 primaries, ~130 cells of any role) is the available count.

## 4. Skip vs phantom — did phantom recover the gains substitution erased? (task 3)

Both arms ran in A (3 markets × 3 k), B (3 labels × 3 markets), D (Arm A × 4 cells) and E (2 definitions). The
substitutes (trades the skip arm takes that the base did not) were decomposed from the per-trade outer joins:

| test / cell | skip net | phantom net | phantom − skip | substitutes: n, side, net R (IS / HO) | removed-set net |
|---|---|---|---|---|---|
| A 2.0 Asia | +66.7 | +66.3 | −0.4 | 30 (17 S / 13 L), +0.3 (−1.1 / +1.4) | +5.9 |
| A 2.0 London | +44.2 | +42.5 | −1.7 | 14 (8 L / 6 S), +1.8 (−2.1 / +3.9) | +9.0 |
| A 2.0 NY | −4.1 | +5.3 | +9.4 | 21 (13 S / 8 L), −9.4 (−1.1 / −8.4) | −43.7 |
| **B ≥ 1.00 Asia (primary)** | +94.4 | +99.2 | **+4.8** | **62, all longs, −2.8** (−0.2 / −2.6); plus 2 longs dropped by state change worth +2.0 | −25.0 |
| **B ≥ 0.95 Asia (cousin)** | +72.9 | +94.6 | **+21.7** | **107, all longs, −18.7** (−3.3 / −15.4) | −19.3 |
| **B VIX/VIX3M ≥ 0.95 Asia (cousin)** | +74.9 | +93.1 | **+18.2** | **71, all longs, −16.2** (−6.0 / −10.2) | −18.8 |
| B ≥ 1.00 London | +34.5 | +36.5 | +2.0 | 4 longs, −2.1 | +14.9 |
| D Arm A Asia | +53.5 | +56.9 | +3.4 | 50, all longs, −3.6 (+3.6 / −7.3) | +15.1 |
| D Arm A London | +53.2 | +56.6 | +3.4 | 9 (8 L / 1 S), −3.5 | −5.2 |
| D Arm A NY-c2 | −34.4 | −35.2 | −0.8 | 12 longs, −0.1 | −4.2 |
| E yen/BoJ Asia | +45.7 | +51.2 | +5.5 | 24, all shorts, −6.5 | +20.1 (the veto removed winners) |
| E 3 % cousin | +50.6 | +51.8 | +1.2 | — | — |

Findings.
1. **Substitutes are almost always the OPPOSITE side, and they lose.** When a short is vetoed and the slot is freed,
   the trade that fills is a long whose setup appears while the vetoed short would still have been open (in B every
   substitute is a long; in E, a long veto, every substitute is a short). Those trades run −0.05 to −0.23 R/t. That
   is the substitution effect that undercut earlier filters, now measured directly: the base's one-position rule
   was silently protecting the strategy from these trades.
2. **Phantom recovered the gain where substitution had erased it — but only in B.** The two B cousins go from
   "about neutral" in skip (+0.6 / +2.6R over S6) to clean stage-1 passes in phantom (+22.3 / +20.8R). That is what
   makes the primary's cousin rule pass in phantom mode and fail in skip mode. For the primary itself the difference
   is 4.8R (HO), both arms pass stage 1, and both beat their own nulls.
3. **Phantom did not change any other verdict.** In A the substitutes are few and neutral (the arms agree within
   2R); in D and E the removed sets were winners, so neither arm could pass; NY stays negative in both arms.
4. Rule for the forward test: a veto that is worth deploying is the phantom form (hold the slot, send no order),
   not the skip form — the skip form re-admits the opposite-side trades that the vetoed position would have blocked.
   Per the build notes, `paper_sim` supports `filter_action: phantom` with the same flags file.

## 5. Verdicts, ranked (task 4)

1. **T37.B / ASIA — phantom veto of Asia shorts on VIX9D/VIX ≥ 1.00 at the prior close: PASS on 2020-26 under the
   pre-registered rule and the T37 family rule.** +99.2R vs +72.3R (IS +41.0 vs +32.8, HO +58.2 vs +39.4), WR 56.9
   vs 54.6, dd 15.8 vs 22.7, 5/7 years; trade-matched null .0026 / .0506 / .0068; both cousins positive in both
   halves; RW-adjusted .049 over 19 primaries, IS single .072. **Strength: moderate** — not strong, because (a) it is
   the one pick of a 400-cell screen on these same trades (RW .46 there), (b) 66 % of the gain is 2025-26 and the
   gain is negative in 2020 and 2024, (c) the IS half is at the edge (.05-.07; one flagged loser either way flips
   it). **Status: research candidate; NOT adopted; confirmation only on data nobody has looked at** (the fresh
   reserve from 2026-10-02 at ≥ 40 flagged Asia shorts ≈ 1.5 years, or a one-shot confirm-only look at 2016-19
   Asia shorts under a RULE 4 exception — user decision, see §7). The report rows settle the scope: London shorts
   on the same nights are winners (+14.9R; never apply this pooled), and Asia LONGS on the same nights earn +36.5R
   in every year (never veto them). Plain language: on nights when the 9-day VIX is at or above the 30-day VIX,
   Asia short setups lost money in every tercile of VIX and in both halves; not taking them would have added about
   +27R over 6.75 years. It is a plausible, cheap, live-safe rule — and the one that a 400-way search would have
   found even if nothing were there, so it waits for new nights.
2. **T37.C4P / LONDON — 20-day drift size tilt: DID NOT PASS stage 2** (IS p .257, BOCPD cousin IS −1.5); +77.5
   vs +51.4 normalised (IS +6.1 / HO +20.0), 6/7 years, every period positive (39 % from 2025-26), HO p .040; RW
   adj .34. **Strength: moderate-weak.** The strongest positive of the sweep was found post hoc inside this lane:
   the same tilt on the **New York** row (+18.4 / +33.1 normalised, block p .010 / .104 / .014, BOCPD cousin agrees
   +24.0 / +13.2) — NY still net-negative in IS (−6.1), post hoc, uncounted; a candidate for its own pre-registered
   test ("with-drift tilt or side filter, London + NY"), charged to the family. Not tried: 10d / 40d windows, 1.25×.
3. **T37.C3P / ASIA — post-selloff long size tilt: DID NOT PASS stage 2** (HO p .190); +80.6 vs +72.3 normalised
   (IS +5.8 / HO +2.6), 7/7 years, RW adj .24. The GEX leg is IS-only at the live-safe lag (as the brainstorm
   predicted); the prior-week-low leg carries HO. **Strength: weak.** Note the 2×2 report row (C3P sizes + B shorts
   at 0): Asia +107.6R raw, HO dd 12.0 — reported, not judged.
4. **T37.A — stop-width cap: DID NOT PASS** in every market, arm and k. The removed trades are positive (+5.9R
   Asia, +9.0R London at 2.0), so the cap costs R. **Positive: drawdown halves** (Asia 22.7 → 10.8-11.7, London
   22.8 → 15.7) and R/trade rises (+0.086 → +0.11; WR +1.3 pts); 2023 Asia −10.9 → −2.1. Strength as a risk tool:
   **weak** (it buys lower drawdown with −6 to −9R). As an edge: likely-noise (phantom-null .076 / .117 says the
   removed set is below average, not negative). Lead: the floor-relative cap max(12, k × vol24), which separates
   "wide stop" from "quiet night" — a new numbered test (needs an option or a careful emulation).
5. **T37.D — pooled event calendar: DID NOT PASS** in any market. Asia's flagged trades were winners (+15.4R, mostly
   earnings nights after mid-2023); London phantom +56.6 vs +51.4 but IS −4.3 and the gain is 2024-26 only. The one
   consistent component, **London opex-week shorts** (124t −9.1R, −5.0 / −4.1, p .062 / .081 / .195), is post hoc:
   **weak**, needs its own numbered test and the reserve. Arm B (11 trades) is unjudgeable on this history
   (**likely-noise**). The calendar (`data/calendar_days.csv`, 2020-26, every event known in advance) is a reusable,
   live-safe asset.
6. **T37.F — fractional runner: DID NOT PASS.** F1 (to 00:00) HO −28.9R; F2 (to 09:30) passes stage 1 (+84.7, IS
   +14.9 / HO −2.4) but fails every tail guard (top-5 % trades +142R vs +12.4 gain; 2020 = 130 % of the gain; dd HO
   19.4; allow bound HO −9.8). The mechanism is clear and measured: the runner adds +12 to +22R per half on the
   trades it keeps, and loses more by **blocking 196 later setups worth +6.7 / +14.1R**. **Strength: weak** (a
   lead for a runner that does not hold the slot — needs a second position slot in the engine, not built). London
   0.6667 +60.9 vs +51.4 is 2026-only (174 % of gain): likely-noise. NY loses less (−153 vs −261) but stays negative.
7. **T37.E — yen / BoJ Asia long veto: DID NOT PASS**, with the sign reversed: the 79 flagged longs earned +21.1R
   (+0.27 R/t, WR 63 %, both halves, 5/7 years), so the veto costs ~21R in both halves. The post-hoc reverse reading
   ("size up Asia longs after a yen surge / on BoJ nights") is the same "post-stress dip-buy" family as idea 3 and
   C3P; 24 IS trades. **Likely-noise** as a stand-alone; a legitimate component for a future pre-registered
   composite long tilt, charged with this look.

Every failure above is "this definition, on S6, over 2020-01 → 2026-10-01, did not pass"; none closes its axis.

## 6. What to log in the forward test (from 2026-10-02; `paper_sim` on S6)

- **Nightly (before 18:00 ET):** VIX9D/VIX and VIX/VIX3M at the 16:15 ET close (CBOE live, not FRED's next-day
  republication) → the B flag; the NQ 20-day return sign (and BOCPD posterior) → C4 shadow size; GEX trailing-252d
  percentile at lag 2 with its publication time and the prior-week low → C3 shadow size; USDJPY 5-day change and
  BoJ / FOMC / CPI / NFP / PCE / earnings / opex-week flags (`calendar_days.csv`, `yen_flags.csv`); monthly 0DTE share.
- **Per trade:** stop in points and stop / vol24 (the A label), the B flag and whether the trade would have been a
  phantom, the shadow sizes for C3 / C4 (never applied), event component labels, first-of-night flag, same-night
  prior-loss count, and — for the runner question — the 1R exit plus what a 1/3 runner would have made and whether a
  later setup was blocked.
- **Counters:** flagged Asia shorts under B (verdict only at ≥ 40, by summed R vs the trade-matched null); London
  opex-week shorts; flagged yen/BoJ Asia longs; NY with-drift vs against-drift R.
- **Run B as a phantom shadow, not a skip:** `filter_action: phantom` + `ext_flags_file` written nightly before
  18:00 ET (paper_sim reads it once at start-up). Risk budget unchanged (≤ 0.5 % per trade; 25-35R drawdown is normal).

## 7. Needs the user

1. **Confirmation path for B (choose one, or both in order):** (a) wait for the reserve — ≥ 40 flagged Asia shorts
   from 2026-10-02 (≈ 1.5 years at ~27/yr); (b) grant a **RULE 4 exception** for ONE confirm-only look at 2016-19
   Asia shorts under the same flag (verdict = sign of their summed R vs a trade-matched null; the stop-in-points
   caveat applies, and the look is spent whatever it shows). Without one of these, B stays "research candidate".
2. **Databento purchase** (brainstorm idea 10 / T8: NQ trades + tbbo 2020-26, ~$50-400). It is the only route to the
   order-flow grab-vs-breakout question, it restores the three lost tick months, and it is the only way to judge
   the runner's intrabar ordering (F is "pessimistic bound only" on bars). Rule to be fixed before buying.
3. **Start the forward test** (`paper_sim.py` on S6) with the §6 logging — needs the user's go; B's confirmation
   clock does not start until the flags are being logged on live nights.
4. **Code work orders (each a MINOR version, user decides whether to spend on them):** a second position slot so a
   runner leg does not block new setups (F's lead); a floor-relative cap option (A's lead); a side-restricted
   `skip_prob` null (B's skip null thins both sides); an ext-flag match on FILL time (D's London cousin).
5. **Trader question:** would they veto a short on a "fear-inverted" VIX night and still take the long? (B's
   report rows say the long side must stay on.) And would they hold a runner past 00:00 at all (F2's shape)?

## 8. Not tried (per lane, for the next pre-registration)

A: floor-relative cap max(12, k × vol24); touch-time R cap; tr120 / pdr as the vol measure; cap as a 0.5× size.
B: shorts-only thinning null; lag-2 robustness; continuous ratio; half-size instead of veto; 2016-19 confirm look;
the 2×2 with C3P as a judged cell. C: 10d / 40d drift windows, 1.25×, other GEX thresholds, NY with-drift as a
primary, ES London out of sample. D: macro flag in the NY window (08:30 releases, 14:00 FOMC), window from 08:30,
pre-market reporters, weekly-opex definition, London opex-week shorts as a stand-alone test. E: Asia shorts on these
nights, yen weakness, the D-day noon rate, BoJ change vs hold nights. F: non-blocking runner (multi-slot), f = 1/3,
runner capped at 2-3R, trailing runner on ticks, R6 conditional cousin.

## 9. Files

`research/T37/<lane>/` — `prereg.md` + `prereg_sha256.txt`, `RESULTS.md`, `runs/` (t27_c1 JSON + trades + phantoms),
per-trade files for the bootstrap, nulls, scripts, data pulls. `research/T37/flags/` (VIX flags),
`research/T37/family_wise.{py,json}` (this synthesis' bootstrap). `research/T37/C_tilts/out/*.pkl` (bar caches,
~110 MB each) are git-ignored and not committed.


## Addendum 2026-10-05 — 2016-19 confirmation (one-time RULE 4 exception)

**INCONCLUSIVE, exception spent.** Only 5 flagged Asia shorts in 2016-05 → 2019-12 (pre-registered minimum 20); S6's Asia cell took 28 trades in the whole window because the 12-pt floor removes almost every setup at 2016-19 prices. The 5 netted +0.9R (wrong sign, no information at n = 5). T37.B remains a moderate, unconfirmed candidate; only the fresh reserve can confirm it. Details: `research/T37/B_vix/confirm_2016_19/RESULTS.md`.
