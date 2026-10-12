# T41 Phase 0 + 1: results (2026-10-12)

**Verdict: K1. P(S6's side wins) is not predictable from Groups A+B+D (sweep and candle features,
setup flow, daily context) on this base at this n.**
- The test used in-sample data only, 2020-01 → 2023-06.
- No holdout row was scored, and no bar ≥ 2026-10-02 was loaded.
- By the pre-registered rule, there is **no Phase 2 (holdout look)**.

## In plain words
- **The best model was barely better than a coin.** It was the simple logistic regression: AUC 0.508
  on Asia+London. On shuffled labels, the best of the same 21 models scores 0.512 on average, so the
  real result is ordinary noise (p = 0.41).
- **The tree models did worse than a coin.** They scored 0.46–0.49 out of sample.
- **So did the plain base rates.** The model that only uses "win rate of this market × side" scored
  0.455 (London 0.397).
- **Reading:** what holds in one stretch of 2020–23 tends to *reverse* in the next stretch. That
  matches what the project found before: P&L gates, the win-rate gate and many single indicators all
  showed patterns that flip between periods.
- **In practice:** a model trained on the past would have pointed the wrong way about as often as the
  right way.

## Phase 0 (dataset and audits), all passed
| check | result |
|---|---|
| Fresh engine run of `config/current.yaml` vs `dashboard/data/trades_S6.json` | 2,097 = 2,097 trades, **0 mismatches** (fill, side, outcome) |
| Flow-ledger run (`setup_flow_source: setups`, 120 min) vs OFF run | identical, trade for trade (S6 and NY) |
| Prefix leakage test (`test_prefix.py`): every bar from the fill bar on replaced by junk | 40 trades × 64 features, **0 changed** |
| Purged CV unit test (`cv.py`) | every row tested once; no training night inside a test chunk or its 5-session embargo |
| Rows (all) | S6 Asia 1,044, London 1,053, NY 1,772 |
| In-sample resolved (the Phase 1 data) | Asia 328 (WR 55.8 %), London 421 (54.2 %), NY 831 (49.3 %) |
| Missing values | ≤ 0.9 % for all features except sma150 (7 %, the first 150 sessions) |

**Workflow falsification** (sign-randomised martingale bars 2020-01 → 2023-06, same configs and pipeline):
- Selected AUC: 0.541 (Asia+London) and 0.564 (London).
- Null over 100 draws: mean 0.516, 95th percentile 0.550, **p = 0.099**.
- The harness is not broken: the pre-registered fail line was p ≤ 0.05.
- It is near the edge, though. Picking the best of 21 models on noise at this n routinely reaches
  AUC 0.52–0.55. **The 0.55 pass bar is about the 95th percentile of pure noise here.** That is why
  the null is the deciding number.

## Phase 1 numbers (in-sample out-of-fold, 3 seeds averaged)
Selected configuration: **M1_C1.0**, the L2 logistic on 9 inputs (highest seed-0 Asia+London AUC
of the 21).

| | Asia+London | Asia | London | NY |
|---|---|---|---|---|
| AUC selected (M1_C1.0) | 0.508 | 0.476 | 0.518 | 0.488 |
| AUC M0 (market × side base rates) | 0.455 | 0.481 | 0.397 | 0.409 |
| best M2 (trees) | 0.512 (ABD_g5) | 0.512 | 0.509 | 0.451 |
| null mean of the selected AUC (200 draws) | 0.512 | 0.509 | 0.510 | 0.493 |
| null p | **0.41** | 0.85 | 0.36 | 0.58 |
| calibration slope | 0.31 | −0.35 | 0.67 | −0.35 |
| Brier skill vs training base rate | +0.001 | +0.002 | +0.001 | −0.010 |

- **All 18 tree configurations** scored between 0.463 and 0.512 on Asia+London. Adding the flow
  features (B) or the daily context (D) did not help.
- **Walk-forward inside in-sample** (selected configuration), AUC on Asia+London:

  | test year | AUC |
  |---|---|
  | 2021 | 0.48 |
  | 2022 | 0.51 |
  | 2023-H1 | 0.44 |

- **Coverage rows** (diagnosis only; not a policy test):
  - Bottom 10 % of the score in Asia+London: WR 46.7 % (75 trades) vs 55.8 % for the rest.
  - In Asia the bottom 20 % *won more* (60.6 % vs 54.6 %).
  - With the null at p = 0.41, none of this is a signal.
- **Decile lift by year** (top vs bottom tenth of the score): 2020 positive, 2021 negative,
  2022 positive. The sign is not stable.

**Gate checks:**
- Asia+London AUC 0.508 < 0.53 and p 0.41 > 0.10 → **K1**.
- Calibration slope 0.31 < 0.5 → K2 would also have triggered.
- Markets alive: none.

**Clustered MDA** (feature importance; diagnosis only, the gate failed): the model leaned on, in order:
1. sweep depth over 20 bars;
2. VIX9D/VIX × side;
3. position in the prior session's range;
4. setup-candle relative volume.

The importances are ≤ 0.018 AUC each. They are not findings.

## Looks counted
- 21 configurations, plus M0, on real labels.
- 21 on synthetic labels.
- Null draws: 200 real and 100 synthetic.
- No holdout cell was used.

## What this means for the program (PLAN §7, K1 branch)
- **What was measured:** sweep and candle microstructure from 1-minute OHLCV (open-high-low-close
  bars), the shadow setup flow and the prior-close daily context together have no usable signal about
  S6's side in-sample. The level of signal this test could detect at this n starts around AUC 0.55.
- **What it does not show:**
  - It does not say the side is unpredictable from *other* data.
  - The untested carrier PLAN.md names is **aggressor order flow** (NQ trades and tbbo, a purchase).
    Under the plan's decision rule, the deferred data purchase now becomes decision-relevant. The
    decision stays with the user.
- **Not run (listed in the pre-registration):**
  - The Tier B / C / D sample enlargement (more rows, same triggers).
  - ES cross-asset features (Group C).
  - The dense regime-target model (PLAN §8.1-3).
  - Each would be a new numbered test (T41.2+) with its own pre-registration. Given M0's
    anti-prediction, more rows of the same kind are unlikely to change the sign.
- **The strongest lesson is the base-rate reversal.** Even "Asia longs win more than Asia shorts"
  anti-predicts across purged folds. Any rule picked on one stretch of this data needs the per-half
  test S6's research already uses.

## Files
- `prereg_phase1.md`: committed before any fit (c6a44aa).
- `build_dataset.py`, `cv.py`, `test_prefix.py`, `phase1.py`.
- `features/audit_*.json`: the audits.
- `results_phase1_real.json`, `results_phase1_synth1.json`: the full numbers.
- `phase1_*.log`: run logs.
- Bug fixed after the first synthetic run crashed in the MDA step (pandas 3 read-only array). This
  was a one-line `.copy()` with no method change. Every reported synthetic and real number comes from
  the fixed code.
- `features/*.parquet` (the datasets, 2 MB) are rebuilt by `build_dataset.py` and git-ignored.
