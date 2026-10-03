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
