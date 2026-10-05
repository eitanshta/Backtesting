# T37.B_vix: Asia short veto on VIX front-end inversion. Results

Pre-registration: `prereg.md`, sha256 `38c5fe84060c2a5be7f3a01830799fb27e7f249a15da3efeaadad78e180c172e`.
The hash was computed before the first run and re-checked after all runs; it had not changed.
Code: every one of the 48 run JSONs (23 cells and 25 null seeds) is stamped `v0.47.0+06ff4b3`, with no `-dirty`.
Last bar loaded: 2026-10-01 19:47. The last VIX close used is dated 2026-10-01.
Window 2020-01-01 → 2026-10-01. IS < 2023-06-01 ≤ HO. All figures are net R after the bar_window friction, same_bar_tp defer.

## Verdict (pre-registered rule)

**T37.B_vix / ASIA, phantom, VIX9D/VIX ≥ 1.00 (primary): PASS stage 1 and stage 2 (in-sample to the screen).**
Definition: Asia shorts whose setup candle falls on a night after a prior close with VIX9D/VIX ≥ 1.00 are made phantom.
Base: S6 cell t31_asia. Window: 2020-01 → 2026-10-01.
- Result: +99.2R against +72.3R (IS +41.0 vs +32.8, HO +58.2 vs +39.4). 5/7 years not worse. Gross R/trade +0.130.
- Trade-matched phantom null (market×side×half, 5000 draws): p 0.0026 pooled / 0.0506 IS / 0.0068 HO.
- Both cousins are positive in both halves:
  - VIX9D/VIX ≥ 0.95: IS +5.3 / HO +17.0.
  - VIX/VIX3M ≥ 0.95: IS +7.3 / HO +13.6.
- Status: **research candidate pending confirmation on unseen data.** Confirmation needs the fresh reserve (≥ 40 flagged Asia shorts from 2026-10-02, about 1.5 years) or a RULE 4 exception for 2016-19. Nothing was adopted.

**What this pass is worth (multiplicity, stated plainly):** the brainstorm picked this flag out of about 400 screened cells. Romano-Wolf over that screen gave p 0.46. This test re-ran the same 176 trades on the same 2020-26 bars, so the in-engine result reproduces the screen; it is **not** independent evidence. The IS half passes p ≤ .10 only narrowly (0.0506), which is what the power pre-check predicted (IS ~1.3 SD). Read the pass as "the mechanics and the identity hold, and the effect is as large in-engine as in the screen". It does not show the effect is real. Inside this lane's own family of 9 phantom short cells, the max-z family-wise p is 0.022. That figure ignores the 400-cell search.

**T37.B_vix / ASIA, skip, VIX9D/VIX ≥ 1.00: DID NOT PASS stage 2** (definition D, base S6, window 2020-26).
- Stage 1 passes: +94.4R (IS +40.8 / HO +53.6), 5/7 years.
- The in-engine skip_prob null passes: q = 1 − 13454/15058 = 0.1065, 25 seeds, null trade count 978 against the cell's 928 (within 10%, so this null is decisive). p 0.038 pooled / 0.077 IS / 0.038 HO.
- The **cousin VIX9D/VIX ≥ 0.95 in skip mode is negative in HO** (−1.3R), so the pre-registered cousin rule fails. Substitution costs about 4.8R against phantom (94.4 vs 99.2) and is larger in HO.

**London shorts (report row):** DID NOT PASS. The flag removes winners: flagged London shorts are +14.9R, and phantom gives IS −8.7 / HO −6.2. The same holds for both cousins and for skip. This matches the brainstorm's reverse sign.
**New York shorts (report row, t31_ny_c2):** DID NOT PASS. No NY cell is net-positive in both halves. The best is VIX9D/VIX ≥ 0.95 skip at −9.7 / −9.3, which is better than the base −24.6 / −13.8 but still negative.
**Asia longs on the same nights (report row, NOT a veto):** the flagged Asia longs earn +36.5R (163t, +0.22 R/trade), in every year. Vetoing them would cost IS −15.4 / HO −21.0. This confirms the opposite sign; the effect is side-specific.

Not tried here:
- a shorts-only in-engine skip null (skip_prob thins both sides);
- 2016-19 confirmation (RULE 4 exception);
- the 2×2 with the idea-3 long tilt;
- half-size instead of a veto on flagged Asia shorts;
- a continuous ratio, or a lag-2 robustness check.

Next: log VIX9D/VIX at 16:15 ET every night on the forward test, and count flagged Asia shorts until there are ≥ 40. Then compare their summed R against the trade-matched null. That comparison is the confirmation test.

