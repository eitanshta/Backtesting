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
| A1 | Direction | Trend-aligned **tiebreak** when both long+short setups are executable | ✅ | scrapped | OOS-KILLED: inverts on untouched 2024-25 NQ (−108R full) |
| A2 | Direction | When both executable, take the **tighter-stop** side (better R potential) | ✅ | scrapped | +21.4 / **−47.6** (overfit, like A1) |
| A3 | Direction | Trend **filter**: long only when trend up, short only when trend down (ALL trades) | ⚠️ | scrapped | +10.7 / **−66.8** (lb125 train-best) |
| B1 | Stop | ATR-buffered extreme stop (extreme ± k·ATR) | bundle | scrapped | **−60 / −144** (both halves, every mult) |
| B2 | Stop | Stop beyond setup-candle wick + k ticks | | ✅ **PROMOTED v0.4.0** | in+out-of-sample, both halves (IS +29.5/+38.6, OOS yr +8.7/+40.3) |
| C1 | Exit | Trail stop after +X·R instead of flat 1R TP | ✅ | scrapped | gate-passed but fill-fragile (see below) |
| C2 | Exit | Partial at 1R + breakeven runner (scale-out) | ✅ bundle | scrapped | −25.6 / −20.4 (WR↑77% but R↓) |
| C3 | Exit | Vol-scaled target (TP = k·ATR, not 1R) | ✅ | proposed | — |
| C4 | Exit | Time-stop: exit if unresolved within N bars | ✅ | scrapped | neutral +1.8 / +1.5 (no-op by N=60) |
| D1 | Regime | Time-of-day gate (session strength; hour-08 ET looked weak) | ⚠️ | proposed | — |
| D2 | Regime | Two-sided vol band (upper bound on top of the proven vol-gate) | ⚠️ | scrapped | +13.1 / **−21.1** (high-vol reversions are profitable) |
| E1 | Setup | Require 2 successive sweeps (`min_successive_sweeps`, currently 1) | ⚠️ | proposed | — |
| E2 | Setup | Require breakout to close >= k ticks beyond setup (conviction) | ⚠️ | proposed | — |
| F1 | Sizing | Vol-scaled sizing (constant $ risk) — affects $/drawdown, not R | ✅ | proposed | — |
| G1 | Regime | Dynamic/relative vol-gate + R-floor (price-level-general) | ⚠️ | scrapped | relativizing BLOWS UP early years (friction kills tiny-R trades) |

## 10-year regime finding (2026-06-25) — why G1 matters
Ran the deployed wick config over 10yr NQ (2016-05..2026-05, data/NQ_1m_10yr.csv). The
absolute thresholds (`vol_gate_pts=7.75`, `min_r_pts=8`) are a PRICE-LEVEL filter: at
NQ 4.7-7.6k (2016-19) a 1m candle rarely moves 7.75pts, so the gate took 0 trades in
2016/17/19 (vs ~13-14k raw setups/yr). Strategy effectively only trades 2020+. Wick
beats extreme across the full 10yr (+495.5R→+663.0R, half the drawdown 91R→46R; 6/6
active years positive incl. COVID-2020 +49%, 2022 bear +30%) — the wick promotion holds
— BUT profit is concentrated: 2025-26 = +427R of +663R (64%); 2020-24 ~+48R/yr. Forward
expectation is the +20-50%/yr of a typical active year, not the recent +100%.

