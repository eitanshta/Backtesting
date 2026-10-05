# T37-D — Pooled event calendar (idea 8) — RESULTS

Pre-registration: `prereg.md`, sha256 `a76304828900b5e7b3f27501f45b18d76621edbafbe3de2e426ad72c42ebba0a` (hashed before the first run).
Code: every run stamped `v0.47.0+06ff4b3` (14/14 JSONs, no -dirty). Window 2020-01-01 → 2026-10-01 (last bar 2026-10-01 19:47); IS < 2023-06-01 ≤ HO.
Runner: `scripts/t27_c1.py --keep-session` via `sweep_tools run -P 2`; same_bar_tp defer; bar_window friction.

## Verdicts (per pre-registered rule)

- **T37-D Arm A (pooled flag, phantom) / ASIA: DID NOT PASS** — pooled flag F, base S6, window 2020-01→2026-10: the flagged trades were *profitable*:
  211 phantoms, +15.4R (IS −0.2 / HO +15.5). Phantom = 833t +56.9R vs OFF +72.3R (dIS +0.1, dHO −15.5), 2/7 years. Null p 0.73 pooled.
- **Arm A / LONDON: DID NOT PASS** — 223 phantoms −5.2R (IS +4.3 / HO −9.5): ON +56.6R vs +51.4R, but IS −4.3R breaks the 3R tolerance. Null p 0.106 pooled / 0.41 IS / 0.07 HO. Gain sits in 2024-26 (+16.4R) after losing IS (−4.3) and 2023-H2 (−6.9).
- **Arm A / NEW YORK (report row): DID NOT PASS** — noc2: ON −237.7R (IS −102.8 / HO −134.9), NY still loses in both halves; c2: −35.2R. dHO negative in both.
- **Arm A skip form: DID NOT PASS in any market** — Asia +53.5R (dHO −22.6), London +53.2R (dIS −8.1), NY noc2 −245.0, NY c2 −34.4. Substitution made skip worse than phantom in Asia and London.
- **Cousin A-ft (fill-time matching):** in Asia and New York it is the *same trade set* as the setup-time flag (the earnings/opex intervals cover the whole window), so it is not an independent cousin there. London: 239 flagged, −4.6R; it passes stage 1 by itself (dIS −1.1, dHO +5.7, 4/7 years), null p 0.108 / 0.26 / 0.14. It is a cousin, not a primary, so it gets no stage-2 verdict.
- **T37-D Arm B (earnings-night fade side, 1.00 × hourly ATR, phantom) / ASIA: DID NOT PASS (stage 2), UNDERPOWERED** — 11 trades flagged in 6.75 years, −2.1R (IS −2.1 over 4 trades / HO +0.04 over 7 trades). Stage 1 passes only because so few trades move (dIS +2.1, dHO −0.04, 4/7 years). Stage 2 fails: null p 0.178 pooled (needs ≤ .05), IS 0.064, HO 0.43; cousin 0.75 × ATR HO gain −0.6 (wrong sign); gain without best year −1.0R.
- **vol24 kill rule** (flagged minus unflagged mean net R < 0 in ≥ 2 of 3 terciles): Asia A KILLED (1/3; the flagged set is positive in low/mid vol); London A not killed (3/3 negative); Bph not killed (2/3); B0.75 KILLED.

Plain language: removing trades on macro mornings, mega-cap earnings nights and in options-expiry weeks did not improve the strategy. In Asia the removed trades actually made money, mostly on earnings nights after mid-2023. London gained a little, but only after 2023, and the in-sample half got worse. The direction-aware earnings arm touches about 11 trades, so on this history it can't show anything either way. Nothing is adopted.

