# Optimization research — idea ledger

> # Read this first (2026-10-03)
>
> **Current state: `docs/START_HERE.md`; versions and results: `docs/VERSIONS.md`.** The current
> best is S6 (`config/trader_ict_asia_london.yaml`, +123.7R over 2020-26 on the standard yardstick);
> the latest sweeps are T27 (`research/T27_ict_test_cases.md`) and T31 (`research/T31_sweep2.md`).
>
> **How to read the older sections.** This file is the chronological lab notebook since 2026-06.
> Everything before T27 (2026-10-02) was measured on other yardsticks — 2016+ data, the `allow` /
> `guard` fill conventions, 12-month splits — and is **not comparable** with the current numbers
> (RULE 4; the `same_bar_tp="allow"` figures such as the +206.4R baseline below are artifacts of an
> unobservable intrabar assumption). The 2026-09-02 "PROGRAM CLOSED" verdict (legacy baseline S1
> not profitable after costs; see "CLOSURE" below) was correct about THAT base and is **withdrawn as
> a statement about the ideas**: the T27-T31 work found a positive rule set on the trader's setup,
> and several "scrapped/closed" families were re-tested on it. Per the no-premature-closure rule, a
> failed test here means "this definition, on this base, over this window, did not pass".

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
| C3 | Exit | Vol-scaled target, hybrid **TP = max(1R, k·vol)** (only extends, never clips) | ✅ | proposed | — |
| C4 | Exit | Time-stop: exit if unresolved within N bars | ✅ | scrapped | neutral +1.8 / +1.5 (no-op by N=60) |
| D1 | Regime | Time-of-day gate (session strength; hour-08 ET looked weak) | ⚠️ | proposed | — |
| D2 | Regime | Two-sided vol band (upper bound on top of the proven vol-gate) | ⚠️ | scrapped | +13.1 / **−21.1** (high-vol reversions are profitable) |
| E1 | Setup | Require 2 successive sweeps (`min_successive_sweeps`, currently 1) | ⚠️ | proposed | — |
| E2 | Setup | Require breakout to close ≥k ticks beyond setup (conviction) | ✅ | **scrapped (OOS-inverted)** | in-sample K4 +24.1/+10.8, but fresh 2024-25 train flips +24.1→−11.8 → A1 fingerprint |
| F1 | Sizing | Constant-$ sizing (R-identical; smooths the $-equity curve) | ✅ | **PROMOTED v0.4.2** | ~20% lower max-$-DD both halves (train 11.2→8.6%, test 8.6→6.8%), R-stream byte-identical |
| G1 | Regime | Dynamic/relative vol-gate + R-floor (price-level-general) | ⚠️ | scrapped | relativizing BLOWS UP early years (friction kills tiny-R trades) |
| A4 | Direction | Pick the **tighter-R** of two competing opposite-side sweeps | ✅ | scrapped (≡A2) | DUP of A2 (already scrapped, train +21.4/test −47.6, OOS-inverts both R-formulations) — NOT a new variation |
| A5 | Direction | At opposite-side contention, select the **higher-VOLUME** sweep | ✅ | scrapped | **+3.8 / −47.4** (test-inverts; lower_vol mirror ALSO hurts both → churn, no volume edge) |
| B3 | Stop | Wick-stop buffer scaled to setup-candle size (`wick_stop_frac`) | ✅ | scrapped | **−9.2 / −43.7** (every frac widens the stop → test half regresses) |
| B4 | Stop | Stop at the sweep **origin** (pre-sweep candle level), not the wick | ✅ | proposed | — |
| B5 | Stop | Multi-sweep: anchor wick-stop at the FIRST/deepest sweep of a ≥2-sweep run | ✅ | proposed | — |
| D3 | Sizing | Time-of-day **sizing** (block-weighted $, NOT a gate) — judged on account-sim | ✅ | proposed | — |
| G2 | Regime | **Friction-relative** R-floor (R_$ ≥ k·friction_$), k≈20.36 | ✅ | sound but neutral | reproduces abs-8 floor BIT-FOR-BIT (12mo + 10yr every year); generality/correctness win, NO perf change (vol-gate fires first at cheap prices) |
| G3 | Regime | `max(absolute, vol-relative)` vol-gate, upper-only (can only tighten) — reopens G1 | ⚠️ | proposed | — |
| H1 | Meta | Small calibrated win-prob model on 10yr labeled trades (P(win) → size/gate) | ✅ | **scrapped (Phase 0)** | OOS AUC 0.518 on basic features (bar ≥0.55); real but faint +3.8pt quintile lift — gating not viable, sizing marginal vs F1 |
| H2 | MTF | 5m-derived features (HTF trend/ATR/range-pos/swing-dist) feeding 1m decisions | ⚠️ | **scrapped (Phase 0b)** | OOS AUC 0.517 (no gain); only m5_atr separates and it's a vol24 proxy (r=0.57) → redundant, no new info |
| H3 | Setup | setup_momentum = # same-side setups replaced before breakout | ⚠️ | **scrapped (Phase 0b)** | WR by buildup flat/non-monotonic (0:53.9 1:53.8 2:55.0 3+:52.8); 71.5% of fills build up ≥1 but depth carries no signal |
| X1 | Cross | Daily/weekly/4h cross-ticker regime features (13 tickers) → session outcomes | ✅ | **scrapped (Phase 0)** | 0/137 pass on QUALITY; apparent net-R corrs are an ACTIVITY mirage (predict trade count, which the vol-gate already governs) |
| X2 | Cross | Trade-level ZN fresh-session-extreme sweep confirmation (± sizing boost) | ✅ | **scrapped (fresh-yr inverted)** | IS: +11.8/+11.6pt WR both halves + survived ~20 robustness checks; 2024-25: **−8.3/−1.7pt** — A1/E2 fingerprint |
| X3 | Cross | Remaining 9 trade-level lead-lag passers (RTY/ES div, 6J/CL newext, BTC mom) | ✅ | **7/9 dead; BTC-mom survives** | fresh-yr: newext family + ES/BTC-div all dead; BTC_mom240/60 + RTY_div60 same-sign 4/4 halves → X5 |
| X4 | Sizing | Session risk-budgeting on the activity channel (F1 sequel; taper / n-hat budget) | ✅ | **scrapped** | de-concentration RAISES H1 max-DD in BOTH years (busy sessions are the winning ones); cross adds ZERO activity-forecast power over NQ-self |
| X5 | Cross | BTC 4h aligned momentum → graded sizing tilt (the surviving X3 candidate) | ✅ | **scrapped (decade test)** | risk-on years only: +2 to +7pt in 2021/24/25/26 but **−4.6pt 2020, flat 2022**; deployable z-rule 4/6; regime-conditional without a detector |
| X6 | Cal | Roll-week flag (7d before quarterly expiry) on 10yr pool | ✅ | **scrapped** | pooled +0.8pt, per-year signs random (4+/3−) |
| X7 | Cal | 08:30 macro-release mornings (CPI/NFP; shock-detected) + FOMC nights | ✅ | **scrapped** | post-8:30 −3.1pt at 1.2σ, per-year mixed, 2.7% coverage; FOMC nights −0.7pt noise |
| X8 | Direction | Side-gap (short−long WR) conditioned on cross-asset state (ZN/6J/ES trend, risk-off) | ✅ | **scrapped** | gap FLAT across every state tercile on the decade (e.g. risk_off +2.5/+2.5/+3.0); direction axis CLOSED |
| X9 | Cross | Session-open shock nights (16:05-16:35 range spike; earnings proxy) | ✅ | **scrapped** | 6/6 years positive BUT collapses within vol24 strata to ~+1.5pt residual — the known vol channel, sub-actionable |
| C5 | Exit | EARLY partial at f·R + breakeven stop on the remainder, rest to the ORIGINAL 1R TP (distinct from C2) | ✅ | **scrapped (arithmetic)** | fails at every f by 1.6-2.8×; −36R to −118R vs +125.5R baseline. Breakeven-stopping is a coin flip: saves A losers, gives up B winners, A≈B |
| Z1 | Method | **Same-bar entry+exit resolution audit** — the engine books a same-bar TP using range that may predate the fill | — | **CONFIRMED BIAS** | 16-18% of trades = 64-70% of ALL backtest R; 91-93% structurally suspect; live 2/7 survived; **invalidates the B2 promotion**; **SETTLED by Z2 (tick data): guard bound confirmed, decade -199.8R** |

## Batch 3 — proposed (2026-06-28): WR+profit & build-on ideas
Generated by an idea-gen sub-agent against the validated learnings (see
`research/archive/idea-batch-handoff.md`). Aimed at the ONLY two levers that move WR AND
net-R together: **(a) selection among COMPETING setups**, **(b) R-distribution /
structure change**. Sizing ideas (D3, F1) move $/drawdown, NOT WR. Each must clear
the both-halves gate via `scripts/test_idea.py`; new keys default OFF (RULE 2).

**Bucket A — WR+profit (new):**
- **B3 wick-depth-scaled stop** (lever b): buffer = `max(wick_stop_ticks·tick,
  wick_stop_frac·setup_candle_range)`. Continuous generalization of the proven B2
  wick stop — reshapes R per-trade, rejects nothing. Test `--set stop_mode=wick
  --set wick_stop_frac=0.15`. Vary frac {0.10,0.20,0.33}; full-range vs
  far-wick-only; with/without the 1-tick floor. Failure: no-op once min_r=8
  re-trims the widest stops.
- **B4 sweep-origin stop** (lever b): stop at the pre-sweep candle's extreme/close
  (the level price reverted FROM) ± ticks. New `stop_mode=origin`. Vary
  extreme/close/`min(wick,origin)`. Failure: if origin is wider than the wick →
  B1-style widening blowup (use the `min()` hybrid).
- **B5 multi-sweep stop consolidation** (lever b): on a ≥2 same-side sweep run,
  anchor the wick-stop at the first/deepest sweep; entry line stays latest.
  `--set multi_sweep_stop=true`. Vary first/deepest/run≥3. Failure: too rare to
  move aggregate net-R → neutral scrap.
- **A4 tighter-R competing-sweep selection** — SCRAPPED WITHOUT RE-TEST (2026-06-28):
  this IS A2. A2 ("take the tighter-stop side") used the same opposite-sweep-vs-
  incumbent contention and the same tighter-R/structural criterion, and was scrapped
  at train +21.4/test −47.6 (OOS-inverts in BOTH provisional-R formulations). The
  "structural not directional" framing was wrong — tighter-stop already is the
  structural-R criterion. The selection AXIS stays open ONLY for a *fundamentally
  different* signal (e.g. sweep DEPTH, setup-candle volume, level significance, or
  freshness/recency) — NOT another R/stop/trend proxy.

**Bucket B — build on prior:**
- **G2 friction-relative R-floor** (reopens G1): floor in pts =
  `k·friction_$/$per_pt`, replacing the absolute min_r_pts. The cost-relative (NOT
  vol/price-relative) generalization §0 named but never built. ≈ current floor at
  today's prices → NQ halves ~neutral; real test is the 10yr cheap years (must NOT
  blow up). `--set min_r_pts=0 --set min_r_friction_mult=40`. Vary k {30,40,55};
  `max(absolute, friction)` hybrid.
- **G3 upper-only vol-gate** (reopens G1): effective gate =
  `max(vol_gate_pts, mult·rolling_baseline)` — can only tighten, never relax below
  the absolute floor (the lower-bound relaxation is what blew G1 up). `--set
  vol_gate_mult=0.6`. Vary baseline mean/EWMA/percentile; mult {0.5,0.6,0.75}.
  Failure: D2 showed capping high-vol reversions hurts the test half (−21R).
- **C3 vol-scaled target** (sharpened; absorbs the NW4 form): hybrid TP =
  `max(1R, k·vol)` — only ever EXTENDS, never clips, so it dodges the WR-clip ban;
  testable on 1m (completed-bar level, unlike trailing C1). `--set tp_vol_mult=1.5`.
  Vary k {1,1.5,2}; vol24 vs ATR-N; pure k·vol (no floor) as falsification.
  Failure: extended targets → more misses → WR drag fails the calm train half.
- **D3 time-of-day SIZING** (build on D1, not a gate): block-weight $-risk
  (Asia/Europe/pre-NY); sizing sidesteps substitution; judged on the account sim,
  weights from TRAIN only. Failure: block-strength a regime artifact, inverts OOS.
- **F1 constant-$ sizing** (already in ledger): size to constant $-risk; R-stream
  byte-identical (WR/coupling untouched), pure $-variance/drawdown win, judged on
  the v0.4.1 account sim. `--set risk_per_trade_$=500`. Failure: over-sizes tiny-R
  trades → raises tail DD (cap contracts; keep the min_r floor).

Agent priority: G2 > B3 > B4 > F1 > A4 > C3 > G3 > D3 > B5. NOTE: F1 & D3 move
$/drawdown, NOT WR. **Starting the optimize-research loop on B3** — the cleanest
WR+profit bet (extends the only proven win), since the user's goal is WR↑ + profit↑.

## Batch 3 — RESULTS (2026-06-28)
- **E2 breakout-confirmation entry → CANDIDATE (fresh-OOS pending).** `breakout_confirm_ticks=k`:
  the breakout candle must CLOSE ≥k ticks beyond the setup line to arm (else the setup waits).
  Changes entry price + which setups fill → R-distribution (not pure selection). K=4 PROMOTEs both
  halves (train +24.1 / test +10.8) + lower DD both, WR 54.2→55.1%. NOT substitution washout —
  R/trade rises 0.062→0.080 as trades fall 4339→3784 (the surviving breakouts are genuinely
  better). Robust region K=3-4; K≥6 overfits (test gains evaporate: K6 test −3.1, K8 −4.8); K=1
  is a no-op (sub-tick). Looked like the FIRST WR+profit win since B2 — but
  DECISIVE TEST FAILED (2026-06-28): on the untouched 2024-25 year (split 2024-11-27) E2 INVERTS —
  K=4 train flips +24.1→−11.8 (test still +14.6), K=3 regresses both (−15.1/−2.2). Same A1
  fingerprint: the in-sample train gain fit the 2025-26 slice, not a general edge. The test half
  helps on both files but the train half is regime-fragile, so the both-halves OOS gate correctly
  rejects. SCRAPPED — the in-sample pass was a false positive, caught exactly as the fresh-data
  step is designed to. (Lever stays in the worktree, default OFF; NOT carried to config/paper_sim.)
  LESSON: even a 1-parameter entry-conviction rule manufactures an in-sample both-halves mirage —
  a sobering prior for H1 (a multi-feature model has far more capacity to do the same).
- **F1 constant-$ sizing → PROMOTED v0.4.2.** R-stream byte-identical (WR,
  net-R, R-drawdown unchanged — doesn't touch the edge); at equal $-exposure it cuts max-$-DD
  ~20% in BOTH halves (train 11.2→8.6%, test 8.6→6.8% of peak) + higher end balance, by not
  over-betting wide-R trades. perf.py's HEADLINE balance line already assumes idealized constant-$;
  F1 fixes the REALISTIC integer-contract sim (flat-1 today). The 0.5%/1% budget "variants" are
  leverage, not smoothing — matched-exposure is the clean read. Promotable as default-OFF sim
  option (judged on $-DD, not the R-gate).
- **G2 friction-relative R-floor → SOUND but behaviorally NEUTRAL.** At k≈20.36 (friction_$=$7.86
  = $2.86 comm + $5 slip; 1 tick = 0.25pt × $20 = $5, NOT $20) the floor = 8.0pt and reproduces
  the absolute floor BIT-FOR-BIT on 12mo AND 10yr (every year identical), declines cheap-year
  sub-friction trades, NO G1 blow-up (vol-gate OFF: abs avoids the −7009R trap, fric ≡ abs +594R).
  Economically-correct, price-level-AGNOSTIC expression of the floor — a correctness/generality
  win, but changes NOTHING at today's prices (and vol_gate 7.75 fires before the R-floor at cheap
  prices anyway). Promote only if we want the principled form on record; no performance reason to.

## H1 — small calibrated win-probability model (user's idea, 2026-06-28)
We have ~13k historical trades (10yr) each LABELED win(+1R)/loss(−1R) in a fixed condition window
— a supervised dataset. Train a SMALL, INTERPRETABLE classifier (logistic regression or shallow
GBM, calibrated probabilities) on features computable AT SETUP TIME (no look-ahead): vol24,
time-of-day block, sweep depth, sweep-candle volume (raw+relative), R_pts, recent range/ATR,
distance to recent swing levels, day-of-week, etc. Output = calibrated P(win) per setup, used as
a META-signal three ways (substitution-safety order): (a) SIZE by P(win) — like F1 but
prob-weighted, no substitution; (b) GATE by a P(win) threshold — changes the trade population,
can raise WR IF the model has real OOS power (E2 proves entry-side selection CAN work without
washout); (c) SELECT higher-P(win) at contention — but A5 showed contention-selection is churn,
so only if the model is far stronger than single signals.
WHY it could work where single signals failed: individual indicators carry ~no signal ALONE
(goal-60pct), but a model can find INTERACTIONS; E2 just proved a hand-crafted conviction rule
raises WR without washout — H1 is the learned generalization. THE DOMINANT RISK = OVERFITTING:
the single highest data-mining-risk idea in the program (A1 inverted OOS on ONE hand-picked
signal; a model has far more capacity to fit regime noise, and the data is really ~6 active
regime-shifting years). MANDATORY: strict WALK-FORWARD (train rolling-past, predict forward,
never peek) + the same fresh-data OOS + both-halves gate as every idea. Start 2-3 features, expand
only if it survives OOS. Architectural note: adds a model artifact + train/retrain pipeline + a
small black-box element to a system whose CLAUDE.md prizes "report exactly what it did" — keep it
interpretable + auditable (log feature importances + per-trade P(win)).
**Phase 0 (2026-06-29) — signal-existence probe, BASIC features only** (vol24, r_pts,
r/vol, side, hour, dow, setup→breakout latency; from the 10yr trades, walk-forward
logistic): pooled OOS AUC **0.518** (greenlight bar was ≥0.55) — a faint heartbeat,
below bar. Per-year unstable (0.49–0.53; 2024 inverts to 0.493). In-sample AUC only
0.529 → overfit gap +0.010, i.e. little signal to fit, not overfitting. BUT the OOS
predicted-prob quintiles separate monotonically + calibrated: top 20% win 56.3% vs
bottom 52.5% (+3.8pt OOS spread). READ: GATING (the WR use) is NOT viable on these
features — a ~+2pt WR gate that sheds ~60% of trades will fail net-R/substitution like
E2 did. SIZING (tilt by P(win)) is the only substitution-proof use but the tilt is tiny
at AUC 0.518 — likely adds little over F1's variance-only ~20% DD win. FORK: escalate
ONCE to RICHER entry-time features (sweep depth, raw+relative volume, recent range,
distance-to-swing, trend slope — needs engine instrumentation) with a hard bar (kill
unless walk-forward AUC ≥0.55), OR kill H1 (the reversion outcome is near-unpredictable,
consistent with the program's core finding).
**DECISION (user, 2026-06-29): KILL H1.** Basic-feature signal below bar; the realistic
payoff was only a marginal SIZING gain over the already-banked F1, and the WR use (gating)
is dead at this signal level. REOPENABLE per §0 ONLY with genuinely RICHER DATA (order-flow
/ tick / volume-profile / cross-asset lead-lag) — NOT more features derived off 1m OHLCV,
which Phase 0 indicates is near-exhausted for win-prediction. Probe: scratchpad/h1_phase0.py.
**Phase 0b (2026-06-29) — escalated the probe with H2 (5m features) + H3 (setup_momentum),
the user's ideas.** Both FAINT, neither greenlit (instrumentation clean: trades still 13,137,
anchor green). Walk-forward OOS AUC: basic 0.518, +5m 0.517, +setup_momentum 0.518, all 0.516
— adding either family does NOT improve OOS. **H2 (5m):** the only separating feature (m5_atr,
OOS quintile +3.4pt) correlates 0.57 with vol24 → it just re-expresses the EXISTING vol signal.
This confirms EMPIRICALLY what's true by construction: a 5m candle is a lossy aggregation of its
five 1m candles, so 5m-from-1m adds NO information — only smoothing. **H3 (setup_momentum):** WR
by build-up depth is flat/non-monotonic (0:53.9% 1:53.8% 2:55.0% 3+:52.8%, 3+vs0 = −1.1pt), coef
−0.008 — replacement depth does NOT predict outcome, even though 71.5% of fills build up through
≥1 same-side replacement (the "lots of replacements" observation is confirmed by VOLUME, just not
predictive). Reinforces the closure: new FEATURES off the 1m feed (HTF aggregation, replacement
structure) don't surface signal — only a DIFFERENT DATA FEED (order-flow/tick/cross-asset) could.

