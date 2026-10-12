# T41.2: multi-timeframe indicator panel + raw windows, IN-SAMPLE only. Pre-registration

Written 2026-10-12, **before any T41.2 model is fit**. It follows T41.1 (K1) at the user's request:
"a window of timeframes on every candle + the standard indicators from a well-known library".
Code: `build_mtf.py`, `t41_2.py`, `test_prefix_mtf.py`. The CV, null, selection, calibration and
verdict code are `phase1.py`, unchanged from T41.1.

## What is new vs T41.1
- **Indicators, from TA-Lib 0.8.1 (pip wheel):** 11 per timeframe on {1m, 5m, 15m, 60m, 240m,
  daily CME session}, 66 columns.
  - RSI14, Stoch %K(14,3,3), MACD histogram/ATR14, Bollinger %B(20,2), ATR14/close, ADX14,
    distance to SMA20/50/200 in ATR14, ROC10/ATR14, MFI14.
  - Each is read on the **last completed candle** at the decision bar (the last bar before the fill).
  - Daily means completed sessions only.
  - Direction-dependent indicators are centred and signed into the trade's side.
- **Raw windows:** the last 60 one-minute returns and the last 24 five-minute returns, in 24h
  mean-bar-range units, signed into the side. 84 columns.
- **Leak check:** `test_prefix_mtf.py` compares bars[s:fill] with bars[s:fill+5000] on 40 trades ×
  150 features: **0 mismatches** (run before this file was committed).

## Grid: 21 configurations (N = 21; cumulative T41 N = 42 of the plan's 60)
Feature sets:
- **I:** base (side, market dummies, minutes into window, day of week, R/vol) + 66 indicators.
- **W:** base + 84 raw windows.
- **IWP:** T41.1's Groups A+B+D + the indicators + the raw windows, 216 columns.

Models on each set:
- **L1-logistic** (it drops useless inputs on its own), C ∈ {0.01, 0.03, 0.1}. Median imputation and
  scaling inside each fold.
- **HistGradientBoosting** with max_features 0.3 (column subsampling), max_iter 200, l2 1.0, early
  stopping. Settings of (depth, learning rate, min leaf): (2,.03,50) (3,.03,50) (2,.05,100) (3,.05,100).

## Unchanged from T41.1
- **Data:** in-sample only (< 2023-06-01), resolved trades, Tier A + A-NY pooled for training.
- **CV:** purged K = 5 by night with a 5-session embargo, seeds 0/1/2.
- **Selection:** highest seed-0 Asia+London (Tier A) AUC.
- **Null:** 200-draw circular shift of labels within each stream, with the full selection re-run per
  draw.
- **Verdict:** K1 / K2 / GO / GREY, per-market "alive". There is no holdout look in this test.
- **Workflow falsification:** the same pipeline on the seed-1 random-sign bars with the same
  features, 100 null draws. The harness is broken if p ≤ 0.05.

## Wording
A failure reads "P(S6's side wins) is not predictable from the standard multi-timeframe indicator
panel or raw return windows on this base at this n".
