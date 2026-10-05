# T37.E — Yen carry / BoJ Asia long veto (idea 9) — RESULTS

- Pre-registration: `prereg.md`, sha256 `f1196439a60f6f3e4e7aeeea37d858f47aa6ce0a46708c31fdf1474f17af8772`
  (in `prereg_sha256.txt`), hashed 2026-10-05 16:41 IDT, before the first run.
- Code: every run stamped `v0.47.0+06ff4b3`, no `-dirty`. Last bar loaded 2026-10-01 19:47 (reserve untouched).
- Window 2020-01-01 → 2026-10-01, `same_bar_tp defer`, `--keep-session`. IS < 2023-06-01 ≤ HO.
- Data: FRED DEXJPUS (`data/DEXJPUS_raw.csv`, last obs 2026-09-25); BoJ decision dates from boj.or.jp
  (`data/past.htm`, `data/index.htm`; 55 decisions 2020-01 → 2026-09, including the 2020-03-16 and
  2020-05-22 unscheduled meetings). Flags: `flags/yen_flags.csv` (built by `scripts/build_yen_flags.py`;
  per-night audit `flags/nights_audit.csv`).

## Verdict

**T37.E / ASIA: DID NOT PASS (stage 1)**. Definition: veto Asia longs on nights after USDJPY fell ≥ 2% over 5
observations (prior-day DEXJPUS) OR on BoJ decision nights. Base S6. Window 2020-01 → 2026-10-01.
Every cell lost R in both halves. The cousin (3%) lost R too. Both arms failed: phantom and skip.
The flagged longs were *better* than the other Asia longs, not worse: 79 trades, +21.1R, WR 63%, +0.27 R/trade
against +0.10 for unflagged longs. That is the opposite of the hypothesis.
London and New York are unchanged by the rule, which acts on Asia only.

In plain language: skipping Asia longs on yen-surge or BoJ nights would have cost about 21R, in both halves of the
data. On those nights the dip-buys actually worked better than usual.

This is "this definition, on S6, over 2020-01 → 2026-10-01, did not pass", not a closure. See "Not tried / next" below.

## Mechanics checks
- OFF reproduces S6: Asia 1044t, WR 54.6, +72.3R (IS +32.8 / HO +39.4); London 1053t, WR 53.6, +51.4R (IS +25.9 / HO +25.5).
- The option fires. In P_phantom the engine phantoms (79) equal the flagged Asia longs I computed independently with
  `ExtFlags` on the OFF trade list's setup_dt: symmetric difference 0, net +21.09 vs +21.09.
  Booked trades plus phantoms equal the OFF list exactly (C3: 39 / 39, +20.46).
- 20 flagged trades printed against the night audit (`smoke/flagged20_check.txt`). Each falls on a flagged night,
  and the DEXJPUS observation used is always dated ≤ D-1. One trade (2024-08-04 21:17 long) was checked by hand
  against 1m bars: entry on the retest, stop 3pt below the 21:15 swing low, target hit at 21:18.
- Aug-2024 unwind check: nights 07-27..07-29 and 08-02..08-07 are flagged (r5 down to −6.5%).

## Power pre-check (flag counts only, computed before reading flagged R)
| flag (Asia) | flagged longs / all Asia trades | q | IS n | null SD (R) | 2-SD gain | detectable effect (R/trade below null) |
|---|---|---|---|---|---|---|
| PRIMARY yen2 ∪ BoJ | 79 / 1044 (15% of 520 longs) | 0.076 | 24 | 8.4 | 16.7 | 0.21 |
| COUSIN yen3 ∪ BoJ | 39 / 1044 | 0.037 | 14 | 6.0 | 12.0 | 0.31 |
| yen2 alone (report) | 61 | 0.058 | 18 | 7.4 | 14.9 | 0.24 |
| BoJ alone (report) | 18 | 0.017 | 6 | 4.1 | 8.2 | 0.46 |
Pooled power was adequate for an effect of about −0.2 R/trade. IS power was low (24 trades). As pre-registered, the
run went ahead regardless. The result is not a power problem: the sign is reversed.

## Stage 1 — Asia (rule cell); London and NY rows unchanged
Net R after friction, from the engine JSON. dd = max drawdown in R.