Plain language: skipping Asia shorts on nights when short-dated VIX is at or above 30-day VIX would have added about +27R over 2020-26, in both halves and with both neighbouring definitions. The idea came from a 400-way search, though, so it stays a candidate until new nights confirm it.

## Smoke / mechanics (`smoke_out.txt`)

- OFF reproduces S6:
  - Asia 1044t, WR 54.6, +72.3 (IS +32.8 / HO +39.4).
  - London 1053t, WR 53.6, +51.4 (IS +25.9 / HO +25.5).
  - NY-C2 1772t, −38.4 (IS −24.6 / HO −13.8).
- My flag file `flags/b_vix_flags.csv` (built by `scripts/build_flags.py`) is identical, interval by interval, to the shared `research/T37/flags/vix_flags.csv` for all three short labels (307 rows). It adds an `r9_100_long` label.
- The flag fires correctly on all 524 Asia shorts:
  - engine phantoms 176, matching my independent prior-close lookup of r9 ≥ 1 (176), with 0 mismatches;
  - 0 longs flagged.
- Booked plus phantom trades equal the OFF list trade by trade (fill, exit, side, entry, stop, tp, r, rr, outcome, exit_kind). Net: 72.25 = 99.24 + (−26.99).
- 20 phantoms spread over 2020-26 were checked against the 1m bars. Each night's prior-close r9 was in 1.01-1.31. Fill price was inside the fill bar in 19/20 cases. The exception, 2025-04-10 23:11, is a short limit that the bar gapped through above the limit (open 18371.5, limit 18365); the engine books it at the limit, which is conservative and engine-wide. Exit levels were touched on the exit bar in 20/20 cases.

## Stage 1: all cells, three markets (`stage1_out.txt`, `stage1.json`)

| cell | market | n | WR | net | IS | HO | ΔIS | ΔHO | dd (base) | yrs not worse | gross R/t | S1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF | ASIA | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | | | 22.7 | | +0.086 | |
| **PH r9≥1.00** | ASIA | 868 | 56.9 | **+99.2** | +41.0 | +58.2 | **+8.2** | **+18.8** | 15.8 (22.7) | 5/7 | +0.130 | **PASS** |
| SK r9≥1.00 | ASIA | 928 | 56.2 | +94.4 | +40.8 | +53.6 | +8.0 | +14.2 | 14.0 | 5/7 | +0.118 | PASS |
| PH r9≥0.95 (cousin) | ASIA | 762 | 57.5 | +94.6 | +38.1 | +56.4 | +5.3 | +17.0 | 11.7 | 6/7 | +0.140 | PASS |
| SK r9≥0.95 (cousin) | ASIA | 866 | 55.3 | +72.9 | +34.8 | +38.1 | +2.0 | −1.3 | 11.5 | 3/7 | +0.100 | no |
| PH VIX/VIX3M≥0.95 (cousin) | ASIA | 840 | 56.7 | +93.1 | +40.1 | +53.0 | +7.3 | +13.6 | 15.8 | 5/7 | +0.127 | PASS |
| SK VIX/VIX3M≥0.95 (cousin) | ASIA | 909 | 55.2 | +74.9 | +34.0 | +40.9 | +1.2 | +1.5 | 16.2 | 5/7 | +0.099 | PASS |
| PH r9≥1.00 LONGS (report) | ASIA | 881 | 53.0 | +35.8 | +17.4 | +18.4 | −15.4 | −21.0 | 22.5 | 0/7 | +0.057 | no |
| OFF | LONDON | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | | | 22.8 | | +0.065 | |
| PH r9≥1.00 | LONDON | 891 | 53.3 | +36.5 | +17.2 | +19.3 | −8.7 | −6.2 | 21.3 | 3/7 | +0.057 | no |
| SK r9≥1.00 | LONDON | 895 | 53.1 | +34.5 | +16.2 | +18.3 | −9.7 | −7.2 | 21.3 | 4/7 | +0.055 | no |
| PH r9≥0.95 | LONDON | 776 | 53.2 | +31.2 | +10.8 | +20.4 | −15.1 | −5.1 | 22.6 | 3/7 | +0.056 | no |
| SK r9≥0.95 | LONDON | 788 | 53.1 | +32.2 | +10.3 | +21.8 | −15.6 | −3.7 | 21.6 | 3/7 | +0.057 | no |
| PH VIX/VIX3M≥0.95 | LONDON | 886 | 52.6 | +23.5 | +10.3 | +13.1 | −15.6 | −12.4 | 24.1 | 2/7 | +0.043 | no |
| SK VIX/VIX3M≥0.95 | LONDON | 892 | 52.5 | +23.7 | +10.1 | +13.6 | −15.8 | −11.9 | 24.1 | 2/7 | +0.043 | no |
| PH r9≥1.00 LONGS (report) | LONDON | 889 | 53.0 | +33.8 | +14.9 | +18.9 | −11.0 | −6.6 | 19.1 | 1/7 | +0.054 | no |
| OFF | NEWYORK | 1772 | 49.7 | −38.4 | −24.6 | −13.8 | | | 66.6 | | −0.008 | |
| PH r9≥1.00 | NEWYORK | 1502 | 49.8 | −31.6 | −17.9 | −13.7 | +6.7 | +0.1 | 54.8 | 4/7 | −0.007 | no (NY not positive) |
| SK r9≥1.00 | NEWYORK | 1511 | 49.8 | −29.1 | −16.0 | −13.1 | +8.6 | +0.7 | 52.3 | 4/7 | −0.005 | no |
| PH r9≥0.95 | NEWYORK | 1341 | 50.0 | −20.3 | −13.6 | −6.7 | +11.0 | +7.1 | 44.4 | 5/7 | −0.001 | no |
| SK r9≥0.95 | NEWYORK | 1365 | 50.0 | −19.0 | −9.7 | −9.3 | +14.9 | +4.5 | 44.0 | 5/7 | −0.000 | no |
| PH VIX/VIX3M≥0.95 | NEWYORK | 1550 | 49.5 | −39.6 | −31.2 | −8.4 | −6.6 | +5.4 | 55.8 | 5/7 | −0.012 | no |
| SK VIX/VIX3M≥0.95 | NEWYORK | 1559 | 49.6 | −35.1 | −29.2 | −5.9 | −4.6 | +7.9 | 52.3 | 5/7 | −0.009 | no |

