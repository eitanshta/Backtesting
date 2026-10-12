# T42: HMM market regimes + speed model on S6 triggers, IN-SAMPLE only. Pre-registration

Written 2026-10-12, **before any HMM is fitted and before any model is fit on any label**.
Code: `t42.py` (+ a 3-line kind dispatch in `phase1.py`, nothing else changed). No engine change,
so `STRATEGY_VERSION` stays as it is. Data, rows, CV, null, calibration and verdict code are exactly
T41.1's (`prereg_phase1.md`). Only the features and the grids differ.

## Questions
1. **hmm row:** does the causal regime state of the market predict whether S6's side wins? The
   state comes from a Gaussian hidden Markov model fitted on price only.
2. **surv row:** does training on four outcomes (win/loss × fast/slow) instead of two make the
   P(win) ranking better than T41.1's M1?

## hmm row: features
- **Fit data:** bars 2020-01-01 → 2023-06-01 only. Holdout and reserve bars are not loaded at all.
  No labels are used.
- **5-minute observations** (clock-aligned 5m candles), three per candle:
  - the 5m close change divided by the trailing 288-candle mean range;
  - log(range / that mean);
  - the 12-candle efficiency ratio.
- **Daily observations** (completed CME sessions), three per session:
  - the session change divided by ATR20;
  - log(range / ATR20);
  - close position in the range.
- **Fitting:** values are clipped to ±10. Full-covariance GaussianHMM, K ∈ {2, 3, 4}, 3 random
  starts, best log-likelihood kept. States are ordered by mean range (state 0 = quietest).
- **Per-trade features:** the **filtered** posterior (forward pass only, never smoothed), read at
  the last completed 5m candle at the decision bar, and at the last completed session before the
  decision session for daily. They are:
  - state probabilities;
  - expected drift (Σ p·μ_return) × side;
  - expected range.
- **Causality check:** in the build, the posterior at t computed from x₁..x_t must equal the
  full-run value. The build asserts this.
- **Deviation, stated now:** the HMM parameters are fitted on all IS bars, including the bars of
  the test folds. This is acceptable because the fit is unsupervised: it never sees a label. The
  synthetic-bar run guards the harness.

## Grids (N counts toward the program's 60 budget; T41 used 42)
- **hmm (7 configurations):** L2 logistic (kind M1) on side, mkt_asia, mkt_ny plus one HMM's
  features, C = 1, for each of the 6 (timeframe × K) combinations. Plus HMM_all: all six HMMs'
  features, C = 0.1.
- **surv (2 configurations):** 4-class multinomial L2 logistic. Classes are y × (bars_held >
  training-fold median for that outcome). Score = P(win fast) + P(win slow).
  - SURV_M1: M1's 9 inputs, C = 1.
  - SURV_A: Group A, C = 0.1.
  - bars_held is used only to form the training classes and is never read at prediction.
- Each row runs its own selection (best seed-0 Tier-A OOF AUC), its own 200-draw circular-shift
  null re-running that row's whole selection, and its own verdict. Total looks after T42: 51.

## Verdict (per row, Tier A pooled, selected configuration): unchanged from T41.1
- **K1:** AUC < 0.53 or null p > 0.10.
- **K2:** calibration slope < 0.5 or Brier skill ≤ 0.
- **GO:** AUC ≥ 0.55, p ≤ 0.05 and slope in [0.7, 1.3]. Phase 2 (one holdout look) is then
  warranted, and the user decides.
- **GREY:** anything else.
- **Per-market alive:** that market's own AUC ≥ 0.55 and null p ≤ 0.05.
- **Diagnosis only, not a gate** (`--row states`):
  - win rate per argmax state per market;
  - a purged-CV phantom rule: phantom any (cell, market, state) whose *training-fold* win rate is
    < 50 % with n ≥ 30, and report the test-fold R kept vs all.

## Workflow falsification
The same build and both rows are run on sign-randomised bars (`synth1`), with a 100-draw null.
If either row shows p ≤ 0.05 there, that row's real result is void.

## Wording
A failure reads "S6's side is not predictable from causal HMM regime states (or from the speed
model) on this base at this n". It is never "closed".
