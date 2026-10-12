# T42: HMM market regimes + speed model (2026-10-12)

**Verdict: K1 on both rows.**
- S6's side is not predictable from causal HMM regime states, or from the speed model, on this
  base at this n.
- In-sample only (2020-01 → 2023-06). No holdout row was scored, and no bar ≥ 2023-06-01 was even
  loaded for the HMM fit.
- Pre-registration: `prereg_t42.md` (b223182), committed before any fit.

## In plain words
- **The market-regime model works as a model.** On 5-minute candles it finds persistent states:
  each state has about a 90 % chance of carrying into the next candle (quiet / trending / volatile).
  On daily sessions the "states" are just up days vs down days, with only a 20–55 % chance of
  carrying into the next day.
- **Knowing the state does not tell you whether S6's trade wins.**
  - Best of 7 configurations: AUC .502, vs .503 for the best of 7 on shuffled labels (p .40).
  - The 5-minute HMM models scored .44–.47, i.e. slightly *anti*-predictive, the same reversal seen
    in T41.
- **The simple rule "skip trades in the state that lost in the training years" hurts**, judged
  out-of-fold:
  - In Asia and London it lowered R in 11 of 12 HMM variants.
  - The skipped trades won 51–69 % of the time.
  - The one exception is Asia under the daily K=4 model: +2R on 8 trades.
- **Speed model (win/loss × fast/slow):** best AUC .530 (SURV_M1), null p .13 → K1.
  - Its random-bars run hit p .0495, which is inside the pre-registered void line (p ≤ .05).
  - So the speed row's harness is not trustworthy at this n either way. The real row is void as
    well as K1.

## Numbers (out-of-fold, 3 seeds; null = the whole selection re-run on circular-shifted labels)
| row | selected | Asia+London | Asia | London | NY | null mean / p95 | p | calib. slope |
|---|---|---|---|---|---|---|---|---|
| hmm, real | HMM_D_k4 | .502 | .484 | .502 | .460 | .503 / .539 | .40 | −0.11 |
| hmm, random bars | HMM_D_k4 | .532 | .503 | .527 | .496 | .518 / .551 | .15 | 0.56 |
| surv, real | SURV_M1 | .530 | .511 | .536 | .484 | .502 / .536 | .13 | 0.65 |
| surv, random bars | SURV_A | .525 | .505 | .531 | .486 | .509 / .537 | **.0495** | 0.29 |

M0 (market × side base rates), real: .455 (London .397), same as T41.1.

**Walk-forward, Asia+London AUC:**

| row | 2021 | 2022 | 2023-H1 |
|---|---|---|---|
| hmm | .47 | .50 | .44 |
| surv | .51 | .50 | .46 |

**All hmm configurations, real, Asia+London:**

| configuration | AUC |
|---|---|
| 5m K2 | .463 |
| 5m K3 | .443 |
| 5m K4 | .471 |
| D K2 | .485 |
| D K3 | .465 |
| D K4 | .502 |
| all six | .508 |

**Win rate by 5m K=2 state (real, IS)** (state 0 = quiet, 1 = active):

| market | state 0 (quiet) | state 1 (active) |
|---|---|---|
| Asia | 56.6 % (244) | 53.6 % (84) |
| London | 56.9 % (253) | 50.0 % (168) |
| NY | 48.9 % (92) | 49.4 % (739) |

- The London quiet/active gap looks like a hint in hindsight.
- Used as an out-of-fold skip rule, it cost London 9R: the skipped trades won 56 %.

**Phantom-rule R** (full table in `results_t42_states_real.json`). Each cell is the R of all trades
→ the R of the trades kept by the rule:

| HMM | Asia | London | NY |
|---|---|---|---|
| 5m K2 | 38 → 32 | 35 → 26 | −11 → −34 |
| 5m K3 | 38 → 27 | 35 → 30 | −11 → −25 |
| 5m K4 | 38 → 24 | 35 → 22 | −11 → 0 |
| D K2 | 38 → 37 | 35 → 35 | −11 → −28 |
| D K3 | 38 → 33 | 35 → 31 | −11 → −12 |
| D K4 | 38 → 40 | 35 → 30 | −11 → −30 |

## Fixes during the run (before any label was used)
1. **Efficiency ratio:** it was 0/0 on 12 flat 5m candles. It is now defined as 0. This is a build
   fix and happened before any fit.
2. **pandas 3 read-only array:** fixed in the diagnostic state table (`mm &=` changed to
   `mm = mm &`). Same results logic.

## Looks
- 9 configurations on real labels, 9 on random bars.
- Program total: 51 of the 60 budget.
- No holdout.

## What this adds
- Three model families have now failed in-sample at the same triggers:
  - T41.1: sweep, flow and daily features;
  - T41.2: multi-timeframe indicators;
  - T42: regime states and outcome speed.
- In all three, what held in one stretch reverses in the next.
- The untested carrier is still aggressor order flow, which is a purchase and the user's decision.