**RESOLUTION — G1 (relativize the thresholds) TESTED and SCRAPPED (2026-06-25):** built a
dynamic vol-gate (vol24 >= mult × rolling-baseline) + a vol-relative R-floor (min_r_vol_mult,
mirror of max_r_vol_mult). On the last 2 years the dynamic gate alone roughly MATCHED the
absolute gate (mult 0.5: 2025-26 +263.9 vs +268.4, 2024-25 +189.9 vs +188.2) — but over 10yr
the dynamic gate alone is ~neutral and DIDN'T unlock 2016-17 because the absolute min_r=8 was
the OTHER price-level filter. Relativizing BOTH did unlock 2016-19 — and they BLEW UP: full
−3228R / maxDD 4105R / 110k trades; 2016 −905R, 2017 −1543R, with HIGH win-rate 56-57% (the
small-R + friction trap, same as ZN/ZB). WHY: at NQ ~5k a relative floor admits 1-2pt (~$25-40)
trades; fixed friction (~$5-8/RT) eats 15-30% of each → the thin edge can't survive. THE INSIGHT:
the absolute min_r=8 floor is doing essential, economically-CORRECT work — guaranteeing enough
ABSOLUTE $-movement per trade to clear FIXED-$ friction. "Only trades 2020+" is partly the
strategy correctly declining sub-friction trades, NOT a bug. Keep the absolute config. (If a
general fix is ever wanted: a FRICTION-relative floor R_$ >= k×friction_$ — which ≈ the current
absolute floor at today's prices anyway.) Code reverted, never committed.

## PROMOTED — deployed in the live config
- **B2 setup-wick stop** (batch 2, 2026-06-25): new `stop_mode="wick"` — stop just
  beyond the SETUP (sweep) candle's OWN far wick ± k ticks (frozen at install, can't
  drift like the running extreme), instead of the [setup..breakout] extreme. k=1:
  train +29.5R / test +38.6R, full +268.4R vs +206.4R, lower drawdown both halves,
  WR 53.3→54.2%. Distinct from the scrapped "swing" stop (anchors on the sweep candle,
  not a swing pivot). Mechanism: tighter structural stop -> smaller R -> closer 1R TP
  + the min-R floor trims wide-stop low-conviction setups (4741->4339).
  Stage-2 verification (2026-06-25) — STRONG but not unambiguous:
    + parameter-robust: train dR monotonic in k (k=1>2>4 all PROMOTE, k=8 scraps).
    + INTRINSIC, not a floor artifact: at min_r=0 (no floor) wick still +66.6R over
      extreme; positive at floors 0/6/8/12 (but −29.7R at floor 10 — baseline is noisy
      across floors too).
    + mechanically coherent: B1 (widen stop) HURTS, B2 (tighten) HELPS — mirror image,
      internally consistent for a fade-the-extreme system.
    − concentration: wick ≥ extreme in only 6/13 months; the +62R is ~4 months (Feb
      +34, Mar +43, Nov +19, Jun +18) and it UNDERPERFORMED extreme the last 2 months
      (Apr −28.5, May −16.6).
    + FRESH-DATA OOS (2026-06-25), the decisive test: on an UNTOUCHED year (2024-25 NQ,
      split 2024-11-27) wick HELD in BOTH halves at every k (k1 train +8.7 / test +40.3,
      full +188R vs +139R; lower DD) — the exact opposite of A1, which inverted on the
      same window. Confirmed across two independent years, in- and out-of-sample.
  DECISION (user, 2026-06-25): first HELD pending fresh-data confirmation, then PROMOTED
  once the OOS test passed (the revisit trigger it set was met). Stage-2 DONE (v0.4.0):
  stop_mode=wick + wick_stop_ticks=1 ON in paper_sim_nq.yaml + paper_sim.yaml; plumbed
  into BOTH backtest_sim AND paper_sim (RULE 2); wick unit test added; anchor +211.0R
  green (replay uses extreme). FIRST research-driven improvement to the deployed strategy.

## Closed after deeper investigation (real IN-SAMPLE signal, KILLED out-of-sample)
- **A1 trend tiebreak** (batch 1 + mirror + fresh-data OOS, 2026-06-25): at the cross-side
  contention (an opposite-side sweep vs a same-side incumbent; requires same_side_replace),
  pick the TREND-ALIGNED side. trend = sign/SMA/EMA over a lookback.
  - DEPLOYABLE-AS-IS? No. The specific momentum-proxy config passes both NQ halves
    (lb60 +17.5/+19.5) but sma/ema regress the NQ train half; profit is concentrated in
    the NQ test window and does NOT transfer to ES (aligned-momentum ES train −64.7 /
    test −7.4, i.e. net-negative). So it's not a robust standalone edge.
  - BUT the SIGNAL IS REAL & DIRECTIONAL (counter-trend mirror, 2026-06-25): on the NQ
    TEST half, dir=aligned helps across ALL 3 proxies (+13.7…+19.5R) and dir=counter
    HURTS across all 3 (−44…−73R); the mirror also holds on ES test (aligned −7.4 >>
    counter −66.7). An artifact (any contention change) would NOT mirror like this.
    This RESOLVES the A1/A3 paradox: a trend FILTER on all trades hurts (A3, blocks good
    counter-trend reversions), but picking the trend-aligned one of TWO competing setups
    is genuinely better. "Trend-at-contention" carries real information.
  - DECISIVE FRESH-DATA OOS (untouched prior 12mo, 2024-05..2025-05, split @ 2024-11-27):
    it does NOT hold — it INVERTS. aligned-momentum: train +28.4R / test **−136.1R**
    (full −108R vs baseline, the exact opposite of its +37R in-sample gain). All 3
    proxies same shape; and the clean in-sample MIRROR COLLAPSED — here BOTH aligned and
    counter destroy the test half, and the effect flips between each window's two halves
    (helps train, kills test). Sign-flipping-by-regime = noise, not a persistent edge.
    CONCLUSION: the in-sample "directional signal" was itself a 2025-26 regime artifact.
    A1 / trend-at-contention is CLOSED — do not retry. (Lesson banked: even a clean
    in-sample counter-trend MIRROR can be regime-specific; only fresh-period OOS settles
    it. The fresh prior-12mo data is now on disk at data/NQ_1m_prior12mo.csv for reuse.)

