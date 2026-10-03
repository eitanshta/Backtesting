# T34 — Sweep 5: session-only vol measures (wick, floor), K1 with the 1m gap, vol-tilted sizing, max-hold, Asia full block (2026-10-03)

Executor: autonomous subagent (pre-registration stands in for the Fable work orders). Backlog:
`research/BACKLOG_RESEARCH.md`. Window 2020-01-01 → 2026-10-01 (RULE 4), 1m bars, `same_bar_tp: defer`,
IS < 2023-06-01 ≤ HO; three markets (RULE 3); **fresh reserve never loaded**. Code **v0.45.0** (219 tests).
Pass rules = T33's (P2 stage 1 / stage 2, P2-X with the operational concentration rule). **Written before any T34 run.**

## Calibration (IS bars only, 2020-01-01 → 2023-05-31, before any ON run)
Median tr120 (mean 1m true range of the last 120 bars) in London hours **4.40 pt** (Asia hours 3.40; vol24 in London
hours 5.65). Median previous-trading-day range (18:00→17:00 ET) **253.25 pt** (884 days).
→ wick k = 3.0 / 4.40 = **0.68** (N2c's 3pt at the IS median; cousin 0.78 ≈ 3.5pt); floor k = 12 / 253.25 = **0.047**
(the 12pt floor at the median day; cousin 0.057).

## Decisions taken from T33 before T34
- B16 (long-only on the Asia no-target hold): X1 on its T31 definition (`tp_r_mult 0`, `--flatten day`) reproduces
  +143.6R; side split longs IS +103.3 / HO +36.9 vs shorts −18.0 / +21.3. Pre-set bar (≥ 2:1 in both halves) not met
  in HO (1.7:1) → **deferred** with that reason (and T33.LOA showed long-only substitution costs in the engine).
- B05 / B20 dropped (anti-churn after V2b).
- B18: with `flatten: window`, the Asia window is 240 bars and London 450 — a 480 or 720 cap can never bind in B2's
  cells, so max_hold 720 is bit-identical to base (run once as identity, not a test). Only a SHORTER cap can matter.

## The tests

### T34.WT — setup wick ≤ k × tr120 (the London wick idea on a session-only vol measure)
- `vol_measure: tr120`, `setup_wick_max_vol_mult: 0.68`. Cousin 0.78. Markets: LONDON (main), ASIA, NY-C2.
- Prior: moderate in London (same idea as N2c/V3), but it is the fourth wording — weight any pass accordingly.

### T34.FP — floor = max(12, k × previous-day range)
- `vol_measure: pdr`, `min_r_vol_mult: 0.047` (with `min_r_pts 12`). Cousin 0.057. Markets: A / L / NY-C2.
- Prior: low (T32.V1b failed on vol24 for the same reason this may: it removes high-vol trades).

### T34.K1F — K1 (1h → 5m) with the setup closing in a 1m gap instead of a 5m gap
- `strategy_mode iccisd`, `htf_c2_tf_min 60`, `htf_c2_filter false`, `stop_mode protected_swing`, `iccisd_ltf_min 5`,
  **`iccisd_ltf_fvg: 1m`**, floor 12, 1R. Cousin: `iccisd_ltf_min 15` with the 1m gap.
- Markets: ASIA, LONDON (vs B2 cells), NY (noC2 cell; positive in both halves). Reference T32.K1m5: A +1.7, L −0.1, NY −5.6.

### T34.D4 — vol24-tilted sizing (re-score; exact for sizing)
- Weight 1.5 when the trade's vol24 at fill ≥ the median vol24 of the cell's IS trades, else 0.5; renormalised to mean 1
  (size-neutral). Cousin: tercile tilt (1.5 / 1.0 / 0.5 at the IS terciles). `scripts/d4_vol_sizing.py`.
- Pass: weighted net ≥ base in IS and HO (±3R), strictly better in one; ≥ 4/7 years not worse; year-stratified
  weight-shuffle null (1000 draws) p ≤ .05 ALL and ≤ .10 each half; cousin agrees in sign in both halves; drawdown ≤ 2× base.
- Markets: ASIA, LONDON (NY is not traded). Prior: low-moderate (legacy WR-by-vol24 monotone; never tested on B2).

### T34.MH — max hold 240 bars (4h) in London (exit)
- `max_hold_bars: 240`. Cousin 360. Market: LONDON only (cannot bind in Asia's 4h window). P2-X.
- Prior: low (1R exits rarely run 4h).

### T34.AW — Asia traded over the full block 18:00-02:00 instead of the 20:00-00:00 killzone
- `--window 18:00-02:00` on the Asia cell (flatten at 02:00). Cousin: 19:00-01:00. Market: ASIA (the label covers 16:00-02:00).
- A loosening (more setups) → no thinning null; stage 2 = cousin in both halves + per-year signs, said so in the verdict.
- Honest note: T28 measured a near-identical rule over the whole Asia block at +98.2R (IS +45.9 / HO +52.4) — this is a
  confirmation run, not out-of-sample; at most "moderate" if it passes.

### B21 probe (not a test)
London 02:00-05:00 only (the trader's own killzone, Q15), descriptive.

## Multiple testing
Primary cells: WT 3 + FP 3 + K1F 3 + D4 2 + MH 1 + AW 1 = **13**. Program count before T34: 16 cells, 3 stage-1 passes, 0 full.

---

# Results (code v0.45.0+bed82ba, all stamps clean, reserve assertion printed)

Identity: OFF cells reproduce (ASIA +72.3, LONDON +51.4, NY-C2 −38.4).

## Verdicts

| test | market | ON net (IS / HO) vs OFF | verdict | plain words |
|---|---|---|---|---|
| **WT wick ≤ 0.68 × tr120** | **LONDON** | **+69.3 (+32.2 / +37.1), 830t, WR 55.5, dd 15.0 vs 22.8, 6/7 yrs** | **passed stage 1; DID NOT PASS stage 2**: installed-ratio null (q .19, 894t, +7.7% → decisive) p .038 ALL / **.269 IS** / .077 HO; trade-matched (q .27, 825t) p .077 / .154 / .077; **cousin 0.78 disagrees in IS** (+23.8 vs +25.9) | The short-wick London idea in a fourth wording: the holdout gain is real-looking, the in-sample half is what random thinning gives. Same picture as T32.V3. |
| WT | ASIA | +74.2 (**+40.9** / +33.3), dd **12.4 vs 22.7** | DID NOT PASS (HO −6.1, 3/7 yrs) | In Asia the session-vol wick gate improves in-sample and halves the drawdown but loses holdout money. |
| WT | NY | −41.6 | DID NOT PASS | — |
| FP floor max(12, 0.047 × PDR) | A / L / NY | +31.7 · +5.8 · −24.6 | DID NOT PASS (all) | A floor tied to yesterday's range removes most of the trades and the profit, as the vol24 floors did in T32. Cousin 0.057 the same. |
| K1F K1 1h→5m, setup in a 1m gap | A / L / NY | +3.4 (155t) · +32.3 (+12.2 / +20.0, 566t, WR 54.3, dd 11.6) vs +51.4 · −12.7 | DID NOT PASS (all) | Keeping the 1m gap lifts London's K1 from −0.1 (5m gap, T32) to +32.3, positive in both halves on its own, but still below B2. 15m cousin: A +1.1, L −0.0, NY +3.7. |
| D4 vol24-tilted sizing (median split 1.5/0.5) | **LONDON** | **+61.6 (+27.9 / +33.8)** vs +51.4; dd 24.3 vs 22.8; 4/7 yrs | **passed stage 1; DID NOT PASS stage 2**: weight-shuffle null p .040 ALL / **.230 IS** / .038 HO | Sizing up in busy tape helps London's holdout; in-sample it is not distinguishable from random weights. |
| D4 cousin (tercile 1.5/1.0/0.5) | LONDON | +63.1 (+32.3 / +30.8), dd 21.1; null p **.020 / .085 / .047** | cousin — would meet the stage-2 numbers; agrees in sign in both halves | A cousin lead (anti-churn: one re-test as a primary, T35). |
| D4 | ASIA | +79.6 (+35.9 / +43.7), dd 15.1 vs 22.7; 3/7 yrs; p .424 / .219 / .652 | DID NOT PASS (years, null) | Tercile cousin +75.0 (+37.6 / +37.4), p .628. |
| MH max hold 240 | LONDON | identical to base (+51.4) | **UNJUDGEABLE — vacuous**: no London trade lasts more than 226 bars, so a 240 cap (and 360, 720) never binds | `max_hold_bars` does not shape B2 at 1R with window flattens; it matters only for no-target exits. Not counted as a cell. |
| AW Asia 18:00-02:00 | ASIA | +73.0 (**+39.3** / +33.6), 2,041t, dd 31.7 | DID NOT PASS (HO −5.8) | Twice the trades for the same money and a bigger drawdown; T28's +98.2 (a different run) is not reproduced. Cousin 19:00-01:00 +72.0 (+42.7 / +29.2). |
| probe London 02:00-05:00 | LONDON | +8.1 (+6.4 / +1.8), 381t | probe | The trader's own London killzone keeps only ~1/6 of London's profit: the 05:00-09:30 block carries it (Q15). |

## Raw stage-1 table

| cell | trades | WR | net | IS | HO | dd (IS/HO) | g/t | yrs | per year 2020 → 2026 |
|---|---|---|---|---|---|---|---|---|---|
| WT_asia | 888 | 55.4 | +74.2 | +40.9 | +33.3 | 12.4 (6.8/11.5) | +0.100 | 3 | +20.6 +5.8 +18.7 −6.1 +1.2 +1.9 +32.1 |
| WTc_asia | 931 | 54.8 | +68.1 | +39.9 | +28.2 | 17.0 | +0.089 | 3 | |
| FP_asia | 367 | 55.1 | +31.7 | +16.3 | +15.3 | 12.4 | +0.101 | 3 | |
| FPc_asia | 236 | 52.2 | +8.1 | +7.0 | +1.1 | 12.5 | +0.049 | 1 | |
| K1F_asia | 155 | 53.2 | +3.4 | +0.9 | +2.5 | 10.5 | +0.038 | 1 | |
| K1Fc_asia | 59 | 57.7 | +1.1 | −1.3 | +2.4 | 7.2 | +0.035 | 1 | |
| AW_asia | 2041 | 52.7 | +73.0 | +39.3 | +33.6 | 31.7 (22.2/28.4) | +0.052 | 4 | +17.1 +4.6 +20.3 −14.3 +6.9 −3.6 +41.9 |
| AWc_asia | 1491 | 53.4 | +72.0 | +42.7 | +29.2 | 25.9 | +0.065 | 3 | |
| WT_london | 830 | 55.5 | +69.3 | +32.2 | +37.1 | 15.0 (10.2/15.0) | +0.099 | 6 | +0.7 +12.8 +18.1 +6.4 +17.8 +17.9 −4.3 |
| WTc_london | 888 | 54.9 | +64.2 | +23.8 | +40.4 | 16.7 (16.7/11.6) | +0.088 | 5 | +1.6 +12.8 +9.9 +5.3 +12.6 +20.6 +1.5 |
| FP_london | 524 | 51.8 | +5.8 | +1.0 | +4.8 | 15.6 | +0.026 | 1 | |
| FPc_london | 367 | 52.0 | +4.0 | +2.9 | +1.1 | 16.3 | +0.025 | 2 | |
| K1F_london | 566 | 54.3 | +32.3 | +12.2 | +20.0 | 11.6 (9.4/11.6) | +0.070 | 4 | +4.7 +0.8 +0.9 +8.4 +18.4 −1.9 +1.0 |
| K1Fc_london | 202 | 50.3 | −0.0 | +9.8 | −9.9 | 16.1 | +0.011 | 2 | |
| P_L0205 | 381 | 52.2 | +8.1 | +6.4 | +1.8 | 16.4 | +0.038 | – | −1.9 +7.8 +5.2 −5.8 −1.5 +8.0 −3.7 |
| WT_nyc2 | 1398 | 49.3 | −41.6 | −28.6 | −13.0 | 58.7 | −0.015 | 4 | |
| WTc_nyc2 | 1489 | 50.1 | −22.9 | −22.5 | −0.4 | 49.7 | −0.001 | 4 | |
| FP_nyc2 | 1279 | 49.8 | −24.6 | −18.3 | −6.3 | 42.9 | −0.006 | 4 | |
| FPc_nyc2 | 1064 | 49.2 | −34.4 | −29.8 | −4.5 | 44.8 | −0.020 | 4 | |
| K1F_ny | 511 | 49.0 | −12.7 | −8.0 | −4.8 | 24.7 | −0.016 | 4 | |
| K1Fc_ny | 130 | 50.0 | +3.7 | +10.8 | −7.1 | 10.3 | +0.035 | 5 | |

D4 detail: `research/results/T34/D4_{asia,london}_{median,tercile}.json` (IS-trade vol24 cuts: Asia median 8.74,
London median 7.74, London terciles 6.68 / 9.04). Nulls: `research/results/T34/null_nWT.json`, `null_tWT.json`.

## Multiple-testing accounting (T34)
12 counted cells (MH vacuous, excluded) → 2 stage-1 passes (WT-London, D4-London) → 0 survived stage 2.
**Program running count: 28 cells, 5 stage-1 passes, 0 full passes** (chance alone: ~1.5-2 stage-1 passes).

## Not tried / next
D4 tercile came from a cousin → its one pre-registered re-test as a primary (T35). B10, B16 stay deferred (their
pre-set conditions were not met). Backlog otherwise exhausted.