## Power pre-check (protocol idea 6), from OFF trades before any ON number was read
```
POWER PRE-CHECK (q, null SD, required flagged R/trade for a 2-SD gain) — computed from OFF trades only, no ON number read
asia    pooled    ALL N  1044 flagged  211 q 0.202 nullSD  12.7R null-mean-gain -14.6 need gain>= +10.8R => flagged R/trade <= -0.051 (base +0.069/t; diff needed -0.121)
asia    pooled    IS  N   357 flagged   63 q 0.176 nullSD   7.1R null-mean-gain  -5.8 need gain>=  +8.3R => flagged R/trade <= -0.132 (base +0.092/t; diff needed -0.224)
asia    pooled    HO  N   687 flagged  148 q 0.215 nullSD  10.6R null-mean-gain  -8.5 need gain>= +12.6R => flagged R/trade <= -0.085 (base +0.057/t; diff needed -0.143)
asia    armB1.00  ALL N  1044 flagged   11 q 0.011 nullSD   3.2R null-mean-gain  -0.8 need gain>=  +5.7R => flagged R/trade <= -0.519 (base +0.069/t; diff needed -0.588)
asia    armB1.00  IS  N   357 flagged    4 q 0.011 nullSD   1.9R null-mean-gain  -0.4 need gain>=  +3.5R => flagged R/trade <= -0.883 (base +0.092/t; diff needed -0.974)
asia    armB1.00  HO  N   687 flagged    7 q 0.010 nullSD   2.6R null-mean-gain  -0.4 need gain>=  +4.8R => flagged R/trade <= -0.680 (base +0.057/t; diff needed -0.737)
asia    armB0.75  ALL N  1044 flagged   22 q 0.021 nullSD   4.5R null-mean-gain  -1.5 need gain>=  +7.6R => flagged R/trade <= -0.344 (base +0.069/t; diff needed -0.413)
asia    armB0.75  IS  N   357 flagged    5 q 0.014 nullSD   2.2R null-mean-gain  -0.5 need gain>=  +3.9R => flagged R/trade <= -0.778 (base +0.092/t; diff needed -0.870)
asia    armB0.75  HO  N   687 flagged   17 q 0.025 nullSD   4.0R null-mean-gain  -1.0 need gain>=  +7.0R => flagged R/trade <= -0.412 (base +0.057/t; diff needed -0.469)
london  pooled    ALL N  1053 flagged  223 q 0.212 nullSD  13.0R null-mean-gain -10.9 need gain>= +15.1R => flagged R/trade <= -0.068 (base +0.049/t; diff needed -0.117)
london  pooled    IS  N   456 flagged  104 q 0.228 nullSD   8.8R null-mean-gain  -5.9 need gain>= +11.6R => flagged R/trade <= -0.112 (base +0.057/t; diff needed -0.169)
london  pooled    HO  N   597 flagged  119 q 0.199 nullSD   9.6R null-mean-gain  -5.1 need gain>= +14.0R => flagged R/trade <= -0.118 (base +0.043/t; diff needed -0.161)
```
Reading: the pooled flag is about 2 SD at the brainstorm's prior effects for Asia and London over the whole window (needs flagged ≤ −0.05 / −0.07 R/trade). It is UNDERPOWERED in each half (IS needs a −0.17 to −0.22 R/trade gap). Arm B is grossly underpowered: 11 trades need ≤ −0.52 R/trade. As the task ordered, every cell was still run once.

## Stage 1 — all cells (net R with bar_window friction; WR = wins / (wins + losses); DD = max drawdown of net R within each half)