**Activity-dataframe probes (2026-06-29) — user ideas: density-as-regime + long/short windows.**
Built a 15m/30m frame aggregating per-candle long/short setup counts + swing counts
(scratchpad/build_*). Two disciplined tests on 10yr engine trades (each trade tagged with its
PRIOR completed 15m candle's density — leakage-free):
(a) **DENSITY**: corr(15m setup/swing density, vol24) ≈ **+0.02** — density is NOT a vol proxy
(prior guess of ~0.6 was WRONG; it's choppiness/frequency, not magnitude). Faint in-sample
monotonic tendency "higher prior-candle activity → lower WR" (setups tercile 54.1→53.8→52.7%,
~1.4pt) but it adds NO out-of-sample signal (walk-forward AUC 0.515 vs 0.519 basic). → not a
usable win-predictor; choppy regimes mildly worse for reversion but too weak to gate. DEAD.
(b) **LONG vs SHORT WR by year**: short>long **+2.8pt** overall (short 55.2% / long 52.4%,
2020-26), positive in 5/7 years INCLUDING the 2022 bear (+3.0) — more persistent than A1 — BUT
flips negative in 2024 (−1.3, n=1076) and 2023 (−2.5, tiny). Sign-flipping by regime is the A1
non-stationarity signature AND 2024 is the untouched OOS year → a STATIC short-bias carries real
regime risk. Most interesting directional finding so far, not cleanly bankable. Testable as a
side-conditional SIZING tilt (substitution-proof) through the both-halves+fresh-OOS gate — sober
prior given the 2024 flip. Probe: scratchpad/activity_tests.py.

## FIRST OOS FORWARD MONTH (2026-06-30) — worst month on record, diagnosed
Ran scripts/oos_update.py for the first time (v0.4.3) over the unseen window 2026-05-31→06-30
(NQ ~30k). Result: **981 trades, 47.3% WR, −71.9R, DD 72.9R** — would be the WORST month in the
10yr backtest by ~4× (worst prior month −19.2R; mean +11.7R; June = −3.7σ). Diagnosed
(scratchpad/activity_tests.py-style ablation; June data verified CLEAN — no dups/OHLC violations):
- NOT a data artifact; NOT caused by any accepted config change. ABLATION on June: stop=extreme
  (pre-B2) is WORSE (−85R vs wick −74R) → the wick stop HELPED; removing same_side_replace/vol_cap
  is same-or-worse. So recent changes (B2 wick v0.4.0, F1 sizing v0.4.2 — R-neutral) did NOT cause it.
- CAUSE = price-level OVER-TRADING. The absolute thresholds (min_r=8, vol_gate=7.75), calibrated at
  NQ ~10-15k, are ~2-3× too loose at 30k → 37 trades/DAY (most ever; bad historical months had only
  139-273 trades TOTAL, because low price/vol naturally filtered them). The strategy LOST its natural
  brake and fed a record number of trades into a violent trend month (06-05 −4.4%, ±500-790pt days)
  where reversion fails. Scaling thresholds up monotonically rescues June: min_r=24 → −15R (a normal
  bad month); ×3 both (24/23.25) → +2.8R / 55% WR / 29 trades. Tightening vol_cap 2.0→1.0 also halves
  it (−34R).
- IMPLICATION: **reopen G1 from the HIGH-price side.** G1 was only tested/scrapped from the low-price
  (cheap-year) side, where relativizing caused a FRICTION blow-up. The high-price failure is the
  mirror: absolute thresholds too LOOSE → over-trading. A regime-relative gate (and/or a circuit-
  breaker: max-trades/day or daily-loss cap) is the fix direction. This is a STANDING risk at NQ 30k,
  not a one-off. OOS log: reports/oos_log.jsonl; growing data file: data/NQ_1m_oos.csv (gitignored).

**G1 HIGH-PRICE hybrid floor TESTED & SCRAPPED (2026-06-30) — and "stop trading" too; the tail is
INSEPARABLE from the edge.** Built the untested hybrid `min_r = max(min_r_pts, min_r_vol_mult*vol24)`
(scrapped G1 was the pure-relative floor; the max() hybrid never relaxes below 8, so no cheap-year
blow-up — confirmed: 10yr 2016-19 unchanged). Swept K=0.3-1.0 across both-halves + fresh-OOS + 10yr
per-year + the June window. RESULT: the K that stays neutral in-sample (0.5) does NOTHING for June
(−89R) and dents fresh-OOS; the K that cuts June (0.7-1.0) GUTS the in-sample test half (−67R),
fresh-OOS (−50R) and the 2025/2026 winners (−46R/−77R → 10yr +663→+492R). **June's losing trades
ARE the same high-vol/high-price/small-R trades that made the +427R in 2025-26 — price/vol can't
separate them.** ALSO tested "stop trading" (the user's angle) in ~6 forms: daily-loss stop & trade-
cap & cooldown (3-losses→4h) all cut the mean-reversion recoveries (hurt the full record more than
they save the month); trend-strength (efficiency-ratio) gate is a no-op (June was whipsaw, not clean
trend); a slow trailing-drawdown breaker is marginal (+3%) and param-fragile. CONCLUSION: June's tail
is inseparable from the edge by EVERY in-strategy lever (winner-prediction H1, stop-rules, thresholds
G1 both sides) — same wall: the bad regime is indistinguishable from the good one on price/volume.
The −36% tail is the structural PRICE of the +100%/yr returns. Honest responses: SIZING (F1) to make
the tail survivable; accept it; or NEW DATA (order-flow/cross-asset) to separate good vs bad high-vol.
Probes: scratchpad/g1h_validate.py (engine prototype reverted, never committed; anchor stayed green).

**SWING-HIGH/LOW idea (trader's "fade sweeps of swing highs in a downtrend") TESTED & SCRAPPED
(2026-07-01) — closes the swing/level chapter.** (1) B2 swing-penetration FEATURE probe: deeper
penetration BEYOND a swing = WORSE fade (WR 55%→51% across buckets, negative 6/7 years) — it's the
overext/reversion-vs-continuation signal (washes out as a filter via substitution). It also pre-empts
A1: 76% of trades already sweep a swing, and requiring it would DROP the best (didn't-reach-swing)
bucket. (2) C1 swing-to-swing TARGET (the one untested EXIT lever): extend TP to max(1R, nearest
opposing swing); substitution-immune, 1m-verifiable (also fixed sim_engine._close to compute win-rr
from the actual exit level, not a hard-coded +1R — anchor +211R held). Result: HURTS everywhere —
12mo test −34.4R (WR 54.8→52.3), fresh-OOS test −28.3R, June −74.5→−91.0, 10yr +663→+559R. Extending
the target lowers WR (reversions bounce partway, not to the full pool) and the bigger wins don't
compensate — 1R is hard to beat on the target side too. NET: the swing-high/low angle is now
exhausted across ENTRY (setup A1, filter B2/overext, stop swing/B3, density H2) AND EXIT (target C1) —
none improves the strategy. Engine prototypes reverted, never committed.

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

- **B3 wick-depth-scaled stop** (batch 3, v0.4.1+e6cde2c): every frac/mode/floor
  setting SCRAPS — the test half always regresses. Range mode is MONOTONIC: net-R
  +268→+220→+144→+100→+50R as frac 0.10→0.33; scaling the buffer to candle size
  (frac·range > 1 tick almost everywhere) WIDENS the stop → bigger R, lower WR,
  fewer trades reach the 1R TP. Far-wick mode (frac 0.10) is the only near-miss
  (train +10.5, lower DD both) but test −38.8 → fails the gate. The 1-tick floor
  never binds at these scales (no-floor run byte-identical). CONFIRMS the stop axis
  is mapped: B1 (widen)− , B2 (flat 1-tick wick)=PROMOTED , B3 (scale)− — the flat
  1-tick wick is the tightness sweet spot; any candle-proportional buffer widens it.

- **A5 higher-volume contention selection** (batch 3, v0.4.1+e6cde2c): SCRAP, a CLEAN
  negative. Contention is FREQUENT (~17-19k fires, 3,756 side-switches) so it got a
  fair test, not a no-op. higher_vol: train +3.8 (noise) / test −47.4 — the A2-ghost
  signature. The lower_vol falsification mirror hurts BOTH halves (−14.8/−23.2) → NOT
  mirror-symmetric; a real volume edge would be higher-helps + lower-hurts, so both-hurt
  = pure churn, no directional info in sweep volume at the contention. relvol
  (volume/rolling-avg) ≈ higher_vol. This CLOSES the selection-at-contention axis across
  THREE orthogonal signal families: trend (A1 — mirrors in-sample but inverts OOS),
  R/stop-geometry (A2/A4), and volume (A5 — no mirror = churn). Mechanistic closure: both
  competing sweeps are ~54% setups; swapping which you take trades one ~54% coin for
  another + churn cost — the reversion outcome is the unpredictable part, so no selection
  signal systematically wins. The WR ceiling (#1) holds from the selection side too.

## Z1 — SAME-BAR RESOLUTION BIAS (2026-08-07): the measurement itself is optimistic
Found by replaying two live MNQ paper sessions (2026-08-04, 08-05) through the engine on
IBKR 1m bars refetched for the same minutes. Live matched the engine on **26/26 setups**
(side + stop identical, 24/26 same entry price) — the state machine is faithful. But live
lost to its own backtest both nights, and every trade that flipped shared one property.

**THE BIAS.** When a trade's entry and exit fall in the SAME 1m bar, `sim_engine` resolves
the exit against that bar's full high/low — including price action that may have printed
**before** the entry filled. SL is checked before TP (conservative), but a bar whose range
merely *contains* both entry and TP is booked +1R regardless of tick order.
Canonical case, 2026-08-05 19:36 ET: bar `O=29604.75 H=29609.50 L=29592.75 C=29596.25`,
long entry 29599.75, TP 29608.00. The bar OPENED ABOVE the entry, so the fill required a
drop first; live filled at 19:36:53 (end of the minute, on the way down) and the 29609.50
high had already happened. Backtest +1.00R, live took the stop.

**MAGNITUDE** (deployed wick config):

| data | trades | same-bar | same-bar net R | total R | % of total |
|---|---|---|---|---|---|
| NQ_1m_train | 1781 | 292 (16.4%) | +80.0R | +125.5R | **64%** |
| NQ_1m_test | 2545 | 472 (18.5%) | +170.0R | +244.6R | **69%** |

Grading same-bar WINS by whether the TP could plausibly follow the fill (clean = bar opened
on the far side so price crossed the entry our way; suspect = opened against us AND closed
away, so the favourable extreme probably came first): train 16 clean / 62 likely / **108
suspect**; test 21 / 104 / **196 suspect**. Live check: **2 of 7** same-bar backtest wins
survived (2026-08-05). Adverse bound (suspect wins → losses) flips both halves negative
(train +125.5→−90.5R, test +244.6→−147.4R). Multi-bar-only ("verifiable") edge stays
POSITIVE but roughly halves: +0.070→+0.031 R/trade (train), +0.096→+0.036 (test).

**THIS IS THE C1 STANDARD, NEVER APPLIED TO THE BASELINE.** C1 (trailing) was correctly
scrapped because `lagged` vs `adverse` swung ~450R on an unobservable within-bar path. The
BASELINE carries a ~340-600R swing under the same treatment and was never bounded. The rule
"bound path-dependent exits, scrap on material divergence" was applied to candidates only.

**B2 (the ONLY deployed improvement) RE-AUDITED → the promotion does not survive.**
Wick-vs-extreme split into verifiable (multi-bar) vs same-bar:

| half | TOTAL delta | **VERIFIABLE delta** | same-bar delta |
|---|---|---|---|
| discovery train (2025-26) | +25.9R | **+11.2R** | +14.8R |
| discovery test | +35.7R | **−9.3R** | +45.0R |
| fresh OOS H1 (2024-25) | +6.6R | **−7.4R** | +14.0R |
| fresh OOS H2 | +35.1R | **−3.0R** | +38.2R |

Both-halves gate on verifiable trades: **SCRAP on the discovery year AND SCRAP on the fresh
OOS year** — the very test that promoted B2. Same-bar delta is positive in 4/4 halves; that
is where 100% of the +62R headline lives. MECHANISM (and it is predictable, not bad luck):
a tighter stop → smaller R → TP closer to entry → likelier to sit inside the entry bar's
range → MORE same-bar wins. B2's mechanism is literally "increase exposure to the most
optimistic assumption in the backtest." Same fingerprint the program already named for
A1/E2/X2 false positives, but here in the *deployed* config.
CAREFUL: this does NOT prove wick is WORSE than extreme — verifiable deltas are small and
mixed (+11.2/−9.3/−7.4/−3.0 ≈ flat). Honest reading: **wick ≈ extreme on trustworthy
evidence; the +62R gain is not established.** Also alarming beyond B2: on fresh-OOS H1 the
multi-bar total is NEGATIVE for both modes (wick −24.4R, extreme −17.0R) while same-bar is
+58.0/+44.0 — that half's entire profit is same-bar.

**CONSEQUENCE for the daily-loss distribution** (asked by the user re: a live −17.4R night):
181 trading days train+test, mean +2.04R, median +1.00R, sd 5.23R; days ≤−5R 7.7% (~1 in 13),
≤−10R 1.7% (~1 in 60), ≤−17.4R 0.6% (~1 in 181, worst −19.0R). Built on the same optimism,
so these frequencies are a **FLOOR, not an estimate** — real bad days are more common.

### Z1 BUILT & MEASURED (v0.10.0, 2026-08-07) — the bound is far worse than the estimate
`same_bar_tp` shipped as a research option, DEFAULT `"allow"` = legacy, so the +211.0R anchor
and every prior result are byte-unchanged (122 tests green). Modes: `allow` (optimistic,
legacy) / `guard` (credit the fill-bar TP only when the bar OPENED at/through the entry, so
the fill is at the open and the whole bar is post-fill) / `defer` (never credit it). The
fill-bar SL is NEVER suppressed — that would be optimistic, and the engine's convention on an
unobservable path is the pessimistic branch (cf. `trail_mode="adverse"`).

**Deployed wick config, gross → AFTER commission+slippage:**

| mode | train gross | train NET | test gross | test NET | WR | max DD (after costs) |
|---|---|---|---|---|---|---|
| allow (legacy) | +125.5R | **+22.6R** (+11%) | +244.6R | **+109.3R** (+55%) | 53.5 / 54.8% | 23% / 16% |
| guard | +12.5R | **−91.6R** (−46%) | +37.1R | **−100.5R** (−50%) | 50.3 / 50.7% | 51% / 58% |
| defer | +8.5R | — | +35.1R | — | 50.3 / 50.7% | — |

**THE STRATEGY IS NET-LOSING IN BOTH HALVES UNDER THE HONEST BOUND.** Trade counts barely
move (1781→1776, 2545→2542) — deferred positions stay OPEN and resolve on later bars, and
they mostly go on to lose. WR collapses to ~50.5%: a coin flip, which with symmetric ±1R and
~$7.86/RT friction is a losing game. `guard` ≈ `defer` (+12.5 vs +8.5; +37.1 vs +35.1) because
"defensible" same-bar TPs are RARE (16/186 train, 21/321 test clean) — the guard is barely
softer than never crediting them. The engine's honest resolution AGREES with the live evidence
(2 of 7 survived).

**B2 under each bound** (wick − extreme, both-halves gate): allow train +25.9 / test +35.7 →
PROMOTE; guard +21.9 / **−6.6** → SCRAP; defer +19.9 / **−6.6** → SCRAP. The promotion is an
artifact of the optimistic resolution, exactly as the multi-bar decomposition indicated.

**VERDICT (project's own C1 rule).** "If the two bounds diverge materially, the idea is NOT
verifiable on 1m data and must NOT be promoted." The spread here is ~210R on the test half
(+109.3 → −100.5 after costs) — vastly more material than the ~450R gross swing that killed
C1, because it decides the sign of the whole strategy, not one lever. **Profitability is
UNRESOLVED; the burden is now on evidencing the optimistic side, not assuming it.**
NOT established: that the strategy IS unprofitable. `guard` is a principled heuristic about
intrabar order, not ground truth; the true value sits between guard and allow.

**HOW TO SETTLE IT — now clearly worth the money:** tick/second data (GLBX trades schema,
flagged in the X synthesis at ~$10-100s) for a sample of same-bar trades, asking one question:
did the TP print AFTER the fill? That measures the true credit fraction directly and fixes the
resolution. Until then: do NOT scale live risk on the "allow" numbers.

## Z2 — TICK-RESOLVED EXECUTION (v0.15.0, 2026-08-30): Z1 SETTLED, the pessimistic side is right

Z1 ended with "profitability is UNRESOLVED; the burden is on evidencing the optimistic side"
and named the fix: buy tick data. It was bought (~$43 Databento GLBX.MDP3, manifests with
sha256 under `data/orderflow/`): TBBO June 2026, trades March 2026, trades September 2022 —
deliberately one historically strong month, one bad, one recent.

`src/hybrid_engine.py` (HybridTickEngine) replays the SAME completed-bar decisions with
observed trade-event ordering, so a fill-bar TP is credited only if it printed AFTER the fill.
`PaperSimEngine` is untouched (still defaults `same_bar_tp="allow"`); anchor +211.0R green.

**THE BAR-ONLY `guard` BOUND IS CORRECT.** Tick truth lands ON or just above it, never below,
and far below legacy — measured with L1 OFF (the config the campaign ran):

| month | legacy (allow) | guard bound | HYBRID (tick truth) |
|---|---|---|---|
| Sept 2022 | 46.73% / -18.20R | 45.23% / -24.29R | **45.23% / -24.29R** (exact match, all 200 trades) |
| March 2026 | 55.25% / **+77.09R** | 50.84% / -1.96R | **51.34% / +6.31R** |
| June 2026 | 47.40% / -73.98R | 43.35% / -156.80R | **43.95% / -144.69R** |

March is the tell: the strong month reports **+77.1R on bars and +6.3R on ticks**, ~0 after
excluding Databento's three degraded days. Diagnostics: 0 tickless bars, 0 unmatched touches
in all three months. Applied to the decade, `guard` turns 13,137 trades / 53.67% / **+663.0R**
into 13,108 / 50.40% / **-199.8R** (max DD 46R -> 257R).

**L1 DOES NOT RESCUE THE DEPLOYED CONFIG** (the question the campaign left open — it ran on a
v0.9.16 base that predates L1). Re-run with `liq_filter: true` under tick truth:

| month | L1 off | L1 ON | delta |
|---|---|---|---|
| March 2026 | +6.31R | +3.83R | -2.48 |
| Sept 2022 | -24.29R | -16.95R | +7.34 |
| June 2026 | -144.69R | -125.48R | +19.21 |
| **pooled** | **-162.67R** | **-138.60R** | **+24.07** |

L1 is worth +24.07R across the three months and its sign is consistent between legacy and
hybrid — so L1 is NOT a same-bar artifact, it is a genuine loss-reducer. It is not an
edge-maker: deployed config under tick truth = 1,926 trades, 47.5% WR, **-138.60R net**.

**WHERE THE MONEY GOES.** Decade under `guard`: gross **+108.1R** against **~298R of friction**
(~0.022R/trade at R~12pt, $2.86/RT + 1 tick slip on stops). Friction is ~2.75x the gross edge.
Break-even needs ~51.1% WR; we measure 50.40%. The problem is not that the edge is absent —
it is that the system trades ~13k times to collect ~108R of it. Any future candidate must
either raise per-trade edge ~3x or cut trade count ~3x at constant per-trade edge (bigger R
also cuts friction-in-R proportionally). Quote the HYBRID or `guard` number for every idea
from here; legacy labels are dead for evaluation.

Artifacts: `reports/hybrid_{march_2026,september_2022,june_2026}_{liqon,liqoff}/`.
Script: `scripts/backtest_hybrid.py`. Prior campaign (~40 further ideas tested against hybrid
labels, all rejected): worktree `~/orca/workspaces/Backtesting/taniwha`, research/IDEAS.md.


## C5 — early partial + breakeven runner (user's idea, 2026-08-07): SCRAPPED arithmetically
Distinct from the scrapped C2 (partial AT 1R with a runner BEYOND it, which needed
continuation the system lacks): take fraction `p` off at `f·R`, move the stop to entry, let
the remainder run to the ORIGINAL 1R TP. No move beyond 1R required, so C2's result does not
cover it. **The breakeven half was already built** — `be_r` in `src/sim_engine.py:83`,
default 0.0, never set by any config key; it arms AFTER the bar's exit checks (honest,
same discipline as `trail_mode=adverse`).

`be_r` sweep (deltas vs deployed baseline; `multi` = verifiable subset):

| be_r | train dR | (multi) | WR% | scratches | test dR | (multi) | WR% | gate |
|---|---|---|---|---|---|---|---|---|
| 0.25 | +39.1R | +32.1R | 36.3 | 681 | +9.1R | **−5.9R** | 36.8 | PROMOTE |
| 0.33 | +5.1R | −1.9R | 38.1 | 580 | +8.1R | **−4.9R** | 38.7 | PROMOTE |
| 0.50 | −6.9R | −11.9R | 42.3 | 404 | −27.9R | −36.9R | 42.5 | SCRAP |
| 0.75 | −9.1R | −13.1R | 48.3 | 179 | −27.3R | −33.3R | 48.9 | SCRAP |

be_r 0.25/0.33 PASS the headline both-halves gate (rare!) but their gain is same-bar (Z1) —
verifiable delta is NEGATIVE on the test half at both. Not promotable under Z1.

**The full C5 closes without new code.** Taking `p` off at `f·R` haircuts every clean winner
by `p(1−f)·R` and banks `p·f·R` on trades that reach `f·R` then fall back to entry, so it
pays only when `scratch-backs / clean-winners > (1−f)/f`. From the sweep counts (train):

| f | scratches | clean wins | need ratio > | actual | verdict |
|---|---|---|---|---|---|
| 0.25 | 681 | 647 | 3.00 | 1.05 | FAIL by 2.8× |
| 0.50 | 404 | 753 | 1.00 | 0.54 | FAIL by 1.9× |
| 0.75 | 179 | 860 | 0.33 | 0.21 | FAIL by 1.6× |

Net vs the +125.5R baseline: f=0.25 → −64.7R (p=.33) / −118.2R (p=.5); f=0.50 → −64.5 /
−94.2; f=0.75 → −35.8 / −49.5. It only improves as f→1, and f=1 IS C2 (already scrapped).
**ROOT CAUSE — breakeven-stopping is a coin flip.** Split the scratches into "saved a loser"
(A) vs "gave up a winner" (B): f=0.25 → A=360/B=321; f=0.50 → A=199/B=205; f=0.75 → A=85/B=94.
A≈B at every f, so the pot being fought over nets to ~zero while the haircut is paid on
647-860 winners. Third independent confirmation of the WR↑/net-R coupling law (after C2, C1).
NOT closed: as a pure VARIANCE reducer a partial does work (C2 showed WR→78%, DD down) — but
F1 constant-$ sizing already banks ~20% lower max-$-DD with the R-stream byte-identical, so
paying 35-120R for more smoothness is a bad trade.

## L1 — LIQUIDITY-LEVEL design-space screen (trader's idea, 2026-08-11): best candidate since B2
Trader's concept: a swing high on the 15m chart is "buy-side liquidity" (resting TP orders);
price reaching it should reverse. Swing = high above its k neighbours; "everytime there is a
new swing high/low we mark it" (so LATEST pivot, not largest); the 15m chart is used ONLY to
produce the price, then any 1m candle breaking it can reverse the setup.

**Screened ~90 variants** over 4 dimensions, all CAUSAL (pivots confirmed only once the k-th
right neighbour closes; level value shifted one bar), on **4 halves of 2 independent years**
(2025-26 train/test + 2024-25 prior12mo split 2024-11-27) x **both `same_bar_tp` modes** (Z1):
  level def: latest_k1/k2 · nearest-UNSWEPT_k1/k2 (consumed on close-through) ·
             largest over rolling 24/96 15m bars · session extreme
  event:     sweep (wick through, close back) · close_through · reach
  pairing:   confirm (short vs buy-side) · **conflict** (long vs buy-side)
  window:    setup candle · setup->fill life
  timeframe: 5m / 15m / 30m / 60m, k=1,2
Probes: scratchpad/liq_{sweep,live,matrix,control,tf,lead}.py.

**LEADER — 5m pivots / conflict / setup candle / CLOSE-THROUGH, k=2.** Flag = our setup
candle CLOSES through the OPPOSING latest 5m pivot (long setup closing above the latest 5m
swing high; short closing below the latest swing low). Flagged trades are consistently worse:

| mode | half | cov | n | WR flagged vs rest | gain from skipping |
|---|---|---|---|---|---|
| guard | train25 | 8.9% | 158 | 46.2% vs 50.8% | **+12.3R** |
| guard | test25 | 9.5% | 242 | 46.7% vs 51.2% | **+16.0R** |
| guard | priorH1 | 9.0% | 80 | 37.5% vs 49.8% | **+20.0R** |
| guard | priorH2 | 7.1% | 153 | 43.8% vs 51.8% | **+19.0R** |
| | | | | | **+67.3R, 4/4** |

k=1 is the same shape but weaker (+35.3R, 4/4). Under `allow` both collapse (k=2 +3.3R,
k=1 −16.7R, signs mixed) — **the filter only shows value once same-bar wins stop being
credited**, which is coherent with Z1 but see the caveat below.

**TIMEFRAME GRADIENT — monotonic, which argues against a fitted artifact:**
5m 4/4 negative in ALL FOUR (k x mode) configs -> 15m 4/4 only at k=1 guard, weakening ->
30m ~zero, test25 flips positive -> **60m consistently POSITIVE (inverted)**. The trader's
15m sits on the decaying edge; the signal is strongest at 5m and reverses by 60m. (Same
window-decay shape X2 had — but unlike X2 this holds on a year it was NOT discovered on.)

**BEATS THE MOMENTUM CONTROL (X3-style self-control).** Suspicion: "long setup closed above
the last swing high" ~ "price is in an uptrend". Controls = plain momentum (close vs close
15/30/45 bars back), no levels: mom15 6/8 cells, mom30 5/8 (flips positive on priorH1 where
LIQ is −0.19), mom45 5/8. LIQ close_through is 7/8 at 15m and 8/8 at 5m with larger
magnitudes -> it carries information momentum alone does not.

**Everything with 8/8 at the top of the raw ranking is an artifact**: `unswept_k1 sweep
conflict setup` shows exactly −1.07R but at 0.0% coverage (a handful of all-losing trades),
`largest_96x15m` variants at 0.2-2.9%. With ~90 variants screened, sub-3%-coverage "winners"
are expected by chance. Also underpowered: the trader's core SWEEP case (wick through, close
back) is only 1-3% of trades (n=23-82) in every formulation — below the method-law floor, so
**the sweep-as-reversal mechanic is NOT decidable on this data**, neither confirmed nor dead.

### L1 IN-ENGINE (v0.11.0, 2026-08-11) — SUBSTITUTION SURVIVED. 7 of 8 cells positive.
Built as `liq_filter` (+ `liq_tf_min`, `liq_pivot_k`), default OFF, anchor +211.0R
byte-unchanged, 134 tests green. Blocked entries emit `liq_gated` and leave the slot free,
so a later setup can still fill — the real substitution test. Net R after comm+slippage:

| mode | half | liq OFF | liq ON | delta | trades | WR |
|---|---|---|---|---|---|---|
| guard | train 25-26 | −91.6R | −76.3R | **+15.3** | 1776→1626 | 50.3→50.6% |
| guard | test 25-26 | −100.5R | −82.0R | **+18.5** | 2542→2323 | 50.7→50.9% |
| guard | prior H1 24-25 | −73.7R | −47.3R | **+26.4** | 891→817 | 48.7→49.9% |
| guard | prior H2 24-25 | −64.8R | −33.8R | **+31.0** | 2153→2008 | 51.2→51.8% |
| allow | train 25-26 | +22.6R | +26.7R | +4.1 | 1781→1630 | 53.5→53.7% |
| allow | test 25-26 | +109.3R | +99.6R | **−9.7** | 2545→2326 | 54.8→54.8% |
| allow | prior H1 | −16.8R | +6.6R | +23.4 | 897→822 | 51.9→53.2% |
| allow | prior H2 | +106.8R | +119.7R | +12.9 | 2156→2011 | 55.1→55.6% |

**Under `guard`: 4/4 positive, +91.2R total across four halves of TWO independent years —
PROMOTE on the both-halves gate in BOTH years.** Under `allow`: 3/4, fails test25 (−9.7R) =
SCRAP. WR improves in 7/8 cells. So its status is CONTINGENT ON Z1: honest resolution ->
promote, legacy resolution -> scrap.

**Substitution ate ~half the post-hoc gain** (gross +6.3/+7.0R in-engine vs +12.3/+16.0R
post-hoc) exactly as A3/overext warned — but a real gain survived, and the NET gain is bigger
than gross because skipping ~8.6% of trades also drops ~8.6% of friction, which dominates
when friction is ~104-138R per half.

**RANDOM-SKIP NULL (computed from the same runs).** Since friction savings are half the
story, the null is "skip 8.6% of trades at random": that scales gross and friction alike.
guard train: gross 12.5x0.916 − friction 104.1x0.916 = −83.9R (gain +7.7 vs +15.3 actual).
test: −91.9R (+8.6 vs +18.5). H1: −67.6R (+6.1 vs +26.4). H2: −60.5R (+4.3 vs +31.0).
**The filter beats random skipping in all 4 guard halves by +7.6 / +9.9 / +20.3 / +26.7R**,
and WR rises (random skipping cannot move WR) — so SELECTION is contributing, not just
trading less.

**IT DOES NOT RESTORE PROFITABILITY.** Under `guard` the strategy stays net-losing in all
four halves (−76.3 / −82.0 / −47.3 / −33.8R). L1 roughly halves the loss in the OOS year; it
does not flip the sign. Z1 remains the dominant open question.

**STATUS: strongest in-engine result since B2 — but NOT deployable yet.** Remaining gaps:
1. **Coverage 7-9.5% is below the 10-15% method-law floor.** The 4/4-across-two-years
   consistency partly offsets this, but it is not a pass.
2. **SUBSTITUTION IS UNTESTED — the decisive gap.** These are POST-HOC removals. In-engine,
   skipping a setup frees the single slot for the next one, and the ledger is emphatic that
   pure entry filters wash out that way (A3, overext). Needs a config-gated engine option
   (level tracking in the state machine) and the both-halves gate run properly.
3. **Z1 circularity — CHECKED, it is NOT circular (2026-08-11).** Restricted to MULTI-BAR
   (verifiable) trades only, the skip gain survives at **+34.3R vs +67.3R, still 4/4
   positive** (train +1.3 / test +1.0 / priorH1 +19.0 / priorH2 +13.0), and the WR deficit
   holds in all four halves (49.7 vs 53.5 · 49.8 vs 54.0 · 37.7 vs 51.4 · 45.5 vs 54.9 =
   −3.8 to −13.7pt). So the flag carries information beyond same-bar resolution. BUT the
   R value is CONCENTRATED: the 2024-25 year keeps +19.0/+13.0 while 2025-26 collapses to
   +1.3/+1.0 — i.e. directionally consistent everywhere, economically material in one year
   of two. Read it as a genuine but weak effect, not a banked edge.

## What we already know (don't waste an idea re-discovering)
- WR has a **structural ceiling ~53–55%**; WR and net-R are coupled in this
  symmetric ±1R single-position system. Ideas aimed purely at WR are dead ends.
- Pure **entry filters wash out** via substitution unless they change which-of-two
  competing setups is taken, or change the R-distribution.
- Static **exit levers tend to reduce R** (1R TP is hard to beat with a fixed rule);
  the promise in C* is *adaptive* exits, not fixed ones.
- **Stop-PLACEMENT is mapped & tapped** (B1 widen−, B2 flat-1-tick-wick=promoted,
  B3 scale−): the flat 1-tick wick is the tightness sweet spot. Don't propose new
  buffer-width tweaks; the open R-distribution territory is the TARGET side, not stop width.
- **⚠️ MEASUREMENT FIRST: the baseline itself is optimistic (Z1, 2026-08-07).** 16-18% of
  trades resolve entry+exit inside one 1m bar and supply **64-70% of all backtest R**; their
  outcome is unverifiable on 1m data and 91-93% are structurally suspect. Quote the
  MULTI-BAR (verifiable) delta alongside the headline for every future idea — Z1 already
  reversed the B2 promotion and would have caught the be_r near-miss. Any idea whose gain
  concentrates in same-bar trades is a Z1 artifact, not an edge.
- **BREAKEVEN-stopping is a coin flip** (C5, 2026-08-07): it saves as many losers as it
  converts winners into scratches (A≈B at every trigger 0.25/0.5/0.75·R). No partial size
  rescues it — the haircut is paid on 3-4× more winners than the pot is worth. Don't propose
  breakeven/partial/scale-out variants again; the arithmetic closes the whole family.
- **SELECTION-at-contention is a CLOSED axis** (A1 trend, A2/A4 R-geometry, A5 volume —
  three orthogonal signal families all fail): picking the "better" of two competing
  opposite-side sweeps yields no persistent WR/net-R edge. Signals that mirror in-sample
  invert OOS (A1); signals that don't even mirror are churn (A5). Both sweeps are ~54%
  setups and the reversion outcome is the unpredictable part. Don't propose another
  contention-selection PROXY — only a fundamentally new MECHANISM could reopen this.

## X — cross-ticker correlation research (2026-07-31, branch research/correlation_tickers)
User goal: indicators computed on QQQ-leading / cross tickers (weekly/daily/4h/intraday)
that say when to DOUBLE DOWN or HALT. This is the "cross-asset lead-lag" door the H1
closure explicitly left open. Data: 12mo 1m for ES/YM/RTY/ZN/ZB/6E/6J/GC/SI/HG/CL/NG/BTC/QQQ
aligned to NQ_1m_12mo; prior-year (2024-25) fetchable per symbol from Databento (~$1.2).
Probes: research/corr_tickers/*.py. Baseline for the study: v0.4.2 wick config, 12mo
+268.4R net / 4339 trades / 54.2% WR (reports/20260731-130414__…corr_baseline_repro).

**X1 — session-level (daily/weekly) features: SCRAPPED.** 137 pre-registered features
(returns/trend/vol/volume/breadth/risk-on-off/corr-regimes, leakage-free at 16:00 ET
session start): 0 pass both-halves |rho|>=0.15 on session net-R. Decomposition shows the
near-passes (range_norm family, RTY_ret_5d, 6J_ret_20d) predict session TRADE COUNT
(activity — the vol-gate's territory, vol24-corr up to 0.54), NOT quality (mean_rr/WR
inconsistent across halves). Daily cross-asset state does not know whether tonight's
reversion works.

**X2 — trade-level ZN fresh-extreme confirmation: SCRAPPED — the instructive one.**
Flag: ZN printed a fresh session extreme in the sweep direction within N min of the NQ
setup bar (macro-flush simultaneity). In-sample it was the strongest candidate this
program has produced: +11.8/+11.6pt WR (train/test, N=211 covering ~5% of trades),
survived window-decay (3m>5m>10m→0 at 15m), lag-1, both sides, 4/5 quarters, all vol
terciles, every active hour but 09, tick-depth, reopen-exclusion, session-cluster
bootstrap CI95 [+5.7,+18.2]pt, and a matched-risk sizing gate (+16.1R train / +29.2R
test at x2 boost). Then the DECISIVE test — untouched 2024-25 (ZN refetched from
Databento; tick-identical to the discovery feed on the overlap day, so not a source
artifact): **inverted, dWR −8.3pt (H1) / −1.7pt (H2), 3/4 quarters negative, matched
dR −7.5R/−3.0R.** LESSON (now proven at the highest robustness level yet): single-year
both-halves + perturbation robustness + cluster significance is STILL not evidence —
the 2025-26 year carries a regime that manufactures coherent-looking cross-asset
micro-signals. Nothing is a candidate until it survives a year it was not discovered on.

**X3 — fresh-year validation of the 9 remaining trade-level passers (2026-07-31):**
prior-year 1m fetched for ES/RTY/6J/ZB/CL/BTC (~$8.4 Databento total). Result: the
entire newext5 family (6J/CL after ZN), ES_div15, BTC_div_sess, ZB_mom240, RTY_div240
= DEAD on 2024-25 (sign flips or <2pt). THREE survive with same-sign in all 4 halves
of two independent years: **BTC_mom240_signed** (disc +3.4/+4.3pt, prior +7.8/+8.1pt
Q-spread), its sibling **BTC_mom60_signed** (+2.1/+2.0, +2.2/+4.2), and **RTY_div60**
(−4.3/−2.9, −3.3/−3.7). BTC beats the NQ-self control (NQ_mom240 rho +0.002/+0.019 vs
BTC +0.024/+0.039; ES ≈ 0) and stays positive in 5/6 NQ-mom strata → carries info the
NQ stream doesn't. Caveats: tail-concentrated (only Q5 separates cleanly), faint
(rho ~0.03 ≈ H1's kill zone), one prior-year quarter −12pt. Hypothesis (user's "4h"
horizon exactly): BTC is the only ticker awake overnight — when BTC's last-4h momentum
ALIGNS with the direction NQ should revert toward, the sweep is likelier a fake-out.

**X4 — session risk-budgeting on the activity channel: SCRAPPED.** Ladder of nulls
(flat / deterministic 1/sqrt(k) taper / EWMA n-hat budget / NQ-self forecast /
+cross-ticker forecast), matched total risk, both years: every de-concentration
variant RAISES H1 max-DD in both years (disc 29.7→34.5+, prior 39.0→45.8+) because
high-activity sessions are net-WINNING sessions (coheres with D2: high-vol reversions
are profitable — the vol-gate already exploits this channel correctly, from inside).
Sub-finding that closes the daily-horizon question completely: cross-ticker features
add ~ZERO activity-forecast power over NQ-self (n-hat corr +0.24 vs +0.28 disc,
+0.345 vs +0.348 prior). At the DAILY horizon cross-tickers are (a) not quality-
predictive (X1) and (b) redundant for activity (X4) → the daily cross-ticker door
is CLOSED; only intra-night lead-lag (X5) remains open.

**X5 — BTC 4h aligned momentum, the decade verdict (2026-07-31): SCRAPPED.** Fetched
full CME BTC 1m history 2018→2026 (~$5). Per-year Q5-vs-rest: 2020 **−4.6pt**
(rr Q5 +0.005 vs rest +0.106 — a x2 tilt would have doubled into the WORST quintile),
2021 +6.8, 2022 **flat +0.3** (largest year, n=3037), 2024 +3.8, 2025 +6.9, 2026 +2.1.
The vol-normalized global-threshold form (the deployable one) is only 4/6 years.
READ: the signal lives in risk-on years and dies/inverts in macro-stress years — and
the two years used for discovery+validation (2024-26) were BOTH risk-on, which is why
it looked 4/4-halves consistent. Regime-conditional without a validated regime detector
= not deployable (E2 lesson, now at the two-year-validation level). METHOD UPGRADE for
future cross-ticker work: two adjacent years can share a regime — the decade pool with
per-year signs is the ONLY adequate instrument for faint (rho ~0.03) effects.
**RTY_div60 (the last X3 survivor): scrapped free** — not hour-confounded, but
quarter-level signs are random in both years (DISC +9.1/−0.8/+1.4/+0.9 against a
negative claim; PRIOR −5.2/+5.9/+5.0/−7.4). Tail noise, no mechanism (side-blind).

**X7/X8/X9 + calendar (2026-07-31, closing the campaign):** roll-week noise; 08:30
release-morning trades −3.1pt at 1.2σ (rare-flag, unfalsifiable & immaterial); FOMC
and pre-FOMC nights noise; side-gap flat across every cross-asset state tercile on
the decade (the which-direction axis is now closed at the cross-asset level too);
session-open shock nights (earnings proxy) 6/6 years positive but explained by the
known vol channel (within-vol24 residual ~+1.5pt < noise floor).

### X campaign synthesis — the cross-ticker door is CLOSED (2026-07-31)
14 tickers, 3 horizons (daily/weekly, 4h/1h/15m, per-setup), 4 use-shapes (gate,
sizing, direction, session-budget), 2 independent years + the decade pool, ~$16 of
Databento data. EVERY formulation died honestly:
  daily state → activity-only, redundant with NQ-self (X1, X4)
  per-setup lead-lag → fresh-year mirages (X2) or regime-conditional (X5)
  calendar/events → noise at every power level tried (X6, X7, FOMC)
  direction conditioning → side-gap flat in every cross-asset state (X8)
The edge is UNCONDITIONAL: ~53-55% WR in every regime slice 14 tickers can define.
The only exploitable conditioning remains the in-engine vol gate (+ its vol24
channel, which X9 re-confirmed from outside). METHOD LAW going forward: (1) two
adjacent years can share a regime — faint effects (rho ~0.03) are only decidable on
the decade pool with per-year signs; (2) a screen that surfaces a <10-15%-coverage
WR flag has surfaced noise by construction (detectability math in the 2026-07-31
brainstorm doc); (3) same-year robustness checks (windows/strata/bootstrap) have
ZERO evidential value against regime-fit — they resample the same regime.
STILL OPEN (not tested, flagged for the future): (a) order-flow at the sweep
(GLBX trades schema, aggressor imbalance — the only 100%-coverage per-trade quality
data left; ~$10-100s, estimate before buying); (b) the ES+NQ static 50/50 blend
(banked memory: turns the worst month positive; needs realistic-ES-config work, not
signal research); (c) D4 idea: vol24-TILTED sizing (WR by vol24 quintile is monotone
0.517→0.553 at trade level; interacts with F1 — account-sim judged, NOT cross-ticker).

---

# CLOSURE — the program ends here (2026-09-02)

## The rule, written down before the runs

Continue only if **all three** held:
1. the R-floor config is net-positive under **hybrid (tick) labels** on all three purchased months;
2. it shows **positive per-year signs in >=7 of 10 years** on the decade (method law: a faint
   effect is only decidable on the decade pool with per-year signs);
3. **ES is independently non-negative under `guard`** (the diversification path).

**Result: 0 of 3.**

## Condition 3 — ES: the diversification path is dead, and the "transfer" was the same artifact

12mo, deployed config (NQ $20/pt, ES $50/pt, $2.86/RT, 1 tick slip on stops):

| book | legacy (allow) | **honest (guard)** |
|---|---|---|
| NQ deployed | 3,967 / 54.28% / +251.0R | 3,960 / 50.67% / **-35.9R** |
| ES deployed | 1,914 / 53.65% / +29.4R | 1,905 / 50.21% / **-107.0R** |
| 50/50 blend | +140.5R | **-71.1R** |

ES is WORSE than NQ honestly measured. Monthly correlation +0.26 under guard, and both books
are negative in the SAME months (2025-10, 2025-11, 2026-02): the blend's worst month (-23.8R)
is worse than NQ's own (-20.7R). Blending two negative-expectancy books only shrinks variance
around a negative mean. The banked ES+NQ finding (memory: "ES +122R in June 2026 when NQ was
-52R, corr +0.18, blend turns the worst month positive") rested on legacy labels and does not
survive.

**The bigger correction: "the edge transfers to ES" was never validation.** Core strategy
(scale-dependent filters off) on ES: **56.10% WR under `allow`, 50.63% under `guard`** — ES's
apparent edge was MORE same-bar-dependent than NQ's. Cross-instrument agreement confirmed that
one measurement bug applies to two instruments, not that an edge exists on either.

## Condition 2 — the R-floor is a single-year artifact

Friction is ~2.75x the gross edge, so trade-count/R-size is the leveraged axis and raising the
floor does move the pooled sign. Per-year, it does not survive. Decade, `guard`, L1 on:

| min_r | trades | WR% | net | per-year positive | what carries it |
|---|---|---|---|---|---|
| 8 | 12,053 | 50.73 | -107.5R | **2/8** | — |
| 12 | 5,482 | 51.40 | +59.5R | **4/8** | 2025 alone = +57.0 of +59.5 |
| 16 | 2,288 | 51.10 | +17.9R | **3/7** | 2022 alone = +65.8; without it **-48R** |
| 20 | 917 | 52.04 | +28.4R | **4/7** | 2022 +21.7 and 2025 +12.3 |
| 24 | 393 | 52.32 | +15.3R | **3/5** | — |

Never near 7/10; every positive total collapses on removing one year; the peak wanders with no
stable region; and **2026 — the regime actually being traded — is negative at every floor**
(-12.5 / -36.2 / -10.3 / -1.5). The decade is also thinner than it looks: the ABSOLUTE vol gate
is a price-level filter, so 2018 has n=20 and 2023 has n=16 at floor 16. About four usable years,
and they disagree.

## Condition 1 — under tick truth it is still negative

Three purchased months, L1 on, HybridTickEngine:

| | min_r 8 | min_r 16 |
|---|---|---|
| Sept 2022 | -17.0R | +3.9R (n=8, noise) |
| March 2026 | +3.8R | -30.7R |
| June 2026 | -125.5R | -39.2R |
| **pooled** | **-138.6R** | **-66.0R** |

Halving the bleeding is real friction relief, exactly as the arithmetic predicted. It lands at
less-negative, not positive.

## The screening rule to carry forward

**The system collects ~108R gross over ~13,000 trades and pays ~300R in friction.** No
downstream filter fixes that ratio — that is why forty ideas failed. Before backtesting ANY
future hypothesis, check the arithmetic first: expected gross edge per trade against round-trip
cost as a fraction of R. If friction is a large multiple of gross edge, the idea is dead before
a single bar is replayed. Corollaries measured here: break-even needs ~51.2% WR on NQ at
R~12.6pt and **~52.4% on MNQ** (commission is ~1/3 of NQ's while point value is 1/10), against a
measured honest WR of ~50.4-51.1%. And the effect is too small to ever settle forward: at ~229
trades/yr the annual WR standard error is 3.3pt, so resolving a 1pt effect at 2 sigma needs
~10,000 trades — about 44 years.

## What survives, and transfers to any future strategy

- `src/hybrid_engine.py` — tick-ordered execution replay, validated trade-for-trade against the
  bar engine's `guard` bound on all 200 Sept-2022 trades. Most retail backtests still carry the
  bug this removes.
- The gate: both halves, fresh untouched year, per-year signs on the decade pool, random-skip
  nulls, and pessimistic bounds on anything the data cannot observe.
- Live plumbing: broker reconciliation, the naked-position fix (v0.8.1), the single-lot rule and
  fill-quality audit (v0.14.0), the supervisor and its pre-flight gate.
- This ledger: 40+ dead ends WITH mechanisms. That is the prior for whatever comes next.
- Data: a decade of NQ 1m, twelve tickers at 1m, three months of GLBX tick data (~$43, manifests
  under `data/orderflow/`), and ~$26 of unspent Databento credit.

## Open, deliberately not pursued

- **Order flow at the sweep.** The last 100%-coverage per-trade axis. The affordable version was
  tried (June TBBO: model AUC 0.598 train -> 0.495 holdout, inverted). Deciding it properly needs
  decade-scale tick data — hundreds of dollars against $26. Budget-blocked, not disproven.
- **A structurally different hypothesis.** The infrastructure can evaluate one honestly in days.
  Screen it on the friction arithmetic above before writing any code.

## Status

**MTLS sweep-reversion on overnight index futures: CLOSED, not profitable.** Do not reopen on
the strength of any legacy-labelled number in this file. Reopening requires a mechanism that
reaches 53%+ WR under hybrid or `guard` labels on a year it was not discovered on.


# POST-CLOSURE — matching the trader's rules in person (2026-09-02)

## T1 — trader's stop, decided at the entry (`stop_mode: swing_entry`, v0.16.0)
3pt (12 ticks) beyond the FIRST swing high/low to the left of the ENTRY candle, no lookback
limit, no fallback. Tick-resolved, three purchased months, trader basics (all OUR filters off):

| config | Sep 2022 | Mar 2026 | Jun 2026 | pooled |
|---|---|---|---|---|
| deployed (wick + filters) | -17.0 (182) | +3.8 (829) | -125.5 (915) | **-138.7** (1,926) |
| trader basics (swing_entry, no filters) | -45.8 (944) | +2.3 (1,167) | -167.9 (1,178) | **-211.4** (3,289) |
| basics with our wick stop (control) | -100.3 (1,275) | -20.5 (1,438) | -183.1 (1,393) | **-303.9** (4,106) |

The stop rule itself HELPS (+92R vs the wick stop, median R 9-14pt vs 5-11pt), removing our
filters hurts more (+1,360 trades of negative gross). Anchor bar: ~50% the setup candle itself,
~32% a swing between setup and trigger, ~16% older than the setup, 2% the trigger candle.
Artifacts: `reports/hybrid_{sep2022,mar2026,jun2026}__{trader_basics,trader_basics_wickstop,paper_sim_nq}/`.

## T2 — swing-count setup gate (trader's indicator, v0.17.0): SIGNAL ONLY AT W=10, NOT STABLE
Setup candle must close beyond >= X swing highs/lows inside the last W minutes. In-engine sweep on
trader basics, tick-resolved (`scripts/sweep_swing_count.py`, `reports/swing_count_sweep/`).
Null = random skip of the same trade fraction (net x keep-ratio).

| W | X | trades | pooled net | vs random-skip | months beating random |
|---|---|---|---|---|---|
| — | 0 | 3,289 | -211.4 | — | — |
| **10** | **2** | 2,200 | **-111.1** | **+33.9** | 2/3 (Sep +31.8, Jun +52.2, **Mar -50.1**) |
| 10 | 1 / 3 / 4 | 3,104 / 886 / 140 | -202 / -63 / -4 | -1 / -3 / +5 | noise |
| 30 | 1..4 | ~3,000 | -215..-252 | -14..-42 | worse than baseline |
| 45 | 1..4 | ~3,150 | -193..-235 | -25..+7 | flat |

W=10, X>=2 is the only cell with a real effect: per-trade expectancy -0.064 -> -0.050R,
drawdown halved in Jun/Sep. But March — the one positive month — flips from +2.3 to -48.6 (every
gated cell is worse than random there). By the both-halves rule this is regime noise; pooled it
is a loss-reducer, not a sign-flipper. Longer windows filter almost nothing (most setups already
have >= 1 swing within 30-45 min) and do nothing useful. NOT promoted; decade guard check with
per-year signs is the next honest step if the trader wants to pursue it.

## T3 — fair-value-gap setup gate (trader's indicator, v0.18.0): REAL LOSS-REDUCER, NOT AN EDGE
Setup candle must CLOSE inside the last unbroken FVG (zone between the wicks of candles 1 and 3,
either direction — trader's clarification); sub-gates on fraction eaten, gap size, wick break.
Trader basics, tick-resolved (`scripts/sweep_fvg.py`, `reports/fvg_sweep/`):

| gate | trades | pooled net | vs random-skip | months net>0 |
|---|---|---|---|---|
| none | 3,289 | -211.4 | — | 1/3 |
| in FVG | 1,385 | -28.4 | +59.4 | 0/3 |
| in FVG, eaten <= 25% | 688 | **+11.9** | +55.4 | 2/3 (Sep +15.4, Jun +12.4, Mar -15.8) |
| in FVG, wick did not break | 1,063 | **+15.0** | +82.5 | 2/3 (Sep +13.9, Jun +5.5, Mar -4.4) |
| in FVG, size >= 2pt | 1,215 | +7.9 | +86.6 | 2/3 |

Post-hoc on ungated trades (11% sat in a gap): eaten-fraction is monotonic in June (54% WR
<25% eaten -> 32% >75%) but flat in March; wick-break is negative in both months; size has no
clean pattern; 252 of 255 in-gap trades sat in a gap FACING the setup, so the directional split
is untestable yet.

**Decade check (bar engine, `same_bar_tp=guard`, NQ economics $20/pt $2.86/RT 1-tick slip):**

| config | trades | WR | gross | net | years net>0 | years beating random-skip |
|---|---|---|---|---|---|---|
| basics | 85,020 | 48.2% | -1,673R | -5,073R | 0/11 | — |
| in FVG | 44,874 | 48.2% | -554R | -2,327R | 0/11 | 9/11 |
| in FVG, eaten <= 25% | 23,943 | 48.2% | -261R | -1,215R | 0/11 | 8/11 |
| in FVG, wick did not break | 36,403 | 48.0% | -493R | -1,949R | 0/11 | 9/11 |

The gate beats a random skip in 8-9 of 11 years — a genuinely better-than-random setup
selector, the most consistent one found in this program. But net/trade only moves -0.060 ->
-0.051R, GROSS is negative in every variant (WR 48% at a 1R target), and not one year ends
positive. The three-month tick result (+12/+15R) was the June rescue plus a good September, the
same shape as L1. NOT promoted as an edge; it is the natural candidate to combine with the
friction levers (R floor / vol gate), which is the only remaining route to a positive sign.
Charts for the trader: `scripts/export_setup_charts.py` -> `reports/setup_charts/mar2026_losses/`.

## T4 — stop buffer above/below the swing (`swing_stop_ticks`), trader basics, tick-resolved
Prompted by chart review (2026-03-01 20:51 short: TP would have hit only with a ZERO buffer, by one tick).

| buffer | Sep 2022 net (medR) | Mar 2026 net (medR) | Jun 2026 net (medR) | pooled |
|---|---|---|---|---|
| 0 ticks | -63.4 (5.25pt) | -47.8 (10.5) | -209.4 (11.25) | -320.6 |
| 1 tick | -65.8 (5.5) | -43.8 (10.75) | -201.7 (11.5) | -311.3 |
| 4 ticks (1pt) | -51.1 (6.25) | -14.7 (11.5) | -204.5 (12.5) | -270.3 |
| **12 ticks (3pt)** | **-45.8** (8.5) | **+2.3** (13.75) | **-167.9** (14.75) | **-211.4** |

The 3-point buffer the trader gave is the best of the four in all three months. Tighter stops
raise GROSS in Sep 2022 (+19R at zero buffer) but the smaller R makes friction a bigger fraction
of each trade and net is worse everywhere. The single chart was a knife-edge, not a rule.
Artifacts: `reports/param_sweep/swing_stop_ticks_*.json`.

## T5 — EMA trend gate (no shorts above / longs below the EMA), alone and stacked on FVG + swing-count
Trader's request. `trend_ema_len` in {50, 200, 600} 1m bars, tick-resolved, trader basics.

**Alone** (basics -211.4 pooled): EMA50 -147.5 (Sep -63.2 / Mar -7.3 / Jun -77.0), EMA200 -183.0,
EMA600 -168.6. It rescues June (-168 -> -77) and hurts BOTH other months (Sep -46 -> -63..-93).
Same verdict as A3 in June: a trend filter fights a fade strategy; the June gain is regime.

**Stacked** (FVG on, W=10; `reports/grid_sweep/trend_x_swing_*.json`), pooled net over 3 months:

| swing X>= | no trend | EMA50 | EMA200 | EMA600 |
|---|---|---|---|---|
| 0 | -28.4 (1,385) | -17.4 (1,083) | -23.0 (980) | -23.8 (972) |
| **1** | **+21.3 (515) — Sep +18.7, Mar +9.6, Jun -7.0; WR 53.2%** | -4.5 (321) | -1.4 (322) | -6.1 (301) |
| 2 | -5.6 (140) | -8.4 | -12.5 | -14.4 |
| 3 | -6.6 (31) | -6.2 | -6.2 | -8.3 |

Findings: (a) the trend gate removes the winners wherever the other gates already work — at X>=1
it turns +21.3 into -1..-6, killing Sep (+18.7 -> -7.4); (b) FVG and swing-count are close to
mutually exclusive (a close inside a gap rarely also clears swing highs in the last 10 min), so
stacking them collapses the sample: X>=2 leaves ~45 trades/month, X>=3 ~10; (c) the one cell
that is positive in 2 of 3 months with the third near flat is **FVG + at least 1 swing high,
no trend** (515 trades, +0.041R/trade). It is one cell out of ~60 examined today, so it must
pass the decade per-year check before it means anything (running).

**Decade check of the +21R cell (bar engine, guard, NQ economics):**

| config | trades | WR | gross | net | years net>0 | years beating random-skip |
|---|---|---|---|---|---|---|
| FVG + swing>=1 (W=10) | 16,721 | 48.3% | -134R | -809R | 0/11 | 7/11 (margins <= 64R) |
| FVG + swing>=1 + EMA50 | 9,799 | 48.3% | -77R | -462R | 1/11 (2020: +1R) | 8/11 |

Net/trade -0.048R in both — no better than FVG alone (-0.052). The three-month +21.3R was
selection over ~60 cells. WR is pinned at 48.2-48.3% in EVERY variant tested today (basics,
FVG, FVG+eaten, FVG+nowick, FVG+swing, +EMA): the gates change WHICH 1R coin-flips are taken,
not the coin. Trend gate: REJECTED (alone and stacked). FVG + swing>=1: NOT promoted.

## T6 — swing-count OR fair-value-gap (`setup_gate_mode: or`, v0.20.0), trader basics, tick-resolved
Trader: "either X swing highs or a close inside the FVG, so they don't contradict each other".

| rule | Sep 2022 | Mar 2026 | Jun 2026 | pooled (trades) |
|---|---|---|---|---|
| basics | -45.8 | +2.3 | -167.9 | -211.4 (3,289) |
| FVG only | -2.4 | -15.9 | -10.1 | -28.4 (1,385) |
| swing>=1 OR FVG | -9.6 | -11.3 | -136.3 | -157.2 (3,117) |
| swing>=2 OR FVG | +33.8 | -23.7 | -67.4 | -57.3 (2,443) |
| swing>=3 OR FVG | -0.4 | +2.5 | -43.4 | -41.3 (1,729) |

The OR admits every swing-count setup on top of the FVG set; those extra trades are the same
~48%-WR coin-flips the swing-count sweep (T2) already showed, so the union is worse than FVG
alone in Mar and Jun at every X; Sep 2022 alone likes X>=2 (+33.8, its best cell of the day) but
that cell is -23.7 / -67.4 in the two 2026 months. Pooled every OR cell is worse than FVG alone.
NOT promoted.

## T7 — FVG attempts (candles that wicked into the active gap without closing through), v0.21.0
Trader's indicator. Gate on the count of prior attempts, FVG gate on, trader basics, tick-resolved
(`reports/grid_sweep/fvg_attempts_*.json`). March 2026 candle flags: gaps that eventually broke
had survived 0 attempts in 43% of cases, 1 in 26%, 2 in 14%; setups closing inside a gap most
often found it with exactly one prior attempt (436 of ~870).

| attempts before the setup | Sep 2022 | Mar 2026 | Jun 2026 | pooled (trades) | net/trade |
|---|---|---|---|---|---|
| any (FVG only) | -2.4 | -15.9 | -10.1 | -28.4 (1,385) | -0.021 |
| exactly 0 | +18.2 | -31.6 | -20.5 | -33.9 (1,061) | -0.032 |
| <= 1 | +11.3 | -22.8 | -18.3 | -29.8 (1,222) | -0.024 |
| <= 3 | +8.2 | -21.7 | +0.6 | -12.9 (1,337) | -0.010 |
| >= 1 | -1.5 | -5.3 | -1.6 | -8.4 (849) | -0.010 |
| **exactly 1** | **+12.9** | **-0.8** | **+13.1** | **+25.2 (499)** | **+0.051** |
| 1..3 | +0.3 | -0.5 | +6.1 | +5.9 (752) | +0.008 |
| >= 2 | +1.9 | -4.8 | -8.4 | -11.3 (567) | -0.020 |
| 2..3 | +8.7 | -4.6 | +4.6 | +8.7 (420) | +0.021 |

"Exactly one prior attempt" is the first cell today where March is flat rather than negative
while the other two months are positive; WR 54.8 / 50.6 / 54.9. Fresh gaps (0 attempts) are
the WORST bucket outside Sep 2022, and the >= 2 buckets fade — the signal, if real, is
"the gap has been tested once and held". Decade guard check with per-year signs running.

**Decade check (bar engine, guard, NQ economics):**

| config | trades | WR | gross | net | years net>0 | years beating random-skip |
|---|---|---|---|---|---|---|
| FVG + exactly 1 attempt | 19,601 | 48.0% | -289R | -1,097R | 0/11 | 8/11 (margins <= 34R) |
| FVG + <= 3 attempts | 43,239 | 48.1% | -587R | -2,285R | 0/11 | 9/11 |

Net/trade -0.056 (exactly 1) vs -0.052 (FVG alone): the three-month +25.2R does not survive.
WR 48.0% — the seventh variant today pinned within 48.0-48.3%. NOT promoted. The attempts
count is a fine descriptive feature (kept on every trade + candle flag) but not a gate.

## Z2 — the fill-candle target as a RANGE, not a bound (`same_bar_tp: frac`, v0.22.0)
Trader's question: does "guard" deny both SL and TP on the entry candle? No — SL always, TP
denied unless the candle opened through the entry. Tick truth on the 3 months (trader basics):
184 of 3,289 fill candles were ambiguous (TP in range, no open-through); **51% printed the TP
after the fill, 12% hit the SL on that candle, 38% ran on**. So guard is too harsh by about half
of ~6% of trades. Decade at 0/20/50/100% credit of the ambiguous TPs (NQ economics):

| config | credit | WR | gross | net | years net>0 |
|---|---|---|---|---|---|
| basics | 0% (guard) | 48.2% | -1,673R | -5,073R | 0/11 |
| basics | 20% | 48.3% | -1,426R | -4,822R | 0/11 |
| basics | **50% (measured)** | 48.6% | -1,022R | **-4,412R** | 0/11 |
| basics | 100% (allow) | 48.9% | -470R | -3,852R | 0/11 |
| FVG gate | 0% | 48.2% | -554R | -2,327R | 0/11 |
| FVG gate | 20% | 48.3% | -418R | -2,188R | 0/11 |
| FVG gate | **50% (measured)** | 48.6% | -175R | **-1,942R** | 1/11 (2026: +9R) |
| FVG gate | 100% | 49.0% | +208R | -1,552R | 1/11 (2026: +47R) |

The whole range is negative. Even the optimistic bound (every ambiguous TP credited) leaves the
FVG gate at -1,552R net with WR 49.0%; only 2026 is positive there. The fill-candle question
moves ~0.8-1.7 WR points and ~500-1,200R over a decade — real, and now shown honestly as a
range — but it does not change the sign of anything tested today.

## T8 — liquidity sweep (HTF swing = liquidity price; wick to it, close inside = sweep), v0.23.0
Trader's indicator. Gate: the setup candle is a liquidity sweep in its direction (lookback 0) or one
happened within the previous 3 / 10 candles; timeframes 5m and 15m; with and without the FVG gate.
Coverage is thin: in March 2026 only 162 of 7,220 short sweeps were 15m liquidity sweeps (2.2%).
Tick-resolved, trader basics (`reports/grid_sweep/liq_sweep_*.json`):

| FVG | tf | lookback | Sep 2022 | Mar 2026 | Jun 2026 | pooled (trades) | net/trade |
|---|---|---|---|---|---|---|---|
| off | 5m | 0 | -3.3 | -4.4 | -19.3 | -27.0 (839) | -0.032 |
| off | 5m | 3 | +36.7 | -12.1 | -30.8 | -6.2 (1,511) | -0.004 |
| off | 5m | 10 | +32.2 | -19.8 | -70.6 | -58.2 (1,987) | -0.029 |
| off | 15m | 0 | +5.1 | -3.5 | -24.1 | -22.5 (498) | -0.045 |
| off | 15m | 3 | +44.3 | -20.5 | -30.8 | -7.0 (839) | -0.008 |
| off | 15m | 10 | +19.7 | -23.3 | -70.6 | -74.2 (1,186) | -0.063 |
| on | 5m | 3 | +6.4 | -3.5 | +4.5 | +7.4 (88) | +0.084 |
| on | 5m | 10 | -0.9 | +6.9 | +4.4 | +10.4 (445) | +0.023 |
| on | 15m | 3 | +2.7 | -1.2 | +4.9 | +6.4 (33) | +0.194 |
| on | 15m | 10 | +2.9 | -4.5 | -8.1 | -9.7 (227) | -0.043 |
| on | any | 0 | ~0 | ~0 | -4.1 | 2-9 trades | — |

Alone it is a loss-reducer with WR 43-50% and negative in both 2026 months at every setting;
Sep 2022 likes the 3-candle lookback (+37/+44), the same month that liked every other filter.
Stacked on FVG the sample collapses (a sweep candle closes BELOW the level, an FVG setup closes
INSIDE a gap — rarely the same candle); the +10.4R cell is 445 trades / 3 months. Decade check
(50% fill-candle credit) of 5m/lb3 alone and 5m/lb10+FVG running.

**Decade check (bar engine, 50% fill-candle credit = the measured share, NQ economics):**

| config | trades | WR | gross | net | years net>0 | net/trade |
|---|---|---|---|---|---|---|
| basics | 85,088 | 48.6% | -1,022R | -4,412R | 0/11 | -0.052 |
| FVG gate | 44,886 | 48.6% | -175R | -1,942R | 1/11 | -0.043 |
| **liquidity sweep 5m, within 3 candles** | 43,401 | **49.5%** | **+413R** | -1,244R | 2/11 (2016 +13, 2022 +48) | -0.029 |
| liq sweep 5m within 10 + FVG | 16,229 | 49.1% | +148R | -507R | 1/11 (2026 +11) | -0.031 |

First gate with a clearly POSITIVE decade gross (+413R before costs) and the highest WR seen
today (49.5%). Still ~1,650R of friction on 43k trades -> -1,244R net, 2/11 years. Trade count
is the killer again: the gate leaves ~4,000 trades/yr at ~+0.01R gross each vs ~0.04R/trade
friction. NOT promoted; it is the strongest candidate for pairing with the friction levers
(min_r_pts / fewer trades) because it is the only selector whose gross sign is positive.

## T9 — EMA20, every side combination (v0.24.0), trader basics, tick-resolved
Trader (2026-09-05): "only enter when above EMA20 — not sure how it splits between long and short,
check all". Rule applies to the SETUP candle's close vs EMA20 of 1m closes.

| rule | Sep 2022 | Mar 2026 | Jun 2026 | pooled (trades) | net/trade | months better than no gate |
|---|---|---|---|---|---|---|
| no gate | -45.8 | +2.3 | -167.9 | -211.4 (3,289) | -0.064 | — |
| **both sides only ABOVE ema20** | **-34.2** | **+37.0** (WR 53.3) | **-38.4** | **-35.6 (2,291)** | **-0.016** | **3/3** |
| long only above, short any | -25.8 | +6.1 | -79.3 | -99.0 (2,832) | -0.035 | 3/3 |
| WITH trend (short below, long above) | -32.2 | -48.0 | -67.7 | -147.9 (2,030) | -0.073 | 2/3 |
| long only below, short any | -46.6 | -7.3 | -146.9 | -200.8 (3,346) | -0.060 | 1/3 |
| AGAINST trend (short above, long below) | -23.5 | -52.2 | -134.6 | -210.3 (3,302) | -0.064 | 2/3 |
| short only above, long any | -18.5 | -51.4 | -156.6 | -226.5 (3,242) | -0.070 | 2/3 |
| both sides only BELOW ema20 | -52.0 | -51.2 | -133.4 | -236.6 (2,350) | -0.101 | 0/3 |
| short only below, long any | -70.6 | -38.8 | -158.7 | -268.1 (2,870) | -0.093 | 0/3 |

"Both sides only above EMA20" is the FIRST filter in the program to improve ALL THREE months
(-46->-34, +2->+37, -168->-38) and the best pooled cell so far (-35.6R, -0.016/trade). It is not
a trend rule in the usual sense: longs become dip-buys in short-term up conditions (the setup
candle closes below the previous low yet above EMA20), and shorts remain pops above EMA20.
"Below EMA20" is bad for both sides (-237). Decade (50% credit) running for both-above,
long-only-above, and both-above + liquidity sweep 5m/3.

**Decade check of T9 (50% fill-candle credit):**

| config | trades | WR | gross | net | years net>0 | years beating random-skip |
|---|---|---|---|---|---|---|
| both sides only above EMA20 | 64,220 | 48.8% | -378R | -3,013R | 0/11 | 8/11 |
| long only above EMA20 | 76,466 | 48.6% | -722R | -3,757R | 0/11 | 8/11 |
| both above EMA20 + liquidity sweep 5m/3 | 25,577 | 48.7% | -132R | -1,167R | 0/11 | 6/11 |

Net/trade -0.047 vs -0.052 for the basics: a mild, consistent improvement (better than random in
8 of 11 years) but nowhere near a sign change; WR pinned at 48.6-48.8%. The 3-month "all three
months improved" was mostly June + March 2026 (2026 is the gate's best relative year on the
decade too, +38R vs random). NOT promoted. SMA20 variant requested — testing next.

## Y3 — the validation window is now the LAST 3 YEARS (Jun 2023 → May 2026), trader's request
Bar engine, 50% fill-candle credit (the measured share), NQ economics, trading years Jun→May:

| config | trades | WR | gross | net | 2023-24 | 2024-25 | 2025-26 | years net>0 |
|---|---|---|---|---|---|---|---|---|
| trader basics | 32,715 | 48.9% | -391R | -1,525R | -411 | -573 | -542 | 0/3 |
| FVG gate | 15,751 | **49.7%** | **+119R** | **-393R** | -40 | -242 | -111 | 0/3 |
| liquidity sweep 5m / 3 | 15,850 | 49.3% | -37R | -549R | -187 | -177 | -186 | 0/3 |
| EMA20 both above | 24,132 | 49.3% | -108R | -963R | -171 | -408 | -384 | 0/3 |
| SMA20 both above | 23,707 | 49.3% | -130R | -974R | -161 | -396 | -417 | 0/3 |
| EMA20 long above only | 29,157 | 49.2% | -171R | -1,177R | -183 | -501 | -493 | 0/3 |

On the recent regime the FVG gate is the best selector (gross positive, WR 49.7%, loss cut by
three quarters vs the basics) but every config is negative in every one of the three years.
EMA20 and SMA20 are interchangeable (within 11R over 24k trades). The moving-average rule's
"all three months improved" on the tick months does not carry to the 3-year window: 2024-25 and
2025-26 are its worst years relative to the FVG gate.

**T9b — SMA20 instead of EMA20, same nine cells, tick months:** identical shape. Both-above
-32.3R pooled (EMA -35.6), long-only-above -106.6 (EMA -99.0), both-below -200.1, short-only-
below -265.7. The average type is irrelevant (`reports/grid_sweep/sma20_rules_*.json`).

## Y3b — do the working gates work TOGETHER? (trader's question) — 3-year window, 50% credit
FVG gate × liquidity sweep 5m/3 × MA20 both-above (SMA per the trader; EMA shown for reference):

| config | trades | WR | gross | net | 2023-24 | 2024-25 | 2025-26 |
|---|---|---|---|---|---|---|---|
| FVG | 15,751 | 49.7% | +119 | -393 | -40 | -242 | -111 |
| FVG + SMA20 above | 10,292 | 49.5% | +57 | -279 | -4 | -209 | -66 |
| FVG + EMA20 above | 10,195 | 49.3% | +17 | -317 | -25 | -184 | -107 |
| liq + SMA20 above | 9,212 | 49.2% | -59 | -371 | -161 | -49 | -160 |
| FVG + liq | 1,239 | 48.9% | -8 | -47 | -28 | -3 | -15 |
| FVG + liq + SMA20 | 662 | 49.4% | +2 | -19 | -11 | +4 | -12 |
| FVG + liq + EMA20 | 663 | 48.4% | -11 | -33 | -12 | -9 | -11 |

Stacking never produces a positive year. FVG + SMA20 is the best config with a usable trade
count (-279R / 3 yrs, ~3,400 trades/yr) — it removes a third of the FVG trades and a quarter of
the loss, but net/trade is unchanged (-0.027 vs -0.025). FVG + liquidity sweep leaves ~400
trades/yr and is flat-to-negative; all three together is ~220 trades/yr, statistically empty.
Gates do not compound: each removes trades, none raises the per-trade odds past ~49.5%.

## T10 — "SMA20" as the 20-DAY line (trend_ma_tf_min=1440, v0.25.0) vs 20 one-minute closes
Trader asked whether SMA20 meant 20 candles or 20 days; the earlier runs were 20 one-minute
closes. Daily = closes of completed trading days (18:00→17:00 ET), fixed within the day.

**3-year window (Jun 2023 → May 2026), 50% credit:**

| config | trades | WR | gross | net | 23-24 | 24-25 | 25-26 |
|---|---|---|---|---|---|---|---|
| basics | 32,715 | 48.9% | -391 | -1,525 | -411 | -573 | -542 |
| 20-DAY SMA both above | 21,841 | 48.6% | -356 | -1,173 | -272 | -388 | -512 |
| 20-DAY SMA long above only | 31,460 | 48.9% | -360 | -1,448 | -420 | -519 | -508 |
| 20 × 1m SMA both above | 23,707 | 49.3% | -130 | -974 | -161 | -396 | -417 |
| FVG | 15,751 | 49.7% | +119 | -393 | -40 | -242 | -111 |
| **FVG + 20-DAY SMA both above** | 10,842 | **50.0%** | **+155** | **-224** | -35 | -143 | -45 |
| FVG + 20 × 1m SMA both above | 10,292 | 49.5% | +57 | -279 | -4 | -209 | -66 |

The 20-day line alone is a weaker filter than the 1-minute one (it just says "bull market"
and NQ was one). Stacked on the FVG gate it gives the best 3-year config of the program:
**-224R, WR 50.0%, gross +155R over 10,842 trades** — still negative in all three years,
still -0.021R/trade net. 2025-26 at -45R is the closest any year has come to zero.

**Tick months, gate combinations with the 1-minute SMA20 (`reports/grid_sweep/combo_sma_*.json`):**
FVG + SMA20 above +6.9R (874 trades; Jun +8.7 / Mar -11.2 / Sep +9.4), liq + SMA20 +5.4 (788),
FVG + liq +7.4 (88 trades), all three +3.2 (45 trades). Positive but tiny (+0.007..0.08R/trade
on ≤ 300 trades/month), and none of it survives the 3-year window above.

## T11 — 20-DAY SMA (main) + 20 × 1m SMA (second), both "above", v0.26.0 — 3-year window, by side
Trader's request. 50% fill-candle credit, NQ economics, Jun 2023 → May 2026.

| config | side | trades | WR | gross | net | /trade | 23-24 | 24-25 | 25-26 |
|---|---|---|---|---|---|---|---|---|---|
| FVG | all | 15,751 | 49.7 | +119 | -393 | -0.025 | -40 | -242 | -111 |
| FVG + 20d SMA | all | 10,842 | 50.0 | +155 | -224 | -0.021 | -35 | -143 | -45 |
| FVG + 20d SMA | long | 5,599 | 50.3 | +122 | -74 | -0.013 | -17 | -79 | **+21** |
| FVG + 20d SMA | short | 5,243 | 49.6 | +34 | -150 | -0.029 | -19 | -64 | -67 |
| **FVG + 20d SMA + 20×1m SMA** | all | 7,205 | 49.8 | +83 | **-168** | -0.023 | **+4** | -144 | -28 |
| FVG + 20d SMA + 20×1m SMA | **long** | 4,639 | **50.4** | **+114** | **-43** | **-0.009** | +9 | -92 | **+39** |
| FVG + 20d SMA + 20×1m SMA | short | 2,566 | 48.7 | -30 | -125 | -0.049 | -5 | -52 | -67 |
| 20d SMA alone | all | 21,841 | 48.6 | -356 | -1,173 | -0.054 | -272 | -388 | -512 |
| 20d + 20×1m SMA, no FVG | all | 16,112 | 48.7 | -246 | -862 | -0.054 | -144 | -291 | -428 |

The stack helps only on top of the FVG gate: FVG + both averages is the best full config so far
(-168R / 3 yrs, first year within noise of zero at +4R). Its LONG side is the best cell of the
program: 4,639 trades, WR 50.4%, gross +114, net -43R (-0.009/trade), with 2025-26 POSITIVE at
+39R and 2023-24 at +9R. The short side of the same config is the drag (-125R, WR 48.7%).
Without the FVG gate the two averages do nothing (-862R). Per-side reporting added to sweep_grid.

**T11 on the tick months** (`reports/grid_sweep/stack_sma20d_sma20m_*.json`): two of the three
purchased months (Sep 2022, Jun 2026) were mostly BELOW the 20-day line, so the stack leaves
247 trades in 3 months with the FVG gate (-3.0R; long +1.1 on 165, short -4.2 on 82) and 611
without it (-15.4R). Direction agrees with the 3-year window, sample too small to add anything.
The 3-year window is the reference for any 20-day rule.

## T12 — best stack + swing-count gate (>= X swing highs/lows in the 30 min before the setup), 3-year window, by side
On top of FVG + 20-day SMA above + 20×1m SMA above (T11). 50% credit.

| min swings (30 min) | side | trades | WR | gross | net | /trade | 23-24 | 24-25 | 25-26 |
|---|---|---|---|---|---|---|---|---|---|
| none (T11) | all | 7,205 | 49.8 | +83 | -168 | -0.023 | +4 | -144 | -28 |
| none (T11) | long | 4,639 | 50.4 | +114 | -43 | -0.009 | +9 | -92 | +39 |
| >= 1 | all | 4,451 | 48.9 | -27 | -185 | -0.042 | +5 | -50 | -140 |
| >= 1 | long | 1,506 | 49.5 | +2 | -50 | -0.033 | +1 | -2 | -48 |
| >= 2 | all | 3,147 | 49.1 | +2 | -108 | -0.034 | -14 | -7 | -87 |
| >= 2 | long | 603 | 49.6 | +5 | -15 | -0.025 | -8 | +20 | -27 |
| >= 3 | all | 2,204 | 49.0 | -2 | -80 | -0.036 | 0 | -26 | -53 |
| >= 3 | long | 255 | 50.6 | +5 | -3 | -0.012 | -2 | +5 | -7 |
| >= 3 | short | 1,949 | 48.7 | -7 | -77 | -0.039 | +1 | -32 | -46 |

The swing gate removes the LONG side almost entirely (4,639 -> 255 at X>=3: a long setup inside
a gap and above both averages rarely also closed below 3 swing lows) and leaves the losing
shorts; per-trade gets worse on both sides. Total net "improves" only because fewer trades are
taken. NOT helpful; T11 without the swing gate remains the best config, its long side the best cell.

**T12 on the tick months** (`reports/grid_sweep/stack_sw30_*.json`, 247 stack trades to start
with): X>=1 leaves 159 trades (-20.9R), X>=2 124 (-20.2), X>=3 86 (-15.4); longs 165 -> 57 -> 25 -> 9.
Same picture, no sample.

## T13 — SMA length sweep on the best stack (FVG + daily SMA above + 1m SMA above), 3-year window
Daily SMA {10, 20, 50, 100} × 1m SMA {off, 10, 20, 50}, both sides above, 50% credit, by side.

| daily | 1m | trades | WR | gross | net | /trade | long: n / WR / net / yrs>0 | short: n / net |
|---|---|---|---|---|---|---|---|---|
| **10** | **50** | 6,148 | 50.0 | +98 | **-118** | -0.019 | 3,819 / 50.2 / -46 / 2 | 2,329 / -72 |
| 10 | 20 | 6,512 | 49.8 | +74 | -153 | -0.023 | 4,193 / 50.2 / -55 / 2 | 2,319 / -98 |
| 20 | 50 | 6,726 | 49.8 | +75 | -161 | -0.024 | 4,183 / 50.3 / -46 / 1 | 2,543 / -115 |
| 20 | 20 | 7,206 | 49.8 | +84 | -167 | -0.023 | **4,640 / 50.5 / -42 / 2** | 2,566 / -125 |
| 10 | off | 9,798 | 50.0 | +154 | -189 | -0.019 | 5,072 / 50.2 / -70 / 1 | 4,726 / -119 |
| 20 | off | 10,842 | 50.0 | +155 | -224 | -0.021 | 5,599 / 50.3 / -74 / 1 | 5,243 / -150 |
| 50 | 50 | 7,100 | 49.5 | +32 | -216 | -0.030 | 4,422 / 50.0 / -79 / 1 | 2,678 / -136 |
| 50 / 100 | any | 7,100-12,709 | 48.5-49.8 | -130..+109 | -216..-410 | -0.025..-0.051 | -79..-175 | -136..-236 |
| any | 10 | 6,874-8,871 | 48.5-49.0 | -130..-46 | -288..-410 | -0.041..-0.051 | -135..-175 | -148..-236 |

Findings: (1) the 1m SMA10 is harmful everywhere (too noisy — it flags every 1m wobble);
(2) daily 50/100 are worse than 10/20 on every 1m setting (the shorter daily line adapts to the
2024-25 drawdown); (3) the long side is flat across daily 10-20 × 1m 20-50: -42..-55R, WR
50.2-50.5%, 2 of 3 years positive — the 20/20 cell (T11) stays the best long cell (-42R) and
10/50 the best full config (-118R). No cell is net-positive over 3 years on either side; the
short side is negative in all 16 cells. Length is not the lever.

## T14 — SMA20 on intermediate timeframes (30m / 1h / 4h / 12h), on FVG, ± 1m SMA20 — 3-year window
Candles session-aligned (18:00 ET). 50% credit. By side.

| tf | 1m SMA20 | all: n / WR / gross / net | LONG: n / WR / gross / net / yrs>0 | SHORT: n / net |
|---|---|---|---|---|---|
| **1h** | **on** | 6,191 / 50.1 / +110 / -98 | **3,993 / 51.1 / +150 / +22 / 2** (23-24 +13, 24-25 -35, 25-26 +43) | 2,198 / -120 |
| 1h | off | 9,053 / 49.8 / +113 / -195 | 4,747 / 50.9 / +168 / **+8** / 2 | 4,306 / -203 |
| 4h | on | 6,210 / 49.7 / +66 / -146 | 3,978 / 50.8 / +133 / **+3** / 2 | 2,232 / -149 |
| 4h | off | 9,317 / 49.4 / +27 / -294 | 4,799 / 50.4 / +123 / -40 / 2 | 4,518 / -254 |
| 12h | off | 9,801 / 50.2 / +187 / -154 | 5,082 / 50.5 / +134 / -43 / 2 | 4,719 / -111 |
| 12h | on | 6,517 / 49.8 / +72 / -154 | 4,209 / 50.2 / +91 / -51 / 2 | 2,308 / -103 |
| 30m | on | 6,397 / 50.0 / +90 / -122 | 4,158 / 50.3 / +86 / -48 / 2 | 2,239 / -74 |
| 30m | off | 9,162 / 49.3 / +8 / -303 | 4,917 / 49.9 / +72 / -92 / 0 | 4,245 / -211 |
| (1d, on — T11) | | 7,206 / 49.8 / +84 / -167 | 4,640 / 50.5 / +115 / -42 / 2 | 2,566 / -125 |

**First net-positive cells over the 3-year window**, all LONG-only: FVG + 1h SMA20 above + 1m
SMA20 above = **+22R on 3,993 trades (WR 51.1%, +0.005R/trade, 2 of 3 years positive)**; 1h alone
+8R; 4h + 1m +3R. The short side is negative in every cell (-74..-254). The 1h line is the sweet
spot between the noisy 30m and the slow daily. Caveats before anyone believes it: +0.005R/trade
is ~1 tick of NQ per trade; it is one long cell out of ~50 examined; the 3-year window is where
every parameter was chosen. Out-of-sample (Jun 2020 → May 2023) and tick-month checks running.

**T14 out-of-sample (Jun 2020 → May 2023, same configs, 50% credit):**

| config | side | trades | WR | gross | net | 20-21 | 21-22 | 22-23 |
|---|---|---|---|---|---|---|---|---|
| FVG + 1h SMA20 + 1m SMA20 | long | 3,751 | 49.1% | +6 | **-126** | -71 | -21 | -33 |
| FVG + 1h SMA20 + 1m SMA20 | short | 2,115 | 49.0% | +2 | -80 | -48 | -13 | -19 |
| FVG + 1h SMA20 | long | 4,528 | 49.1% | -5 | -171 | -65 | -54 | -52 |
| FVG + 4h SMA20 + 1m SMA20 | long | 3,619 | 49.2% | +19 | -113 | -53 | -22 | -38 |

The +22R long cell is **-126R out of sample, negative in all three earlier years, WR 49.1%**.
It was in-sample selection on the 3-year window (2023-26 was a strong bull tape for NQ). Every
"first positive cell" of the last two days has now failed its holdout the same way. CLOSED.

Housekeeping: reports persisted between commits 02316a7 and e9f7e68 (2026-09-05/06) are stamped
v0.23.0 — the version constant was not bumped (RULE 1 failure, fixed in 0.26.2); hashes are right.

**T14 tick months (exact execution, `reports/grid_sweep/tf_stack_*.json`):** FVG + 1h SMA20 + 1m
SMA20 pooled -4.6R on 474 trades (long +4.3 on 315: Jun +3.3 / Mar -15.5 / Sep +16.5; short -8.9);
4h variant +0.1 on 362. Roughly 100-190 trades a month — flat, no information either way.

## T15 — second-gate sweep on FVG + 1h SMA20: SMA {5,10,20} on {1m,5m,10m} candles, in-sample AND holdout
in = Jun 2023 → May 2026, oos = Jun 2020 → May 2023, 50% credit. LONG side (the only side that ever
got near zero):

| 2nd gate | in: n / WR / net | oos: n / WR / net |
|---|---|---|
| 1m SMA20 | 3,993 / 51.1 / **+22** | 3,751 / 49.1 / -126 |
| 5m SMA5 | 3,944 / 51.0 / +17 | 3,722 / 49.3 / -110 |
| 5m SMA10 | 3,707 / 50.8 / +2 | 3,493 / 49.3 / -104 |
| 10m SMA5 | 3,708 / 50.8 / -2 | 3,473 / 49.5 / -91 |
| 10m SMA20 | 3,567 / 50.7 / -4 | 3,292 / 49.9 / **-67** (best oos) |
| 1m SMA10 | 3,648 / 50.4 / -32 | 3,421 / 49.5 / -89 |
| 5m SMA20 | 3,580 / 50.3 / -45 | 3,275 / 49.0 / -118 |
| 10m SMA10 | 3,577 / 50.1 / -52 | 3,280 / 49.0 / -121 |
| 1m SMA5 | 1,783 / 49.1 / -69 | 1,547 / 49.7 / -45 |

ALL sides: in -80..-283, oos -106..-233, every cell negative in both. SHORT: in -97..-214, oos
-9..-158, every cell negative in both. The in-sample ranking of the second gate does not survive
the holdout (rank correlation ~0); the holdout WR is 49.0-49.9% for every long cell — the same
coin as everything else. The second gate is not the lever either. CLOSED.

## T16 — the SETUP-CANDLE definition: expansion close vs ICT liquidity sweep (`sweep_mode`, v0.27.0)
Trader's observation (2026-09-11): "close above the previous high is a TRENDING sign, not
reversion — the reversion candle is one whose HIGH takes the previous high while its CLOSE comes
back below." Implemented as a config lever, four readings of "closes below the previous candle"
(all mirror for longs; a SHORT always needs `high > prev.high` first):

| mode | short rule | fires on N of all 1m candles |
|---|---|---|
| `close` (incumbent) | `close > prev.high` (no wick condition) | 48.0% |
| `reject_high` | `close < prev.high` — back inside the prior range | 37.3% |
| `reject_close` | `close < prev.close` | 23.9% |
| `reject_low` | `close < prev.low` — full bearish engulf | 5.2% |
| `reject_body` | `close < own open` — the sweep candle is bearish | 25.1% |

Everything downstream is untouched: line = the setup candle's far extreme, trigger = a close
through it, entry = retest of the line, stop = swing_entry 12 ticks, TP 1R. So `reject_*` is the
canonical ICT sequence — raid the prior high, close rejected back, break the sweep candle's low
(MSS), sell the retrace — while `close` is the same entry mechanism fed by expansion candles.
The populations are near-disjoint (a short close CANNOT be both > and < prev.high).

**Three independent 3-year windows, 9 years of NQ, 50% fill-bar credit, net R per trade:**

| config | mode | 2017-20 | 2020-23 | 2023-26 | WR range |
|---|---|---|---|---|---|
| basics | close | -0.056 | -0.055 | **-0.047** | 49.1-49.7 |
| basics | reject_high | -0.059 | -0.050 | -0.053 | 49.1-49.5 |
| basics | reject_close | -0.060 | **-0.042** | -0.048 | 49.2-49.7 |
| basics | reject_low | **-0.040** | **-0.025** | -0.045 | 49.3-50.4 |
| basics | reject_body | -0.055 | -0.047 | -0.049 | 49.3-49.7 |
| FVG | close | -0.045 | -0.051 | **-0.025** | 49.2-50.4 |
| FVG | reject_low | -0.047 | **-0.015** | -0.062 | 48.5-51.0 |
| FVG+1h+1m | close | **-0.032** | -0.034 | **-0.019** | 50.1-50.9 |
| FVG+1h+1m | reject_high | -0.062 | **-0.013** | -0.037 | 49.7-51.4 |
| FVG+1h+1m | reject_close | -0.049 | -0.043 | -0.023 | 49.8-50.7 |
| FVG+1h+1m | reject_low | -0.100 | -0.014 | -0.054 | 47.8-51.2 |
| FVG+1h+1m | reject_body | -0.050 | -0.040 | -0.035 | 50.1-50.4 |

**All 45 cells (3 configs x 5 modes x 3 windows) are net-negative.** Two cross zero — the SHORT
side of FVG+1h+1m at `reject_high` (+12.3R) and `reject_low` (+3.1R) — both only in 2020-23, and
both are the WORST short cells of the 2017-20 window (-189R, -121R). Win rate stays 47.8-51.4%
in every cell: the setup definition does not move the per-trade odds.

**GROSS R per trade (the raw edge; friction is ~0.034 R/trade):**

| config | mode | 17-20 | 20-23 | 23-26 |
|---|---|---|---|---|
| **FVG+1h+1m** | **close** | **+0.018** | **+0.002** | **+0.015** |
| FVG+1h+1m | reject_high | -0.007 | +0.027 | -0.000 |
| FVG+1h+1m | reject_close | +0.006 | -0.004 | +0.013 |
| FVG+1h+1m | reject_low | -0.044 | +0.022 | -0.020 |
| FVG+1h+1m | reject_body | +0.006 | +0.001 | +0.002 |
| FVG | reject_low | +0.004 | +0.020 | -0.030 |
| basics | reject_low | +0.007 | +0.008 | -0.014 |

Every `reject_*` mode CHANGES SIGN between windows; whichever one looks best in a window is
negative in another. The incumbent `close` on the best stack is the only cell with a positive
gross edge in all three windows — and at +0.012 R/trade on average it is still ~1/3 of the
friction it has to cover. The trader's definition does not raise the gross edge; it reshuffles
which coin-flips get taken.

**Fill-credit bound (FVG+1h+1m, 0% / 50% / 100% same-bar TP credit, both windows):** the ranking
is identical at every credit level, so the 50% convention is not doing the work; and at the
optimistic 100% bound — which the purchased tick data says overstates reality — every mode is
still negative in both windows (best: reject_high -9.3R over 2020-23, -0.002/trade).

One real observation the trader is right about: because the old rule looks only at the close, a
candle that takes the prior high and closes below the prior LOW is labelled a LONG setup (it is
a down-close, so the old rule expects an up-reversion off its high). Under `reject_low` the same
candle is a SHORT. It is internally consistent either way — the old rule names the direction the
candle MOVED and trades the break of its far extreme — and the data says neither labelling has
an edge. Artifacts: `reports/grid_sweep/T16_sweep_mode{,_old}.json`. **CLOSED.**

NOT tested (a different strategy, not this one): entering AT the rejection candle — at its close
or at 50% of its range — instead of waiting for the break of its far extreme and a retest. Every
T-result above shares the same trigger+retest entry; only the qualifying candle changed.

## T16b — does the reversion setup candle pay when paired with a gate it was never tested against?
T16 ran the five setup definitions on basics / FVG / FVG+1h SMA20+1m SMA20. T16b adds every other
gate that ever showed anything: FVG + 20-day SMA (T10), FVG + 20-day + 1m SMA (T11), FVG +
liquidity sweep 5m/3 (Y3b), FVG + swing-count >=2 in 30 min (T12), liquidity sweep + 1m SMA20.
6 configs x 5 definitions x the same 3 windows = 90 cells, 50% credit, NQ economics.

**Net R/trade — 2 of 30 config x definition cells are positive in ANY window, 0 in more than one:**

| config | definition | 17-20 | 20-23 | 23-26 | windows > 0 |
|---|---|---|---|---|---|
| FVG + liq5m | close | -0.035 | **+0.015** | -0.038 | 1/3 |
| FVG + swing>=2 | reject_low | -0.049 | **+0.003** | -0.071 | 1/3 |
| FVG + liq5m | reject_low | -0.021 | -0.016 | -0.035 | 0/3 |
| FVG + 20d + 1m | reject_close | -0.039 | -0.042 | -0.044 | 0/3 |
| FVG + 20d + 1m | close | -0.043 | -0.051 | -0.023 | 0/3 |
| (the other 25 cells) | | -0.084..-0.037 | -0.058..-0.001 | -0.071..-0.022 | 0/3 |

**Gross R/trade — no cell is positive in all three windows.** The best are `FVG + reject_close`
(+0.0050 / -0.0014 / +0.0006) and `FVG + liq5m + reject_low` (+0.029 / +0.017 / -0.004), i.e. two
windows positive and one negative, at a size that never covers the ~0.034 R/trade friction. The
single biggest gross number in the matrix, `FVG + liq5m + close` at +0.0477 in 2020-23, is
-0.0172 and -0.0067 in the other two — the same window-shopping the whole T-series keeps finding.

Gates do not rescue the reversion definition, and the reversion definition does not rescue the
gates: every pairing lands in the same -0.02..-0.07 R/trade band with a 48.6-51.6% win rate.
Artifact: `reports/grid_sweep/T16b_sweep_mode_x_gates.json`. **CLOSED.**

## T17 — enter AT the rejection candle instead of break-of-extreme + retest (`entry_mode`, v0.28.0)
Every T-result before this shared ONE mechanism: the setup candle's far extreme must be broken by
a close, and the entry is a retest of that extreme. Only the qualifying candle ever changed. T17
removes the shared step (the untested idea flagged at the end of T16):

  `break_retest` (incumbent) | `sweep_close` = market entry at the OPEN of the bar after the
  rejection candle | `sweep_mid` = resting limit at 50% of the rejection candle's range (ICT
  equilibrium of the raid leg)

3 configs x 3 entry modes x 5 setup definitions x 3 windows x 2 stop rules (the trader's swing
stop; 1pt beyond the rejection candle's own raid wick) = 270 cells, 50% credit.

**`sweep_close` is dead on arrival** — 0 of 30 cells positive-gross in all three windows, and the
expansion-candle version is a catastrophe (`close` + sweep_close = -0.23..-0.36 net R/trade: it
is a market buy at the top of the move that just ran).

**`sweep_mid` on the ENGULF definition was the first sign-stable gross edge of the program:**

| stop | config | window | trades | WR | avgR | gross $/t | cost $/t | net $/t |
|---|---|---|---|---|---|---|---|---|
| wick 1pt | basics | 17-20 | 20,963 | 51.7 | 2.73 | +1.85 | 6.69 | -4.84 |
| wick 1pt | basics | 20-23 | 27,409 | **52.3** | 4.19 | +3.82 | 6.59 | -2.77 |
| wick 1pt | basics | 23-26 | 29,139 | **52.2** | 4.91 | +4.41 | 7.02 | -2.61 |
| swing 12t | basics | 17-20 | 13,207 | 51.0 | 6.34 | +2.36 | 6.67 | -4.31 |
| swing 12t | basics | 20-23 | 20,254 | 50.9 | 8.46 | +2.94 | 6.87 | -3.92 |
| swing 12t | basics | 23-26 | 22,162 | 50.9 | 9.52 | +3.18 | 7.28 | -4.10 |

Positive gross in 3/3 windows in BOTH stop regimes, win rate 50.9-52.3% (the ledger's ceiling had
been ~51%), on 20-29k trades a window. The FVG-gated version is the same shape.

## T17b — is there a stop width where that edge covers the friction? (no) — and the credit trap
Stop width swept 0.5pt -> 16pt beyond the raid wick, plus two swing widths, all three windows
(`reports/grid_sweep/T17b_stop_width.json`). Gross $/trade DECREASES monotonically as the stop
widens (23-26: +5.51 at 0.5pt -> +0.53 at 4pt -> -0.31 at 8pt) while cost only falls from $7.55
to $5.76. The edge is a fixed, small number of POINTS that does not scale with R, so no width
closes the gap — the tightest stop has the best edge and the worst cost ratio.

Then the bound that mattered. This config's R is 2-5 points, so its 1R target sits INSIDE the
fill minute constantly, and the fill-bar TP convention is doing the work:

| 23-26, 1pt stop | WR | gross R |
|---|---|---|
| 0% fill-bar credit | 47.3 | -3,693 |
| 50% (the convention) | 52.2 | +1,311 |
| 100% credit | 57.1 | +2,186 |

A $19-per-trade swing between the bounds. Unjudgeable on 1m bars — exactly the C1-trailing rule.

## T18 — TICK-EXACT verdict on the engulf + 50%-retrace entry (v0.28.2): the edge was the convention
`sweep_mode` and `entry_mode` now reach `HybridTickEngine` (they did not before, so no tick check
was possible). All three purchased months, basics, 1pt stop, ~900 trades each:

| month | bar 0% | bar 50% (convention) | bar 100% | TICK-EXACT | implied credit |
|---|---|---|---|---|---|
| Sep 2022 | 48.4% / -24.2 | 53.1% / +47.8 | 58.7% / +134.8 | **49.8% / -3.2** | 13% |
| Mar 2026 | 47.6% / -45.5 | 53.1% / +57.5 | 59.2% / +172.5 | **49.9% / -2.5** | 20% |
| Jun 2026 | 47.4% / -49.7 | 54.8% / +96.3 | 59.9% / +197.4 | **49.4% / -12.6** | 15% |

Pooled tick truth: **2,676 trades, gross -18.3R (-0.007 R/trade), WR 49.7%** — the same coin as
every other cell in the program, and net -145R after costs. Stop widths 0.5/1/2/4pt all land in
the same place (gross -30..+5R per month). The 52.2% win rate was manufactured by crediting half
the ambiguous fill-bar TPs. **CLOSED.**

**METHOD LAW (new, important):** the `same_bar_tp_frac = 0.5` convention was calibrated on tick
data for a config whose R was ~10-15 points (v0.22.0: 51% of ambiguous cases). It is NOT a
constant — the true share falls with R, because a nearer target is likelier to have printed
BEFORE the fill. Measured here at 13-20% for R = 2-5 points. **Any config whose R is materially
smaller than the config the constant was calibrated on must be judged on ticks, not bars.** A
small-R config scored at 50% credit will always look like it found the edge everything else missed.

## T19 — the trader's rules re-confirmed in person 2026-09-23, TICK-EXACT on the 3 purchased months
Session rule: tick months only (Sep 2022, Mar 2026, Jun 2026), no 9-year runs until the logic is
settled. `config/trader_ict_reject.yaml` + `scripts/tick_months.py`. Setup decisions are still made
on COMPLETED 1m candles — the tick stream only resolves WHEN in the minute the resting limit filled
and whether the stop or the target printed first.

**Rule 1 confirmed: `high > previous high` AND `close < previous high`** (one reference level, used
twice) = `sweep_mode: reject_high`, already coded exactly. Body direction irrelevant, as he said.

**Rule 2 was the open question — and the literal wording LOSES.** Four readings of "tests the FVG
but does not break it", everything else identical (swing_entry +3pt, break/retest, 1R):

| reading of rule 2 | trades | WR | gross R | net R |
|---|---|---|---|---|
| **close INSIDE the gap** (`fvg_mode: close_in`, the old gate) | 1,015 | **52.1** | **+42.7** | **+17.8** |
| close inside AND wick did not pass the far edge | 325 | 53.3 | +21.3 | +13.5 |
| wick in, WICK did not pass the far edge | 1,647 | 47.7 | -75.3 | -116.1 |
| wick in, CLOSE did not pass the far edge (`fvg_mode: test`, the literal wording) | 2,549 | 48.2 | -90.3 | -152.7 |
| no FVG gate at all | 4,014 | 47.3 | -214.3 | -318.2 |

Widening the gate from "close inside" to "wicked into" triples the population and the extra 1,534
trades are worth -133R gross. The CLOSE sitting inside the gap is what does the selecting. Note the
structural reason this was never obvious: a `reject_high` candle must close BELOW the previous
candle's high, so it can only ALSO close inside a gap above when price had already rallied into
that gap on an earlier candle — the qualifying picture is price already mitigating the gap and
sweeping a local high from inside it.

**Rule 1 does help, holding the gate fixed (`close_in`, +3pt, tick-exact, pooled):**

| setup definition | trades | WR | gross R | net R |
|---|---|---|---|---|
| `reject_high` (trader, 2026-09-23) | 1,015 | 52.1 | +42.7 | +17.8 |
| `close` (the old expansion rule) | 1,385 | 50.1 | +3.4 | -28.4 |

**Rule 6 — the stop buffer beyond the swing has an interior optimum** (`reject_high` + `close_in`):

| buffer | 0pt | 1pt | 2pt | **3pt (trader)** | **5pt** | 8pt | 12pt | 20pt |
|---|---|---|---|---|---|---|---|---|
| pooled net R | -54.5 | -19.6 | +0.4 | **+17.8** | **+58.4** | +34.8 | +3.8 | +19.2 |
| pooled WR | 49.7 | 50.8 | 51.4 | 52.1 | 54.0 | 52.7 | 50.8 | 51.9 |

Not a timeout artifact: flats stay at 4-8 of ~1,000 trades across the whole sweep, and wins hold at
526-538 while losses fall 540 -> 448. Too tight = noise stop-outs; too wide = the 1R target is out
of reach. The 2-8pt band is positive; 3pt sits on the rising side, 5pt is the sample peak.
**+5pt is positive in ALL THREE months** (Sep +6.5, Mar +11.3, Jun +40.6; WR 52.4 / 52.6 / 56.9),
where +3pt is carried by June alone (-4.0 / -8.7 / +30.5).

**What this is and is not.** ~1,000 trades, 3 months, tick-exact — so unlike T17 it is NOT a
fill-convention artifact. At +5pt it is ~2 sigma from zero (net +0.060 R/trade, SE ~0.031). But the
buffer is a free parameter chosen on this sample, and **this exact config at +3pt was already run
over 9 years on bars in T16 (`fvg | reject_high`) and was NEGATIVE in all three windows**
(-0.054 / -0.031 / -0.046 R/trade). Either the 3 months are a friendly slice, or the T16 gate was
mis-specified in some other way. The 9-year re-run at `close_in` x the 2-8pt buffer band is the
test that settles it — deliberately deferred until the rule set is frozen with the trader.

Artifacts: `reports/grid_sweep/S1{,b,c,d}_*_tick.json`.

**Still unconfirmed with the trader (both change the trade population a lot):**
1. "Break the line" = a candle CLOSING through it (what we implement), not a wick through it.
2. The stop buffer: is 3 points fixed, or does he adapt it?

## T20 — the best tick-month config over ALL of 2026 (to Jul 21), same-bar TPs NOT counted
Config: `config/trader_ict_reject.yaml` + `swing_stop_ticks: 20` (5pt beyond the swing) +
`same_bar_tp: "defer"`. Bars stitched from NQ_1m_10yr (to 2026-05-31) + NQ_1m_oos (to 2026-07-21),
10,560 overlapping timestamps agreeing bar-for-bar, 194,612 bars, no duplicate stamps.

| fill-bar TP rule | trades | WR | gross R | net R | maxDD | net R/trade |
|---|---|---|---|---|---|---|
| **defer (never credit a TP on the entry candle)** | **2,173** | **50.30** | **+13.4** | **-29.0** | 57.3 | **-0.013** |
| allow (credit them all) | 2,178 | 52.02 | +87.2 | +45.6 | 38.6 | +0.021 |

**Which bound is right is not a matter of opinion here — we own tick data for two of these months:**

| month | TICK-EXACT | bar "defer" | bar "allow" |
|---|---|---|---|
| Mar 2026 | +11.3 | **+12.2** | +22.3 |
| Jun 2026 | +40.6 | **+42.6** | +56.7 |

Tick truth sits ON the defer bound (within 1.5R twice) and nowhere near allow. At this config's
avg_r_pts = 17.0 the honest year is **-29.0R**, not +45.6R. (Contrast T18, where at R = 2-5pt the
true credit share was 13-20% — the share is a function of R and here it is ~0.)

**By month (defer):** Jan -6.5, Feb -4.3, Mar +12.2, Apr -17.9, May -8.5, **Jun +42.6**,
**Jul -46.5** (partial, to Jul 21). Positive in 2 of 7. June and July cancel almost exactly.
**By side (defer):** long 1,042 trades / 51.3% / **+6.7R**; short 1,131 / 49.4% / **-35.6R**.

**Why the 3 tick months looked good: two of them ARE the good months.** Mar (+12) and Jun (+43)
are the best of 2026; Apr (-18) and Jul (-46) were never in the tick sample. T19's +58.4R pooled
was month selection, not an edge — the same failure as T14/T15, caught one window earlier this time
because the year was cheap to run. The 5pt buffer was also chosen on those same three months.

Caveats: the run starts cold at 2026-01-01 (no warm-up; January is the exposed month) and July is
3 weeks. Neither changes the sign. Artifacts: `reports/grid_sweep/S2_year2026_5pt_defer.{json,txt}`.

## T21 — the short's gap and the long's gap are DIFFERENT gaps (`fvg_side_mode`, v0.30.0)
Trader, 2026-09-23: "FVG should be kept for long and short, each one is a different GAP... when we
check if the setup closed inside a gap it must be a gap from the right side per the setup."
This REVERSES his 2026-09-02 answer that the gap counts regardless of the direction it formed in.

**The defect.** The engine held ONE slot, `last_fvg`, for the most recently formed gap of EITHER
direction, and a setup of either side was judged against it. So (a) a new bullish gap silently
erased a live bearish one, and (b) a SHORT could be gated on a bullish gap sitting BELOW price —
meaningless for a short. Now `fvg_down` (zone above price) and `fvg_up` (zone below) are tracked,
broken and attempt-counted independently, and `fvg_side_mode: "directional"` judges a short only
against the down gap, a long only against the up gap. Default stays `"any"`.

**Tick-exact, all 3 purchased months, pooled:**

| stop | mode | trades | WR | gross R | net R | maxDD | long net | short net |
|---|---|---|---|---|---|---|---|---|
| on the swing | any | 1,077 | 49.7 | -7.2 | -54.5 | 81.0 | -37.8 | -16.7 |
| on the swing | **directional** | 814 | 50.7 | +12.0 | **-28.9** | 67.1 | -9.6 | -19.3 |
| +3pt | any | 1,015 | 52.1 | +42.7 | +17.8 | 43.3 | +26.2 | **-8.4** |
| +3pt | **directional** | 761 | 53.9 | +59.0 | **+39.5** | **25.1** | +24.5 | **+15.0** |
| +5pt | any | 982 | 54.0 | +77.5 | **+58.4** | 23.3 | +53.9 | +4.5 |
| +5pt | **directional** | 741 | 54.3 | +63.3 | +48.2 | **18.2** | +30.5 | +17.6 |

It removes ~25% of trades. Net R improves at the 0pt and 3pt stops (+25.6R and +21.7R) and gives
back 10.2R at 5pt; **drawdown improves at every stop setting** (81->67, 43->25, 23->18).

**The mechanism check is the reason to believe this one.** The defect was specifically that shorts
could be gated on a bullish gap. The SHORT side is exactly where the fix lands: -8.4 -> +15.0R at
3pt and +4.5 -> +17.6R at 5pt, while the long side is flat-to-worse (+26.2 -> +24.5, +53.9 ->
+30.5). Shorts had been the drag in every configuration this program has measured since T11; under
directional gaps they are positive for the first time. The improvement appears where the mechanism
predicts it, not spread evenly — that is what separates a fix from a fitted parameter.

**Per month at +3pt directional:** Sep 2022 +12.0 (any: -4.0), Mar 2026 -1.2 (any: -8.7), Jun 2026
+28.8 (any: +30.5) — positive in 2 of 3 where `any` was positive in 1 of 3. At +5pt directional all
three months are positive (+12.6 / +8.2 / +27.4), as they are under `any`.

**Caveats.** Still 3 months and ~760 trades. T20 showed two of these months are the two best of
2026, so the LEVELS are optimistic; the any-vs-directional DELTA is like-for-like on identical data
and is the trustworthy part. Promoted into `config/trader_ict_reject{,_sl0}.yaml`.
Artifact: `reports/grid_sweep/S4_fvg_directional.json`.

## T22 — setup-candle wick vs the nearest prior swing's wick (`setup_wick_rule`, v0.31.0)
Trader, 2026-09-23: *"the wick of the setup candle needs to always be longer than the wick of the
nearest previous swing high/low (depends on side of the setup)."* Screened in a worktree, then
ported to main and re-verified there (numbers below reproduce exactly in both).

"Longer" is ambiguous, so both readings were built: **`longer`** = wick LENGTH (short:
`high - max(open, close)` strictly greater than that swing candle's own upper wick) — the trader's
own wording; **`beyond`** = price LEVEL (the setup high sits above the swing high, i.e. it raided
that swing). Pivot = the same definition `_swing_stop` / `entry_stop` use; causality enforced by
capping the pivot centre at setup-2, whose confirming right neighbour is the last completed bar
before the setup candle.

**Tick-exact, 3 purchased months, ON TOP of v0.30.0 directional gaps, pooled:**

| stop | gate | trades | WR | gross R | net R | **gross R/trade** | maxDD |
|---|---|---|---|---|---|---|---|
| on swing | off | 814 | 50.7 | +12.0 | -28.9 | +0.015 | 67.1 |
| on swing | **longer** | 450 | 53.0 | +27.0 | **+7.3** | **+0.060** | 17.4 |
| on swing | beyond | 345 | 52.2 | +15.0 | -2.3 | +0.044 | 25.9 |
| +3pt | off | 761 | 53.9 | +59.0 | +39.5 | +0.078 | 25.1 |
| +3pt | **longer** | 430 | 56.9 | +59.0 | **+48.9** | **+0.137** | **9.7** |
| +3pt | beyond | 338 | 55.6 | +38.0 | +29.3 | +0.112 | 15.1 |
| +5pt | off | 741 | 54.3 | +63.3 | +48.2 | +0.085 | 18.2 |
| +5pt | **longer** | 425 | 57.3 | +62.0 | **+54.0** | **+0.146** | **8.8** |
| +5pt | beyond | 333 | 55.3 | +35.0 | +28.2 | +0.105 | 9.0 |

`longer` beats OFF on net R at all three stops and on gross-R-per-trade by **1.7-1.8x**, on ~44%
fewer trades. At +3pt it earns OFF's ENTIRE gross R (+59.0 both) from 430 trades instead of 761.
**Drawdown roughly halves at every stop** (25.1 -> 9.7, 18.2 -> 8.8). Both sides improve. It is
positive in all three months at +3pt (+11.4 / +14.9 / +22.7) and +5pt (+14.5 / +16.4 / +23.0), and
its largest contribution is Mar 2026 — the month OFF cannot make work at +3pt (-1.2 -> +14.9).
Coverage: removes 53.5% of candidate sweeps; `no_swing` fired 0 times (a confirmed prior swing
exists for every candle on 1m NQ, max observed gap 33 bars over 60k bars).

**⚠️ STABILITY CAUTION — the two readings SWAPPED RANK when the base changed.** On the pre-v0.30.0
single-slot "any-direction" gaps the ranking was the other way round:

| | old "any" base | directional base |
|---|---|---|
| `longer` at +3pt vs OFF | +0.2 vs +17.8 (**worse**) | +48.9 vs +39.5 (**better**) |
| `beyond` at +3pt vs OFF | +21.7 vs +17.8 (**better**) | +29.3 vs +39.5 (**worse**) |

Part of this is explicable: `beyond`'s old edge was standing in for the directional fix and
evaporates once that fix is in properly. But a gate whose ranking inverts under one base-config
change is not demonstrably stable, and this program has been burned by exactly that shape before
(T13/T14/T15, A1).

**NOT YET TESTED and decisive:** the full 2026 year on bars with `same_bar_tp: "defer"`, OFF vs
`longer`, the same run that caught T19's month-selection (T20). The 3 tick months contain Mar and
Jun 2026 — two of 2026's best — so these LEVELS are optimistic; the OFF-vs-longer DELTA on
identical data is the trustworthy part. `setup_wick_rule` defaults OFF; not promoted into any
config pending that run. Artifacts: `reports/grid_sweep/S5_wick_gate_verify.json` (main),
`S3_swing_wick_gate.json` / `S3b_swing_wick_gate_directional.json` (worktree).

## T23 — the year check on BOTH 2026-09-23 changes: real improvements, still net-negative
The test T19->T20 taught us to run: full 2026 (Jan 1 -> Jul 21, 194,612 bars), same-candle TPs
NEVER credited (`same_bar_tp: "defer"` — the bound tick data put truth on for a ~15-17pt-R config).
4 combinations x 2 stop settings. Cell 5 reproduces T20 exactly (2,173 trades, -29.0R), so the
harness is verified against the earlier independent run.

| # | FVG | wick gate | stop | trades | WR | gross R | net R | maxDD | **gross R/trade** |
|---|---|---|---|---|---|---|---|---|---|
| 1 | any | off | +3pt | 2,253 | 49.2 | -35.3 | -89.6 | 91.5 | -0.016 |
| 2 | directional | off | +3pt | 1,667 | 49.1 | -28.1 | -70.4 | 98.9 | -0.017 |
| 3 | any | longer | +3pt | 1,370 | 48.8 | -33.0 | -64.8 | 65.8 | -0.024 |
| **4** | **directional** | **longer** | **+3pt** | **960** | **50.2** | **+3.6** | **-18.9** | **45.9** | **+0.004** |
| 5 | any | off | +5pt | 2,173 | 50.3 | +13.3 | -29.0 | 57.3 | +0.006 |
| 6 | directional | off | +5pt | 1,632 | 49.9 | -2.1 | -35.5 | 51.9 | -0.001 |
| 7 | any | longer | +5pt | 1,340 | 48.5 | -41.1 | -66.8 | 73.5 | -0.031 |
| 8 | directional | longer | +5pt | 944 | 49.8 | -2.5 | -20.8 | 38.3 | -0.003 |

**All eight cells are net-negative over 2026.** The 3-month tick figures (+39.5R and +48.9R) do not
survive the year — the same collapse as T19 -> T20, and for the same reason: Mar and Jun are two of
2026's best months and April/July are not in the tick sample.

**Neither change works alone on the year; only the pair does.** Directional gaps alone: -89.6 ->
-70.4 at +3pt (net better only because it takes 26% fewer trades — per-trade is unchanged at
-0.017) and -29.0 -> -35.5 at +5pt (worse). The wick gate alone on the old gaps: -29.0 -> -66.8 at
+5pt (much worse). Together (#4) they give the best cell the program has produced on a full year:
**-18.9R, the only cell with POSITIVE gross R (+3.6), drawdown 45.9 vs T20's 57.3.**

That "only in combination" shape is itself a caution — a two-part interaction selected on three
months is exactly the structure that has failed here before. Against it: the pairing has a
mechanism (the gate compares the setup wick to a swing; the directional fix stops shorts being
judged against a gap on the wrong side — both sharpen WHICH sweep counts), and #8 shows the same
pairing effect at the other stop setting (-35.5 -> -20.8).

**Why it still loses:** gross edge in #4 is +0.004 R/trade against ~0.023 R/trade of friction — it
needs roughly six times more edge to clear costs. Per month #4 is positive in 2 of 7
(Jan -34.3, Feb -1.9, Mar +12.7, Apr -2.0, May -14.0, Jun +23.7, Jul -3.0, partial).

Status: `fvg_side_mode: directional` stays in the trader configs (it is a correctness fix, adopted
on those grounds). `setup_wick_rule` stays DEFAULT OFF — it improves the year only in combination
and the combination is still negative. Artifact: `reports/grid_sweep/S6_year2026_fvg_x_wickgate.json`.

## T24 — SPLIT BY MARKET: Asia carries the edge, the NY pre-open destroys it
The BACKLOG ask, built (`src/sessions.py`, v0.31.1) and run. Buckets cover the whole 16:00->09:30
window so the rows add up; `asia` (20:00-00:00) and `london` (02:00-05:00) are exactly the ICT
killzones the trader's chart marks. 2026 to Jul 21, same-candle TPs excluded.

**The split, on four independent configs — this was measured BEFORE any window was chosen:**

| config | ASIA 16:00-02:00 | LONDON 02:00-09:30 |
|---|---|---|
| directional FVG + wick gate, +3pt | 521 / 53.0% / **+18.9** | 439 / 46.9% / **-37.8** |
| directional FVG + wick gate, +5pt | 511 / 53.0% / **+21.4** | 433 / 46.0% / **-42.2** |
| directional FVG, no gate, +3pt | 918 / 50.1% / -22.0 | 749 / 47.9% / **-48.4** |
| T20 baseline (any FVG, no gate, +5pt) | 1,162 / 51.8% / **+18.8** | 1,011 / 48.5% / **-47.7** |

Asia beats London in all four, by 50-65R each time, and London is heavily negative in all four.
Fine-grained, the damage concentrates in **london_pm (05:00-09:30 ET, the run-up to the NY open):
267 trades, WR 45.2%, -31.8R, -0.097 gross R/trade** — the worst bucket in every config.

**Then the trader's rule (2026-09-23): "when UK trading hours are over there is a gap until Asia
begins, we do not trade those hours."** Implemented as session mode `windows` (v0.32.0):

| window traded | trades | WR | gross R | net R | maxDD | gross R/trade | cut |
|---|---|---|---|---|---|---|---|
| full 16:00-09:30 (what we had) | 960 | 50.2 | +3.6 | -18.9 | 45.9 | +0.004 | 5 |
| killzones 20:00-00:00 + 02:00-05:00 | 380 | 51.1 | +9.3 | **+0.2** | 20.0 | +0.025 | 20 |
| **Asia killzone 20:00-00:00 only** | 220 | **53.2** | +13.8 | **+8.4** | **13.1** | **+0.063** | 15 |
| London killzone 02:00-05:00 only | 160 | 48.4 | -4.5 | -8.2 | 13.3 | -0.028 | 5 |
| **wide sessions 19:00-02:00 + 03:00-09:00** | 726 | 52.2 | +28.7 | **+11.7** | 25.9 | +0.040 | 23 |

**The first net-positive full-year results the program has produced.** `cut` = trades flattened at
a window close instead of reaching stop or target (5-7% of trades) — the real cost of a disjoint
window, and an argument for letting a position run past the boundary once opened inside it.

**What is robust and what is fitted.** The Asia-beats-London DIRECTION is robust: it holds across
four configs measured before any window was selected, and the losing bucket is the same one every
time. The exact best window is NOT: five windows were tried on one year and the best kept, which is
a free parameter chosen on the test data. The wide-session cell also hints the 02:00-03:00 hour is
the bad part of the London block (+9.2R on 89 trades when it starts at 03:00 vs -8.2R on 160 when
it starts at 02:00) — a hypothesis, not a finding, at that slice size.

Still one partial year (7 months), and the 3 tick months sit inside it. Next: the tick months under
these windows, then earlier years. Artifacts: `reports/grid_sweep/S7_year2026_by_session.json`,
`S9_killzones.json`.

## T25 — hold a position through the gap between markets instead of flattening at the window close? NO
T24 flagged that under disjoint windows 5-7% of trades are marked to market at a window boundary
instead of reaching stop or target, and that this looked like a cost worth removing. `session.flatten`
"day" (v0.33.0) defers the forced exit to the end of the trading DAY: entries stay confined to the
windows, but a live position runs through the dead hours between markets — and both engines keep
WALKING it there, so its stop and target still fire. 2026 to Jul 21, same-candle TPs excluded.

| window | flatten at window close | **HOLD to day end** | delta | cut: window -> day |
|---|---|---|---|---|
| killzones 20:00-00:00 + 02:00-05:00 | +0.2 | **+1.1** | +0.9 | 20 -> 0 |
| wide 19:00-02:00 + 03:00-09:00 | **+11.7** | +6.8 | **-4.9** | 23 -> 3 |
| Asia killzone only | **+8.4** | +6.8 | **-1.6** | 15 -> 0 |

**Rejected.** Better in 1 of 3, worse in 2, and the one gain (+0.9R over 380 trades = +0.002 R/trade)
is noise. Trade counts are IDENTICAL in every pair (380/380, 726/726, 220/220), so this is a clean
re-scoring of the same trades rather than a different population — the comparison is as direct as it
gets. Win rate barely moves (51.1->51.3, 52.2->51.7, 53.2->52.7).

The reading: a trade that has not resolved by the time its window closes is a trade that is not
working, and marking it to market there is no worse than letting it run. Consistent with a
short-horizon reversion play. The wide-session cell makes the point sharpest — holding positions
into the 05:00-09:30 NY pre-open block takes that bucket from -18.3R to -22.4R, i.e. the block that
is worst to ENTER in is also worst to sit through. `session.flatten` stays "window" by default.

Housekeeping caught on the way: `scripts/paper_sim.py` held a FOURTH private copy of the window
predicate that understood only a single start->end block, so a live bot on a disjoint-window config
would have traded the dead hours the backtest skips. All four call sites now share
`src.sessions.window_pred` (RULE 2). Artifact: `reports/grid_sweep/S10_hold_across_markets.json`.

## T26 — the trader's 2026-10-02 chart notes, screened as FEATURES: location is dead, HTF C2 is the only signal
The trader graded six exported charts. Four (03-01, 03-05, 03-12, 03-25) came from the
`fvg_mode: test` export T19 already rejected; their critique of those is T19 re-derived. The
notes name the confluences the bot ignores: location in a measured range (premium/discount),
the gap's 50% level, a gap "not working", range vs trend, HTF "C2" candles. Questions for the
trader are in BACKLOG.md; we went ahead without them.

`scripts/location_features.py` (v0.33.3) runs one config UNGATED and labels every trade with
each candidate, definitions pre-registered in its docstring before the first run. Kill rule:
allowed half beats forbidden by >= 2 WR pts in >= 70% of years AND ahead in both markets.
Decade Jun 2016 -> Jul 2026, bar engine, `same_bar_tp: defer`, full 16:00-09:30 window.
(Report stamp reads `-dirty`: BACKLOG.md was uncommitted during the run; no code differed.)

**Base = `trader_ict_reject.yaml` (26,764 trades, WR 49.4%, -1,468R):**

| feature | allowed share | WR allowed / forbidden | gross/t allowed | years >= +2 |
|---|---|---|---|---|
| premium/discount vs 15m bracket | 0.34 | 49.2 / 49.6 | -0.016 | 2/11 |
| premium/discount vs 60m bracket | 0.41 | 49.1 / 49.7 | -0.018 | 1/11 |
| premium/discount vs day range | 0.43 | 49.0 / 49.8 | -0.020 | 2/11 |
| setup wick reached gap 50% (CE) | 0.92 | 49.5 / 48.7 | -0.011 | 4/11 |
| gap intact until the fill | 0.65 | 49.2 / 49.9 | -0.017 | 1/11 |
| **1h C2 (CRT sweep of prev 1h candle)** | **0.18** | **51.4 / 49.0** | **+0.028** | **6/11, >= 0 in 11/11** |
| 4h C2 | 0.17 | 48.8 / 49.6 | -0.024 | 1/11 |
| side agrees with last 15m BOS | 0.56 | 49.3 / 49.7 | -0.016 | 3/11 |

With the setup-wick gate (`trader_ict_reject_asia.yaml` on the full window, 15,114 trades) the
picture is the same: every location cell flat or inverted, 1h C2 51.4 / 49.3 but 4/11 and
2026 -4.6.

**Reading.** The trader's central claim — premium/discount — carries NO information, on three
range definitions, in either market; the forbidden half is if anything slightly better.
Range-position quintiles are flat (48-50% WR). The March 2026 smoke test (pd60 65.6 vs 44.4%
WR on 160 trades) was exactly the one-month mirage the method laws predict. CE fires on 92%
of close_in setups (a close inside the gap usually already reached the middle), so it cannot
select. "Gap broken before the fill" happens on 35% of trades and those trades are NOT worse.
BOS-side = trend gate again, dead as expected.

**1h C2 is the one consistent selector** — WR diff >= 0 in every year of the base run — but
it fails the pre-registered bar (6/11), its allowed half is still net-negative (-64R on 4,808
trades: +0.028 gross vs ~0.043 friction/trade at avgR 8.2pt), and it weakens on the wick-gate
base. Same shape as T8 (liquidity sweep): a real but small loss reducer. Only worth an
in-engine test stacked with a friction lever (min_r_pts) — not on its own.
Artifacts: `reports/grid_sweep/T26_{base,wickgate}_decade.{txt,json}`.

## T26b — 1h C2 split by stop size: on the base config C2-yes with R >= 12pt is net-positive and (barely) passes the pre-registered rule; the wick-gate config does not agree
Question: friction is ~fixed in $, so it shrinks with R. Does T26's 1h-C2 advantage clear
friction on wide-stop trades? Post-hoc over the same ungated T26 streams (no engine change).
`location_features.py --trades-csv` (v0.33.4) dumps one row per trade (r, rr, net R with
bar_window FR: NQ $20/pt, $2.86 RT, 1 tick slip on losses/flattens); decade Jun 2016 -> Jul
2026, full 16:00-09:30 window, `same_bar_tp: defer`. Report stamp `v0.33.4+43b59c8` (clean).
Pre-registered kill rule (fixed before the split was looked at): C2 goes in-engine only if,
on the BASE config, C2-yes with R >= 12 is net-positive in BOTH Asia and London AND in >= 7/11 years.

**Base `trader_ict_reject.yaml` — net R (n, WR):**

| R bucket | C2 yes ALL | C2 no ALL | C2 yes ASIA | C2 yes LONDON | C2 no ASIA | C2 no LONDON |
|---|---|---|---|---|---|---|
| <8 | -74.0 (3109, 51.4) | -1062.4 (14400, 49.0) | -46.8 | -27.3 | -519.7 | -542.6 |
| 8-12 | -24.4 (924, 50.0) | -185.6 (4299, 49.3) | +3.5 | -28.0 | -134.0 | -51.6 |
| 12-16 | +19.0 (362, 53.5) | -76.5 (1697, 48.8) | +8.7 | +10.3 | -29.0 | -47.6 |
| >=16 | +15.4 (413, 52.8) | -79.6 (1560, 48.3) | +1.5 | +13.9 | +2.9 | -82.5 |
| **R>=12** | **+34.5 (775, 53.1), +0.045/t** | -156.1 (3257, 48.5), -0.048/t | **+10.2 (259)** | **+24.2 (516)** | -26.1 | -130.0 |

All R>=12 trades: -121.6R, -0.030/t -> C2-yes is +0.075 R/t better than the R floor alone, so
it is C2, not just the floor (C2-no at R>=12 is as bad as the whole book).

Per year, C2-yes R>=12 net (n): 16 +0.9 (2) · 17 0 (0) · 18 -1.1 (15) · 19 -2.6 (14) ·
20 +2.3 (92) · 21 +8.3 (59) · 22 +21.2 (139) · 23 +0.04 (58) · 24 +5.0 (89) · 25 -7.0 (157) ·
26 +7.3 (150) -> **7/11 positive** (C2-no R>=12: 2/11). R>=12 trades per year (all):
8, 1, 82, 60, 511, 313, 700, 251, 448, 858, 800 — 2016-19 have almost none.

**Verdict vs the rule: PASSES on the base config** (Asia +10.2, London +24.2, 7/11 years) ->
goes forward to an in-engine test. But it passes on the minimum: two of the seven positive
years are 2016 (2 trades) and 2023 (+0.04R); t ~ 1.25 on 775 trades; ex-2022 the cell is
+13R. **Wick-gate config (`trader_ict_reject_asia.yaml`, full window) does NOT agree:**
C2-yes R>=12 -8.2R (429, WR 50.0); Asia +11.5 but London -19.8; 5/11 years; 2025 -6.4 and
2026 -10.4.

Caveats: (1) R>=12 is a price-level/volatility regime proxy — 96% of these trades are 2020+,
and the 2016-19 years are near-empty, so "7 of 11 years" is effectively 5 of 7 real years.
(2) Post-hoc on the ungated stream; an R floor + C2 gate in-engine changes which setups get
armed. In-engine test must be `min_r_pts`-style floor (or a vol-relative floor) x C2 on
train AND test, per market, vs random skip at the same rate.
Artifacts: `reports/grid_sweep/T26b_{base,asia}{.log,.json,_trades.csv,_analysis.txt}`,
`reports/grid_sweep/T26b_analyze.py`.

## T27 work order #1 — Stage-L labelling pass on 2020-01 → 2026-10 (v0.34.0): 0 passes, 1 lead, 15 fails
Battery: `research/T27_ict_test_cases.md` (+ amendment 1). Manager = Fable subagent (orders and
validation), executor = main session. B0 = `trader_ict_reject.yaml`, full 16:00-09:30 window,
defer: **20,345 trades, WR 49.1%, -1,125R; IS -638 / HO -488; every year negative.** Script
`scripts/t27_labels.py`; leak violations 0 on every label (programmatic, all trades). Rule L =
>= +2 WR pts in IS and HO, >= 5/7 years, both markets, year-stratified null p <= .05 in IS and HO,
holds ex-2022. Artifacts `reports/grid_sweep/T27_L_{base,wickgate}.*`, `T27_W1_{open,lunch}.*`.

| test | label | WR yes / no | verdict |
|---|---|---|---|
| C2 | trade the hour AFTER a 1h C2 (`c3_60`) | 47.9 / 49.4 | FAIL (inverted) |
| A1 | sweep of PDH/PDL, closed-session H/L, day H/L (`key_sweep`) | 56.2 / 49.0, +35R on 390t | FAIL Rule L — **LEAD**: 1.9% coverage, HO p .067, ex-2022 p .149, Asia worse; all gain in London (+49.6R) |
| A2 | equal highs/lows | 49.3 / 49.1 | FAIL |
| B1 | CISD close at the trigger (lowest-low reading) | 48.6 / 49.6 | FAIL — B2 cancelled |
| B3 | expansion-body trigger | 49.8 / 48.1 | FAIL (HO +1.4, p .082, 4/7 yrs) |
| C3 | trigger in first 20 min of the hour | 48.8 / 49.3 | FAIL |
| D1 | gap's move broke a 1m swing | 49.2 / 48.9 | FAIL (67% coverage) |
| D2 | displacement >= 2x median | 48.5 / 49.6 | FAIL (inverted) |
| D3 | midnight-open side | IS 48.0/49.8, HO 50.8/48.2 | FAIL (sign flips) |
| D4 | also inside a 5m gap | 49.7 / 49.1 | FAIL |
| E2-1 | small setup wick | 48.9 / 49.3 | FAIL |
| E1b-skip | room >= 2R to the next pool | 48.9 / 49.3 | FAIL |
| F1 | 1m SMT vs ES | 49.1 / 49.1 | FAIL — family F closed |
| F2 | 1h SMT on C2 trades | 49.1 / 51.8 | FAIL |
| W1 | RTH 09:30-10:30 / 12:00-13:00 | IS g/t -0.018 / -0.012 | FAIL (HO-only positive) |
| ref | `c2_60` on 2020+ | 51.2 / 48.7, IS p .004, HO p .116 | C1 cell (C2 & R>=12): IS +39.2R, HO -3.8R |

Reading: the ICT confluences carry no information on this setup stream, except the big-level sweep
in London (thin). The 1h C2 lead is carried by the in-sample half. Next: work order #2 (exit
re-scores E1a/E1b/E4/E5, C1 in-engine with a seeded random-skip null).

## T27 work order #2 — exits closed; 1h C2 + 12pt floor PASSES Rule E on the minimum (v0.34.1 / v0.35.0)
**Exits** (`scripts/t27_rescore.py`; identity replay reproduces all 20,345 outcomes): E1a flat 2R
-36.0R (IS -55.9 / HO +20.0, London -109) FAIL; E1b pool target +7.3R but IS +23.7 / HO -16.4,
Asia +200 / London -193, WR 20% FAIL; E4 close-beyond-protected-swing -72.8R (saved 5,978 losers
+2,691R, killed 1,845 winners -2,744R) FAIL; E5 3-bar time stop -288.6R, every year negative
FAIL. **Family E closed, E3 trailing not built** — the fixed 1R target is the right exit for a
~50% coin (C4/C5 laws confirmed).

**C1 in-engine** (`htf_c2_tf_min` / `htf_c2_filter`, `skip_prob` / `skip_seed` — v0.35.0, default
OFF, wired in backtest_sim + backtest_hybrid + paper_sim; engine flag == T26 label on 788/788):

| cell | trades | WR | net R | IS | HO | ASIA | LONDON |
|---|---|---|---|---|---|---|---|
| A base | 20,345 | 49.1 | -1,125.4 | -638.0 | -487.5 | -594.0 | -531.4 |
| B min_r_pts 12 | 4,322 | 49.7 | -110.9 | -50.8 | -60.1 | -6.7 | -104.2 |
| **C B + 1h C2** | **1,104** | **53.5** | **+55.2** | **+38.3** | **+16.9** | +2.8 | +52.4 |
| D 1h C2 alone | 4,653 | 51.0 | -73.2 | -24.7 | -48.5 | -50.4 | -22.8 |
| null: B + random skip 81.8% (5 seeds) | ~1,300 | 48.2-52.3 | mean -31.3, max +32.5 | | | | |

C per year: -10.4 +19.3 +22.0 +2.9 +18.0 -0.6 +3.9 (5/7; ex-2022 +33.2); max DD ~17R vs ~150R
for B. Manager verdict: **PASS on Rule E, on the minimum — adopt-candidate pending confirmation.**
Flags: Asia HO -4.6 vs +1.2 (test_idea's per-market-per-half gate says SCRAP by 0.8R); the null
had only 5 draws; most of the gain is IS 2021-22 and London. Work order #3 = confirmation suite
(25-seed null, tick months, wick-gate agreement, Asia-only G2, floor 10/14 stability).

## T27 — the ICT / IC-CISD battery: OUTCOME (work orders #1-#3, 2026-10-02)
24 pre-registered tests, manager = Fable subagent, window 2020-01 → 2026-10 (RULE 4), B0 =
`trader_ict_reject.yaml` 16:00-09:30, bars, defer. **0 of 15 Stage-L labels pass; A1 (session-level
sweep) a London-only lead at 1.9% coverage; families E (exits) and F (SMT vs ES) closed; W1 (the
source's RTH windows) fails; T27.C1 PASSES as a research result.**

**T27.C1 = `min_r_pts 12` + 1h C2 gate (`htf_c2_tf_min 60`, `htf_c2_filter true`)** —
`config/trader_ict_c2_floor12.yaml` (reproduced by bar_window at v0.35.2: 1,104t, +55.2R).

| year | C1 net (n) | floor 12 alone | random-thinning null, mean of 25 |
|---|---|---|---|
| 2020 | -10.4 (133) | -55.0 (529) | -9.2 |
| 2021 | +19.3 (90) | +1.2 (327) | +3.5 |
| 2022 | +22.0 (182) | -3.6 (718) | +5.3 |
| 2023 | +2.9 (82) | -6.5 (257) | -2.8 |
| 2024 | +18.0 (127) | +21.5 (461) | +8.0 |
| 2025 | -0.6 (217) | -85.6 (878) | -18.3 |
| 2026 | +3.9 (273) | +17.0 (1,152) | -2.3 |
| **all** | **+55.2 (1,104), WR 53.5, maxDD 14R** | -110.9 (4,322), maxDD ~150R | -15.8 |

- **Null:** 25 seeds of random skip at the gate's own rate (81.8%): none reach +55.2 (pooled p .038);
  per half IS p .077, HO p .115 — the holdout alone is not distinguishable from thinning. Trade-
  matched q .85: all 5 below.
- **Second base config (wick gate ON):** floor 12 -85.8 → +12.6 with C2 (IS +51.6 / HO +46.8) — agrees.
- **Stability:** floor 10 +68.2 (IS +48.2 / HO +20.0), floor 14 +37.1 (IS +21.0 / HO +16.0) — not fitted.
- **Attribution:** C2 alone -73R, floor alone -111R; only the pair is positive (floor cuts friction
  per trade, the hourly sweep picks the hour).
- **Where:** LONDON / NY pre-open +52.4R (730t; IS +30.9 / HO +21.5; positive 6/7 years);
  ASIA +2.8R (374t; HO -4.6). Long +66.9R / short -11.7R. 82 months, 45 positive; worst month
  2026-05 -9.6R. Asia killzone G2: the gate leaves 12-24 trades/yr there — **fails G2**, nothing
  to deploy in Asia.
- **Size:** ~+0.05R/trade, ~+8R/yr.

**Status: PASS as research, LEAD for deployment, NOT adopted** — the profit sits in the hours the
trader excludes (BACKLOG trader Q15). Recommended: forward paper-sim on the research config.
Tick months not required (avgR 20pt; the files were lost, see BACKLOG tick-data incident).
Next: work order #4 = B4 (Track A: market entry on the trigger close + protected-swing stop).

## T27 — closing: B4 FAIL, battery complete (v0.36.0)
**B4 (ICT Track A: market entry on the trigger close, stop beyond the protected swing,
`entry_mode trigger_close` + `stop_mode protected_swing`, default OFF):** 22,408t WR 49.5%
-980.2R vs B0 -1,125.4R — IS worse (-686.4 vs -638.0), HO better (-293.8 vs -487.5), gross
still negative → **FAIL** (one-half improvement). B4 + C1 gates: -50.1R vs C1's +55.2R — the
retest entry is part of C1's mechanism. Fill-bar stop+TP ambiguity: 6 trades (immaterial).

| ledger | battery | result |
|---|---|---|
| **T27** | 24 ICT / TTrades cases pre-registered (`research/T27_ict_test_cases.md` §8) | **1 pass-as-research (C1: 1h C2 + 12pt floor, London-carried, not deployed), 1 lead (A1 session-level sweeps), 22 fail/cancelled** |

The post-hoc side split of C1 (long +66.9R / short -11.7R) is **descriptive, not actionable**.
Deployment of C1 is the user's and trader's call (BACKLOG Q15); zero-cost next evidence =
forward paper-sim on `config/trader_ict_c2_floor12.yaml`.

## T28 — C1 follow-ups (2026-10-02, v0.36.0): candle length, loosening the base rules, and a confirmation of "C1 + gap either side"
**Exploratory** (chosen after seeing C1's result; not pre-registered). Window 2020-01 → 2026-10, bars,
defer, 16:00-09:30 unless stated. Artifacts `research/results/T27/T27_x_*.json`, `T27_y_*.json`.

**Candle length of the C2 gate (floor 12):** 15m -48.9R (WR 48.1) · 30m +8.4R (IS -3.6 / HO +12.0) ·
**1h +55.2R** · 4h -16.6R. A single-value peak, unlike the floor (10/14 both hold) — a caution on C1.

**Loosening one base rule with the 1h gate ON (floor 12 unless stated):** gap rule off -219R; wick-touch
gap -34R; old `close` setup candle -8R; floor 8 +21R (HO -33); floor 10 +68R; 5pt buffer +55R;
**`fvg_side_mode: any` (a gap on either side) +84.0R, 1,745t, WR 53.4, IS +43.6 / HO +40.4, ASIA +34.4 /
LONDON +49.6, 6/7 years positive.** (`directional` was adopted in T21 on 3 tick months only.)

**Confirmation of X = floor 12 + `fvg_side_mode any` + 1h C2, vs B' = the same without C2 (rules written
before the run):**

| rule | result | pass? |
|---|---|---|
| 1. better in both halves, both markets, >= 5/7 years | IS +43.6 vs -50.4, HO +40.4 vs -49.3, LONDON +49.6 vs -198.0, 5/7 years — but **ASIA +34.4 vs +98.2** | **no (Asia)** |
| 2. beats 25 random-skip runs (q .8232) | 0/25 reach X in ALL / IS / HO (null max +30.2 / +32.7 / +6.1); p .038 each | yes |
| 3. wick-gate config agrees | -187.2 → +28.2 (IS +15.7 / HO +12.5) | yes |
| 4. Asia killzone, both wick settings | wick on: +17.7 → +11.4 (HO worse); wick off: **+72.3 → +16.3** | **no** |
| 5. neighbours | floor 10 +90.7 (43.3 / 47.3), floor 14 +49.6 (16.8 / 32.8); 30m +12.3 (IS +23.0 / HO -10.7), 4h -31.4 | floors yes, **timeframe no** |

**Verdict: X FAILS as a single config** — but the failure has a clear shape. **The 1h C2 gate is a
LONDON filter: it turns London from -198R into +50R, and it CUTS Asia from +98R to +34R.** Without the
gate, floor 12 + gap-either-side is already positive in Asia in both halves:
- B' Asia block (16:00-02:00 fills, full-window run): +98.2R (IS +45.9 / HO +52.4).
- **Asia killzone 20:00-00:00, floor 12, gap either side, no wick rule, no C2 (`G_off_floor`): 1,044t,
  WR 54.6%, +72.3R, IS +32.8 / HO +39.4, maxDD 22.7R; years +11.3 +7.9 +18.7 -10.9 +4.9 +5.2 +35.1.**

That is a NEW hypothesis (session-specific gating: Asia without C2, London with C2), found by slicing —
it must be pre-registered and re-tested before anyone trusts it. Not adopted.

## T29 — PRE-REGISTERED (written 2026-10-02 before any run): one rule set per market, three markets reported
Common to every cell: `trader_ict_reject.yaml` rules + `min_r_pts 12` + `fvg_side_mode any`; bars, defer,
2020-01-01 → 2026-10-01; IS < 2023-06-01 ≤ HO; each market traded as its OWN window (session.mode windows,
flattened at the window close); v0.37.0. "C2" = `htf_c2_tf_min 60` + `htf_c2_filter true`.

| market | window (ET) | rule set under test | role |
|---|---|---|---|
| ASIA | 20:00-00:00 (the trader's killzone, T24) | **no C2** | candidate |
| LONDON | 02:00-09:30 | **with C2** | candidate |
| NEW YORK | 09:30-16:00 | with and without C2 | information only — the trader does not trade it |

Pass rules:
- **ASIA (no C2):** net > 0 in IS and HO; ≥ 5/7 years positive; floor 10 and floor 14 positive in both halves;
  the wick-gate variant (`setup_wick_rule longer`) positive overall. NOT out-of-sample: this cell was seen in
  T28 (`G_off_floor`, +72.3R); the new evidence is the neighbours and the wick check.
- **LONDON (C2):** C2 net > 0 in IS and HO; C2 ≥ no-C2 in IS and HO; C2 beats 25 random-skip runs at its own
  rejection rate (p ≤ .05 pooled); floor 10 and 14 (with C2) same sign as floor 12 in both halves.
- **NEW YORK:** the London rules, reported as information.

### T29 — RESULTS (v0.37.0+0908fca, 74 runs) — ASIA PASS, LONDON PASS, NEW YORK FAIL
| market (own window) | rule set | trades/mo | WR | net R | IS / HO | years + | maxDD | verdict |
|---|---|---|---|---|---|---|---|---|
| **ASIA 20:00-00:00** | floor 12 + gap either side, **no C2** | 12.9 | **54.6** | **+72.3** | +32.8 / +39.4 | 6/7 | 22.7 | **PASS** — floor 10 +34.0 / +19.5, floor 14 +32.1 / +38.4, wick-gate variant +17.7 |
| ASIA (C2 added, descriptive) | + C2 | 3.5 | 54.1 | +16.3 | +4.8 / +11.5 | 5/7 | 12.0 | C2 cuts Asia's profit |
| **LONDON 02:00-09:30** | floor 12 + gap either side **+ C2** | 13.0 | **53.6** | **+51.4** | +25.9 / +25.5 | 5/7 | 22.8 | **PASS** — vs no-C2 -186.8 (-97.8 / -88.9); 0/25 random-skip runs (q .8127) reach it in ALL / IS / HO (null max -10.7 / +20.0 / -1.2), p .038; floor 10 C2 +6.9 / +44.9, floor 14 C2 +11.6 / +10.5 |
| NEW YORK 09:30-16:00 | + C2 | 21.9 | 49.7 | -38.4 | -24.6 / -13.8 | 3/7 | 66.6 | **FAIL** — beats no-C2 (-261.0) but not the random-skip null (p .154) |
| NEW YORK (no C2) | floor 12 + gap either side | 79.6 | 48.6 | -261.0 | -133.4 / -127.7 | 1/7 | 277.2 | — |

Years ASIA: +11.3 +7.9 +18.7 -10.9 +4.9 +5.2 +35.1 (74 months, 43 positive, worst -6.1R).
Years LONDON C2: -0.2 +18.2 +8.1 +6.4 +12.2 +12.0 -5.2.

**Reading.** The C2 gate is a LONDON-specific filter; Asia's edge stands on the floor + gap rule alone; New
York has no edge either way. Asia + London together ≈ +124R over 6.75 years (~+18R/yr, ~26 trades a month),
measured as two separate windows (non-overlapping, so close to additive; a single-config run needs a per-window
gate option that does not exist yet). Caveats: the Asia cell was selected in T28 before this test (only its
neighbours and wick check are new evidence); London's window includes 05:00-09:30, which the trader excluded;
London 2026 is -5.2R. Not deployed. Artifacts `research/results/T27/T29_*.json`.

## T30 — PRE-REGISTERED (2026-10-02, before any run): the T27 labels re-tested on the NEW base, per market
Combined config `config/trader_ict_asia_london.yaml` (v0.38.0) reproduces T29 exactly: 2,097t, WR 54.1%,
+123.7R (IS +58.7 / HO +65.0), ASIA +72.3 / LONDON +51.4, maxDD 14.7R; years +11.1 +26.1 +26.8 -4.5 +17.2
+17.1 +29.9. The 15 Stage-L labels of T27 (+ `c2_60`) were judged on the old losing B0; here they are
re-judged on this base, **separately inside ASIA and inside LONDON** (and inside NEW YORK on the NY window
with the London rule set, information only). Rule L applied within each market, unchanged: yes-minus-no WR
>= +2 pts in IS AND HO; gap > 0 in >= 5 of the years with >= 20 trades on each side; year-stratified null
p <= .05 in IS and HO; holds ex-2022 (IS-ex-2022 p <= .05); yes-share 3-85%. A label passing in one market
is a candidate for THAT market only, and still needs an in-engine test vs random skip before adoption.

### T30 — RESULTS (v0.38.1+83fce4c): 0 passes in any market; three near-misses
16 labels x {ASIA 1,044t, LONDON 1,053t, NEW YORK 1,772t}. No label meets Rule L in any market (at 32
market-label tests ~1.6 false passes were expected; none occurred). Closest (gap >= +2 WR in BOTH halves,
failing on the null or the years):
- **ASIA `trig_expansion`** (breakout candle body >= 60% of its range): WR 59.4/51.1 IS, 55.0/52.5 HO;
  5/6 years ahead; null p IS .061, HO .298, ex-2022 .030; yes +61.3R vs no +10.9R on a 59% share.
- **LONDON `wick_small`** (setup upper wick <= 50% of range): WR 54.9/52.6 IS, 56.4/47.3 HO; 5/7 years;
  null p IS .304, HO .014; yes +63.2R vs no -11.8R.
- **LONDON `smt_es`** (ES did NOT make the new 1m high/low): WR 56.3/53.1 IS, 56.5/51.7 HO; 5/7 years;
  null p .434 / .161.
- Tiny-coverage cells (key_sweep, fvg5_in, smt60_es in Asia, < 8%) show large gaps on < 90 trades — noise.
Everything else flat or inverted. NEW YORK: nothing helps (base -38.4R). Artifacts `research/results/T27/T30_*.json`.
Reading: the ICT confluences still do not select on the new base; the edge is the floor + gap + (London) C2
structure itself. The three near-misses are leads only, each failing a pre-registered condition.


## T31 — Sweep 2 OUTCOME (2026-10-03) → full write-up `research/T31_sweep2.md`
| ledger | battery | result |
|---|---|---|
| **T31** | ~40 tests x 3 markets on base B2 (`trader_ict_asia_london.yaml`, +123.7R), every earlier closure re-opened | **1 adopt-candidate (N2c: London setup wick ≤ 3pt, +62.9 vs +51.4, dd 12.8 vs 22.8, trade-matched null p .038 in ALL/IS/HO) → forward sample; held leads: ASIA no-target hold, K1-NY no-target; everything else DID NOT PASS on this base** |
Also discovered: `max_hold_bars` 480 is a live strategy parameter (now in config); the full IC-CISD sequence
(`strategy_mode iccisd`) loses in all three markets on 1m NQ; London's C2 edge is tied to the clock-hour candle
(phase probe :00 +51 → :30 -17 → :45 -80). Fresh reserve from 2026-10-02 untouched.

## T32 — Sweep 3 OUTCOME (2026-10-03) → full write-up `research/T32_sweep3.md`

| sweep | scope | outcome |
|---|---|---|
| **T32** | 9 pre-registered tests x 3 markets on B2 (code v0.43.0): vol-relative floor (replace / stacked), vol-relative TP, vol-relative setup wick, K1 on 5m structure (1R and no target), C2 on 15m / 30m (+ phase probes), A3 key-level setup reference, SMT on the hourly candle vs ES | **0 passes. V3 (London wick ≤ 0.53×vol24: +67.9 vs +51.4, dd 12.5) passed stage 1, failed stage 2 in IS (trade-matched null p .192; ALL/HO .038) — it is N2c plus extra 2025-26 trades, held beside N2c. Leads: TP = 1.5×vol24 in London (cousin: +60.9, WR 61%); SMT-1h in NY (+20.0, IS −5.2 / HO +25.2). Vol-scaled floors fail everywhere (the 12pt floor is a friction lever). Everything else DID NOT PASS on this base.** |
Also found: `backtest_hybrid.py` could not build an engine since v0.35 (fixed v0.43.0); `pytest -q` at the repo root
fails at collection (use `pytest -q tests`). Fresh reserve from 2026-10-02 untouched.

## T33 — Sweep 4 OUTCOME (2026-10-03) → full write-up `research/T33_sweep4.md`

| sweep | scope | outcome |
|---|---|---|
| **T33** | 8 pre-registered tests, 16 primary cells on B2 (code v0.44.0): V2b TP 1.5×vol24 (the one re-test of the T32 cousin lead), Asia long-only, London long-only on N2c, NY SMT-1h + 20d SMA, NY K1 + SMT-1h, A3 key-level raid as an overlay, Asia C2 on 4h, K1 4h → 15m | **0 passes. 3 stage-1 passes (~1 expected): V2b London (+60.9 vs +51.4, dd 16.0) fails P2-X on concentration — the gain is tail-driven; V2b Asia neutral; NY SMT-1h + 20d SMA (+21.7, IS +3.4 / HO +18.3, first NY stack positive in both halves) fails the trade-matched null (p .192). Asia long-only loses a third of Asia's profit in the engine despite the shorts netting only +8.7R post-hoc (substitution). Vol-target family closed for this program (anti-churn).** |
Also built: `side_mode`, `setup_wick_windows` (the London wick gate can now live inside B2 — `config/t33_b2_n2c_scoped.yaml`
reproduces S6-Asia + S6c-London exactly), `key_level_filter`, `vol_measure`; `scripts/sweep_tools.py`, `scripts/p2x_guards.py`.
Positives ledger: `research/POSITIVES.md`. Backlog: `research/BACKLOG_RESEARCH.md`.

## T34 — Sweep 5 OUTCOME (2026-10-03) → full write-up `research/T34_sweep5.md`

| sweep | scope | outcome |
|---|---|---|
| **T34** | 12 counted cells on B2 (code v0.45.0): setup wick ≤ k × tr120 (session-only vol), floor max(12, k × previous-day range), K1 1h→5m with the 1m gap, vol24-tilted sizing (D4), max-hold 240 (vacuous), Asia 18:00-02:00 window; probe London 02:00-05:00 | **0 passes. 2 stage-1 passes: London wick ≤ 0.68×tr120 (+69.3 vs +51.4, dd 15.0) fails IS on the null (p .269) and its cousin disagrees in IS; London D4 sizing (+61.6) fails IS (shuffle p .230) — its tercile cousin meets the stage-2 numbers (p .020 / .085 / .047) → one re-test (T35). `max_hold_bars` never binds B2 at 1R (longest London trade 226 bars). The trader's London killzone 02:00-05:00 alone = +8.1R (05:00-09:30 carries London).** |

## T35 — Sweep 6 OUTCOME (2026-10-03) → `research/T35_sweep6.md`
One test: the anti-churn re-test of the T34 D4 tercile cousin, on the N2c London base: +66.7 vs +62.9 (IS −0.7 / HO
+4.4), shuffle null p .098 / .484 / .039 — **did not pass stage 2**. Program T33-T35: 29 primary cells, 6 stage-1 passes,
0 full passes; backlog exhausted (`research/BACKLOG_RESEARCH.md`), positives in `research/POSITIVES.md`.

## T36 — Setup flow on the shadow ledger (2026-10-03, v0.46.0) → `research/T36_setup_flow.md`

| sweep | scope | outcome |
|---|---|---|
| **T36** | The user's idea: the rate of long / short setups and the rate at which each side's setups succeed as a reason not to take the next one. Built `src/shadow_ledger.py` (every qualifying setup or raw sweep of both sides resolved by the strategy's own rules without the one-position constraint; outcomes usable only from the bar they resolved on — prefix-invariance test) + 4 gates (`setup_flow_gate` opp_flow / same_flow / same_loss / opp_win), RULE 2 wired. Stage 0: 288 label tests, 5 hits at p ≤ .05 (~14 expected). Stage 1: 4 definitions × Asia / London + NY rows, cousins, 1 re-test on N2c | **0 passes. 2 primary stage-1 passes (~0.5 expected): Asia "opposite side just won" (+77.4 vs +72.3, WR 55.5, dd 29.2 vs 22.7) is in-sample only and fails the trade-matched null in HO (p .269), cousin collapses; London "same-side sweeps failing" (+54.6) fails the null (p .269). Cousin lead London "third same-side setup inside the hour" (+69.1, HO-driven) fails IS on the null (p .308) and its N2c re-test (p .154 / .192). The user's own wording (opposite setup in the last hour) costs 2/3 of Asia's profit — S6's replacement rule already uses that information. NY never positive in both halves. Family stopped (anti-churn).** |
## T37 — Sweep 7: the 2026-10-05 brainstorm ideas, six parallel lanes (2026-10-05, v0.47.0) → `research/T37_sweep.md`

| sweep | scope | outcome |
|---|---|---|
| **T37** | Ideas 1-5, 8, 9 of `research/brainstorm_2026-10-05/REPORT.md` under the protocol upgrade (idea 6: power pre-check, Romano-Wolf family, live-safe lags, join asserts). Build v0.47.0: `filter_action skip\|phantom` (a vetoed trade can hold the slot and book nothing — the user's idea; gain = minus the flagged trades' R), `ext_flags_file` (date × side flags), `tp_fraction` (partial target + runner), `sweep_tools phantom-null`. Six owners, one directory each, no shared code edits: **A** stop cap `max_r_vol_mult` 2.0 (1.75 / 2.5) × skip / phantom × 3 markets; **B** Asia short veto on VIX9D/VIX ≥ 1.00 (cousins 0.95, VIX/VIX3M ≥ 0.95); **C** size tilts (Asia longs on low-GEX / prior-week-low; London 20-day drift) as exact re-scores; **D** pooled event calendar (macro mornings, mega-cap earnings nights, opex-week shorts) + direction-aware earnings arm; **E** Asia long veto on yen-surge / BoJ nights; **F** Asia 1/3 runner to 00:00 (F1) and to 09:30 (F2). 19 primaries, 25 cousins, 33 report rows; all preregs hash-verified, all 85 runs `v0.47.0+06ff4b3`, reserve untouched | **1 pass, unconfirmed: B phantom (Asia shorts vetoed on VIX9D/VIX ≥ 1.00: +99.2 vs +72.3, IS +41.0 / HO +58.2, WR 56.9, dd 15.8 vs 22.7, 5/7 yrs; trade-matched null .0026 / .0506 / .0068; both cousins agree; RW over the 19 primaries adj .049, IS single .072)** — but it is the pick of the brainstorm's 400-cell screen on the same trades (RW .46 there), 66 % of the gain is 2025-26, so it is a research candidate that waits for unseen data (reserve ≥ 40 flagged Asia shorts, or a RULE 4 exception for 2016-19). London shorts on those nights WIN (+14.9R) and Asia longs on them earn +36.5R every year — scope is Asia shorts only. Its skip form fails stage 2 (cousin HO −1.3): substitutes are 62-107 longs filling while the vetoed short would have been open, −2.8 to −18.7R — **phantom recovered what substitution erased, and is the deployable form of any veto.** C4P London drift tilt: stage 1 pass (+77.5, IS +6.1 / HO +20.0, 6/7), fails IS (p .257) + cousin; the same tilt on NY (post hoc) is +18.4 / +33.1 with p .010 / .104 / .014 and NY still −6.1 IS → candidate for its own test. C3P Asia long tilt: stage 1 pass (7/7 yrs), fails HO (p .190); GEX leg IS-only at the live-safe lag. A: DID NOT PASS everywhere — the capped trades are net positive; drawdown halves at −6 to −9R; the cap is partly a hidden vol gate (k × vol24 < 12). D: DID NOT PASS — Asia's flagged trades won (+15.4R); London opex-week shorts (−9.1R both halves, p .06 / .08 / .20) is a post-hoc lead. E: DID NOT PASS, sign reversed (flagged Asia longs +21.1R, +0.27 R/t). F: F1 HO −28.9; F2 passes stage 1 (+84.7) and fails every tail guard — the runner adds +12-22R/half on kept trades but blocks 196 later setups worth +6.7 / +14.1R (re-score could not see it). Nothing adopted.** |
Positives P20-P28 in `research/POSITIVES.md`; not-tried lists per lane in `research/T37_sweep.md` §8; user decisions
(B confirmation path, Databento, forward-test start, multi-slot engine) in §7. Fresh reserve untouched.

Reusable: the ledger gives a resolved shadow population ~15× the trade stream (Asia 1,744 resolved vs 1,044 trades on
qualifying setups; 19,269 on raw sweeps) — a base-rate monitor for the forward test. Fresh reserve untouched.

## T46 — TTrades playbook, Wave 1 (2026-10-26/27, v0.47.0, phantom re-scores) → `research/T46_ttrades_playbook/`

| sweep | scope | outcome |
|---|---|---|
| **T46 W1** | Transcripts of the 10 most-viewed TTrades videos → three Fable lanes → `PLAYBOOK.md` (18 entries). Wave 1 = the flag-file screens: B2 one-tick sweep, C3 CE-invalidated gating gap (bars replica of the engine FVG tracker, identity 3,869/3,869), A3 Power of 3 / AMD session state, A1 daily closure bias, A2 intraday PD draw, C1 Silver Bullet 10-11 slice (stage 0), B4 OB body quality, A5 weekly bias / A4 open premium-discount (sign rows). Fable manager, side-stratified trade-matched null, 7 exact engine confirmations. | **24 cells, 0 PASS**; 1 stage-1 pass (A2 NY-c2 +15.5 / +0.7, p_HO .28). Every cell underpowered (MDE 35-62R) — non-passes are "uninformative below ~.22-.36 R/t". London reverse sign in six wordings (P29); Asia A4 reversed (flagged +63R, reverse p .046); C1 slice −18.4R both halves (engine cell not built). Did not pass on this base; not tried: per-entry lists in `wave1/VERDICTS.md`. Wave 2 (B1, C2, C4) next. |
| **T46 W2** | B1 `line_mode` ob_open / cisd_low (v0.48.0, engine ON vs OFF), C4 London C2-strict (fresh raid candle, phantom), C2 `fvg_inversion` or / only (v0.49.0-0.49.1, engine, added-trade bootstrap). | **6 cells, 0 PASS.** B1 informative negative (Δ Asia −50 HO, London −45; deeper OB lines enter later). C4 London sign row reversed (fresh 72t −4.8R; stale 1-5 bars after the raid best, +.128 R/t). C2 added trades flat/negative in Asia/London; NY `only` +23.8R both halves (lead). Program T46: 30 cells, 0 passes, 3 NY leads. `wave2/VERDICTS.md`. |
| **T46 W3** | C6 `flatten: day` on S6 (P2-X; combined + Asia cells, London hold-into-NY report row) + independent audit of Waves 1-2. | **C6 DID NOT PASS** (Δ IS +2.2 / HO −4.0; cut trades coin flips; 0 London trades displaced). Audit 7/7 PASS. T46 program: 33 cells, 0 PASS; reserve-only follow-ups pre-registered in `wave3/PREREG.md` §2. |

## T47 — Volume profile, Wave L (2026-10-27, v0.49.1, phantom re-scores + size tilt) → `research/T47_volume_profile/battery/`

| sweep | scope | outcome |
|---|---|---|
| **T47 L** | TEST_IDEAS VP1-VP14 as overlays on S6 (VP2, VP7, VP8, VP9, VP4, VP6 phantoms; VP1 size tilt; VP3/VP5 cousins; VP12/VP14 slices). Fable manager, side-stratified null, hlc3 + fixed-point cousins, 6 engine confirmations. | **0 PASS** (11 cells + 10 sign rows; Holm min .93). VP12/VP14 empty by construction. London reverse sign (VP7 rev .026, VP1 .02); Asia P/D reversed (VP4 rev .036 = P31); NY VP5 extremes keep set +0.8 / +12.1 (p .12). E-stage VP10/VP11/VP13 not run. |
| **T47 E** | Wave E, engine, ideas in their own roles: E.1 VP10 node target (v0.50.0), E.2 VP13 Asia balance fade (v0.51.x), E.3 VP11 node stop (v0.52.x, + floor-fallback cousin), E.4 first-tap entry at prior VAH/VAL (v0.53.0). P2-X / random-target, random-stop and level-shift nulls. | **0 PASS** (11 cells). E.1 Asia +10.8R both halves but tail-carried, null p .061; E.2 −39R WR 40 (84 % marketable-fill bug caught at the mechanics gate, PATCH v0.51.1); E.3 Asia +6.5R = 2026 + floor veto, London −40R; E.4 −19 / −75 / −94R, inward shift beats the edge. Leads P39-P42. |
| **T47 F** | Wave F leftovers: F.1 POC-reclaim exit (v0.54.0, P2-X, random-early-exit null), F.2 value-migration retest (H) and F.3 broken-level retest (C) as L-stage keep sets, F.4 E.2 balance fade + stop-after-k-losses (v0.55.0). | **0 PASS.** F.1 Asia −9.7 / London −18.1 / NY −2.9 (HO −18.1), null p .67 / .94 / .40, next-open fill worse — cuts would-be winners, saves nothing on stops. F.2 / F.3 UNJUDGEABLE (0-9 keeps per market). F.4 k1 −60.7 vs −39.0 (later fills are the better ones). Method: mechanics gate, exit-kind counts banned from gate orders, random-target/stop/early-exit re-score nulls for level-based exits. |
| **T47 G** | Wave G: G.1 reclaim as stop-tightening (re-score screen, random-tighten null), G.2 stacked-level count on E.4 fills; 4 leftovers skipped with reasons (PREREG_G §G.0). | **0 PASS.** G.1 ΔR Asia −6.3, London −18.9, NY +2.1 (IS +15.2 / HO −13.1), p .77 / .995 / .47. Cousin (a) (stop at the dev POC) STRUCK: every stop was already through the close (marketable) — method note: a re-scorer must exit such trades at the next open. G.2 Asia UNJUDGEABLE, London keep 53t +3.4R (p .105) inside a −75R family. On-disk T47 list exhausted. |

## T48 — Backlog leftovers (2026-10-27, v0.53.0, phantom re-scores) → `research/T48_backlog_leftovers/`

| sweep | scope | outcome |
|---|---|---|
| **T48** | B27 drift veto (London + NY), B29 London opex-week shorts, B33 floor-relative stop cap max(18, 2·vol24) at the fill (the backlog's max(12, …) is vacuous). Fable manager, side-stratified null, engine phantom identity. | **1 full pass, unconfirmed: B33-NY** (ON +23.1 / +24.7 vs −24.6 / −13.8, p .0005 / .007 / .016, 7/7 yrs) — mostly an absolute 18-pt cap; kept set = 12-18-pt stops (needs ticks); lead P44, reserve only. B27-NY stage-1 pass, IS p .103 (P43). B27-London, B29, B33 Asia/London DID NOT PASS. 0 adoptions. |