WR in phantom cells is the WR of the booked trades only.

### Per year, net R (Asia)

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| OFF | 11.3 | 7.9 | 18.7 | −10.9 | 4.9 | 5.2 | 35.1 |
| PH r9≥1.00 | 9.3 | 11.2 | 22.0 | −5.2 | 3.8 | 15.7 | 42.4 |
| SK r9≥1.00 | 10.2 | 11.1 | 21.2 | −4.4 | 0.7 | 14.5 | 41.1 |
| PH r9≥0.95 | 14.5 | 10.3 | 14.9 | −4.3 | 7.1 | 8.9 | 43.2 |
| PH VIX/VIX3M≥0.95 | 14.5 | 10.1 | 18.0 | −8.2 | 3.9 | 16.1 | 38.8 |
| flagged Asia shorts n / net | 36 / +2.0 | 11 / −3.2 | 35 / −3.3 | 6 / −5.7 | 14 / +1.2 | 38 / −10.5 | 36 / −7.3 |
| unflagged Asia shorts n / net | 27 / −6.9 | 23 / +3.5 | 48 / +16.3 | 5 / −1.5 | 26 / +2.5 | 63 / +4.4 | 156 / +17.3 |

Phantom gain by period (protocol item 4): IS +8.2 | 2023-H2 +2.1 | 2024 −1.2 | 2025 +10.5 | 2026 +7.3.
**66% comes from 2025-26**, below the 80% "forward-only" mark but heavy. Without 2025 the gain is +16.5R.
London flagged shorts by year: +3.6, −0.1, +8.3, −0.2, −2.3, +4.8, +0.8.
NY flagged shorts by year: +11.3, −9.3, −9.2, +5.3, −2.7, +1.0, −3.2.
Asia flagged longs by year: +8.6, +4.8, +1.6, +0.4, +0.8, +10.7, +9.6 (positive in every year).

Flagged Asia shorts: 176t, WR 42.0%, −0.153 R/t. Unflagged: 348t, WR 55.5%, +0.103 R/t.

Drawdown, Asia closed-trade curve (R): base IS 9.4 / HO 15.2 / all 22.7; primary phantom IS 8.7 / HO 12.1 / all 15.8.

## Stage 2

### Trade-matched phantom null (`null/*.json`; strata market×side×half, net, 5000 draws, seed 1)