## Scrapped (do not retry — already failed the gate)
- **A2 tighter-stop tiebreak** (batch 2): train +21.4 / test −47.6 — the SAME
  train-positive/test-negative overfit signature as A1, in BOTH provisional-R
  formulations. Direction-selection-by-tighter-stop does not hold OOS.
- **B1 ATR-buffered extreme stop** (batch 2): −60R train / −144R test at the
  train-best mult (0.25), and worse at every larger mult — a both-halves blowout, not
  parameter-sensitive. A fade-the-extreme system enters AT the extreme, so noise just
  beyond it is where price reverts; widening the stop only enlarges losers and pushes
  the 1R TP away (WR<50%). Stop-WIDENING is the wrong direction here (cf. B2: tightening
  helps).
- **D2 two-sided vol band** (batch 2): best train-selected ceiling (17.0) gives test
  −21.1R; every ceiling regresses test. The test half is a high-vol regime and high-vol
  reversions are net-PROFITABLE here, so capping vol throws away good trades. The proven
  vol-gate's value is its LOWER bound only.
- **swing stop** (stop_mode=swing): −6.1R train / −18.2R test vs extreme. Worse in
  both halves. (v0.2.0)
- **overext entry filter**: looked good post-hoc, neutral in-engine (single-position
  substitution — WR stayed ~53%). (v0.1.1)
- **A3 trend filter** (batch 1): pure entry filter, ALL trades. Best-on-train lb=125
  gives test −66.8R — and it doesn't just wash out, it *destroys* edge: WR pinned
  ~53% (substitution) but net-R gutted in test at every lb. Reason: this is a
  *reversion* system that fades extremes, so demanding trend-*alignment* blocks the
  counter-trend reversions that ARE the edge. Trend is the wrong axis for reversion.
- **C1 trailing stop** (batch 1; re-confirmed 2026-06-25 after the fill-model work):
  UNVERIFIABLE on 1m data, therefore SCRAP. The engine now has an honest trailing
  primitive with both intrabar bounds (`trail_mode`). Same config (trail_after_r=0.75,
  buffer=0.5): `lagged` (optimistic) = +180R full / PROMOTE; `adverse` (worst-case,
  the honest default) = −270R full / SCRAP. A ~450R swing from an unobservable
  within-bar path → the lever's value is decided by an assumption 1m OHLC cannot
  resolve. Not promotable without tick/second data. → DONE: the fill model is hardened
  (primitive defaults to `adverse`; whipsaw + mode-divergence unit tests pin it); the
  rule "bound path-dependent exits, scrap on material divergence" is in the skill.
- **C2 partial + breakeven** (batch 1): −25.6R train / −20.4R test. WR jumps to ~78%
  and drawdown drops, but cutting winners to a fractional partial while losers stay
  full −1R wrecks the symmetric ±1R R-distribution, plus a 2nd commission per trade.
  Confirms again: WR↑ and net-R are coupled; you can't buy net-R with win-rate here.
- **C4 time-stop** (batch 1): monotonic — tight N bleeds R (N=10: −47R full); by N=60
  it's a near no-op (+1.8/+1.5R, inside ±5R noise, no drawdown win). Freeing the
  single slot earlier isn't worth more than letting the position resolve.

## What we already know (don't waste an idea re-discovering)
- WR has a **structural ceiling ~53–55%**; WR and net-R are coupled in this
  symmetric ±1R single-position system. Ideas aimed purely at WR are dead ends.
- Pure **entry filters wash out** via substitution unless they change which-of-two
  competing setups is taken, or change the R-distribution.
- Static **exit levers tend to reduce R** (1R TP is hard to beat with a fixed rule);
  the promise in C* is *adaptive* exits, not fixed ones.
