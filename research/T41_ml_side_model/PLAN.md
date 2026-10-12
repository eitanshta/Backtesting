# T41 — A side model at S6's triggers (keep / flip / phantom): research plan

**Status: DESIGN ONLY (2026-10-12). Nothing was run, no code, config or existing file was touched,
no bar from 2026-10-02 on was loaded.** This plan is written to be pre-registered test by test
under the `optimize-research` skill before the first run; every number below that describes S6
comes from `dashboard/data/trades_S6.json` (the S6 trade list already on disk) or from
`docs/VERSIONS.md`, never from a new engine run.

**The user's idea.** S6 (`config/current.yaml`) produces triggers. Its bracket is symmetric
(stop = target = 1R), so at every trigger exactly one of {the S6 side, its mirror} reaches 1R
first (T40: the mirror of 97.6 % of losers wins; the 2.4 % are flats and fill-bar ambiguities).
Keep the triggers as they are; add a model that decides, per trigger, whether to go with S6's
side (**keep**), against it (**flip**), or stand aside while holding the slot (**phantom**).

**The honest one-paragraph verdict.** The idea is well posed and cheaply testable, and this
project already owns most of what it needs (a trade list with labels, a shadow ledger that
resolves every setup, daily external series, ES 1m 2020-26, a phantom mechanism in the engine).
The prior, however, is poor: a calibrated win-probability model on the old base (H1, 2026-06)
reached walk-forward AUC 0.518 on 13k trades; T33-T39 ran ~460 hand-made cells on S6 with one
unconfirmed pass; the edge measures ~53-55 % in every slice anyone has cut. The plan therefore
(1) frames the model as **meta-labeling with a three-way policy** — one model, P(S6's side
wins), and thresholds that make phantom the first product and flip the last; (2) enlarges the
sample 3-20× **without changing a single trigger** (shadow ledger, New York, looser same-shape
universes, ES as a transfer check); (3) fixes the validation so that the holdout is touched once;
(4) builds the smallest engine change that makes keep / flip / phantom one option in both drivers
(RULE 2). Probability that it ends in a deployable **phantom** rule: ~10-15 %. A deployable
**flip** rule: ~3-5 %. Probability that the program leaves behind something durable (a leakage-
tested feature store, a purged walk-forward harness, a flip option in the engine, a measured
ceiling that settles the order-flow purchase question): ~90 %.

---

## 0. The arithmetic that governs everything (read before the sections)

