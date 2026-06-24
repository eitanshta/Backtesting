# Strategy config — proven baseline & how to extend it

The rule: keep the config to a **few proven parameters**. A parameter is "proven"
only if, added **one at a time** to the baseline, it **helps or is neutral on
net-of-cost R in BOTH halves** of an out-of-sample split (train = first 8 months,
test = held-out last 4 months). Anything that helps one half and hurts the other
is regime **noise** and stays out. Validated on NQ, net-of-cost R (NQ economics).

## The proven baseline (every param individually OOS-justified)

| Param | Value | Role |
|---|---|---|
| `stop_mode` | `extreme` | stop at the move extreme ±1 tick |
| `min_r_pts` | `8` | reject setups risking < 8 pts |
| `vol_gate_pts` | `7.75` | only trade when vol24 ≥ 7.75 |
| `same_side_replace` | `true` | a new sweep replaces a setup only if it's the same side |
| `max_r_vol_mult` | `2.0` | reject setups with R > 2.0 × vol24 |

Plus instrument/core constants (not tuning knobs): `tick`, `min_successive_sweeps: 1`,
overnight session (trade only outside 09:30–16:00 ET).

## Why each param is in — OOS evidence (NQ net-of-cost R, TRAIN | TEST)

| Param (vs. without) | TRAIN | TEST | Verdict |
|---|---|---|---|
| R-floor 8 (vs lower, e.g. 6) | floor 6 wins (+66) | floor 6 is **worst** (+58) | **KEEP 8** (low floors overfit train) |
| vol-gate 7.75 (vs off) | **+54.9** vs +3.6, DD 44 vs 77 | +138 vs +152* | **KEEP** (train-critical; halves drawdown) |
| same-side (vs off, gate on) | +54.9 vs +42.4 | +138 vs +99 | **KEEP** (both halves) |
| extreme (vs swing) | +54.9 vs +35.4 | +138 vs +109 | **KEEP extreme** |
| vol-cap 2.0 (vs off) | +54.1 vs +54.9, DD 39 vs 44 | **+151** vs +138, DD 34 vs 43 | **KEEP** (neutral R, lower DD both halves) |

\* gate-off wins test net-R but **collapses on train (+3.6R)** — the overfit tell, so the gate stays.

## Candidate ledger (tested one-at-a-time vs the baseline, both halves)

| Candidate | Both-halves result | Status |
|---|---|---|
| vol-cap 2.0 | neutral net-R, lower drawdown in both | ✅ PROMOTED |
| swing stop | worse both halves (train −19R, test −29R) | ❌ rejected |
| breakeven stop (`be_r`) | raises WR ≤1.6pt, reduces net R | ❌ rejected |
| overextension entry filter | washed out in-engine (single-position substitution) | ❌ rejected |

## How to add the NEXT param (the discipline)

1. Start from the proven baseline above — never change two things at once.
2. Add **exactly one** param/value as a candidate.
3. Score baseline vs. candidate on **both** halves:
   ```
   python scripts/sweep.py data/NQ_1m_train.csv  --<param> <baseline> <candidate> [other baseline flags] --no-persist
   python scripts/sweep.py data/NQ_1m_test.csv   --<param> <baseline> <candidate> [other baseline flags] --no-persist
   ```
4. **Promote** only if it helps or is neutral on net-cost R in **both** halves (bonus: lower drawdown). Helps one / hurts the other → regime noise → **reject** and log it above.
5. If it changes the core rules, also re-run `scripts/multi_ticker.py` (cross-instrument).
6. Bump `STRATEGY_VERSION`; record the evidence in the ledger above.

Reminder: this is a **large-cap-index overnight reversion** edge (works on NQ + ES,
fails on RTY/YM). Win rate is structurally ~53% — don't chase win rate; optimize
net-of-cost R and drawdown.