| cell | role | n | WR | net | IS | HO | dd | gross R/t | ΔIS | ΔHO | years not worse | stage 1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF_asia | base | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 22.7 | 0.086 | — | — | — | — |
| P_phantom | primary | 965 | 53.7 | +51.2 | +24.7 | +26.4 | 22.1 | 0.069 | −8.1 | −13.0 | 2/7 | FAIL |
| P_skip | primary | 988 | 53.3 | +45.7 | +24.6 | +21.1 | 27.3 | 0.063 | −8.2 | −18.3 | 2/7 | FAIL |
| C3_phantom | cousin | 1005 | 53.6 | +51.8 | +25.0 | +26.8 | 21.6 | 0.068 | −7.8 | −12.6 | 2/7 | FAIL |
| C3_skip | cousin | 1018 | 53.5 | +50.6 | +23.9 | +26.7 | 22.7 | 0.066 | −8.9 | −12.7 | 2/7 | FAIL |
| OFF_london (= ON) | report | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 | 0.065 | 0 | 0 | 7/7 | unchanged |
| OFF_ny (t31_ny_noc2, = ON) | report | 6450 | 48.6 | −261.0 | −133.4 | −127.7 | 277.2 | −0.026 | 0 | 0 | 7/7 | unchanged |

IS / HO drawdown (Asia): OFF 9.4 / 15.2; P_phantom 9.4 / 16.7; P_skip 10.3 / 20.9; C3_phantom 9.4 / 15.2; C3_skip 9.4 / 15.2.