| market | cell | n | WR | net | IS | HO | dIS | dHO | gross/t | DD IS | DD HO | yrs ≥ OFF | stage 1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ASIA | OFF | 1044 | 54.6 | +72.2 | +32.8 | +39.5 | | | +0.0855 | 9.4 | 15.2 | | |
| ASIA | Aph | 833 | 54.6 | +56.9 | +33.0 | +23.9 | +0.1 | -15.5 | +0.0845 | 11.7 | 19.2 | 2/7 | fail |
| ASIA | Ask | 880 | 54.2 | +53.5 | +36.6 | +16.9 | +3.8 | -22.6 | +0.0771 | 10.1 | 19.2 | 2/7 | fail |
| ASIA | Aft | 833 | 54.6 | +56.9 | +33.0 | +23.9 | +0.1 | -15.5 | +0.0845 | 11.7 | 19.2 | 2/7 | fail |
| ASIA | Bph | 1033 | 54.7 | +74.3 | +34.9 | +39.4 | +2.1 | -0.0 | +0.0882 | 9.4 | 14.3 | 4/7 | PASS |
| ASIA | B075 | 1022 | 54.8 | +74.8 | +35.9 | +38.8 | +3.1 | -0.6 | +0.0894 | 9.4 | 14.3 | 4/7 | PASS |
| LONDON | OFF | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | | | +0.0648 | 22.8 | 14.9 | | |
| LONDON | Aph | 830 | 54.6 | +56.6 | +21.6 | +35.0 | -4.3 | +9.5 | +0.0842 | 19.8 | 14.0 | 4/7 | fail |
| LONDON | Ask | 839 | 54.4 | +53.2 | +17.8 | +35.4 | -8.1 | +9.8 | +0.0793 | 20.8 | 14.0 | 4/7 | fail |
| LONDON | Aft | 814 | 54.6 | +56.0 | +24.8 | +31.2 | -1.1 | +5.7 | +0.0847 | 19.8 | 14.0 | 4/7 | PASS |
| NEWYORK (noc2) | OFF | 6450 | 48.6 | -261.0 | -133.4 | -127.7 | | | -0.0261 | 165.1 | 142.6 | | |
| NEWYORK (noc2) | Aph | 5728 | 48.6 | -237.7 | -102.8 | -134.9 | +30.6 | -7.3 | -0.0271 | 134.5 | 150.9 | 5/7 | fail |
| NEWYORK (noc2) | Ask | 5928 | 48.6 | -245.0 | -101.5 | -143.6 | +31.9 | -15.9 | -0.0270 | 136.7 | 159.6 | 4/7 | fail |
| NEWYORK (noc2) | Aft | 5728 | 48.6 | -237.7 | -102.8 | -134.9 | +30.6 | -7.3 | -0.0271 | 134.5 | 150.9 | 5/7 | fail |
| NEWYORK (c2) | OFF | 1772 | 49.7 | -38.4 | -24.6 | -13.8 | | | -0.0079 | 50.7 | 39.1 | | |
| NEWYORK (c2) | Aph | 1574 | 49.7 | -35.2 | -18.6 | -16.6 | +6.0 | -2.8 | -0.0085 | 46.9 | 31.6 | 4/7 | fail |
| NEWYORK (c2) | Ask | 1585 | 49.7 | -34.4 | -13.6 | -20.7 | +11.0 | -6.9 | -0.0078 | 44.9 | 31.6 | 5/7 | fail |
| NEWYORK (c2) | Aft | 1574 | 49.7 | -35.2 | -18.6 | -16.6 | +6.0 | -2.8 | -0.0085 | 46.9 | 31.6 | 4/7 | fail |

Per-year net R (OFF / cell)

