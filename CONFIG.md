> # Where the current state lives (2026-10-03)
>
> **Current best config: `config/trader_ict_asia_london.yaml` (strategy version S6)** — see
> `docs/START_HERE.md` for the state of the project and `docs/VERSIONS.md` for every version's
> rules, config and results per market and year on one yardstick. The banners below are the
> history of how we got here.
>
> # Legacy baseline (S1) — superseded 2026-09-02
>
> The "proven baseline" further down (`config/paper_sim_nq.yaml`) was validated under the LEGACY
> 1m fill-bar convention, which tick data later showed to be optimistic. On the honest convention
> it loses (2020-26 yardstick: **−456.5R**, see VERSIONS.md S1). Its parameter evidence remains an
> accurate record of how each knob was chosen under that base; it is not evidence that the config
> makes money. The "program CLOSED" wording used at the time is withdrawn: the ideas failed under
> that definition and base, and several were re-tested on later bases (T30-T31).

> # 🔎 CURRENT RESEARCH CANDIDATE — 2026-10-02 (T27.C1), NOT DEPLOYED
>
> `config/trader_ict_c2_floor12.yaml` = the trader's rule set (`trader_ict_reject.yaml`) +
> `min_r_pts: 12` + `htf_c2_tf_min: 60` + `htf_c2_filter: true` (trade only when the forming
> 1-hour candle has already swept the previous hour's high/low and the setup closed back inside).
> 2020-01 → 2026-10, bars, defer, 16:00-09:30: **1,104 trades, WR 53.5% (vs 49.1% without),
> +55.2R net (vs -1,125.4R), max DD 14R**; IS +38.3 / HO +16.9; 5/7 years positive; beats 25
> random-skip runs (pooled p .038; per half .077 / .115); stable at floors 10 and 14.
> **Not adopted:** ~+8R/yr, and the profit is London / NY pre-open (+52.4R) — Asia keeps
> 12-24 trades/yr. Deployment waits on the trader (BACKLOG Q15) and a forward test.
> Evidence: `research/IDEAS.md` "T27", `research/T27_ict_test_cases.md` §8, `research/results/T27/`.

> # 🔎 2026-10-03 — research base B2 and its one adopt-candidate (T29-T31), NOT DEPLOYED
>
> **B2** `config/trader_ict_asia_london.yaml`: Asia 20:00-00:00 (floor 12, gap either side) + London
> 02:00-09:30 (same + 1h C2) — 2,097t, WR 54.1%, +123.7R (IS +58.7 / HO +65.0), maxDD 14.7R.
> **Adopt-candidate (forward test only):** London `setup_wick_max_pts: 3.0` — +62.9R vs +51.4R, maxDD 12.8 vs
> 22.8; needs a London-only scope before it can run inside B2 (it hurts Asia).
> **`max_hold_bars` (default 480 = an 8-hour time-stop)** is a live strategy parameter that every result to date
> included; it is now read from config. Evidence: `research/T31_sweep2.md`.

# Strategy config — proven baseline & how to extend it

The rule: keep the config to a **few proven parameters**. A parameter is "proven"
only if, added **one at a time** to the baseline, it **helps or is neutral on
net-of-cost R in BOTH halves** of an out-of-sample split (train = first 8 months,
test = held-out last 4 months). Anything that helps one half and hurts the other
is regime **noise** and stays out. Validated on NQ, net-of-cost R (NQ economics).

## The proven baseline (every param individually OOS-justified)

| Param | Value | Role |
|---|---|---|
| `stop_mode` | `wick` | stop at the SETUP candle's own far wick ± `wick_stop_ticks` (tighter than the running extreme) |
| `wick_stop_ticks` | `1` | ticks beyond the setup-candle wick |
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
| extreme (vs swing) | +54.9 vs +35.4 | +138 vs +109 | superseded by wick (below) |
| vol-cap 2.0 (vs off) | +54.1 vs +54.9, DD 39 vs 44 | **+151** vs +138, DD 34 vs 43 | **KEEP** (neutral R, lower DD both halves) |
| **wick** stop (vs extreme) | +29.5 ; OOS-yr +8.7 | +38.6 ; OOS-yr +40.3 | **KEEP** (both halves of TWO independent years; lower DD; intrinsic at floor 0) |

\* gate-off wins test net-R but **collapses on train (+3.6R)** — the overfit tell, so the gate stays.

## Candidate ledger (tested one-at-a-time vs the baseline, both halves)

| Candidate | Both-halves result | Status |
|---|---|---|
| **wick stop (B2)** | **+ both halves of TWO independent years (in-sample +29.5/+38.6, OOS yr +8.7/+40.3); lower DD; intrinsic at floor 0** | ✅ **PROMOTED (v0.4.0)** |
| vol-cap 2.0 | neutral net-R, lower drawdown in both | ✅ PROMOTED |
| swing stop | worse both halves (train −19R, test −29R) | ❌ rejected |
| breakeven stop (`be_r`) | raises WR ≤1.6pt, reduces net R | ❌ rejected |
| overextension entry filter | washed out in-engine (single-position substitution) | ❌ rejected |
| trend tiebreak (A1) | passed in-sample but INVERTED on a fresh year (−108R); regime artifact | ❌ rejected |
| trend filter (A3) | destroys the reversion edge (test −66.8R) | ❌ rejected |
| tighter-stop tiebreak (A2) | train +, test −47.6 (overfit) | ❌ rejected |
| ATR-widened stop (B1) | −60/−144 both halves (widening hurts a fade-the-extreme system) | ❌ rejected |
| two-sided vol band (D2) | caps profitable high-vol reversions (test −21R) | ❌ rejected |
| trailing stop (C1) | unverifiable on 1m (lagged +180R vs adverse −270R) | ❌ rejected |
| partial+breakeven (C2) | WR↑78% but net-R↓ | ❌ rejected |
| time-stop (C4) | near no-op | ❌ rejected |

## Position sizing — LIVE policy (F1, v0.4.2)

Size each trade to a **constant dollar risk**, not a flat 1 contract:
`contracts = round(risk_budget_$ / (R_pts × $/pt))`. Because R varies per setup, a
flat 1-contract book risks far more $ on wide-R trades than tight-R ones, making the
$-equity curve lumpy; sizing to a fixed $ stops over-betting the wide-R trades (where
the big swings cluster). This is **R-neutral** — win-rate, net-R and R-drawdown are
unchanged (it doesn't touch the engine) — it only smooths the $-curve.

Evidence (NQ, both OOS halves, equal $-exposure vs flat-1-contract): **max-$ drawdown
~20% lower** (train 11.2→8.6%, test 8.6→6.8% of peak), higher end balance, identical
R-stream. Inspect it in the backtest report with:
`python scripts/backtest_sim.py data/NQ_1m_12mo.csv --point-value 20 --commission 2.86 --start-balance 80000 --risk-per-trade-usd 400`
(`--contract-cap` optional, to bound tail over-sizing on the tightest-R trades). This
is reporting/sizing only — there is no engine flag and no `paper_sim` parity to do
(the live path logs single-position virtual trades and has no account sim); apply the
constant-$ rule when sizing real orders.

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