Let w = P(S6's side reaches 1R before its stop) at a trigger, f ≈ 0.018 R the round-trip
friction (NQ $2.86 + 1 tick slippage on a 16-pt median R), and ignore flats (6.3 % of trades).

| action | expected R (gross) | expected R (net) | pays when |
|---|---|---|---|
| keep | 2w − 1 | 2w − 1 − f | w > 0.509 |
| phantom | 0 | 0 | — |
| flip | 1 − 2w | 1 − 2w − f − s (s = extra entry slippage: the mirror entry is a stop-market, not a resting limit) | w < 0.49 − s/2 |
| **flip − keep** | **2 − 4w** | | w < 0.5 |
| **phantom − keep** | **1 − 2w** | | w < 0.5 |

Three consequences:

1. **Flip is exactly twice phantom, in both directions.** On a trade the model gets wrong
   (true w > 0.5), flip loses 4w − 2 against keep while phantom loses 2w − 1. Flip is a
   leveraged bet on *calibration*, not on ranking. That is why phantom is the first product and
   flip is only tried where phantom has already passed.
2. **The gain is small by construction.** +1 WR point across all 2,097 trades is +42 R gross
   over 6.75 years. Phantoming the bottom decile (210 trades) at a true WR of 45 % gains
   210 × (1 − 0.90) = +21 R; flipping the bottom 5 % (105 trades) at a true WR of 42 % gains
   105 × (2 − 1.68) ≈ +34 R before extra slippage. A perfect model would gain +1,948 R
   (2 R × 974 losers); nothing on earth gets near that on a 53.5 % coin. Realistic upside of the
   whole program: **+20-50 R over the window (+3-7 R/yr, 15-40 % of S6's profit)** — worth having,
   and exactly small enough to be hard to prove.
3. **Power.** One-sided test of accuracy p1 against p0 = 0.535 at α = .05, power .8
   (computed this session, normal approximation):

   | target accuracy | n needed | — | n available | detectable lift at 80 % power |
   |---|---|---|---|---|
   | 55.0 % | 6,824 | | 500 (one market-side stream) | +5.5 pts |
   | 56.0 % | 2,453 | | 1,000 (one market) | +3.9 pts |
   | 58.0 % | 754 | | 2,000 (S6 pooled) | +2.8 pts |
   | 60.0 % | 360 | | 4,000 | +2.0 pts |
   | | | | 8,000 | +1.4 pts |
   | | | | 15,000 | +1.0 pts |

   SE of an accuracy estimate on the holdout: 0.014 at n = 1,284 (S6's HO), 0.020 at n = 600,
   0.029 at n = 300. **A flip arm can never reach significance on 2020-26**: to show that a
   flipped subset has WR > 55 % you need ≈ 750 flips at 58 % — a third of all trades. The flip
   verdict on history will be a sign, a paired McNemar test on the flipped subset (the only
   trades whose outcome changes), and a bootstrap interval — then the forward sample.
4. **Search luck has a known size** (False Strategy Theorem, Bailey & López de Prado; translated
   to accuracy by the research memo): the expected *best* accuracy of N zero-skill models scored
   on the same 2,100 trades is 55.2 % at N = 10, 55.9 % at N = 45, 56.3 % at N = 100, 57.0 % at
   N = 1,000; on a 700-trade holdout 56.5 % at N = 10 and 58.3 % at N = 100. The minimum-backtest-
   length rule (Bailey et al. 2014) says 6.75 years tolerate roughly **100 independent
   configurations in total** before a target Sharpe of 1 appears by chance. Every feature set,
   hyperparameter, threshold and tier combination looked at is one of those N; the plan budgets
   N ≤ 60 in-sample and ≤ 12 holdout cells.

---

## 1. Problem framing

### 1.1 Meta-labeling, with flip as the limit case — not a direct side predictor

López de Prado's meta-labeling: a primary model decides the *side* (here S6's rules: sweep +
gap + session + C2), a secondary model learns P(primary is right | features) and is used for
sizing / abstaining. We adopt that framing and treat **flip as the policy's third action**, not as
a different model:

- **What is predicted.** y = 1 if S6's chosen side reaches its 1R target before its stop,
  0 if the stop prints first (resolved trades only; flats are handled in §3). Because the bracket
  is symmetric, P(mirror wins) = 1 − P(y = 1) up to the 2-6 % of flats/ambiguities, so "which side
  wins" and "does S6's side win" are the same question. One model, P̂ = P̂(y = 1 | x), with side
  and market as features (and per-stream models as a pre-registered cousin).
- **Why not a direct side predictor** (a model trained on all setups of both sides to output
  long/short)? (a) The S6 trigger already carries side information: Asia longs win 57.3 %, Asia
  shorts 51.9 %, London 53.4 / 53.8 % (this session, resolved trades). A direct predictor would
  have to re-learn that from scratch. (b) At a given trigger only one side is *tradeable at the
  line with a resting limit*; the mirror is a stop entry with slippage. The problem is genuinely
  "is S6 right here", which is meta-labeling. (c) Meta-labeling is the one ML pattern with a
  published track record of adding value on top of a rules-based primary (precision / sizing),
  whereas direct short-horizon direction prediction in index futures is the pattern with the
  track record of 50-53 % out of sample (see §10 sources). The closest published analogue to
  this data — gradient boosting and an LSTM on 5-minute MNQ bars, 944 days 2021-25, expanding
  walk-forward — came out at 50.0-50.9 % OOS against a 51.8 % base rate with permutation
  p = .14-.52 (Mesfin 2026). The meta-labeling evidence on ES (Singh & Joubert 2022) is real but
  modest: the "accuracy" gain comes mostly from abstaining on losers; precision moves 0.48 → 0.54.
  **That is exactly the shape of gain to expect here — an abstain (phantom) gain, not a side
  gain — and it is the honest reading of why phantom comes first.** The literature does not
  evaluate flips at all; a flip is a side model in disguise and is the statistically weakest
  action (fewest trades, in the worst-calibrated region).
- **Policy (three-way, Chow's reject option with costs).** With calibrated P̂ and a safety band
  c that covers calibration error (SE of a calibrated bin probability at n ≈ 2k and AUC ≈ 0.55
  is ~±0.03):
  - keep if P̂ ≥ 0.5 + c
  - phantom if 0.5 − c ≤ P̂ < 0.5 + c   (expected gain below noise + friction either way)
  - flip if P̂ < 0.5 − c′ with c′ ≥ c   (flip needs its own, wider band because it is 2× levered)

  Pre-registered starting values: c = 0.03, c′ = 0.05, i.e. keep ≥ 0.53, phantom [0.47, 0.53),
  flip < 0.45 — plus a **coverage cap** (phantom ≤ 20 % of trades, flip ≤ 10 %) so the policy
  cannot drift into "trade nothing". Thresholds are set on in-sample out-of-fold predictions and
  frozen before the holdout look. The exact numbers are the one free parameter per test; a
  neighbouring value is the cousin.
- **Stage order is fixed by the arithmetic:** (i) shadow (score only) → (ii) phantom arm
  → (iii) flip arm only in a market where the phantom arm passed stage 1 and stage 2.

### 1.2 How keep / flip / phantom map to the engine (RULE 2 terms)

What exists (v0.47.0): `filter_action: phantom` + `ext_flags_file` (`src/ext_flags.py`): a CSV of
(start_et, end_et, side, label) intervals matched on the **setup-candle time**; a flagged setup is
tagged `st["phantom"]` at install (`src/state_machine.py` ~L1104-1146), runs the full lifecycle,
holds the slot, books no P&L (`src/sim_engine.py::_finish`, ~L561-573); read in both
`scripts/backtest_sim.py` (L160-162) and `scripts/paper_sim.py` (L167-169). `paper_sim` reads the
file once at start-up, so the file must be prepared in advance — fine for a nightly flag,
impossible for a per-trigger model score.

What does not exist: **flip**, and any per-trigger model scoring.

Decision point. The honest moment is the **breakout (arm) bar's close**: everything about the
setup, the trigger and the context is known, the order is about to be placed, and the engine
already computes a *provisional* swing-entry stop there (`state_machine.py` ~L830-834, used by
`max_r_vol_mult`). The true stop is resolved at the touch from bars *before* the fill bar
(`entry_stop(st, list(self.recent)[:-1])`, ~L767-777); features may therefore use everything up
to and including the arm bar, plus the provisional R. Nothing from the fill bar.

Engine work (one MINOR version, default OFF, anchor test green, RULE 2 wiring in
`backtest_sim.py`, `backtest_hybrid.py`, `paper_sim.py`):

1. `src/side_model.py` — ONE implementation shared by every driver: a feature builder that reads
   the state machine's `recent` deque, the setup dict `st`, `vol24` and a daily-context file
   (the ext-flag pattern: a CSV of dated rows prepared in advance, one row per session date,
   with the prior-close external values), and a scorer that loads a frozen model bundle
   (feature list + a plain coefficient table for logistic, or a pickled sklearn/LightGBM object +
   its sha256). Deterministic; no network; the bundle path and hash are stamped into every report.
2. Options: `side_model_file` (bundle), `side_model_context_file` (daily CSV),
   `side_model_mode: off | shadow | phantom | three_way`, `side_model_keep_min` (0.53),
   `side_model_flip_max` (0.45), `side_model_phantom_cap` / `side_model_flip_cap` (coverage caps,
   enforced as rolling per-year fractions so the live run cannot exceed them), `flip_entry_slip_ticks`
   (default 1 — the mirror entry is a stop-market at the line).
3. Where it acts: at the **arm** step, right after `st.update(stop=..., r=..., tp=...,
   breakout_dt=...)` (~L890): score → `st["model_p"]`, `st["model_action"]`; `phantom` reuses
   `st["phantom"] = "side_model"`; `flip` sets `st["flip"] = True`.
4. Flip mechanics at the touch (`_on_touch` → `_open` in `sim_engine.py`): after `entry_stop`
   returns {stop, r, tp}, if `st["flip"]`: side ← the opposite side, entry ← line ∓
   `flip_entry_slip_ticks × tick` (a stop-market fill on the touch, pessimistic), stop ← the
   original tp, tp ← the original stop, R unchanged. The fill-bar convention is unchanged
   (SL before TP; `same_bar_tp defer` never credits the fill-bar TP), so the flipped trade is
   scored by the engine exactly as T40's `mirror` walk, but from the fill bar rather than the
   bar after it — the engine's convention is the pessimistic one and that is correct here.
   Trade row gains `flipped`, `orig_side`, `model_p`, `model_action`; the `trades.csv` schema
   stays identical across both writers (new columns appended in both).
5. `shadow` mode writes `model_p` / `model_action` on every trade and applies nothing — the
   forward-test mode.
6. Research shortcut for Phase 3 only: `ext_actions_file` (CSV `setup_et,side,action,score`,
   exact match on the setup-candle time and side) lets offline scores drive the engine before the
   in-engine feature builder exists. It is a research-only option that `paper_sim` must **refuse**
   (raise, per the RULE 2 note in START_HERE §5: "an option a live engine cannot honour must
   raise, not be ignored"). The in-engine builder then has to reproduce the offline features
   with 0 mismatches on all 2,097 trades (the T36 identity check) before any forward run.
7. A `flip_prob` / `flip_seed` option (random flips of the same count) is the in-engine null for
   the flip arm, the way `skip_prob` is for filters; a random flip changes occupancy exactly as
   a model flip does. Phantom's null already exists (`sweep_tools.py phantom-null`,
   trade-matched, no engine run needed because phantoms keep the sequence).
8. Tests: anchor (default off); identity run (`side_model_mode: shadow` == S6 trade-for-trade);
   prefix invariance of every feature (features at bar t from bars[:t+1] == from all bars, as
   `tests/test_t36_setup_flow.py` does); 20 printed flipped trades with fill price, stop, target,
   exit (the "smoke-test mechanics before believing numbers" rule).

Occupancy note (important for how verdicts are judged): **phantom keeps the trade sequence
identical** (the slot is held for the same bars), so a phantom arm can be scored exactly from the
base trade list and its null is trade-matched and cheap. **Flip changes exit timing** (the mirror
exits at a different bar), so the sequence drifts after every flip: flip verdicts are engine-only
("exits are judged in the engine"), never re-scores.

---

## 2. Dataset

### 2.1 The unit of a sample

One **armed trigger**: (setup candle, side, trigger bar, line, provisional R) with the features
known at the trigger bar's close and the label from the trade's resolution. The S6 trade list is
the core: 2,097 trades 2020-01-01 → 2026-10-01, 1,964 resolved (1,062 W / 902 L = 54.07 %),
133 flats (6.3 %: 131 window-close flattens, 2 data-end). Per stream (resolved):

| stream | n | WR | note |
|---|---|---|---|
| Asia long | 482 | 57.3 % | S6's best trades; "dip-buying" edge (T38, brainstorm) |
| Asia short | 482 | 51.9 % | nearest to a coin; where T37.B / T39 hinted at structure |
| London short | 489 | 53.4 % | |
| London long | 511 | 53.8 % | |

Structure that matters for CV and nulls (computed this session): 973 trading nights, 2.16
trades/night (max 11); median hold 8 bars (p90 41, max 225 — nothing ever reaches the 480 cap);
setup→fill median 8 bars (p90 40); 19 % of trades fill within 60 min of the previous exit and
37 % within 4 h; the win/loss correlation between consecutive same-night trades is −0.03. So
trades do not overlap in time (one position) but they share nights, and nights share the
daily context features. **The block for purging, embargo, permutation and bootstrap is the
session night (18:00 ET → 18:00 ET), never the trade.**

### 2.2 Enlarging the sample without touching a trigger

Every tier below is produced by the engine's own rules; S6's triggers are unchanged. Each tier
gets a `tier` indicator feature; models are *evaluated* on Tier A (and A-NY), the rest is
training support. Dedupe across tiers on (setup_dt, side): the same setup appears in several
cells.

| tier | what | how | approx. n (resolved) | base WR | caveat |
|---|---|---|---|---|---|
| **A** | S6's own trades, Asia + London | `dashboard/data/trades_S6.json`, or a fresh OFF run of `t31_asia` / `t31_london` | 1,964 | 54.1 % | the target population |
| **A-NY** | S6's rules in New York (`config/t31_ny_c2.yaml`), the market the trader does not trade | OFF run | ~1,700 (1,772 trades) | 49.7 % | RULE 3 says measure it; also the only stream whose base is *below* 0.5, so it is the natural place to see whether a flip policy does anything at all — and the NY adoption rule (positive in both halves) still applies |
| **B** | the shadow ledger, `setup_flow_source: setups`: every setup that passed every S6 gate, resolved **without** the one-position constraint (T36, `src/shadow_ledger.py`) | one run per market with the ledger on and every gate off (T36 verified trades identical to base) | Asia 1,744 + London 1,313 = 3,057 (A is a subset) → **+~1,100 over A** | 53.0 % / 51.7 % | the extra entries are the ones the slot blocked; earlier work found contention fills non-stationary → keep `taken_by_engine` as a feature and never evaluate on B alone |
| **B-NY** | the same ledger in New York | one run | ~2,000-3,000 | ~50 % | as above |
| **C** | same-shape, looser gates: London without C2 (the T29 base), Asia with C2, the dead hours 00:00-02:00, each under the S6 rules | per-market OFF runs with one gate changed | several thousand | 50-53 % | different base rates by construction; a gate indicator per row |
| **D** | the raw-sweep ledger, `setup_flow_source: sweeps`: every rejection-sweep candle of either side before the gap/C2 gates, resolved by S6's path (trigger → retest → swing stop → 1R) | one run per market | Asia 19,269; London ~15,000 (T36 figures) | 49.9 % | a different population (the FVG gate is the one real selector in the program); use only as pre-training / transfer with a `qualified` feature; a model that only learns "qualified setups are better" has learned S6, not the side |
| **E** | ES 1m 2020-2026-10 (`data/ES_1m_2020_2026-10.csv`, on disk) under the S6 rules with a scale-adjusted floor (12 NQ pts ≈ 3 ES pts; or the vol-relative floor) | a new per-market ES config; an OFF run | ~2,000 | unknown on honest labels (the earlier "ES 55 %" claim was falsified under honest conventions) | **transfer check only, never pooled training**: the pre-registered use is "a model trained on NQ must not be anti-predictive on ES" |
| forbidden | anything before 2020-01-01 | — | — | — | RULE 4; the one exception is spent (T37.B, inconclusive) |
| untouched | bars from 2026-10-02 | — | — | — | the reserve: the one-shot sign check |

Power reading: Tier A alone detects a +2.8-pt lift at 80 % power pooled, +3.9 pts per market,
+5.5 pts per stream. A ∪ B ∪ A-NY ∪ B-NY (~7,000-8,000) detects ~+1.4 pts pooled — but only if
the extra tiers share the signal, which is itself a hypothesis. Tier D (~35,000) would detect
+0.7 pts, on a population that is not the target. **Pre-register the evaluation set as Tier A
(per market) and treat every tier beyond A as a training-support hypothesis with its own ablation
row (model trained on A only vs on A ∪ B vs on A ∪ B ∪ D).**

### 2.3 Dependence and how it is handled

- **Nights are the exchangeable unit.** Purged K-fold by night; embargo of 5 sessions after each
  test block (the daily-context features — vol24, VIX ratios, 20-day drift, GEX — are
  autocorrelated over days; the labels themselves resolve within the night, so a 1-day purge
  would already prevent label leakage; the embargo covers feature autocorrelation).
- **Tier B/D entries overlap in time** (many shadow entries open at once). Use López de Prado's
  average-uniqueness weights (concurrent open entries per bar) as sample weights for those tiers,
  and a sequential bootstrap where a bootstrap is needed. Tier A needs none (one position).
- **Permutation nulls permute labels within night blocks**, so the night-level structure of the
  tape is preserved.
- **Yearly dependence is the real enemy** (A1, E2, ZN, BTC all passed two years and inverted on
  the next): the per-year sign table is mandatory and 2020-03 (16 % of S6's profit in one month)
  gets a "without it" row.

---

## 3. Labeling

### 3.1 Primary label

y = 1 if the S6 side's 1R target prints before its stop, 0 if the stop prints first, measured by
the engine's own convention (SL before TP on every bar; fill-bar TP never credited — `defer`;
480-bar cap; flatten at the window close). This is the triple-barrier label with symmetric
horizontal barriers at ±1R and a vertical barrier at the window close / 8 h, and it is already
what `outcome` encodes in every trade row. **Never re-derive it from bars with a different
convention**; the label must reproduce the engine's outcome with 0 mismatches (identity check).

Same-bar ambiguity: a fill bar whose range holds both the stop and the target is a loss for S6's
side under `defer`/SL-first, and — by the same convention — a loss for the mirror (its stop is the
original target). The 35 same-bar fills in S6 are all losses; they stay labelled 0 and get a
`same_bar_fill` feature-free *weight* of 0.5 (the outcome is partly a convention artefact).
The flipped trade in-engine inherits the same convention, so the label and the engine agree.

Flats (133, 6.3 %): excluded from the training label (they say nothing about the side), kept in
every in-engine evaluation (they are real outcomes). Cousin: label flats by the sign of the
marked-to-market R at the flatten (triple-barrier vertical-barrier label); report both.

Costs: the label is gross; costs enter the decision thresholds (§1.1), not the label.

### 3.2 Auxiliary labels (more information per trigger, same triggers)

- **Barrier family:** which side reaches k·R first for k ∈ {0.5, 1.0, 1.5}, from the same fill.
  Three correlated labels per trigger; their agreement is a confidence weight (a trade that lost
  at 0.5R, 1R and 1.5R is a cleaner "0" than one that won at 0.5R and lost at 1R). Multi-task
  training (shared trees, one head per k) or simply a soft label = mean of the three.
- **Time-to-barrier** (bars from fill to resolution; median 8): fast resolutions are more
  informative about the side; use as a sample weight (e.g. w = 1/√bars_held, capped) in a cousin.
- **R-multiple labels:** not for the primary (the bracket makes rr ∈ {−1, +1}); but MFE before
  the stop and MAE before the target, in R, are useful regression targets for a diagnostic model
  ("how close did the loser come to winning" — T40's `hunt` says 49 % of losers later reached the
  original target).

### 3.3 Leakage traps specific to this codebase (each one bit us before)

1. **Close-based features on an intrabar decision** (the +0.18…+0.57 R trap documented in the
   swing-sweep probe): the decision is at the arm bar's **close**; nothing from the fill bar
   (which is still forming at the touch) may enter a feature — `entry_stop` itself only scans
   `recent[:-1]`. Use the provisional R, not the fill-time R, unless the deployment decision is
   moved to fill time (then the model must run intrabar in `paper_sim`, which it cannot).
2. **Daily series at the right lag** (T37 protocol item 6): VIX family at the prior 16:15 ET
   close for the night that follows; FRED republishes next day — use CBOE's own file; GEX/DIX at
   **lag 2** (published ~05:30 ET next day); macro calendar known in advance; the "20-day SMA"
   from completed 18:00-anchored sessions only.
3. **Feature normalisation over the full sample** (z-scores, quantile bins, tercile cut points):
   compute every scaler inside the training fold only, or on IS only, then freeze.
4. **Shadow-ledger features** read only resolutions with `resolved_dt ≤ now` (the ledger is
   advanced before any gate reads it; `tests/test_t36_setup_flow.py` checks prefix invariance).
5. **Own-P&L features** (recent win rate, drawdown): allowed only as a labelled ablation row —
   T39 showed they are contrarian noise and a model will happily overfit them.
6. **Post-hoc flags imported as features** (the VIX9D/VIX ≥ 1.00 flag, opex-week shorts, "below
   the 20 SMA"): these were *selected* on 2020-26 trades; feeding them to the model re-imports the
   selection into the in-sample half. Use the **raw continuous series** (VIX9D/VIX ratio, days
   to opex, distance to the SMA) and let the model find thresholds inside the fold.
7. **Replacement structure** (how many same-side replacements built the setup) is causal and
   allowed; H3 found it uninformative.
8. **Engine instrumentation must not change trades**: the feature builder runs in `shadow` mode
   and the identity run must reproduce S6 trade-for-trade (T36 did exactly this).
9. **Label from the dashboard JSON vs the engine**: the JSON is a projection (prices ×4, minutes
   since 2020-01-01); rebuild the dataset from a fresh OFF run's `trades.csv` and assert equality
   with the JSON on (fill, side, outcome) before trusting either.

---

## 4. Data to add — ranked by plausible information about reversion vs continuation at the trigger

Legend: **D** on disk · **F** free download, not on disk · **$** needs purchase (deferred by the
user 2026-10-05 → listed, marked BLOCKED). "Why" = the mechanism by which it could separate a
sweep that reverts (S6 right) from one that continues (mirror right).

### Group A — microstructure of the sweep itself, from 1m OHLCV (D, zero cost, highest priority)

| # | feature | why it could carry information |
|---|---|---|
| A1 | sweep depth beyond the swept level, in vol24 / tr120 units; and in ticks | a shallow poke that closes back is a liquidity grab; a deep one that closes back is a failed breakout — different crowds |
| A2 | setup candle anatomy: own-side wick / range, body / range, close position in range, range / vol24 | the London short-wick family (N2c, WT) is the only S6 selector that ever beat a null; a model should see the raw ratios, not the threshold |
| A3 | setup-candle volume / median volume of the last 20 and 120 bars; trigger-candle volume ratio | volume at the grab vs volume on the displacement; the brainstorm's 30-bar tick-rule delta was inconsistent but never used *relative* volume at the setup candle |
| A4 | trigger candle: displacement (close − line) / vol24, body / range, bars between setup and trigger, number of bars the line held before the break | a violent trigger = displacement away from the level (continuation of the reversion); a weak, late trigger = chop |
| A5 | provisional R / vol24, R / tr120, R in points, distance line → nearest swing in bars | the stop-width family (T37.A) halved drawdown; the model should see it continuously |
| A6 | FVG geometry: size / vol24, age in bars, eaten fraction, attempts, gap side vs trade side (`fvg_kind`) | the gap is the one real selector; its geometry may grade the setups |
| A7 | HTF context: 1h candle C2 state (also in Asia where it is not a gate), position inside the current 1h / 4h / session range, prior-day high/low/close distance, prior-week high/low distance, Asia-session high/low distance for London | "swept a prior-day level" vs "swept a 1m noise high" — ICT's own hierarchy; T26/T27 tested these as gates (dead), never as continuous inputs together |
| A8 | time-of-night (minutes into the window), minute-of-hour of the trigger (clock-hour effects are real for C2), day-of-week | seasonality of liquidity; cheap, weak |
| A9 | recent returns 15 / 60 / 240 min in vol units; realized-vol ratios (5-min vs 24-h; tr120 / vol24); Amihud-like |ret| / volume over the last 30 bars; up-move vs down-move volume asymmetry over the last 30 bars (tick-rule proxy); realized semivariance (up vs down) over the last 2 h | short-term reversal profits load on **lagged realized vol and lagged Amihud illiquidity** (Nagel 2012; NY Fed SR 513) — the best-supported cheap conditioners in the literature; the brainstorm's "calm-grind" losing months had no 1m signature one feature at a time |
| A11 | prior RTH-day return and its sign, the overnight return since 18:00, and a flag for the 02:00-03:00 ET hour | the "overnight drift" (Boyarchenko, Larsen & Whelan, NY Fed SR 917): ES returns concentrate 02:00-03:00 ET, tied to the prior close's order imbalance, with **asymmetric** reversals (after selloffs, not rallies) — squarely inside the London window and side-specific by construction |
| A10 | the same-night S6 history: trades so far, last outcome (ablation row only, see §3.3-5) | T39: contrarian noise; included only to show the model ignores it |

### Group B — shadow-ledger flow (D, from `setup_flow_source`)

| # | feature | why |
|---|---|---|
| B1 | n_same / n_opp setups in the last 30 / 60 / 120 min; w/l resolutions per side | T36: no single rule beat the null; as model inputs they are cheap context ("both sides sweeping = expansion") |
| B2 | shadow WR of the trade's own side over the last 2 h / 6 h (raw sweeps) | a denser base-rate monitor than our own trades (~15× more resolutions) |

### Group C — cross-asset intraday, on disk (D)

| # | feature | why |
|---|---|---|
| C1 | ES: did ES make the same sweep (SMT divergence at the setup and at the 1h candle); ES return over the last 15 / 60 min in ES vol units; NQ − ES relative move since 18:00 | SMT is the one NY stack that was positive in both halves (P2, T33); never used as a model input in Asia/London |
| C2 | ES volume ratio at the setup candle | a second read on A3 |
| C3 | 12-month 1m files for YM / RTY / 6E / 6J / CL / GC / ZN / ZB (D, 2025-06 → 2026-06 only) | too short for training (one regime); usable only as a one-year feature-importance sanity check, not as features in the main model |

### Group D — daily context, on disk (D, prior-close lag)

| # | feature | why |
|---|---|---|
| D1 | VIX, VIX9D / VIX, VIX / VIX3M, VXN / VIX, VVIX, SKEW (CBOE/FRED files in `research/brainstorm_2026-10-05/work/regime/ext/`) | the front-end inversion ratio is the one flag that passed a family-wise test in Asia shorts (unconfirmed); continuous, with the model free to pick side × market interactions |
| D2 | DIX, GEX percentile (lag 2) | low-GEX Asia longs +0.30 R/trade partial (IS-only at the live-safe lag) |
| D3 | NQ / ES 20-day return (drift), 5-day return, distance to the 20-session SMA, BOCPD posterior | London with-drift tilt (P23) and NY with-drift (P22) were the strongest post-hoc rows |
| D4 | DGS2 / DGS10 / 2s10s changes (5d, 20d), DXY (DTWEXBGS) 20d change, HY OAS 20d change | macro de-risking regimes; weak individually (R5 withdrawn) |
| D5 | USDJPY 5-day change (DEXJPUS, `research/T37/E_yen/data/`) | Asia longs after yen surges earned +0.27 R/t (post hoc, 79 trades) |
| D6 | calendar (`research/T37/D_events/data/calendar_days.csv`): CPI / NFP / PPI / PCE / GDP / FOMC day, mega-cap earnings night, opex week, days to opex, roll week, BoJ night, month, holiday-adjacent | scheduled shocks; opex-week London shorts the one consistent-sign component |

### Group E — free downloads not on disk (F; add in Phase 2 only if Phase 1 passes)

| # | feature | source | why |
|---|---|---|---|
| E1 | Nikkei 225 / Hang Seng daily close & overnight gap, Nikkei futures session range | yfinance (daily) | the Asia tape's own drivers; never measured here (6J 1m is 12 months only) |
| E2 | DAX / Euro Stoxx daily and the 02:00-03:00 ET open range (daily only free) | yfinance | London's own drivers; intraday needs a purchase |
| E3 | Cboe equity put/call ratio, SPX 0DTE share (monthly) | Cboe | era diagnostic (brainstorm idea 13); 0DTE share as a covariate for the holdout-only family |
| E4 | FRED daily: TED/OIS spreads, breakevens | FRED | low prior; cheap |
| E5 | NQ / ES daily COT positioning | CFTC (weekly) | weekly, low prior |

### Group F — needs purchase (**$, BLOCKED** by the 2026-10-05 decision; listed for the record)

| # | data | why it is the most plausible carrier | cost |
|---|---|---|---|
| F1 | NQ trades + tbbo 2020-26 (Databento GLBX.MDP3): aggressor imbalance and volume **beyond the swept level** during the setup candle and the trigger | the brainstorm's unexplained losers (19 of 22 continuation losers in the worst months) are on unflagged nights; grab-vs-breakout is defined by aggressor flow; also restores the three lost tick months | ~$50-400 |
| F2 | NQ MBO / depth (book imbalance at the level) | resting liquidity at the swept level | more |
| F3 | 6J / FDAX / NKD 1m 2020-26 | intraday Asia / London cross-asset | ~$1.2 per symbol-year |
| F4 | options flow (SpotGamma / SqueezeMetrics paid) | dropped by the brainstorm | $299-720/mo |

**Decision rule for the purchase question:** if Phase 1-2 on Groups A-D yields AUC < 0.53, the
1m-OHLCV + daily-context ceiling is measured on this base and the only untested carrier is F1;
that is the moment the deferred purchase becomes decision-relevant (the memory note says to raise
it only then).

---

## 5. Model training and validation protocol

### 5.1 Model families, in order (start simple; each step must beat the previous on the same folds)

| step | model | capacity discipline | role |
|---|---|---|---|
| M0 | base rates: pooled, per market, per market × side | — | the null every model must beat on AUC, Brier and net R |
| M1 | L2-logistic on ≤ 8 pre-named features (A1, A2 wick ratio, A3, A5, A7 prior-day level flag, D1 VIX9D/VIX, D3 drift, side × market) | C fixed by inner CV from {0.01, 0.1, 1}; features standardised inside the fold | the H1 replication on the new base; interpretable coefficients; calibration-friendly |
| M2 | `sklearn.ensemble.HistGradientBoostingClassifier` (already installed), depth ≤ 3, ≤ 200 trees, learning rate 0.03-0.05, min_samples_leaf ≥ 50, L2 ≥ 1, early stopping on the inner fold; **monotone constraints** where the mechanism is signed (e.g. deeper sweep → lower P̂ is *not* assumed; leave unconstrained unless a fold-stable sign exists) | a fixed grid of ≤ 6 configurations, pre-registered; no Optuna | the non-linear / interaction test (the only reason to expect more than H1) |
| M3 | LightGBM (optional; needs `brew install libomp`) with the same grid; CatBoost not needed | same grid | speed and native monotone/categorical handling; M2 is sufficient if LightGBM is not installed |
| M4 | per-stream models (market × side) vs the pooled model with interactions | same grid | the pre-registered cousin (per RULE 3 the verdict is per market anyway) |
| M5 | bagged ensemble over purged folds (average of the K fold models) | — | variance reduction; cheap; the deployment artefact if anything deploys |
| not | deep learning, sequence models, transformers, SMOTE / class re-balancing, stacking, AutoML | — | n ≈ 2-8k tabular rows with a ~2-pt signal: tree ensembles and logistic are the right tools (Grinsztajn et al. 2022 on tabular data); re-balancing destroys calibration on a 54/46 problem |

Feature-count budget. Events per variable: the minority class in Tier A is ~900 losers →
EPV ≥ 10-20 gives **≤ 45-90 candidate features for a tree model and ≤ 8-12 for logistic**. The
stricter Riley et al. (2019/2020) criteria bind harder: at the C-statistic one can hope for
(≈ 0.56 → Cox-Snell R² ≈ 0.01-0.02) 2,100 trades support only **3-4 unpenalised logistic
parameters** — weak signal, not few events, is what limits the model. So M1 uses L2 shrinkage
with ≤ 8 inputs, M2 ≤ 30 inputs with min_samples_leaf ≥ 50 and depth ≤ 3, and the plan starts
with 8 (M1), expands to ≤ 30 (M2, Groups A+B+D, with A alone as an ablation), and adds Group C
(ES) as the one escalation. Feature selection is by **clustered MDA** (cluster the
features by correlation, permute a cluster at a time, measure the out-of-fold loss) — single-
feature importances on correlated inputs are the known trap (vol24, tr120, R/vol are one cluster).

### 5.2 Walk-forward scheme, aligned with RULE 4

```
2020-01-01 ──────────── IS ──────────── 2023-06-01 ────── HO ────── 2026-10-01 │ reserve 2026-10-02 → (never loaded)
```

- **Inside IS (model development, unlimited looks but counted):** purged K-fold by night,
  K = 5, embargo 5 sessions, repeated with 3 seeds (= 15 out-of-fold predictions per trade,
  averaged); plus an anchored walk-forward inside IS (train 2020 → predict 2021; train 2020-21 →
  predict 2022; train 2020-22 → predict 2023-H1) as the time-ordered check that the CV number is
  not inflated by regime leakage across folds. Every model configuration tried is logged with its
  CV AUC (the count N feeds the multiplicity correction).
- **Workflow falsification before any real label is scored** (Nikolopoulos 2026, "Spurious
  predictability"): run the entire pipeline — feature build, CV, selection, calibration,
  threshold policy, in-engine phantom scoring — on (a) labels permuted within nights and (b) a
  synthetic martingale bar series with S6's rules applied; it must report "no signal" in both.
  A pipeline that finds something on noise is broken, and this is the cheapest test in the plan.
- **Freeze:** feature list, hyperparameters, calibration map, thresholds (c, c′, caps) — written
  into the prereg with a sha256 **before** the holdout is read. Calibration: **Platt / temperature
  scaling** on IS out-of-fold predictions (with ~800 IS trades a calibration set is below the
  ~1,000 points where isotonic starts to beat Platt — Niculescu-Mizil & Caruana 2005; scikit-learn
  docs say the same); isotonic only if a tier gives ≥ 1,000 calibration points; reliability
  diagrams with ≤ 5 bins at this n. The calibrator is always fit on data the classifier did not
  train on (`CalibratedClassifierCV(ensemble=True)` or by hand on the OOF predictions).
- **Holdout, one look, two pre-registered scorings:** (i) static: the IS-trained ensemble scores
  all of HO; (ii) expanding yearly refits (train through year t−1, predict year t, for 2023-H2,
  2024, 2025, 2026) — the realistic deployment path. (ii) is the primary, (i) is the cousin;
  they must agree in sign. HO AUC, Brier skill, reliability diagram, decile lift, per market,
  per year.
- **Reserve:** untouched until an in-engine arm has passed stage 1 and 2; then one sign check
  (≥ 40 phantomed trades in the acting stream, verdict = summed R of the phantomed trades vs the
  trade-matched null, as T37.B is waiting for).
- **Multiplicity:** Romano-Wolf over every HO cell any role looks at (pooled, Asia, London, NY ×
  phantom / flip × primary / cousin), stationary bootstrap over weekly blocks, as
  `research/T37/family_wise.py` does; Hansen's SPA p-value for the chosen configuration against
  the whole set of IS configurations tried (trade-level R series bootstrapped jointly); plus the
  count N for a deflated-Sharpe / False-Strategy statement (§0-4) in the write-up. Budget:
  N ≤ 60 IS configurations (M1 grid 3 + M2 grid 6 × 3 feature sets × 3 tiers ≈ 57), ≤ 12 HO
  cells. Optuna-style search would blow this budget and is excluded for that reason, not taste.

### 5.3 How the verdict is judged (pre-registered)

**Stage 0 — signal existence (IS out-of-fold, then HO once):**
- pooled AUC ≥ 0.55 in IS-CV **and** ≥ 0.53 on HO; permutation null (200 label permutations
  within nights, full refit) p ≤ .05; Brier skill score > 0 on HO; calibration slope in [0.7, 1.3];
  decile lift (top − bottom decile WR) same sign in ≥ 5/7 years and in both markets. The IS-CV
  bar is deliberately above the False-Strategy expectation for N ≈ 60 zero-skill configurations
  (§0-4), and the permutation null — run with the *same* selection procedure, not on the chosen
  model alone — is what protects the bar against the search.
- Per RULE 3, the same rows for Asia, London and NY separately; a model is "alive" in a market
  only if that market's own row passes.

**Stage 1 — in-engine phantom arm, per market** (the skill's P2 rule): net ≥ OFF in IS and HO
(±3 R) and strictly better in one; ≥ 4/7 years not worse; gross R/trade > 0; where the HO
predictions come from the frozen expanding refits (nothing in HO was used to pick anything).
**Stage 2:** trade-matched phantom null (`sweep_tools.py phantom-null`, 5,000 draws) p ≤ .05
pooled and ≤ .10 per half; the threshold cousin agrees in sign in both halves; the per-stream
cousin (M4) agrees.

**Stage 3 — flip arm**, only in a market whose phantom arm passed stages 1-2: in-engine
`three_way` vs `phantom` (the flip's incremental gain over phantom is the cell); `flip_prob`
random-flip null (25 seeds, same count); **paired McNemar on the flipped subset** (the flipped
trades are exactly the discordant cells between the two policies, so the test's power depends on
the number of flips, not on 2,097 — Dietterich 1998); the P2-X tail guards (top-5 % of trades
≤ 50 % of the gain; drawdown ≤ 2× base per half; slippage stress at 2 and 3 ticks on the flip
entry); cousin = c′ ± 0.02. Honest expectation (§0): the flip arm reports a sign, a McNemar p and
a bootstrap interval, not a pass; it becomes a shadow-logged arm of the forward test.

**Calibration** is a pass criterion, not a diagnostic: a model that ranks (AUC 0.56) but is
mis-calibrated (slope 0.4) cannot drive a threshold policy; isotonic maps are refit on each
yearly refit's training out-of-fold predictions, never on the test year.

**Kill criteria (pre-registered, in order):**
- K1 Phase 1: IS-CV pooled AUC < 0.53 with Groups A+B+D, or permutation p > .10 → stop the
  model work; write the measured ceiling; raise the order-flow purchase as the next decision.
- K2 Phase 1: calibration slope < 0.5 or BSS ≤ 0 in CV → the ranking is not usable for a policy;
  report, stop.
- K3 Phase 2: HO AUC < 0.52, or the decile lift is negative in ≥ 2 of the 3 full HO years → did
  not pass; the one escalation (Group C) is allowed only if Phase 1 passed on A+B+D.
- K4 Phase 3: the phantom arm fails stage 1 in both Asia and London → no flip arm is run.
- Anti-churn: at most two feature-set escalations in this program (A+D → A+B+D → +C); threshold
  values are one free parameter per test; a third threshold value is a new numbered test.

---

## 6. Machine, runtime, packages

**Machine checked this session:** MacBook Pro 18,2, Apple M1 Max, 10 cores, 32 GB RAM, 238 GB free
(74 % used), macOS 26.5, arm64, Python 3.11.11 in `.venv`. Installed and relevant: numpy 2.4.6,
pandas 3.0.3, scipy 1.17.1, scikit-learn 1.8.0, pyarrow 24, joblib, matplotlib. **Not installed:**
lightgbm, xgboost, shap, optuna.

| step | size | estimate on this machine |
|---|---|---|
| load 1m bars (NQ 3.5 M rows + ES 3.5 M) as pandas / numpy; vectorised feature build for ~10k triggers | ~1 GB in memory | 2-5 min |
| engine OFF runs with the ledger on (Tiers A/B/C/D, 3 markets, ~8 cells) | each ~1-2 min (`version_report.py` re-runs seven versions in 10-15 min) | 15-30 min sequential |
| purged 5-fold × 3 seeds × 6 GBM configs × 3 markets on ≤ 8k × 40 | ~1-3 s per fit | 10-20 min on 8 workers |
| permutation null: 200 permutations × 5 folds, full refit | 1,000 fits | 15-30 min on 8 workers |
| clustered MDA, SHAP on shallow trees over 8k rows | — | minutes |
| in-engine phantom / three_way cells: 3 markets × (phantom, three_way, cousins) ≈ 12 runs; `flip_prob` null 25 seeds × 2 markets | ~1.5 min each | ~1.5 h sequential, ~20 min on 8 workers (each worker holds ~1 GB of bars — fine in 32 GB) |
| Romano-Wolf bootstrap (5,000 draws) | — | minutes |

No GPU is needed or useful. Disk: the feature store for all tiers is < 100 MB as parquet.

**Packages to add** (into `.venv`, versions pinned in the prereg):
- none strictly required — `HistGradientBoostingClassifier`, `LogisticRegression`,
  `CalibratedClassifierCV`, `calibration_curve`, `permutation_importance` are in scikit-learn
  1.8; a purged/embargoed K-fold by night block is ~40 lines (write it in
  `research/T41_ml_side_model/cv.py`, with a unit test that no train night falls inside a test
  block ± embargo);
- `lightgbm` 4.7 (optional; ships macosx arm64 wheels; `brew install libomp` first — use the
  wheel, never build from source; parallelise with the booster's `n_jobs`, not Python thread
  pools, which can deadlock with recent libomp) for speed and native monotone constraints;
  `shap` 0.53 (arm64 wheels; TreeExplainer supports LightGBM 4.x) for the clustered-MDA
  cross-check — both optional;
- `purgedcv` (PyPI; PurgedKFold, CombinatorialPurgedCV, WalkForwardSplit with embargo, DSR/PSR
  helpers; Py 3.10-3.14) is an acceptable alternative to the 40-line home-grown splitter — pin
  the version, read its purge logic once, and keep the unit test either way;
- **not** `mlfinlab` (closed-source now; `mlfinpy` is a thin fork), **not** Optuna
  (hyperparameter discipline is a fixed grid, and every trial counts against the N budget),
  **not** any AutoML, **not** XGBoost/CatBoost in addition (one GBM is enough).
- pandas 3.0 note: copy-on-write is default; LightGBM/SHAP versions must be checked against it
  before the install is counted as done.

---

## 7. Phased roadmap, gates, probabilities, and what is learned on failure

| phase | work | go / no-go gate | P(pass) | learned even on failure |
|---|---|---|---|---|
| **P0 — dataset & leakage audit** (1-2 days) | engine instrumentation in `shadow` mode (feature builder, identity run = S6 trade-for-trade, prefix-invariance test); Tiers A, A-NY, B, B-NY, C, D built from engine runs; labels asserted against engine outcomes (0 mismatches); daily context file at the right lags; feature store as parquet with a data dictionary; power sheet filed; **workflow falsification** on permuted labels and on synthetic martingale bars (§5.2) | identity 0 mismatches; every feature passes the prefix test; the pipeline reports no signal on noise; Tier A ≥ 1,900 resolved, A∪B∪NY ≥ 6,000 | 90 % (engineering risk only) | a reusable, leakage-tested feature store and the shadow-mode logging the forward test wants anyway |
| **P1 — signal existence on IS** (2-3 days) | M0-M2 on Tier A, then A∪B, then +D; purged CV × 3 seeds; permutation null; clustered MDA; calibration; coverage-accuracy curves per market | K1/K2 not triggered: IS-CV AUC ≥ 0.55 pooled, p ≤ .05, slope ∈ [0.7, 1.3] | **30-35 %** (H1 prior 0.518 on the old base; the new base has better triggers and richer features; the brainstorm's joint regressions found partial effects at the 0.25-0.3 R/t level in sub-populations) | the measured ceiling of 1m-OHLCV + daily context on *this* base; which feature clusters carry anything (the order-flow purchase decision gets its evidence) |
| **P2 — the holdout look** (1 day) | freeze → one HO look (static + expanding refits), per market / per year; Romano-Wolf over the HO cells | K3 not triggered: HO AUC ≥ 0.53 pooled, lift sign stable, at least one market alive | **50 %** given P1 | whether the IS signal was regime-fit (the A1 / E2 / ZN failure mode) — decisive either way |
| **P3 — engine build + phantom arm** (2-3 days) | `side_model` option set (MINOR version), `ext_actions_file` research path, `flip_prob` null, tests; phantom arm per market, stages 1-2 | stage 1 + 2 in ≥ 1 market | **40-50 %** given P2 (phantom is sequence-preserving, so the label-level gain transfers almost exactly; the risk is the null and the per-half rule) | a flip/phantom/three-way option in the engine that every future idea can use; the forward-test shadow logging |
| **P4 — flip arm** (1 day) | `three_way` vs `phantom` in the passing market; `flip_prob` null; P2-X guards; slippage stress | sign positive in both halves and the null not reached; the flip increment is reported with a bootstrap interval, expected underpowered | **30 %** given P3 for a positive sign; < 10 % for a stage-2 pass | whether flips are even directionally right where phantom works — the forward-test arm design |
| **P5 — reserve + forward shadow** (6-18 months) | `side_model_mode: shadow` in `paper_sim`; phantom arm as the shadow of record; counters as in T37 §6; reserve sign check at ≥ 40 acted trades | summed R of the acted trades vs the trade-matched null | — | the only confirmation that counts |

Compound probabilities (rounded): deployable **phantom** model ≈ 0.33 × 0.5 × 0.45 ≈ **7-10 %**
before the reserve check (~10-15 % if the flip-in-place-of-phantom accounting in NY is counted as
a separate chance); deployable **flip** ≈ **3-5 %**. These are honest priors, not pessimism: the
program's own ledger (T33-T39: ~460 cells, 1 unconfirmed pass) and H1 are the base rates.

Calendar: P0-P2 fit in one working week; P3-P4 in a second. The Fable manager issues one work
order at a time (the research-workflow memory); each phase ends with a plain-language report.

---

## 8. What makes it more likely to succeed — and what looks tempting but would mislead

### 8.1 More likely

1. **Abstain first.** Phantom is sequence-preserving, half as levered as flip, needs only ranking
   + rough calibration, and can be scored exactly off the base trade list (T38/T39 did this).
   The whole plan is ordered around it.
2. **Aim at the streams nearest the coin.** Asia shorts (51.9 %) and New York (49.7 %) are where
   a model has the most room and where T37.B / T39 / T38-NY hinted. Pre-register "Asia shorts"
   and "NY longs below the SMA" as the two report rows the model must *not* contradict, without
   feeding those flags as features (§3.3-6).
3. **Regime targets as a second model.** Instead of the trade outcome, predict a night-level /
   2-hour "reversion regime": the shadow ledger's forward WR of all raw sweeps over the next 2 h
   (Tier D gives ~35k resolutions, i.e. a dense label per bar). A regime model trained on the
   dense label and *applied* at S6's triggers is a different hypothesis with far more samples;
   its evaluation is still per S6 trigger. (This is the "setup-flow" idea turned from a gate
   into a learned prior.)
4. **Barrier-family soft labels and time-to-barrier weights** (§3.2) — more label information
   per trigger with no new triggers.
5. **Ensembling over folds and seeds** (M5) and **shrinkage toward the base rate** (a model that
   outputs base-rate ± small deltas is the right shape for a 2-pt signal; isotonic calibration
   on out-of-fold predictions enforces it).
6. **Per-stream cousins** (M4) so that a real Asia-short effect is not diluted by Asia longs.
7. **Count everything** (N of IS configurations) so the HO pass, if any, survives Romano-Wolf;
   the T37.B lesson ("the pick of a 400-cell screen") is the one to avoid.
8. **Keep the flip entry honest** (stop-market at the line, +1 tick, stress 2-3 ticks) so a flip
   pass is not an artefact of a free mirror fill.
9. **Use NY as a third market** rather than ignoring it: it is the stream with the lowest base
   rate, so it is where a flip policy would show a sign first — and it carries no adoption
   pressure.

### 8.2 Tempting but misleading

1. **Reading "97.6 % of mirrors win" as a 2R opportunity.** It is the symmetric bracket's
   arithmetic (the mirror's target *is* the original stop); the exploitable quantity is 2 − 4w per
   trade and it is bounded by how far w sits below 0.5 on an identifiable subset.
2. **Re-scoring flips on the trade list.** Flips change exit timing and therefore the slot;
   T37.F measured exactly this (a runner re-score +27.8 R HO, engine −2.4 R). Flip verdicts are
   engine-only.
3. **Feeding post-hoc flags as features** (VIX9D/VIX ≥ 1.00, opex-week short, below-SMA) —
   these re-import 2020-26 selection into IS; use the raw series.
4. **Tuning thresholds on the holdout** or looking at HO more than once — every look is a cell
   in the family.
5. **Full-sample scalers / quantile bins** — leakage through normalisation.
6. **Deep learning / sequence models / AutoML on 2-8k rows**; **class re-balancing** (the classes
   are 54/46; SMOTE wrecks calibration); **stacking** (more capacity, same signal).
7. **Pooling markets to reach n, then deploying per market** — RULE 3 exists because pooling
   hid Asia +18.9 vs London −37.8 on the same config.
8. **SHAP narratives on a model with AUC 0.52** — explanations of noise; importances are reported
   only for a model that passed stage 0.
9. **Using fill-time quantities (the real R, the fill bar) as features** when the deployment
   decision is at the arm bar — leakage by half a bar.
10. **Trusting the 12-month cross-ticker files** (YM/RTY/6E/6J…) as training data — one regime,
    the A1 / BTC failure mode.
11. **Declaring the axis closed if P1 fails.** The right sentence is "P(S6's side wins) is not
    predictable from Groups A-D on this base at this n"; the untested carrier (F1) is named, not
    inferred.

---

## 9. Pre-registration skeleton for the first numbered test (T41.1, to be filled before any run)

- **Name:** T41.1 — side-model signal existence on S6 triggers (Tier A, Groups A+B+D).
- **Hypothesis:** at the arm bar, features of the sweep, the shadow flow and the prior-close daily
  context carry information about whether S6's side reaches 1R first (AUC > 0.5) that survives a
  purged, embargoed, night-blocked CV and a within-night label permutation null.
- **What changes:** nothing in the strategy; `side_model_mode: shadow` only (identity run
  mandatory).
- **Decision time:** the arm bar's close; features computed from bars ≤ the arm bar and the daily
  context at its stated lag (table in the prereg).
- **Free parameter:** none in Stage 0 (model grid fixed: M1 C ∈ {0.01, 0.1, 1}; M2 six configs
  listed). Cousin: per-stream models (M4).
- **Measured:** AUC, Brier skill, calibration slope, decile lift — pooled, per market (Asia /
  London / NY), per year, IS-CV then HO once.
- **Pass:** §5.3 Stage 0. **Kill:** K1 / K2.
- **Honest prior:** H1 0.518 on the old base; expect 0.52-0.56; P(pass) ≈ 30-35 %.
- **Not tried in this test (listed now):** Group C (ES), Group E downloads, Tier D pre-training,
  regime-target model (§8.1-3), any threshold policy.
- **Artefacts:** `research/T41_ml_side_model/` — `prereg.md` + sha256, `build_dataset.py`,
  `cv.py`, `features/` (parquet), `runs/`, `RESULTS.md`; cited JSONs copied to
  `research/results/T41/` (reports/ is git-ignored).

---

## 10. Sources consulted for the method (web research memo, 2026-10-12)

Meta-labeling and the validation toolkit
- López de Prado, *Advances in Financial Machine Learning* (2018), ch. 3 (triple barrier, meta-labeling), 4 (sample uniqueness, sequential bootstrap), 7 (purged K-fold, embargo), 8 (MDI/MDA/SFI), 10 (bet sizing), 12 (CPCV).
- Joubert, "Meta-Labeling: Theory and Framework", JFDS 4(3), 2022 — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4032018
- Singh & Joubert, "Does Meta-Labeling Add to Signal Efficacy?" (ES E-mini; accuracy gain mostly from abstaining; precision 0.48 → 0.54) — https://hudsonthames.org/wp-content/uploads/2022/04/Does-Meta-Labeling-Add-to-Signal-Efficacy.pdf
- Meyer, Joubert & Alfeus, "Meta-Labeling Architecture", JFDS 4(4), 2022; Thumm, Barucca & Joubert, "Ensemble Meta-Labeling", JFDS 5(1), 2023; Meyer, Barziy & Joubert, "Meta-Labeling: Calibration and Position Sizing", JFDS 5(2), 2023 (calibration helps fixed sizing rules; code https://github.com/hudson-and-thames/meta-labeling).
- Hudson & Thames, "Meta-labeling: a toy example" — https://hudsonthames.org/meta-labeling-a-toy-example/ (a secondary model cannot create expectancy from a < 50 % primary; it reduces losses).
- Purged cross-validation (overview) — https://en.wikipedia.org/wiki/Purged_cross-validation
- López de Prado, "Clustered Feature Importance" (2020) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3517595; Man & Chan (2021) cMDA stability — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3880641
- Israel, Kelly & Moskowitz, "Can Machines 'Learn' Finance?" (AQR 2019) — https://www.aqr.com/-/media/AQR/Documents/Alternative-Thinking/AQR-Alternative-Thinking-2Q19-Can-Machines-Learn-Finance.pdf; Nagel, *Machine Learning in Asset Pricing* (2021).
- Nikolopoulos, "Spurious Predictability in Financial Machine Learning" (2026) — https://arxiv.org/abs/2604.15531 (falsify the workflow on zero-predictability data).

Multiple testing, backtest length, overfitting
- Bailey & López de Prado, "The Deflated Sharpe Ratio" (2014) — https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf; "The Sharpe Ratio Efficient Frontier" (J. Risk 2012, MinTRL).
- Bailey, Borwein, López de Prado & Zhu, "The Probability of Backtest Overfitting" (CSCV / PBO) — https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf; "Pseudo-Mathematics and Financial Charlatanism", Notices AMS 2014 (minimum backtest length) — https://www.ams.org/notices/201405/rnoti-p458.pdf
- White, "A Reality Check for Data Snooping", Econometrica 2000; Hansen, "A Test for Superior Predictive Ability", JBES 2005; Romano & Wolf, "Stepwise Multiple Testing as Formalized Data Snooping", Econometrica 2005; Hsu, Hsu & Kuan 2010 (stepwise SPA, stationary bootstrap); Harvey, Liu & Zhu, "...and the Cross-Section of Expected Returns", RFS 2016 (t > 3).
- Pesaran & Timmermann 2007 (estimation windows); Inoue, Jin & Rossi 2017 (rolling-window choice).

Sample size, power, calibration, reject option
- Stata, *power oneproportion* (formula) — https://www.stata.com/manuals/pss-2poweroneproportion.pdf; Dietterich 1998 / Raschka 2018 (McNemar for paired classifier comparison) — https://arxiv.org/pdf/1811.12808
- Peduzzi et al. 1996 (EPV ≥ 10); Riley et al., Stat Med 2019 and BMJ 2020 m441 (minimum sample size for prediction models; `pmsampsize`); Riley, Van Calster & Collins 2021 (R² from a C-statistic) — https://onlinelibrary.wiley.com/doi/10.1002/sim.7992
- Niculescu-Mizil & Caruana, "Predicting Good Probabilities with Supervised Learning", ICML 2005 (Platt beats isotonic below ~1,000 calibration points) — https://www.cs.cornell.edu/~alexn/papers/calibration.icml05.crc.rev3.pdf; scikit-learn calibration guide — https://scikit-learn.org/stable/modules/calibration.html; Guo et al. 2017 (temperature scaling).
- Murphy 1973 / Stephenson et al. 2008 (Brier decomposition REL − RES + UNC).
- Chow 1970, "On optimum recognition error and reject tradeoff", IEEE TIT 16(1); El-Yaniv & Wiener 2010; Geifman & El-Yaniv 2017 (selective classification, risk-coverage curves); Charoenphakdee et al. ICML 2021 (cost-sensitive rejection).

Evidence on intraday futures direction and on features
- Mesfin 2026, "Sequential Structure in Intraday Futures Data: LSTM vs Gradient Boosting on MNQ" — https://arxiv.org/abs/2605.17724 (OOS 50.0-50.9 %, permutation p .14-.52).
- Grinsztajn, Oyallon & Varoquaux 2022, "Why do tree-based models still outperform deep learning on tabular data?" — https://arxiv.org/abs/2207.08815; Shwartz-Ziv & Armon 2022, "Tabular data: deep learning is not all you need" — https://arxiv.org/abs/2106.03253
- Cont, Kukanov & Stoikov 2014, "The price impact of order book events" (OFI); ES 1-second OFI dynamics — https://arxiv.org/html/2508.06788
- Boyarchenko, Larsen & Whelan, "The Overnight Drift", NY Fed SR 917 — https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf; Lou, Polk & Skouras 2019 (overnight vs intraday tug of war); Gao, Han, Li & Zhou 2018 (intraday momentum); Baltussen, Da, Lammers & Martens 2021 (gamma hedging and intraday momentum) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3760365
- Nagel 2012 "Evaporating liquidity"; NY Fed SR 513 "Decomposing short-term return reversal"; Della Corte & Kosowski (market closure and reversal) — reversal profits load on lagged realized vol and Amihud illiquidity.
- Johnson 2017 JFQA, "Risk Premia and the VIX Term Structure" — https://www.travislakejohnson.com/pdfs/Johnson%20VIXTS%202017%20(JFQA).pdf (monthly-quarterly evidence only).
- Hasbrouck 2003 (E-mini price discovery); Osler 2003 JF and 2005 (stop-loss clustering and cascades, FX) — https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf; CFTC (Fett & McPhail 2017): stops are ~0.9 % of ES volume. No peer-reviewed "sweep-then-reverse" statistics exist for index futures.

Tooling
- LightGBM 4.7 (arm64 wheels, libomp) — https://pypi.org/project/lightgbm/ ; libomp issue — https://github.com/microsoft/LightGBM/issues/4229; SHAP 0.53 — https://pypi.org/project/shap/; `purgedcv` — https://github.com/eslazarev/purged-cross-validation; scikit-learn `TimeSeriesSplit(gap=...)`.

---

## Appendix A — numbers computed this session (from `dashboard/data/trades_S6.json`, no engine run)

```
trades 2097; resolved 1964 (W 1062 / L 902 = 54.07 %); flats 133 (131 session_end, 2 data_end)
Asia short 482 WR 51.9 % (42 flats) | Asia long 482 WR 57.3 % (38) | London short 489 WR 53.4 % (30) | London long 511 WR 53.8 % (23)
bars held: min 0, median 8, p90 41, max 225 (the 480 cap never binds)
setup -> fill: median 8 bars, p90 40
fill within 60 min of the previous exit: 19 %; within 4 h: 37 %
nights 973; trades/night 2.16 (max 11); consecutive same-night outcome correlation -0.03
R (points): median 16.0, p10 12.5, p90 28.75
+1 WR point over 2,097 trades = +41.9 R gross
power (one-sided z, alpha .05, power .8, p0 = .535): p1 .55 -> n 6,824; .56 -> 2,453; .58 -> 754; .60 -> 360
detectable lift at n = 500 / 1,000 / 2,000 / 4,000 / 8,000 / 15,000: +5.5 / +3.9 / +2.8 / +2.0 / +1.4 / +1.0 pts
SE(accuracy) at n = 300 / 600 / 1,284 / 2,097: .029 / .020 / .014 / .011
```

## Appendix B — engine touchpoints (file : approximate line, v0.47.0)

- `src/state_machine.py` ~L736-780: PENDING touch → `entry_stop(st, recent[:-1])` → "touch" event
  (the fill; the flip swap goes here or in `_open`); ~L830-834: provisional swing_entry stop at the
  break bar; ~L870-900: arm step with `max_r_vol_mult` phantom tagging and the `extra_arm_filter`
  hook (`st_probe, bar`) — the natural place to call the side model; ~L1104-1146: ext-flag gate at
  install (setup-time matching) and `skip_prob` null.
- `src/sim_engine.py` L433-520: `_on_touch` / `_open` (fill-bar convention, `same_bar_tp`);
  L536-586: `_close` / `_finish` (phantom branch books no P&L, holds the slot until exit).
- `src/ext_flags.py`: the prepared-in-advance CSV pattern to copy for the daily context file.
- `scripts/backtest_sim.py` L78-162 and `scripts/paper_sim.py` L69-169: the two `PaperSimEngine(...)`
  constructors every new option must be added to (RULE 2); `backtest_hybrid.py` as well.
- `src/shadow_ledger.py`: Tiers B/D; `scripts/t36_flow_labels.py`: the causal post-hoc join with
  the 0-mismatch check to copy for the feature store.
- `scripts/sweep_tools.py phantom-null`, `research/T37/family_wise.py`: the nulls and the
  family-wise correction to reuse unchanged.
- `tests/test_t36_setup_flow.py`, `tests/test_t37_options.py`: the test patterns (prefix
  invariance; phantom identity) to extend.