| market | cell | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| ASIA | OFF | +11.3 (128) | +7.9 (74) | +18.7 (145) | -10.9 (25) | +4.9 (75) | +5.2 (210) | +35.1 (387) |
| ASIA | Aph | +6.0 (111) | +4.2 (60) | +25.0 (117) | -7.0 (15) | -0.7 (58) | +2.2 (169) | +27.1 (303) |
| ASIA | Ask | +11.2 (119) | +4.1 (62) | +23.9 (122) | -6.6 (18) | -0.4 (58) | -2.7 (185) | +24.0 (316) |
| ASIA | Aft | +6.0 (111) | +4.2 (60) | +25.0 (117) | -7.0 (15) | -0.7 (58) | +2.2 (169) | +27.1 (303) |
| ASIA | Bph | +10.3 (127) | +7.9 (74) | +21.8 (142) | -11.0 (24) | +6.0 (74) | +4.2 (209) | +35.1 (383) |
| ASIA | B075 | +10.3 (127) | +7.9 (74) | +22.8 (141) | -11.0 (24) | +5.0 (73) | +3.2 (206) | +36.5 (377) |
| LONDON | OFF | -0.2 (123) | +18.2 (94) | +8.1 (201) | +6.4 (82) | +12.2 (132) | +12.0 (197) | -5.2 (224) |
| LONDON | Aph | +1.1 (92) | +14.6 (69) | +5.5 (165) | +0.1 (59) | +16.8 (96) | +16.7 (155) | +1.8 (194) |
| LONDON | Ask | +1.1 (92) | +14.6 (69) | +4.3 (167) | -2.6 (63) | +16.3 (98) | +17.7 (156) | +1.8 (194) |
| LONDON | Aft | +1.1 (92) | +16.7 (67) | +5.5 (165) | +0.2 (56) | +15.9 (91) | +14.7 (153) | +1.9 (190) |
| NEWYORK (noc2) | OFF | -24.9 (749) | +5.2 (732) | -116.7 (1253) | -13.3 (814) | -39.6 (902) | -21.8 (1096) | -49.8 (904) |
| NEWYORK (noc2) | Aph | -15.5 (672) | +10.4 (648) | -103.6 (1114) | -11.8 (717) | -43.6 (812) | -25.6 (955) | -48.0 (810) |
| NEWYORK (noc2) | Ask | -7.9 (700) | +6.0 (674) | -105.2 (1154) | -11.1 (738) | -49.0 (835) | -23.1 (990) | -54.7 (837) |
| NEWYORK (noc2) | Aft | -15.5 (672) | +10.4 (648) | -103.6 (1114) | -11.8 (717) | -43.6 (812) | -25.6 (955) | -48.0 (810) |
| NEWYORK (c2) | OFF | +10.3 (223) | -1.8 (220) | -26.4 (301) | +0.8 (228) | +3.8 (274) | -8.7 (281) | -16.4 (245) |
| NEWYORK (c2) | Aph | +11.9 (201) | -2.8 (192) | -22.3 (266) | -3.8 (197) | +3.1 (255) | -5.3 (246) | -16.1 (217) |
| NEWYORK (c2) | Ask | +13.9 (203) | -0.8 (192) | -21.3 (267) | -5.8 (199) | +2.1 (256) | -6.3 (247) | -16.2 (221) |
| NEWYORK (c2) | Aft | +11.9 (201) | -2.8 (192) | -22.3 (266) | -3.8 (197) | +3.1 (255) | -5.3 (246) | -16.1 (217) |

Long / short (net R)

| market | cell | long n | long net | short n | short net |
|---|---|---|---|---|---|
| ASIA | OFF | 520 | +63.5 | 524 | +8.7 |
| ASIA | Aph | 474 | +53.0 | 359 | +3.8 |
| ASIA | Ask | 521 | +49.7 | 359 | +3.8 |
| LONDON | OFF | 534 | +28.0 | 519 | +23.4 |
| LONDON | Aph | 480 | +26.9 | 350 | +29.7 |
| LONDON | Ask | 488 | +24.5 | 351 | +28.7 |
| NEWYORK (noc2) | OFF | 3230 | -186.2 | 3220 | -74.8 |
| NEWYORK (noc2) | Aph | 3230 | -186.2 | 2498 | -51.5 |
| NEWYORK (noc2) | Ask | 3430 | -193.5 | 2498 | -51.5 |
| NEWYORK (c2) | OFF | 909 | -14.9 | 863 | -23.5 |
| NEWYORK (c2) | Aph | 909 | -14.9 | 665 | -20.4 |
| NEWYORK (c2) | Ask | 920 | -14.0 | 665 | -20.4 |

## Stage 2 — trade-matched phantom null (sweep_tools phantom-null, strata market×side×half, net, 5000 draws, seed 1)
Run for every phantom cell (not only stage-1 passes), for the synthesis. gain = −(net R of the flagged trades).

