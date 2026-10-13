# T43: "recent HMM state change / recent volatile state" phantom gate. Pre-registration

Written 2026-10-13, before any flag is computed. This is the user's idea after T42:
- not "don't trade in state S";
- but "don't trade when the regime **changed**, or was **volatile**, in the last X minutes".

Code: `t43.py`. No engine change.

## HMM (frozen, no labels)
- **Model:** the T42 5-minute Gaussian HMM, the same observations, seeds and `fit_hmm`, K ∈ {2, 3, 4}.
- **Fit data:** 5m candles ending before 2023-06-01 only. The parameters are then frozen.
- **Posterior:** the filtered (forward-only) posterior runs on bars 2020-01-01 → 2026-10-02.
  Reserve bars are never loaded.
- **Holdout status:** the holdout uses the IS-fitted model as-is, so it is a true out-of-sample use
  of the regime model.
- **State label per candle:** the argmax of the filtered posterior. The "volatile" state is the
  state with the highest mean range (index K−1).

## Rules (18 cells)
- **Window:** at the decision bar (the last completed bar before the fill), take the completed 5m
  candles whose end is within the last X minutes, X ∈ {15, 30, 60}. Always include the last
  completed candle.
- **switch_X:** the argmax state changed between any two consecutive candles in the window,
  counting the change into the window's first candle.
- **vol_X:** any candle in the window was in the volatile state.
- **Grid:** 2 rules × 3 windows × 3 K = 18 cells.
- **Action:** a flagged trade is a **phantom**: the slot is held and nothing is sent. Every other
  trade is therefore unchanged, as in the T37 phantom arm.
- **Scoring:** a re-score of the engine trades in `features/dataset_real.parquet`, which matches
  the S6 run exactly. ΔR = −Σ rr of the flagged trades.

## Markets and halves (RULES 3 and 4)
- **Markets:** S6 Asia, S6 London, and New York (`config/t31_ny_c2.yaml`), each separately.
- **Halves:** IS < 2023-06-01 ≤ HO.

## Pass rule
- **Stage 1 (per cell × market):**
  - ΔR > 0 in **both** IS and HO;
  - flagged n ≥ 20 in each half;
  - and the flagged trades' win rate < 50 % in both halves (below breakeven at 1:1).
- **Stage 2 (per market, family over the 18 cells):**
  - Statistic per cell = min(ΔR_IS, ΔR_HO).
  - Null: 2,000 draws. Each draw circularly shifts rr inside each (market, side, half) stream, so
    the flags stay attached to the market path and the outcomes move. The max over the 18 cells is
    recomputed per draw.
  - A stage-1 pass is a **full pass** only if its statistic's family p ≤ 0.05.
- **A full pass is still a candidate.** It is not adopted. It waits for the reserve and the user.

## Wording
A failure reads "this rule did not pass on this base". It is never "closed".
