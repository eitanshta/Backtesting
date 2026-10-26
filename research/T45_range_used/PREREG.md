# T45 — phantom S6 trades when the trading day has already used most of its typical range (pre-registration)

Written 2026-10-26, BEFORE any flagged-trade outcome is computed. Thresholds below were set from the
in-sample FEATURE distribution of the base trades' setup candles only (`prep.py` reads setup_dt / fill_dt /
market / side; no outcome column). Code v0.47.0 (engine unchanged; HEAD 8d45338 at the base runs). No engine
change.

Source: TTrades, "Fractal Model – Trading Candle 2": when the day has already made most of its typical range,
a reversal should not be expected to expand. No ADR / range-used feature has been tested in T1-T43.

Hypothesis: S6 trades taken when range used is HIGH are worse than the rest; phantoming them (slot held, no
order sent, T37 rule) improves the market's net R.

## Feature (fixed now; `feature.py`)
- 1m bars, labelled by bar OPEN time, naive ET. **Trading day (TD)** = 18:00 ET → 17:00 ET next day; bar dt
  belongs to TD date(dt + 6 h) (Sunday 18:00 opens Monday's TD).
- **Day range so far** at bar i = max(high) − min(low) over i's TD bars with label ≤ dt_i (bar i included).
- **ADR_N** = mean (high − low) of the N prior COMPLETED TDs that have bars (every such TD counts,
  holiday-shortened ones included).
- **ru_N = day range so far / ADR_N.**
- **Decision time = the setup candle**: the bar whose label is the trade's `setup_dt` (the engine's `bar.dt`
  at setup install, the same instant `ext_flags_file` is matched on). The setup bar has closed when the engine
  processes it, so only bars with label ≤ setup_dt are used. ru_N is non-decreasing inside a TD, so the flag
  is one half-open interval per TD: [first bar with ru_N ≥ thr, TD date 18:00) — this is exactly the ext-flag
  file the engine reads (`flags_<MARKET>_ru<N>.csv`, side both).
- Bars loaded 2019-11-01 → 2026-10-02 (exclusive). **Nov-Dec 2019 bars are read only as the ADR look-back
  input**; every base trade is ≥ 2020-01-01. Reserve bars (≥ 2026-10-02) are never loaded.
- **Leak test (done, `leak_test.json`)**: (1) an independent loop implementation on a prefix (bars ≤ t only)
  at 400 points (300 random setups across the 3 markets + 100 random bars) × 2 definitions: 0 mismatches,
  max |diff| 0; (2) the vectorised code re-run on arrays truncated after t, 30 points × 2: 0 mismatches.

## Cells (6 judged + 2 report-only)
- **Primary P = ru20**, **cousin C = ru10** (same 18:00 day boundary, ADR over 10 prior TDs). One parameter
  (the threshold) fixed per market = the **top tercile** (2/3 quantile) of the market's IN-SAMPLE base-trade
  feature values. Both sides phantomed.

| market (base cell) | ru20 thr (P) | ru10 thr (C) | IS n | HO n | HO share flagged P / C |
|---|---|---|---|---|---|
| Asia (`t31_asia.yaml`, 20:00-00:00) | 0.3875 | 0.3562 | 357 | 687 | 38.3 % / 44.3 % |
| London (`t31_london.yaml`) | 0.5994 | 0.5553 | 456 | 597 | 31.3 % / 35.2 % |
| New York (`t31_ny_c2.yaml`) | 0.9164 | 0.9015 | 853 | 919 | 35.0 % / 37.9 % |
| NY no-C2 (`t31_ny_noc2.yaml`, report only) | 0.9426 | 0.9226 | 3097 | 3353 | 35.9 % / 39.8 % |

(exact values in `thresholds.json`.) Judged cells: {Asia, London, NY-c2} × {P, C} = 6; the decision is made
on P with C as the cousin check, so 3 primary tests.

## Base
S6 per-market cells re-run at HEAD (v0.47.0+8d45338, clean): Asia 1044t +72.3R (IS +32.8 / HO +39.4), London
1053t +51.4R (+25.9 / +25.5), NY-c2 1772t −38.4R (−24.6 / −13.8), NY-noc2 6450t −261.0R — identical to S6.
Window 2020-01-01 → 2026-10-01, defer, NQ costs, IS fill < 2023-06-01 ≤ HO.

## Scoring (phantom identity, T37)
Phantoming leaves the trade sequence equal to the base, so gain G = −Σ net R of the flagged trades, ON = base +
G. Per market × (ALL / IS / HO) × side, per-year G, flagged n, flagged net R and WR, kept WR.

## Pass rule (per market, on P)
- **Stage 1:** G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4/7 years (2020-2026) with G_year ≥ −0.5;
  gross R/trade of the kept trades > 0; flagged n ≥ 20 in each half. New York additionally: ON net-positive
  in both halves.
- **Stage 2:** trade-matched phantom null — 2,000 draws (seed 1) of random flag sets with the same flagged
  count per (market × half), from that market's base trades of that half: p = (k+1)/(n+1), k = draws with
  G ≥ observed. Pass needs p_ALL ≤ .05, p_IS ≤ .10, p_HO ≤ .10.
- **Cousin:** C has G > 0 in both halves.
- **PASS = stage 1 + stage 2 + cousin.** With 3 primary tests, a PASS with p_ALL > .0167 (Bonferroni over
  markets) is reported as "weak". A PASS is a forward-test / reserve candidate, never adopted from this test.
- **Engine confirmation:** P of each of the three markets run in-engine (`t27_c1.py --set
  ext_flags_file=research/T45_range_used/flags_<M>_ru20.csv --set filter_action=phantom`): booked trades must
  equal the base and the phantoms must equal the re-score's flagged set (count and net R to 0.1R).

## Descriptive only (not judged)
Feature terciles (IS cut-points) × net R per market × half; side split; NY no-C2 row.

## Honest prior
Low-moderate. T38/T43 found S6's "stretched" conditions (below the MA, volatile HMM state) carry BETTER Asia
trades, and S6 is a 1R mean-reversion exit that does not need expansion. A reverse sign would be reported as
post-hoc, not as a new rule.

## Wording
A failure reads "this definition did not pass on this base". It is never "closed".