| market | cell | n flagged (IS/HO) | flagged R pooled | gain IS | gain HO | null mean ± sd (pooled) | p pooled | p IS | p HO |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | Aph (= Aft) | 211 (63/148) | +15.4 | +0.2 | −15.5 | −8.1 ± 12.1 | 0.726 | 0.300 | 0.859 |
| LONDON | Aph | 223 (104/119) | −5.2 | −4.3 | +9.5 | −10.6 ± 12.5 | 0.106 | 0.409 | 0.070 |
| LONDON | Aft (cousin) | 239 (108/131) | −4.6 | −1.1 | +5.7 | −11.3 ± 12.8 | 0.108 | 0.264 | 0.143 |
| NY noc2 | Aph | 722 (349/373) | −23.3 | +30.6 | −7.3 | +16.7 ± 23.4 | 0.391 | 0.114 | 0.769 |
| NY c2 | Aph | 198 (102/96) | −3.2 | +6.0 | −2.8 | +5.2 ± 12.4 | 0.570 | 0.364 | 0.716 |
| ASIA | Bph (Arm B) | 11 (4/7) | −2.1 | +2.1 | −0.0 | −1.0 ± 3.2 | 0.178 | 0.064 | 0.429 |
| ASIA | B075 (cousin) | 22 (5/17) | −2.5 | +3.1 | −0.6 | −1.3 ± 4.5 | 0.194 | 0.058 | 0.463 |

In-engine skip_prob nulls were not run, because no skip cell passed stage 1 (prereg: stage 2 only for passes).

## vol24 terciles (flagged mean − unflagged mean net R/trade; OFF trades, per-market full-sample cut points)
| market | cell | T1 (n flag, gap) | T2 | T3 | negative | kill |
|---|---|---|---|---|---|---|
| ASIA | Aph | 54, +0.071 | 85, +0.044 | 72, −0.109 | 1/3 | KILLED |
| LONDON | Aph | 89, −0.091 | 81, −0.118 | 53, −0.028 | 3/3 | — |
| LONDON | Aft | 95, −0.063 | 89, −0.161 | 55, +0.012 | 2/3 | — |
| ASIA | Bph | 4, +0.232 | 4, −0.135 | 3, −1.083 | 2/3 | — |
| ASIA | B075 | 4, +0.232 | 8, +0.122 | 10, −0.610 | 1/3 | KILLED |

## Gain by period (phantom, R) and tail
| market | cell | IS | 2023-H2 | 2024 | 2025 | 2026 | w/o best year |
|---|---|---|---|---|---|---|---|
| ASIA | Aph | +0.2 | +1.0 | −5.6 | −2.9 | −7.9 | −21.6 |
| LONDON | Aph | −4.3 | −6.9 | +4.6 | +4.8 | +7.0 | −1.8 |
| NY noc2 | Aph | +30.6 | −1.3 | −4.0 | −3.8 | +1.8 | +10.2 |
| ASIA | Bph | +2.1 | −0.2 | +1.0 | −1.0 | +0.1 | −1.0 |
London: 100% of its positive gain comes from 2024-26 (+16.4R vs −11.2R before), so it would be forward-only even if it had passed.

## Component contributions (diagnostic only, after the pooled verdict; setup-time labels on OFF trades; phantom-null 5000 draws)
| market | component | n (IS/HO) | flagged R | R IS | R HO | p pooled | p IS | p HO |
|---|---|---|---|---|---|---|---|---|
| ASIA | earn_night | 102 (34/68) | +9.9 | −3.0 | +12.9 | 0.64 | 0.15 | 0.89 |
| ASIA | opex_short | 111 (31/80) | +3.4 | +0.8 | +2.6 | 0.57 | 0.50 | 0.59 |
| ASIA | macro_am | 0 | — | — | — | — | — | — |
| LONDON | macro_am | 109 (47/62) | +4.2 | +10.3 | −6.1 | 0.46 | 0.89 | 0.13 |
| LONDON | opex_short | 124 (58/66) | −9.1 | −5.0 | −4.1 | 0.062 | 0.081 | 0.195 |
| LONDON | earn_night | 0 | — | — | — | — | — | — |
| NY noc2 | opex_short (only component in window) | 722 | −23.3 | −30.6 | +7.3 | 0.39 | 0.11 | 0.77 |
| NY c2 | opex_short (only component in window) | 198 | −3.2 | −6.0 | +2.8 | 0.57 | 0.36 | 0.72 |
(Asia components overlap by 2 trades, London by 10.)