Per-year Asia net (2020 … 2026):
| cell | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| OFF | 11.3 | 7.9 | 18.7 | −10.9 | 4.9 | 5.2 | 35.1 |
| P_phantom | 2.1 | 5.9 | 19.8 | −8.8 | 2.2 | −2.5 | 32.4 |
| P_skip | 1.0 | 5.9 | 20.8 | −8.8 | 2.2 | −9.7 | 34.3 |
| C3_phantom | 4.4 | 5.9 | 18.8 | −9.8 | 4.0 | 0.3 | 28.2 |
| C3_skip | 2.3 | 5.9 | 19.7 | −9.8 | 4.0 | −1.7 | 30.1 |
(Per-year values from fill-ordered trade lists. WR in this table set comes from the engine; my own rr>0 count gives
54.1 vs the engine's 54.6 for OFF because the two count flattens differently. The net figures are identical.)

Long/short split. P_skip books the same 441 longs as P_phantom. The freed slot went to 23 extra shorts, which lost
5.5R (shorts +8.7 → +3.2). This is substitution, and here it made the result worse.

## Stage 2 — not triggered. Phantom null reported for completeness
Trade-matched phantom null: 5000 draws, seed 1, strata market × side × half. p is for "gain ≥ observed".
| flag | market | pooled n / gain / null mean±sd / p | IS | HO |
|---|---|---|---|---|
| PRIMARY | ASIA | 79 / −21.1 / −9.5±7.9 / 0.931 | 24 / −8.1 / −4.0±4.3 / 0.830 | 55 / −13.0 / −5.5±6.6 / 0.873 |
| COUSIN | ASIA | 39 / −20.5 / −4.9±5.9 / 0.996 | 14 / −7.8 / −2.4±3.4 / 0.942 | 25 / −12.6 / −2.5±4.7 / 0.986 |
| PRIMARY applied to London longs (report row) | LONDON | 59 / −4.2 / −3.1±7.1 / 0.560 | 20 / +0.7 / p 0.336 | 39 / −4.9 / p 0.690 |
| PRIMARY applied to NY longs (report row) | NEWYORK | 326 / −7.0 / +18.5±16.9 / 0.935 | 148 / −1.1 / p 0.774 | 178 / −5.9 / p 0.908 |
No in-engine skip_prob null was run, because no cell passed stage 1 (pre-registered gating).

## Report rows — flagged-long R by driver (base trades, no engine; diagnostic, no verdict)
| market | flag | n | net | IS | HO | WR | R/t flagged | R/t unflagged longs | by year 2020..2026 |
|---|---|---|---|---|---|---|---|---|---|
| ASIA | yen2 ∪ BoJ | 79 | +21.1 | +8.1 | +13.0 | 63.3 | +0.267 | +0.096 | 9.3, 2.0, −1.1, −2.1, 2.7, 7.7, 2.7 |
| ASIA | yen3 ∪ BoJ | 39 | +20.5 | +7.8 | +12.6 | 76.9 | +0.525 | +0.090 | 6.9, 2.0, −0.1, −1.0, 0.9, 4.8, 6.9 |
| ASIA | yen2 | 61 | +13.4 | +6.2 | +7.2 | 60.7 | +0.219 | +0.109 | 9.3, 0, −1.0, −2.1, 3.7, 2.8, 0.7 |
| ASIA | yen3 | 21 | +12.7 | +5.9 | +6.8 | 81.0 | +0.607 | +0.102 | 6.9, 0, 0, −1.0, 2.0, 0, 4.9 |
| ASIA | BoJ | 18 | +7.7 | +1.9 | +5.8 | 72.2 | +0.428 | +0.111 | 0, 2.0, −0.1, 0, −1.0, 4.8, 2.0 |
| LONDON | yen2 ∪ BoJ | 59 | +4.2 | −0.7 | +4.9 | 52.5 | +0.071 | +0.050 | −4.4, 1.0, 1.9, −0.2, −3.1, 7.9, 1.1 |
| LONDON | yen3 | 13 | −1.2 | −1.1 | −0.1 | 46.2 | −0.091 | +0.056 | |
| NEWYORK | yen2 ∪ BoJ | 326 | +7.0 | +1.1 | +5.9 | 51.2 | +0.021 | −0.067 | −5.6, −3.9, 5.0, 7.3, 4.0, 7.3, −7.1 |
| NEWYORK | yen3 | 94 | −6.3 | −2.6 | −3.7 | 46.8 | −0.067 | −0.057 | |

Kill-check (vol24 terciles, Asia longs; flagged vs unflagged R/t): lo +0.149 vs +0.029, mid +0.056 vs +0.177,
hi +0.474 vs +0.083. The veto direction holds in 1 of 3 terciles only.
Period split of the primary phantom gain: IS −8.1 | 2023-H2 0.0 | 2024 −2.7 | 2025 −7.7 | 2026 −2.7.

## Files (all inside research/T37/E_yen/)
- `per_trade_base_flags.csv`: every OFF trade in all three markets: fill_dt, exit_dt, side, market, setup_dt, r,
  rr, outcome, vol24, net_off, flags (yen2, yen3, boj, flag_P, flag_C3), net_on_P_phantom, net_on_C3_phantom
  (Asia longs flagged → 0). Use it for the family-wise bootstrap.
- `runs/*.csv`: engine trade lists per cell, including net_rr and setup_dt. The skip arms' net_on is their own
  trade list. `runs/*_ph.csv` holds the phantoms. `runs/*.json` holds the engine summaries. `runs/stage1_log.txt`.
- `null/*.json`: phantom-null outputs. `analysis.json`: every number above. `scripts/analyze.py`, `scripts/build_yen_flags.py`.

## Not tried / next
- **Reverse direction (post-hoc, NOT a test).** Flagged Asia longs were strong: +0.27 R/trade, positive in both halves
  and in 5 of 7 years. That fits a "post-stress dip-buy" reading, in the same family as brainstorm idea 3 (low-GEX
  Asia long tilt). Because it was seen here, any "size up Asia longs on yen-surge nights" test must be pre-registered
  as a new test, carry this multiplicity, and be confirmed on the forward reserve. The n is small: 79 trades, 24 in IS.
- The opposite side was not tried: Asia **shorts** on these nights, or yen *weakness*.
- Not tried: the D-day noon rate (observable before the 20:00 window, so live-safe with a real-time quote), a 6J
  futures 18:00 snapshot, BoJ nights with an actual policy change vs hold, intraday yen moves inside the session.
- Live note: FRED publishes DEXJPUS weekly (H.10), so a live version must read USDJPY from IBKR or another real-time
  source. paper_sim reads `ext_flags_file` only at start-up, so the file must be written before 18:00 ET.