| cell | pooled gain (null mean±sd) p | IS gain p | HO gain p |
|---|---|---|---|
| **ASIA r9≥1.00** | +27.0 (−3.4±10.4) **0.0026** | +8.2 **0.0506** | +18.8 **0.0068** |
| ASIA r9≥0.95 | +22.3 (−5.2±10.9) 0.0062 | +5.3 0.0694 | +17.0 0.0202 |
| ASIA VIX/VIX3M≥0.95 | +20.8 (−4.0±10.7) 0.0114 | +7.3 0.0676 | +13.6 0.0406 |
| ASIA longs r9≥1.00 (report) | −36.5 0.93 | −15.4 0.67 | −21.1 0.95 |
| LONDON r9≥1.00 | −14.9 0.75 | −8.7 0.63 | −6.2 0.73 |
| LONDON r9≥0.95 | −20.2 0.74 | −15.2 0.78 | −5.1 0.58 |
| LONDON VIX/VIX3M≥0.95 | −28.0 0.97 | −15.6 0.88 | −12.4 0.93 |
| LONDON longs r9≥1.00 (report) | −17.6 0.82 | −11.0 0.82 | −6.6 0.65 |
| NY r9≥1.00 | +6.8 (+7.1±13.5) 0.51 | +6.7 0.40 | +0.2 0.62 |
| NY r9≥0.95 | +18.1 0.33 | +10.9 0.31 | +7.2 0.44 |
| NY VIX/VIX3M≥0.95 | −1.2 0.71 | −6.6 0.86 | +5.4 0.38 |

Primary: p ≤ .05 pooled ✓, IS ≤ .10 ✓ (0.0506), HO ≤ .10 ✓. Both cousins positive in IS and HO ✓ → **stage 2 PASS**.
Protocol item 2 (beats ≥ 90% of random draws) holds in every half.

### In-engine skip_prob null for the skip primary (`null_skip/`, q 0.1065, seeds 1-25)

| | cell | null mean ± sd | k | p |
|---|---|---|---|---|
| pooled | +94.4 | +65.4 ± 10.6 | 0 | 0.038 |
| IS | +40.8 | +27.8 ± 8.0 | 1 | 0.077 |
| HO | +53.6 | +37.6 ± 8.8 | 0 | 0.038 |

The null passes. The skip cousin r9≥0.95 is HO −1.3, so the cousin rule fails → **skip DID NOT PASS**. The thinning null removes longs as well as shorts; a shorts-only thinning null would be the tighter test (not built).

### VIX-level terciles (prior-close VIX over the 524 Asia shorts; edges 13.1 / 18.5 / 25.3 / 76.5)

| tercile | flagged n / net (R/t) | unflagged n / net (R/t) | gain vs null (within tercile × half) p |
|---|---|---|---|
| low | 10 / −3.7 (−0.37) | 165 / +9.5 (+0.06) | +3.7 vs −0.2 → p 0.105 |
| mid | 59 / −14.2 (−0.24) | 116 / +23.8 (+0.21) | +14.2 vs −2.9 → p 0.004 |
| high | 107 / −9.1 (−0.08) | 67 / +2.4 (+0.04) | +9.1 vs +4.6 → p 0.236 |

The sign is right in all three terciles, so the flag is not just a high-VIX proxy. Most of the separation is in the mid tercile, and the effect is weak in high VIX, where most flagged nights are.

### Mandatory short cousins (protocol item 5, raw R at fixed long size, Asia)

| variant | total | IS | HO |
|---|---|---|---|
| S6 base | +72.3 | +32.8 | +39.4 |
| **phantom r9≥1.00** | **+99.2** | **+41.0** | **+58.2** |
| all Asia shorts 0.5× | +67.9 | +30.4 | +37.5 |
| no Asia shorts | +63.5 | +28.1 | +35.5 |

The primary beats both mandatory cousins in both halves.

### Family-wise inside this lane (max-z, 9 phantom short cells = 3 labels × 3 markets, 5000 independent stratified draws)

ASIA r9≥1.00: z 2.87, single p 0.003, family-wise p **0.022**. ASIA r9≥0.95: z 2.53, family-wise p 0.056. ASIA VIX/VIX3M≥0.95: z 2.33, family-wise p 0.088. All London and NY cells have family-wise p ≥ 0.97.
This adjusts only for this lane. **The ~400-cell brainstorm screen the flag came from had Romano-Wolf p 0.46, and that is still the honest multiplicity cost.** Deflated Sharpe was not computed.

## Files

- `prereg.md`, `prereg_sha256.txt`
- `flags/b_vix_flags.csv`: interval file with the 3 short labels plus `r9_100_long`.
- `flags/daily_vix.csv`: daily VIX / VIX9D / VIX3M and the ratios, forward-filled.
- `scripts/build_flags.py`, `scripts/smoke.py`, `scripts/stage1.py`, `scripts/analyze.py`
- `jobs*.txt`
- `runs/*.json|csv`: 23 cells, with trades and phantoms.
- `null/*.json`: phantom nulls.
- `null_skip/*.json`: 25-seed in-engine null.
- `pertrade/<cell>.csv`: fill_dt, side, market, setup_dt, net_off, rr_off, net_on, flag, label, half, vix_prior, r9_prior and r3m_prior. These are joined on (fill_dt, side) with asserts on length and net-R totals. Skip cells are an outer join, with in_off / in_on columns.
- `stage1.json`, `analysis.json`, `*_out.txt`
