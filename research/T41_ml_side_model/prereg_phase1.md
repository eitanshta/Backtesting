# T41.1: side-model signal on S6 triggers, IN-SAMPLE only. Pre-registration

Written 2026-10-12, **before any model is fit on any label, real or synthetic**. It follows PLAN.md §9.
Code: `build_dataset.py`, `cv.py`, `phase1.py` in this folder, committed with this file.
No engine change, so `STRATEGY_VERSION` stays 0.47.0.

## Question
At the decision bar, do the sweep's features, the shadow setup flow and the prior-close daily context
predict whether S6's side reaches 1R before its stop (AUC > 0.5)?
The test is a night-blocked purged CV, inside 2020-01-01 → 2023-06-01 only.
The answer must also beat a null that keeps each market × side stream's base rate.

## Data (Phase 0, `build_dataset.py`)
- **Tier A:** fresh engine run of `config/current.yaml` (S6, Asia + London), 2020-01-01 → reserve.
  It must match `dashboard/data/trades_S6.json` exactly on (fill, side, outcome) for every trade.
- **Tier A-NY:** `config/t31_ny_c2.yaml` (S6 rules in New York).
- **Group B features:** a second run of each cell with `setup_flow_source: setups`,
  `setup_flow_window_min: 120` and the gate off. It must reproduce the OFF run trade for trade.
- **Label:** the engine's own `outcome`. Win = 1, loss = 0. Flats are excluded from training.
- **Holdout and reserve:** holdout rows (fill ≥ 2023-06-01) get features but **no model is scored on
  them** in this phase. `phase1.py` asserts this. Bars ≥ 2026-10-02 are never loaded.

## Deviations from PLAN.md (decided now, before any fit)
1. **Decision point:** the close of the last completed bar *before the fill bar*, not the breakout
   bar. The engine resolves the exact swing stop from exactly those bars (`recent[:-1]`), so R is
   exact and causal.
   - Live, this means re-scoring the resting order at each bar close while it is pending. Nothing
     is scored intrabar.
   - No feature reads the fill bar.
2. **Null:** a circular shift of labels inside each (cell, market, side) stream in time order,
   200 draws.
   - The plan's within-night permutation does nothing on the many one-trade nights.
   - The shift keeps every stream's base rate and the label autocorrelation.
   - The **whole selection over the 21 configurations** is re-run per draw (seed 0).
3. **M1 uses 9 inputs:** depth20_v, setup_wick, setup_vol_rel, R_v, prior_pos_s, sma20_dist_d,
   vix9d_vix × side, side, mkt_asia. Side and market are added so the logistic can carry base rates.
4. **Not run in Phase 1:** the extra Tier B / C / D rows, Group C (ES), Group E downloads, the
   regime-target model, any threshold policy. They are listed for later.
5. **Dropped:** HY OAS (`BAMLH0A0HYM2`), whose file starts 2023-10 and has no in-sample coverage.
6. **Daily data lags:**
   - VIX family, VVIX and SKEW use the close of calendar day sd−1 (before the 18:00 session start).
   - DIX, GEX, FRED rates, the dollar index and USDJPY use values strictly before sd−1.
   - GEX percentile is over the prior 252 values.
   - Session SMAs and the prior day use completed CME sessions only.
7. **Pooling:** training pools Tier A and A-NY, with market dummies. "Pooled" in the verdict means
   **Tier A** (Asia + London). NY is reported as its own market.

## Features
- **Group A (43):** listed in `build_dataset.GROUP_A`.
  - Market, side, time.
  - Exact R in points and in volatility units.
  - Setup candle shape and volume, sweep depth over 20 and 60 bars.
  - Breakout candle.
  - FVG geometry.
  - Momentum over 15 / 60 / 240 bars.
  - Realized volatility ratio, 30-bar volume asymmetry, Amihud ratio.
  - The night so far, the prior session, distance to the 20 and 150 session SMAs and the 20 SMA slope.
  - Direction-dependent features are signed into the trade's direction.
- **Group B (6):** flow at the setup over 120 minutes: same-side and opposite-side counts, smoothed
  win rates, and number of resolutions.
- **Group D (17):** VIX, VIX9D/VIX, VIX/VIX3M, VXN/VIX, VVIX, SKEW, DIX, GEX percentile, 2s10s 5-day
  change, dollar 20-day change, USDJPY 5-day change, event flags (any / CPI-NFP / FOMC / earnings),
  days to options expiry (opex), month.

## Models: fixed grid, 21 configurations (N = 21 counts against the plan's 60 budget)
- **M0:** market × side base rates, fitted on the training folds. This is the reference.
- **M1:** L2-logistic regression with C ∈ {0.01, 0.1, 1}. Median imputation and scaling are fitted
  inside each training fold.
- **M2:** `HistGradientBoostingClassifier` (max_iter 200, l2 1.0, early stopping on 15 % of the
  training fold). Six settings of (depth, learning rate, min leaf): (2,.03,50) (2,.05,50) (3,.03,50)
  (3,.05,50) (2,.03,100) (3,.03,100). Each is run on feature sets A, A+B and A+B+D.

## Cross-validation
- **Purged K-fold:** K = 5. The ordered nights are cut into 20 contiguous chunks and dealt to the
  folds by a seeded shuffle.
- **Embargo:** the 5 sessions after each test chunk are dropped from training.
- **Seeds:** 0, 1 and 2. OOF (out-of-fold) probabilities are averaged over the seeds for reporting.
- **Selection:** the configuration with the highest **seed-0 Tier-A OOF AUC**. The null re-runs this
  same statistic.
- **Anchored walk-forward inside IS:** train on years before y, test on y, for y = 2021, 2022, 2023-H1.
  Reported, not a gate.

## Verdict (Tier A pooled, selected configuration)
- **K1 (no signal):** AUC < 0.53 or null p > 0.10. Model work on Groups A+B+D stops on this base at
  this n. The order-flow purchase becomes the next decision.
- **K2 (not usable):** calibration slope < 0.5 or Brier skill ≤ 0. Brier skill is measured against
  the training-fold base rate.
- **GO:** AUC ≥ 0.55, p ≤ 0.05 and calibration slope in [0.7, 1.3]. Phase 2 (the one holdout look)
  is then warranted, and the user decides.
- **GREY:** anything else. Not killed, not passed. There is no Phase 2 without the user.
- **Per market "alive":** that market's own AUC ≥ 0.55 and its null p ≤ 0.05.
- **Also reported:** decile lift (top vs bottom decile win rate) per year and market, the
  bottom-10 % and bottom-20 % coverage rows, and calibration per market.
- **Clustered MDA** (feature clusters by permutation importance) is reported **for diagnosis only**.
  A feature ranking is a finding only if the verdict is GO.

## Workflow falsification (Phase 0, run with this same code)
- **Sign-randomised martingale bars:** every 1-minute bar's moves get a random sign. Ranges, volume
  and timestamps are kept; any directional dependence is destroyed.
  - The bars cover 2020-01-01 → 2023-06-01 (seed 1), with the same configs, features and pipeline,
    and a 100-draw null.
  - Expected: the null p > 0.10. **If the pipeline finds a signal there (p ≤ 0.05), the harness is
    broken and the real result is void.**
- **The real null's mean selected AUC** shows how much the 21-way selection inflates AUC on noise.

## Wording
A failure reads "P(S6's side wins) is not predictable from Groups A+B+D on this base at this n".
It is never "closed".