## Mechanics checks
- OFF reproduces S6: Asia 1044t WR 54.6 +72.3R (IS +32.8 / HO +39.4); London 1053t WR 53.6 +51.4R (IS +25.9 / HO +25.5).
- The option fires. Phantom reasons: Asia 109 opex_short + 102 earn_night; London 114 opex_short + 109 macro_am (an overlap gets one label). For every phantom cell, booked ∪ phantoms = OFF list exactly and the two sets are disjoint. My own setup-time re-match of `flags/pooled.csv` on the OFF trades disagrees with the engine on 0 trades.
- 20 flagged trades per market were printed against the bars (`out/smoke.txt`). Every entry lies inside its fill bar's range, and each one sits on the right calendar day: MSFT 2022-01-25 night, the 2026-09-13 Sunday in the 09-18 opex week, CPI 2024-02-13 08:41, and so on.

## Caveats / traps
1. The ext flag matches the **setup-candle** time. The brainstorm's "London fills 07:00-09:30" is the fill-time cousin (A-ft), which differs only in London.
2. In Asia and NY the fill-time cousin is identical to the primary (degenerate), so Asia had no independent cousin.
3. The FOMC "morning" flag is a London 07:00-09:30 flag on decision day. The 14:00 decision falls in the NY window, which this flag does not touch (per spec).
4. The EDGAR rule (8-K item 2.02 accepted 16:00-20:00 ET) also catches a few TSLA after-hours 2.02 filings that are not quarterly results (e.g. 2020-04-02). That was kept, as pre-registered.
5. 2025-26 BEA dates come from FRED's release calendar, and 2025 has fewer releases because of the shutdown. The BLS 2025-26 dates come from the brainstorm scrape.
6. The two unscheduled 2020 FOMC actions were excluded because they were not known in advance (live-safety).
7. Arm B's ATR is the 14 clock-hour bars before 16:00; the brainstorm did not define "1 ATR". The 16:00→17:59 move is close(16:59) − close(15:59), because of the CME halt.
8. NY noc2 opex shorts helped IS (+30.6R) and hurt HO (−7.3R). It is the largest gain in the table, and it does not hold up.

## Not tried / next
- Not tried: the macro flag in the **NY window** (08:30 releases hit 09:30-10:00 and FOMC 14:00 sits there); a macro window that starts at 08:30 instead of 07:00; mega-cap earnings with the **pre-market** reporters; a weekly-opex (0DTE-era) definition; earnings defined by aggregate mega-cap market-cap weight.
- Next (each would be a new numbered test, not a re-run of this one): London **opex-week shorts** as a single pre-registered test. It was the one component with the same sign in both halves (−5.0 / −4.1R, p 0.081 IS), but it was found post hoc inside this family, and the brainstorm's standalone opex screen pooled the markets, so it needs the forward reserve. Arm B needs a far longer history or the forward log (about 1.6 flagged trades a year).
- Failure wording: this definition, on base S6, over 2020-01→2026-10, did not pass. It does not close the event-calendar axis.

## Files
- `data/`: calendar_days.csv (every event day by type), edgar_802.csv, bea_titles.csv, earn_moves.csv, raw HTML pulls
- `flags/`: pooled.csv (Arm A), armB_1.00.csv, armB_0.75.csv
- `scripts/`: fetch_edgar.py, fetch_bea.py, build_calendar.py, smoke.py, analyze.py, tables.py
- `out/`: t27_c1 JSON and trades csv for every cell, phantoms csv, null_*.json, analysis.json, power_precheck.txt, smoke.txt
- **Per-trade files for the family-wise bootstrap:** `out/pertrade_{Aph,Aft}_{asia,london,nynoc2,nyc2}.csv`, `out/pertrade_{Bph,B075}_asia.csv` (fill_dt, side, market, half, year, vol24, setup_dt, net_off, flag, net_on), plus `out/pertrade_Ask_<m>.csv` (the outer join of the OFF and skip lists: net_off, net_on, in_off, in_on).
