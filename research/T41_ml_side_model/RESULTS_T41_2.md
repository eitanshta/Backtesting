# T41.2: multi-timeframe indicator panel + raw windows (2026-10-12)

**Verdict: K1. P(S6's side wins) is not predictable from the standard multi-timeframe indicator panel
or raw return windows on this base at this n.**
- The test used in-sample data only (2020-01 → 2023-06).
- No holdout was scored, and no bar ≥ 2026-10-02 was loaded.
- The pre-registration is `prereg_t41_2.md` (3ddf64d), committed before any fit.
- The verdict string inside the JSON says "Groups A+B+D". That is phase1.py's fixed label; this
  test's feature sets are I / W / IWP.

## In plain words
- **The data:** every trade got 216 inputs:
  - 11 TA-Lib indicators (RSI, stochastics, MACD, Bollinger, ATR, ADX, SMA 20/50/200 distance, ROC,
    MFI) on 1m, 5m, 15m, 1h, 4h and daily candles, each read on the last completed candle at that
    trade's moment;
  - the last 60 one-minute and 24 five-minute returns;
  - all of T41.1's inputs.
- **The best model** scored AUC 0.501 on Asia+London on trades it had not trained on.
- **That is below chance after model picking:** the best of the same 21 models on shuffled labels
  averages **0.524**, so the real labels did slightly *worse* than shuffled ones (p = 0.49).
- **The input-dropping logistic gave up entirely.** At its strongest setting (C = 0.01) it dropped
  every input and predicted the base rate (AUC exactly 0.500): with these inputs, a constant forecast
  was its best guess.

## Numbers (in-sample out-of-fold, 3 seeds averaged)
| | Asia+London | Asia | London | NY |
|---|---|---|---|---|
| selected (HGB_I_g1, indicators only) | 0.501 | 0.497 | 0.499 | 0.488 |
| best of 21 by 3-seed AUC (HGB_I_g3) | 0.503 | 0.510 | 0.492 | 0.489 |
| null mean of the selected AUC (200 draws) | 0.524 | 0.522 | 0.525 | 0.501 |
| null p | **0.49** | 0.86 | 0.92 | 0.75 |
| calibration slope | −0.04 | −0.04 | −0.16 | −0.07 |
| Brier skill vs training base rate | −0.003 | −0.002 | −0.004 | −0.001 |

**Walk-forward inside in-sample** (selected configuration), AUC on Asia+London:

| test year | AUC |
|---|---|
| 2021 | 0.42 |
| 2022 | 0.52 |
| 2023-H1 | 0.44 |

The sign is unstable again.

**Feature importance** (diagnosis only; the gate failed): the model leaned on the 5-minute indicator
cluster, then minutes-into-window, then the 1h and 1m clusters. Each is ≤ 0.02 AUC.

**Workflow falsification** (random-sign bars, same 216 features, 100 draws):
- Selected AUC 0.520, null mean 0.523, **p = 0.38**.
- The harness is fine: it does not find signal in noise.
- With 216 inputs, the best of 21 models on noise scores around 0.52–0.55, so the bar for a real
  signal rises with every column added, as expected.

## Combined T41 reading
- **Tested together, with nothing found:**
  - T41.1: sweep and candle microstructure, setup flow, daily context.
  - T41.2: the standard indicator panel across six timeframes, plus raw return windows.
- **What these inputs can't tell:** whether S6's side wins, at ~1,600 resolved pre-2023 trades.
- **Looks counted:** T41 N = 42 configurations on real labels (21 + 21), plus M0 and 300 + 200
  null draws. No holdout cells were used.
- **The one carrier PLAN.md names as untested** is aggressor order flow (a data purchase; the user's
  decision).

## Files
`build_mtf.py`, `test_prefix_mtf.py` (0 leaks), `t41_2.py`, `results_phase1_real_t412.json`,
`results_phase1_synth1_t412.json`, `t41_2_*.log`.
- phase1.py gained a dispatch for the T41.2 model kinds (L1 / HGB with column subsampling), so the
  null's worker processes can build them. The T41.1 kinds M1 / M2 are unchanged.
- TA-Lib 0.8.1 was installed into `.venv` from the PyPI binary wheel. `pandas-ta` is no longer on
  PyPI.
