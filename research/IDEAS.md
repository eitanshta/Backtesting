# Optimization research — idea ledger

The lab notebook for improving the strategy. **NQ only.** Every idea is tested
ONE at a time, in-engine, against the clean proven baseline, across train AND
test. Run via the `optimize-research` skill (see `.claude/skills/optimize-research/`).
This file is the backlog + results; `CONFIG.md` stays the *proven deployed* config.

## Baseline (what every idea must beat)
`config/paper_sim_nq.yaml` @ current `STRATEGY_VERSION`: stop_mode=extreme,
min_r_pts=8, vol_gate_pts=7.75, same_side_replace=true, max_r_vol_mult=2.0.
Reference numbers (NQ, $20/pt, $2.86/RT, 1 tick slip, split @ 2026-02-01):
**full +206.4R / dd 39.0R · train +54.1R · test +151.4R** (53.3% WR).

## The gate (PROMOTE vs SCRAP) — both-halves, R-or-drawdown
- **PROMOTE** if net-of-cost R is >= baseline in BOTH train AND test (within tol)
  AND either strictly better net-R in >=1 half, OR neutral net-R in both with
  strictly lower drawdown in BOTH (the vol-cap path).
- **SCRAP** if it regresses net-R in either half, or shows no improvement anywhere.
- Tested by `scripts/test_idea.py` (prints raw deltas + verdict). Substitution is
  honored because it's all in-engine — a filter that just frees a slot for the
  next setup will show neutral and get scrapped, as it should.

## Bundling rule (judged by the main agent, not the sub-agent)
One idea = one hypothesis. A 2–3 indicator bundle is allowed ONLY when the parts
are mechanically inseparable in a single mechanism (e.g. ATR driving both the stop
buffer and the target = one "ATR-regime" idea). Stacking independent hypotheses
(EMA filter + RSI filter + time gate) is rejected — a winning stack can't be
attributed, a losing one scraps ideas that might work alone.

## Lifecycle
`proposed` → `testing` (sub-agent screening in a worktree, no version bump) →
`promoted` (integrated into the engine config-gated/default-OFF, plumbed into
BOTH backtest_sim AND paper_sim per RULE 2, anchor test still green, version
bumped, merged) | `scrapped` (kept here as a record so we don't retry it).

`⚠️` = fights substitution (entry/selection filter — higher bar). `✅` = changes
which-of-two or the R-distribution (doesn't fight substitution).

---

## Ledger

| ID | Cat | Idea | Sub | Status | Result (train dR / test dR) |
|----|-----|------|-----|--------|------------------------------|
| A1 | Direction | Trend-aligned **tiebreak** when both long+short setups are executable | ✅ | proposed | — |
| A2 | Direction | When both executable, take the **tighter-stop** side (better R potential) | ✅ | proposed | — |
| A3 | Direction | Trend **filter**: long only when trend up, short only when trend down (ALL trades) | ⚠️ | proposed | — |
| B1 | Stop | ATR-buffered extreme stop (extreme ± k·ATR) | bundle | proposed | — |
| B2 | Stop | Stop beyond setup-candle wick + k ticks | | proposed | — |
| C1 | Exit | Trail stop after +X·R instead of flat 1R TP | ✅ | proposed | — |
| C2 | Exit | Partial at 1R + breakeven runner (scale-out) | ✅ bundle | proposed | — |
| C3 | Exit | Vol-scaled target (TP = k·ATR, not 1R) | ✅ | proposed | — |
| C4 | Exit | Time-stop: exit if unresolved within N bars | ✅ | proposed | — |
| D1 | Regime | Time-of-day gate (session strength; hour-08 ET looked weak) | ⚠️ | proposed | — |
| D2 | Regime | Two-sided vol band (upper bound on top of the proven vol-gate) | ⚠️ | proposed | — |
| E1 | Setup | Require 2 successive sweeps (`min_successive_sweeps`, currently 1) | ⚠️ | proposed | — |
| E2 | Setup | Require breakout to close >= k ticks beyond setup (conviction) | ⚠️ | proposed | — |
| F1 | Sizing | Vol-scaled sizing (constant $ risk) — affects $/drawdown, not R | ✅ | proposed | — |

## Scrapped (do not retry — already failed the gate)
- **swing stop** (stop_mode=swing): −6.1R train / −18.2R test vs extreme. Worse in
  both halves. (v0.2.0)
- **overext entry filter**: looked good post-hoc, neutral in-engine (single-position
  substitution — WR stayed ~53%). (v0.1.1)

## What we already know (don't waste an idea re-discovering)
- WR has a **structural ceiling ~53–55%**; WR and net-R are coupled in this
  symmetric ±1R single-position system. Ideas aimed purely at WR are dead ends.
- Pure **entry filters wash out** via substitution unless they change which-of-two
  competing setups is taken, or change the R-distribution.
- Static **exit levers tend to reduce R** (1R TP is hard to beat with a fixed rule);
  the promise in C* is *adaptive* exits, not fixed ones.
