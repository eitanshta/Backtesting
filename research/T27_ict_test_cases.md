# T27 — ICT / TTrades concepts as a pre-registered test battery

_Drafted 2026-10-02. Design only — no code or config changed. Every definition, parameter
value and kill rule below is fixed BEFORE the first run; changing one afterwards makes it a
new numbered test, logged as such._

## 0. Ground rules this battery inherits

- **Data window: 2020-01-01 → 2026-10-01 only** (new rule: the pre-2020 market had a
  different price level and volume; T26b already showed 96% of R ≥ 12pt trades are 2020+ and
  2016-19 cells are near-empty). Bars = `data/NQ_1m_10yr.csv` (to 2026-05-31) stitched with
  `data/NQ_1m_oos.csv` (2026-05-20 → 10-01, extended 2026-10-02), de-duplicated on the timestamp, as
  `scripts/bar_window.py` / `scripts/location_features.py` already do.
- **Split inside the window:** in-sample (IS) **2020-01-01 → 2023-05-31**, holdout (HO)
  **2023-06-01 → 2026-10-01** (3.4 vs 3.3 years; the HO boundary matches the Y3 "last 3 years"
  window the trader asked for). Per-year signs on **7 years** 2020..2026 (2026 partial to Oct 1).
  2022 is the year that carried T26b — every pass must also be reported **ex-2022**.
- **Tick months** (Sep 2022, Mar 2026, Jun 2026) are all inside the window. Any cell whose
  average R is below ~10pt is judged on them, not on bars (T18 method law: the same-bar credit is
  a function of R). On bars, `same_bar_tp: defer` always (T20: tick truth sits on the defer bound
  at R ≈ 17pt).
- **Report per market** (RULE 3): ASIA (16:00-02:00) and LONDON (02:00-09:30) coarse, plus the
  fine buckets; the Asia killzone 20:00-00:00 is the deployable cell, london_pm 05:00-09:30 the
  known-bad one. Every test runs the **full 16:00-09:30 window** so both markets are measured;
  the Asia-only deployment check is a separate, final step (G2).
- **One engine** (RULE 2): any engine option is read from config and passed to
  `PaperSimEngine(...)` in BOTH `backtest_sim.py` and `paper_sim.py`, defaults OFF, anchor test
  green. Every new option in this file is a proposal, not a change.
- **Friction** (bar_window FR: $20/pt, $2.86 RT, 1 tick slip on losses/flattens): in R terms
  ≈ 0.043/trade at avgR 8pt, 0.029 at 12pt, 0.020 at 17pt. Break-even WR ≈ 51.5-53%.

### Baselines

| id | config | what it is | use |
|---|---|---|---|
| **B0** | `config/trader_ict_reject.yaml`, full window, defer, 2020-01 → 2026-07 | the trader's rule set (reject_high + directional close_in FVG + break/retest + swing_entry +3pt + 1R) | the baseline for EVERY test |
| B1 | `config/trader_ict_reject_asia.yaml` strategy block (+ `setup_wick_rule: longer`) on the full window | the wick-gate variant | survivors only — the T26b "does the other base agree" check |

B0 over the decade had 26,764 trades at WR 49.4% / -1,468R; the 2020+ share is roughly 20k
trades (the baseline run prints the exact number — write it down before any label is looked at).
Per-year cells of ~3k trades give a label with 15-20% coverage ~450-600 trades/year; fine.
Cells under 100 trades are judged on the **sign of net R**, not the WR gap.

### Two kinds of test, two kill rules

**Stage L — post-hoc label** (cheap, run first). The B0 trade stream is produced ONCE; every
label is computed on it in one pass (extend `scripts/location_features.py`: new `FEATURES`,
an `--is-end 2023-05-31` split column, a stratified random null, and for E1/E2 a bar-path
re-scorer). The stream is ungated, so a label cannot see substitution effects — good enough to
kill, never enough to adopt.

> **Kill rule L (a label survives only if ALL hold):**
> 1. allowed half beats forbidden half by **≥ +2.0 WR pts** (or ≥ +0.03 gross R/trade) in **both IS and HO**;
> 2. ahead in **≥ 5 of 7 years** (cells with ≥ 20 trades on each side; thin cells by net-R sign);
> 3. ahead in **both ASIA and LONDON**;
> 4. allowed-half net R beats a **year-stratified random null**: 1,000 draws of the same number
>    of trades per year from the same stream; p ≤ 0.05 in IS and in HO separately;
> 5. still true **ex-2022**.
> A survivor goes to Stage E. A label whose allowed half is ahead but still net-negative is a
> "lead" (= T8/T26 shape: real loss-reducer, no edge) and may only proceed stacked with the
> R-floor (C1 pattern).

**Stage E — engine option** (changes which trades exist: new setup / trigger / entry / exit).

> **Kill rule E (ON vs OFF, same data):**
> 1. net R ≥ OFF in **both IS and HO** (tolerance ±3R), strictly better in at least one;
> 2. not worse in **either market**;
> 3. ≥ 5/7 years not worse;
> 4. beats an **in-engine random skip at the same rejection rate** (a seeded `skip_prob`
>    option does not exist yet — it is a prerequisite build for this stage, default OFF);
> 5. if the ON population's avgR < 10pt, the pooled sign on the **3 tick months** must agree;
> 6. gross R/trade of ON must be **positive** for "adopt"; otherwise "lead".
> Adopt = into the trader configs (default OFF in the engine, ON in the yaml), then B1 agreement
> check, then G2.

---

## 1. Design of the battery

**One change against one baseline.** Every test flips exactly one thing relative to B0 and is
measured on the same bars, same window, same friction. Nothing is stacked until Stage G, and
Stage G stacks only survivors — so a winning pair can be attributed and a losing pair does not
bury a part that worked alone (IDEAS.md bundling rule).

**Families isolate the four ways the ICT model differs from ours:**

| family | the question | current rule touched |
|---|---|---|
| A | WHICH level is swept (prev 1m high vs PDH / session H-L / equal highs) | `sweep_of()` reference level |
| B | WHAT confirms the reversal (close through the setup low vs CISD / displacement) | breakout step `bar.c < st["line"]` |
| C | HTF candle context and timing (C2 vs C3, early vs late in the hour) | none — a gate |
| D | zone quality (FVG alone vs FVG + BOS + displacement) | `_fvg_reject()` |
| E | where the trade ends (1R vs liquidity / wick-class / trailing) | `tp = line ± r`, `trail_*` |
| F | SMT vs ES (YM replication) | none — a gate; ES 2020-01 → 2026-10, YM 12 months |
| G | combinations of survivors; Asia-only deployment check | — |

**Run order (cheapest and most informative first):**

1. **T27.0** — produce the two baseline streams (B0, B1) with every label of Stage L attached,
   IS/HO/year/market columns. One run each. Record the trade count and the per-year baseline
   WR/net before reading any label.
2. Stage L on B0, all at once, in this order of interest: **C2, A1, A2, B1, D1, C3, D2, B3**
   (one pass computes them all; the order only says which to read first).
3. **E1 / E2** bar-path re-scoring on the same stream (needs the post-fill bars; adverse bound).
4. **F1 / F2** on the full window with ES (`data/ES_1m_2020_2026-10.csv`); YM replication on its 12 months only.
5. **C1** in-engine — already owed from T26b, independent of the labels.
6. Stage E for label survivors only: **A3** (if A1 passed), **B2** (if B1 passed), **E1-engine**
   (if the re-score passed). E3 only if E1 or E2 showed the exit side has anything.
7. **G1** factorial of survivors on IS, confirmed on HO once. **G2** Asia-only deployment check.

**Multiple testing.** 17 pre-registered tests. If each has a ~1-in-15 chance of a false IS
pass, expect **about one false pass on IS alone**. Defences, all pre-registered here: (i) every
parameter value is fixed below — trying a second value is a new numbered test; (ii) HO is read
ONCE per test, after the IS verdict, and never used to choose anything; (iii) the per-year,
per-market, ex-2022 and random-null conditions must hold jointly, which is far stricter than a
pooled p-value; (iv) a passer must have a **mechanism check** — the gain appears where the
mechanism predicts (T21's short-side flip is the model), not spread evenly; (v) at most ONE
survivor per family goes into Stage G, so the combination stage has ≤ 4 inputs, not 17.
Expected honest yield: 0-2 leads, most likely C-family, consistent with the T-series record.

**Nulls that matter.** A WR gap alone is not evidence — the ledger has eight filters at
48-50% WR that "beat random skip" and still lose. Hence condition 6 of rule E: adopt needs a
positive gross R/trade, otherwise it is a loss-reducer and goes nowhere on its own.

---

## 2. Shared definitions (used by several tests; fixed now)

- **Trading day**: 18:00 ET → 17:00 ET next day (as `TrendAvg` daily and `htf_start()` already
  anchor). **PDH / PDL** = high / low of the previous completed trading day.
- **Session blocks** = `src/sessions.py` FINE buckets (us_close 16-20, asia 20-00, asia_pm 00-02,
  london 02-05, london_pm 05-09:30). A block's high/low becomes a **level** only after the block
  has closed; the current block contributes its **running** high/low over the bars before the
  setup candle.
- **Key-level pool (short side; long mirrors):** PDH, completed session highs of the current
  trading day, the running day high before the setup candle. (The previous 1h candle's high is
  deliberately NOT in the pool — that is C2, already measured.)
- **1m pivot** = the engine's own: a candle whose high (low) strictly exceeds its single
  neighbour on each side, confirmed only once the right neighbour closed (`nearest_prior_swing`).
- **HTF candle** = `htf_start(dt, 60)` (18:00-anchored 1h). **1h C2 (short)** = forming 1h
  high so far (incl. the setup candle) > previous 1h high AND setup close < previous 1h high —
  identical to `location_features.py` `c2_60`.
- **Up-close run (short)**: the maximal series of consecutive 1m candles with close > open
  ending at the setup candle if it is an up-close, else at setup-1 if that is an up-close;
  if neither is an up-close there is no run (label "na"). **CISD level** = the OPEN of the first
  candle of that run. Long mirrors with down-closes and the open of the first down-close.
- **Wick ratio (short)** = (high − max(open, close)) / (high − low) of the setup candle; long
  = (min(open, close) − low) / range. "Small wick" ≤ 0.5, "large wick" > 0.5.
- **Adverse bar-path re-score** (E1/E2): stop unchanged; walk the post-fill bars; the new TP
  counts only on a bar that reaches it AND does not reach the stop; a bar that reaches both is a
  LOSS; the fill bar itself never credits a TP (defer). This is a lower bound on the new target.
- **Random null**: 1,000 draws, same number of trades per year as the allowed half, from the
  same stream; p = share of draws with net R ≥ observed.

---

## 3. The test cases

### Family A — which level gets swept

#### T27.A1 — Key-level sweep (PDH/PDL, session highs/lows)
1. **Hypothesis.** Our setup sweeps the previous 1m candle's high — a micro level with no
   resting stops behind it. ICT sweeps a MAJOR pool. A setup candle that takes PDH or a session
   high and closes back under it should revert more often than one that only takes a 1m high.
2. **Change from current.** None in-engine; a label on top of `sweep_mode: reject_high`.
3. **Add.** `key_sweep` = yes if for at least one level L in the key-level pool standing before
   the setup candle: prev.high < L (the previous candle had not taken it), setup.high ≥ L,
   setup.open < L and setup.close < L. Record which level (descriptive only). No free parameter.
4. **Stage.** Post-hoc label (B0 stream).
5. **Measure.** n, share, WR, gross R/t, net R: yes vs no; per market, per year, IS/HO, by R
   bucket (<8, 8-12, 12-16, ≥16); random null. Expected coverage 5-15% — if below 3% in any
   year the year is "na" (L1 lesson: sub-3% cells are noise).
6. **Kill rule.** Rule L. Pass → T27.A3 (in-engine). Lead (ahead but net-negative) → stack with
   the R ≥ 12 floor as a label first (same table as T26b).
7. **Expected.** T8 tested the 5m/15m-pivot sweep (a weaker "major level") and got a
   loss-reducer, 2/11 years, WR 49.5%. L1 found the 15m level on a decaying edge and 60m
   inverted. PDH/session levels are the untested corner; most likely another +1-2 WR pt
   loss-reducer, with the real question being whether coverage is high enough to matter.

#### T27.A2 — Equal highs / equal lows sweep
1. **Hypothesis.** Equal highs are the densest stop pools; a sweep of a double-top should be
   the highest-probability reversion of the reject_high family.
2. **Change from current.** None in-engine; a label.
3. **Add.** `eqh` = yes if within the 120 completed bars before the setup candle there are two
   confirmed 1m pivot highs P1, P2 (any two, not necessarily adjacent) with |P1 − P2| ≤ **1.0 pt**
   (4 ticks — the one free parameter), both ≥ setup.open (the pair sat above the market when
   the candle opened), AND setup.high > max(P1, P2) AND setup.close < min(P1, P2). Long
   mirrors. Known at the setup close (pivots are confirmed before the setup candle).
4. **Stage.** Post-hoc label.
5. **Measure.** As A1. Also WR by tolerance bucket (≤0.5 / 0.5-1.0 pt) descriptively — NOT as a
   second parameter.
6. **Kill rule.** Rule L. Pass → fold into A3's level pool (one engine option, two level
   classes) rather than a separate build.
7. **Expected.** Equal highs on 1m NQ are frequent and mostly noise; coverage likely 10-20%.
   Prior: a 1m fractal carries zero information vs null (swing-sweep probe). Most likely dead,
   worth one pass because it is free.

#### T27.A3 — Setup re-anchored on the key level (engine)
1. **Hypothesis.** If A1 passes as a label, the full population of key-level sweeps (not only
   those that also happened to sweep the previous 1m high) is the better setup stream.
2. **Change from current.** `sweep_of()` reference level: replace "previous 1m candle's high"
   with "nearest key level above the previous close" when a new option is on. FVG gate, line,
   trigger, entry, stop, TP unchanged.
3. **Add.** Proposed key `sweep_ref: "prev_candle" | "key_level"` (default prev_candle). Under
   key_level a SHORT setup = setup.high ≥ L and setup.close < L for the nearest key level L
   above prev.close (and, if A2 passed, an equal-highs pair counts as L = min of the pair). No
   free parameter. Causal: all levels are closed-block or prior-bar facts.
4. **Stage.** Needs engine option. Build only if A1 (or A2) passed rule L.
5. **Measure.** Rule E table: ON vs OFF, IS/HO, per market, per year, random skip at the same
   count; tick months if avgR < 10pt (unlikely — key-level sweeps come with wide swings).
6. **Kill rule.** Rule E. Adopt → trader configs + B1 check + G2.
7. **Expected.** Trade count drops ~5-10×; per-trade edge may rise but the year will be thin
   (~200-400 trades/yr full window). If A1 was only a lead, do not build.

### Family B — trigger / CISD

#### T27.B1 — CISD confirmed at the trigger
1. **Hypothesis.** Closing below the setup candle's low breaks one candle; closing below the
   open of the whole up-close run that led into the sweep (CISD) breaks the delivery. Trades
   whose trigger also achieved CISD should be the ones that revert.
2. **Change from current.** None in-engine; a label on the existing trigger candle.
3. **Add.** `cisd_at_trigger` = yes if the breakout candle's close < CISD level (short). "na" if
   no up-close run exists. Record run length (1, 2, 3, ≥4) descriptively. Note: for a run of
   length 1 the CISD level (setup open) lies above the setup low, so "yes" is automatic — the
   label only bites on runs ≥ 2, where the first open can be below the line.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1, plus WR by run length. Mechanism check: the gap must come from runs ≥ 2.
6. **Kill rule.** Rule L. Pass → T27.B2.
7. **Expected.** A displacement-depth condition. E2 (breakout close ≥ k ticks beyond) was
   OOS-inverted and the retest-delay embargo showed waiting keeps losers; expect flat or a mild
   inversion (deeper trigger = entry farther from the stop swing = larger R, lower WR).

#### T27.B2 — CISD trigger with entry at the CISD level (engine)
1. **Hypothesis.** TTrades enters on the retest of the CISD level, not of the sweep candle's
   low. If B1 passed, trading the CISD level itself should keep the gain and add the trades
   that CISD-triggered without breaking the setup low.
2. **Change from current.** Breakout step `bar.c < st["line"]` and the resting limit `line`.
3. **Add.** Proposed key `trigger_mode: "line" | "cisd"` (default line). Under cisd: at setup
   install, compute the CISD level from the up-close run (if none → the setup is not installed,
   `setup_filtered` why="no_run"); trigger = a later candle closes below it; entry = resting
   limit AT the CISD level on the retest; stop = `swing_entry` unchanged; replace logic
   unchanged. No free parameter.
4. **Stage.** Needs engine option. Build only if B1 passed.
5. **Measure.** Rule E table. Expect avgR to rise (entry lower, same swing stop) — report R
   distribution ON vs OFF.
6. **Kill rule.** Rule E.
7. **Expected.** Fewer fills (the retest has to come back further) and the embargo lesson
   applies. Likely neutral-to-worse net; build only on a B1 pass.

#### T27.B3 — Displacement (expansion) trigger candle
1. **Hypothesis.** The trigger should be an expansion candle (big body, small wicks); a trigger
   that barely closes through the line is not displacement.
2. **Change from current.** None in-engine; a label.
3. **Add.** `trig_expansion` = yes if the breakout candle's |close − open| / (high − low) ≥
   **0.6** (one free parameter). Known at the trigger close.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1.
6. **Kill rule.** Rule L. Pass → an `arm_filter`-style engine gate (the `extra_arm_filter`
   hook already exists) — a one-line build.
7. **Expected.** This is E2 by another name (conviction at the breakout) → likely inverts
   between halves. Included because it costs nothing and closes the "displacement" question
   with a number.

### Family C — HTF candle model (C2 → C3) and timing

#### T27.C1 — 1h C2 gate + R ≥ 12 floor, in-engine (the T26b follow-up)
1. **Hypothesis.** T26b: C2-yes with R ≥ 12 was +34.5R / 775 trades / 53.1% WR, both markets
   positive, 7/11 years — the best lead in the program. In-engine, with substitution, it should
   stay net-positive on 2020+.
2. **Change from current.** None removed. Two gates added on B0.
3. **Add.** Proposed keys `htf_c2_tf_min: 60` + `htf_c2_filter: true` (a sweep that is not a 1h
   C2 in its direction is `setup_filtered`), and `min_r_pts: 12` (exists). Definition = the
   shared 1h C2 above. No free parameter beyond the pre-chosen 60 / 12.
4. **Stage.** Needs engine option (the C2 gate). The floor exists.
5. **Measure.** A 2×2: {C2 off, on} × {floor 0, 12}. The test is **(C2 on, floor 12) vs
   (C2 off, floor 12)** — attributing to C2, not to the floor. Rule E table plus: random skip at
   the C2 rejection rate with the floor on; ex-2022; B1 agreement (T26b: the wick-gate base
   disagreed, London -19.8).
6. **Kill rule.** Rule E, with the attribution comparison as the ON/OFF pair. Pass → adopt into
   `trader_ict_reject.yaml` as the first C-family survivor, then G1/G2. Fail → the C2 lead is
   closed; C2/C3 labels (below) still run because they are free.
7. **Expected.** Marginal. T26b passed on the minimum (t ≈ 1.25, ex-2022 +13R). With
   substitution and 2020+ only, 50/50 that it holds IS and HO; the B1 disagreement is the
   likeliest failure mode. Worth running because it is the only candidate with a positive gross
   half.

#### T27.C2 — Trade the C3, not the C2
1. **Hypothesis.** TTrades waits for the HTF C2 to CLOSE, then trades the LTF reversal inside
   C3. Our 1m sweep + trigger inside the following 1h candle is exactly his "LTF CISD inside
   C3". Setups whose previous completed 1h candle was a C2 in the trade's direction should
   outperform setups during the C2 itself.
2. **Change from current.** None in-engine; a label.
3. **Add.** `c3_60` = yes if the previous completed 1h candle was a 1h C2 in the trade
   direction (its high > the high of the candle before it AND its close < that high, for a
   short) AND the forming 1h candle's high before the setup candle has not exceeded that C2's
   high (protected swing intact). Long mirrors. No free parameter. Causal at the setup close.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1, plus the 3-way split {c2_60 yes, c3_60 yes, neither} and the R-bucket
   table from T26b (the ≥ 12 cell is the one that mattered).
6. **Kill rule.** Rule L. Pass → engine option `htf_c2_phase: "c2" | "c3" | "either"` as a
   variant of C1's gate (one build serves both). A pass here with a C1 fail re-opens C1 at
   phase=c3.
7. **Expected.** The most ICT-faithful test in the battery. Coverage ~10-15%. Honest prior:
   same shape as c2_60 (+2 WR pts, net-negative below R 12) — a lead, not an edge.

#### T27.C3 — Timing inside the 1h candle: early vs late trigger
1. **Hypothesis.** TTrades: an LTF CISD early in the HTF candle → trade it; late → skip and
   trade the next candle's open. A trigger in the first half of the hour leaves time for the
   HTF candle to deliver; one in the last minutes does not.
2. **Change from current.** None in-engine; a label.
3. **Add.** `trig_early` = yes if minutes elapsed in the 18:00-anchored 1h candle at the
   breakout candle's close < **30** (one free parameter). Known at the trigger.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1, plus WR by 10-minute bucket (descriptive; a non-monotonic pattern = noise).
   Also the time from trigger to fill (bars) by bucket, since late triggers fill in the next hour.
6. **Kill rule.** Rule L. Pass → `extra_arm_filter`-style gate (one-line build).
7. **Expected.** A clock gate on a 1m reversion play; the hour boundary is arbitrary for NQ
   overnight. Most likely flat. Cheap.

### Family D — zone quality

#### T27.D1 — The gating FVG was created by a break of structure
1. **Hypothesis.** A high-probability zone needs the FVG's displacement to have broken a swing.
   Among our close_in setups, those whose gap came from a BOS move should revert more often
   than those whose gap formed inside structure.
2. **Change from current.** None in-engine; a label on the gap already recorded on the trade
   (`fvg_lo/hi`, `fvg_age_min` → the gap's c3 timestamp; c2 = the bar before it).
3. **Add.** `fvg_bos` = yes if the gap's candle 2 closed below the most recent confirmed 1m
   pivot LOW standing before candle 1 (down-gap gating a short). Long mirrors with a pivot
   high. No free parameter.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1.
6. **Kill rule.** Rule L. Pass → `fvg_require_bos: true` in `_fvg_reject()` (small build, the
   gap dict would carry a `bos` flag computed in `_fvg_update`).
7. **Expected.** A 1m pivot break is frequent (most 3-candle gaps of any size break a 1m
   pivot), so coverage may be 70-90% and the label cannot select — the CE lesson (92% coverage).
   If coverage is that high, report and close without a verdict.

#### T27.D2 — Displacement magnitude of the gap's origin move
1. **Hypothesis.** "Price pushed a significant distance away" — a gap created by a large
   displacement candle is a stronger zone than one from an average candle.
2. **Change from current.** None in-engine; a label.
3. **Add.** `fvg_disp` = yes if range(c2) ≥ **2.0 ×** the median 1m range of the 20 bars before
   c1 (one free parameter). No lookahead.
4. **Stage.** Post-hoc label.
5. **Measure.** As A1; plus gross R/t by displacement quartile (descriptive).
6. **Kill rule.** Rule L. Pass → `fvg_min_disp_mult` gate.
7. **Expected.** T3's gap-size sub-gate (≥ 2pt) had "no clean pattern". A relative measure
   may do slightly better; most likely flat.

_D3 (gap freshness, `fvg_attempts`) is NOT re-run: T7 settled it on the decade (exactly-1
attempt +25R on 3 months → -1,097R decade, 48.0% WR)._

### Family E — targets and exits

#### T27.E1 — Liquidity target instead of fixed 1R
1. **Hypothesis.** The reversion's natural destination is the opposing pool (PDL, session low,
   the last 5m swing low), not a geometric 1R. When that pool is between 1R and 2R away, aiming
   for it should raise R per winner more than it lowers the win rate.
2. **Change from current.** `tp = line − r` (short). Stop unchanged.
3. **Add.** TP_liq = the nearest level below the entry at FILL time from: PDL, completed
   session lows of the day, the running day low before the fill, the latest confirmed 5m
   pivot low (k=1, the L1/T8 tracker). Rule: if **1R ≤ (entry − TP_liq) ≤ 2R** then TP = TP_liq,
   else TP = 1R. The 1R..2R band is the one pre-chosen parameter (no sweep).
4. **Stage.** Post-hoc **adverse bar-path re-score** first (same trades, same stops, bars after
   the fill are known), then engine option `tp_mode: "fixed" | "liquidity"` if it passes.
5. **Measure.** On the trades where TP_liq applies (share!): net R re-scored vs actual; WR,
   avg winner R; per market, per year, IS/HO; the 3 tick months via the tick engine for the
   engine stage (a farther TP is less same-bar-sensitive, but the stop-and-TP-same-bar case is
   adverse-scored on bars and must be checked on ticks).
6. **Kill rule.** Re-score: net R improvement in BOTH IS and HO, ≥ 5/7 years, both markets,
   on the applicable subset, and the improvement is not concentrated in trades whose
   stop-and-TP collided on one bar (if > 25% of the gain is in adverse-resolved bars → "unjudgeable
   on bars", tick months decide). Pass → engine build, rule E.
7. **Expected.** "Static exit levers tend to reduce R; 1R is hard to beat" (ledger). A liquidity
   target is adaptive, which is the one exit direction never properly tested (the C1 swing-to-
   swing target was flagged and never run). Honest prior: WR falls ~10 pts on the applicable
   subset, avg winner rises ~1.4R, net about flat.

#### T27.E2 — Wick-class-dependent target (small-wick C2 → 2R; large-wick → 1R)
1. **Hypothesis.** TTrades: a small-wick reversal candle precedes expansion (aim far); a
   large-wick one is a consolidation signal (aim near). Our setup candle IS the 1m C2.
2. **Change from current.** `tp` for the small-wick subset only.
3. **Add.** Step 1 (label): WR / gross R/t of small-wick (ratio ≤ **0.5**) vs large-wick setups
   at the existing 1R. Step 2 (re-score): small-wick trades at TP = 2R, adverse bar-path bound;
   large-wick unchanged. The 0.5 threshold is the one parameter.
4. **Stage.** Post-hoc label + re-score; engine option `tp_wick_rule` only on a pass.
5. **Measure.** Step 1 as A1. Step 2: net R re-scored vs actual on the small-wick subset, per
   market/year/IS/HO; tick months for the engine stage.
6. **Kill rule.** Step 1 must show the class carries information (rule L on WR, either
   direction — if large-wick wins, the ICT reading is inverted here and step 2 is skipped).
   Step 2: re-scored net ≥ actual in both IS and HO and ≥ 5/7 years. Pass → engine, rule E.
7. **Expected.** Step 1 is the interesting number: the whole program says setup geometry does
   not move the odds (T16: 5 definitions, WR 47.8-51.4 everywhere). Expect flat; a 2R target
   on a ~50% coin is a loser (WR at 2R would need > 35% + friction and the 1m path rarely
   runs 2R before a 1R-sized pullback). Skip step 2 unless step 1 surprises.

#### T27.E3 — Trail behind new protected swings (tick months only)
1. **Hypothesis.** On multi-leg moves, trailing the stop behind each new protected swing
   captures more than 1R.
2. **Change from current.** Exit: 1R TP replaced by a swing-trail once +1R is reached.
3. **Add.** After the trade reaches +1R (unrealised), drop the TP; stop = latest confirmed 1m
   pivot high (short) + 3pt, ratcheting only toward profit. Parameter-free beyond the existing
   +3pt buffer.
4. **Stage.** Needs engine option — in BOTH `PaperSimEngine` (bar bounds, `trail_mode`
   adverse/lagged already exist for a fixed-buffer trail) AND `HybridTickEngine` (no trailing
   support today). **Judge only on the 3 tick months**; bars only to show the two bounds.
5. **Measure.** Tick-exact net R vs the fixed-1R run on the same months; per market; the
   bar bounds alongside.
6. **Kill rule.** Tick-exact net ≥ fixed 1R in all 3 months AND the bar bounds do not diverge
   by more than the gain (the C1 law). Otherwise closed, as C1 was.
7. **Expected.** C1: +180R lagged vs -270R adverse — unverifiable on bars. Three tick months
   (~2,300 B0 trades) can decide the sign but not a year. Lowest priority in the battery; build
   only if E1 or E2 shows the exit side has anything at all.

### Family F — SMT (NQ vs ES / YM)

_Data (updated 2026-10-02): ES 1m now covers **2019-12-29 → 2026-10-01**
(`data/ES_1m_2020_2026-10.csv`, Databento ES.v.0, $8.72; 99.96% of NQ's 2020+ timestamps have an
ES bar; overlap with the old `ES_1m_12mo.csv` matches exactly). F1/F2 are therefore FULL tests
under Rule L (IS/HO, per-year, both markets) — no longer lead-only. YM still covers only
2025-05-27 → 2026-05-29, so `smt_ym` stays a 12-month replication check, not a gate._

#### T27.F1 — 1m SMT at the setup candle
1. **Hypothesis.** NQ takes its previous 1m high while ES fails to take its own — the raid is
   NQ-specific liquidity, not a market-wide impulse, and reverts more often.
2. **Change from current.** None; a label.
3. **Add.** `smt_es` = yes if at the NQ setup candle's timestamp the ES 1m candle has
   ES.high ≤ ES.prev_high (short; long mirrors with lows). "na" if the ES bar is missing. No
   free parameter. Replication label `smt_ym` identically on YM.
4. **Stage.** Post-hoc label, full 2020-01 → 2026-10 window.
5. **Measure.** WR / gross R/t yes vs no, IS vs HO, per market, per year, random null; YM sign
   agreement on its 12 months.
6. **Kill rule.** Rule L. Pass → engine option `smt_gate` (Stage E).
7. **Expected.** X3 found ES/NQ divergence dead at the session level and the 1m fractal carries
   no information; but 1m SMT at the exact sweep candle is a different object and untested.
   Coverage maybe 30-40% (ES and NQ make 1m highs together most of the time). Prior: flat.

#### T27.F2 — 1h SMT on C2 trades
1. **Hypothesis.** The ICT-faithful version: NQ's forming 1h candle has swept the previous 1h
   high (c2_60 yes) while ES's forming 1h candle has not — a cracked correlation at the HTF.
2. **Change from current.** None; a label on the c2_60 = yes subset.
3. **Add.** `smt60_es` = yes if c2_60 = yes for NQ AND ES's forming 1h high so far ≤ ES's
   previous 1h high (short). No free parameter.
4. **Stage.** Post-hoc label, full window, on the c2_60 = yes subset.
5. **Measure.** As F1 within the c2_60 subset; by R bucket.
6. **Kill rule.** Rule L within the c2_60 subset.
7. **Expected.** Underpowered (≈ 120 trades/quarter). Will almost certainly return "not
   decidable"; run it because it is free once F1's alignment code exists, and its number tells
   the trader what data would be needed.

### Family G — combinations and the deployment check (survivors only)

#### T27.G1 — Factorial of survivors
1. **Hypothesis.** Survivors act on different mechanisms (level / trigger / HTF context / zone /
   exit) and should at least add; a sub-additive pair means they select the same trades.
2. **Change from current.** B0 + all Stage-E survivors switched on, in a full 2^k factorial
   (k ≤ 4 by construction).
3. **Add.** Nothing new. Each cell = a config.
4. **Stage.** Engine runs, IS first; the chosen cell is confirmed on HO exactly once.
5. **Measure.** Rule E table per cell; interaction = cell − sum of main effects; per market.
6. **Kill rule.** The chosen cell must beat every single-survivor cell on IS net R AND on HO net
   R, both markets, ≥ 5/7 years, with positive gross R/t. If no cell does, the best single
   survivor stands alone (T23 lesson: "only in combination" is a caution, not a finding).
7. **Expected.** Most likely 0 or 1 survivor reaches here, making G1 a no-op; if two, a
   sub-additive overlap (both are "the trade is in a real HTF sweep" in disguise).

#### T27.G2 — Asia-only deployment check
1. **Hypothesis.** The deployable session is the Asia killzone (T24). The final config must
   improve the Asia killzone cell specifically, not just the pooled window.
2. **Change from current.** Apply the G1/E winner to `trader_ict_reject_asia.yaml` (session
   mode `windows` 20:00-00:00, flatten window, wick gate ON as that config has it) and to the
   same config with the wick gate OFF.
3. **Add.** Nothing new.
4. **Stage.** Engine runs, 2020-01 → 2026-07, IS/HO, both wick-gate settings.
5. **Measure.** Rule E table vs the unchanged Asia config; `cut` count (window flattens);
   max drawdown; the 3 tick months.
6. **Kill rule.** Rule E on the Asia killzone cell in both wick-gate settings; drawdown not
   worse. Pass → the first config change since T24 that is justified on 6.5 years; bump
   STRATEGY_VERSION (MINOR), update CONFIG.md, paper-trade.
7. **Expected.** Whatever reaches here has already passed 6 conditions on 20k trades; the
   Asia cell is ~1/4 of them, so expect the sign to hold and the magnitude to shrink.

---

## 4. Summary table

| # | name | stage | family | free param (fixed) | prior |
|---|---|---|---|---|---|
| A1 | key-level sweep (PDH / session H-L) | L | level | none | loss-reducer |
| A2 | equal highs/lows sweep | L | level | tol 1.0 pt | dead |
| A3 | setup re-anchored on key level | E (if A1) | level | none | thin |
| B1 | CISD confirmed at trigger | L | trigger | none | flat / inverts |
| B2 | CISD trigger + CISD-level entry | E (if B1) | trigger | none | worse |
| B3 | expansion trigger candle | L | trigger | body/range 0.6 | E2 again |
| C1 | 1h C2 gate + R ≥ 12 in-engine | E | HTF | 60 / 12 | marginal, 50/50 |
| C2 | trade C3 not C2 | L | HTF | none | lead |
| C3 | early vs late in the hour | L | HTF | 30 min | flat |
| D1 | FVG + BOS | L | zone | none | cannot select |
| D2 | FVG displacement ≥ 2× median | L | zone | 2.0× | flat |
| E1 | liquidity target in [1R, 2R] | re-score → E | exit | band 1-2R | flat |
| E2 | wick-class target | L → re-score | exit | ratio 0.5 | flat |
| E3 | swing trail (tick months) | E (last) | exit | none | unjudgeable |
| F1 | 1m SMT vs ES (+YM) | L, 2020+ | SMT | none | flat |
| F2 | 1h SMT on C2 trades | L, 2020+ | SMT | none | underpowered |
| G1 | factorial of survivors | E | combo | — | no-op |
| G2 | Asia-only deployment check | E | deploy | — | sign holds |

Cost: T27.0 + all Stage-L labels = two baseline runs and one labelling pass (an afternoon);
C1 = four engine runs; everything else is conditional.

---

## 5. Where the mapping in the brief is right, and where to push back

- **(a) "Our sweep is of the previous 1m high; ICT sweeps major levels — biggest untested
  difference."** Mostly right, with a correction: T8 already tested the sweep of a 5m/15m pivot
  level (loss-reducer, 2/11 years) and L1 mapped pivot levels across 5m-60m (edge decays with
  timeframe and INVERTS at 60m). What is untested is PDH/PDL, session extremes and equal
  highs — A1/A2 — and the sweep as the SETUP REFERENCE rather than a gate (A3). Expect the
  T8 shape, and treat "major level" as several tests, not one.
- **(b) CISD vs one-candle break.** Right as a description. But note the direction of the
  change: CISD is a DEEPER confirmation, and every deeper/later confirmation tested here (E2
  conviction, retest-delay embargo) kept the losers and dropped the winners. B1 is designed so
  the label can show an inversion cleanly (run length ≥ 2 is where it bites).
- **(c) C2 vs C3.** Right, and more favourable than the brief states: TTrades's execution is
  "LTF CISD inside the HTF C3" — our 1m sweep → trigger → retest IS a 1m CISD-and-retest. So
  B0 trades that happen inside a 1h C3 (label C2) are already close to his model; the test is
  cheap and faithful. The "HTF bias from the C2 close" part, by contrast, is a trend gate if
  implemented as direction-only (dead axis, A3/T5/T9-T15/bos15) — define it as the sweep
  (C2/C3 labels), never as direction.
- **(d) Fixed 1R vs dynamic targets.** Right that it is untested in its adaptive form. The
  constraint is measurement: any farther or path-dependent target must be scored on the
  adverse bar bound and confirmed on ticks (C1, T17b). E1/E2 are built as re-scores for that
  reason; E3 is tick-only.
- **Zone quality (D).** Likely a coverage problem rather than a signal problem: on 1m NQ most
  3-candle gaps break a 1m pivot, so "FVG + BOS" may describe 80%+ of our setups (the CE
  lesson). The displacement MAGNITUDE (D2) is the only part with selecting power.
- **SMT.** Was data-limited (12 months); ES 2020+ was bought 2026-10-02, so F1/F2 now run as
  full Rule-L tests. YM remains a 12-month replication check only.
- **Stop at the protected swing / 0.5 of the order block.** Already ours (`swing_entry` +3pt);
  the buffer axis is mapped (T4, T19 interior optimum at 2-8pt, T23 3pt vs 5pt on the year) —
  no test here, by design.
- **Not in the brief but implied by the material:** the ICT model is a ONE-trade-per-HTF-
  candle model (one C3 per C2). Our engine re-arms on every new 1m sweep. If C2 passes, a
  "one entry per 1h candle" rule is the natural next test (it is also a trade-count cutter,
  i.e. a friction lever). Logged as a follow-on, not numbered here.

---

## 6. Open definition questions for the trader (ask before building Stage E)

1. **Which levels count as liquidity** for the sweep: PDH/PDL, session highs (which sessions —
   Asia 20:00-00:00? London 02:00-05:00? the NY RTH high = PDH?), equal highs — and does a
   1m-candle high ever count on its own? (Decides A1 vs A3; today we trade the latter.)
2. **Equal highs tolerance** on NQ 1m/5m: how close is "equal" — ticks, points, or visual?
   (A2 uses 1.0 pt; a different number is a new test.)
3. **CISD run**: does the run of up-close candles include the sweep candle itself if it closed
   up? Does a doji break the run? Is the level the OPEN of the first candle or the LOW of the
   first body? (B1/B2.)
4. **C2 timeframe**: 1h, 4h or daily for an NQ 1m execution? Closed or forming? Must the 1m
   setup direction match the HTF C2 direction? (C1/C2 — T26 found 4h dead and 1h alive.)
5. **C3 entry window**: how late in the HTF candle is "too late" (C3's minute threshold — we
   use 30 of 60)? And does "skip, trade the next candle's open" mean a market order at the
   open or another LTF setup inside C4?
6. **Zone quality**: for "the move broke structure", which swing — a 1m pivot, a 5m/15m pivot,
   or the dealing-range extreme? "Significant distance" — in points, in gap sizes, or in ATR?
   (D1/D2.)
7. **Targets**: when the small-wick C2 says "expansion", is the target the previous candle's
   extreme (which previous candle — 1h?), a deviation projection (which multiple?), or the
   next pool? When no pool sits between 1R and 2R, do you still take the trade at 1R, or skip?
   (E1/E2.)
8. **Trailing**: "behind new protected swings" — swings on the 1m or the 5m? Does the first
   trail step wait for +1R, or does it start at the first new swing? (E3.)
9. **SMT**: compared against ES only, or ES and YM both? At the sweep candle (1m) or at the
   HTF candle (1h)? Does a divergence that appears AFTER the setup candle but before the fill
   count? (F1/F2 — also decides whether to buy ES back-history.)
10. **One trade per HTF candle?** After a C3 entry (win or loss), do you re-enter on a new 1m
    setup in the same 1h candle, or wait for the next HTF candle? (The follow-on in section 5.)
11. **Still open from T19**: is "break the line" a CLOSE through it (what we run) or a wick?
    Is the 3pt stop buffer fixed?

## 7. Amendment 1 (2026-10-02, before any run) — the IC-CISD cheat-sheet delta

The user supplied a fuller IC-CISD cheat sheet. The manager (Fable) accepted the delta; this
section OVERRIDES the earlier text wherever they conflict. Battery is now **24 pre-registered
tests; expect ~1.5 false IS passes; same five defences.**

**Shared definitions (replace the up-close-run bullet; add three):**
- **Up-close run (short):** the maximal series of consecutive 1m candles with close > open ending
  at the setup candle if it is an up-close, else at setup−1 if that is; neither → "na".
  **CISD level (short) = the LOWEST LOW of the run** (source: "a full LTF candle close below the
  lowest low of the entire up-close series"). **Protected swing (short) = the HIGHEST HIGH over
  the run ∪ the setup candle**; with no run, the setup candle's high. Long mirrors. For a run of
  length 1 the CISD level equals our line, so B1 bites only on runs ≥ 2.
- **Midnight open** = open of the most recent 00:00 ET 1m bar at or before the setup candle
  (16:00-00:00 setups reference the previous midnight); "na" if none in the last 24h.
- **5m FVG** = the engine's three-candle gap on clock-aligned 5m candles, tracked directionally,
  marked broken on a 5m close through the far edge (as `_fvg_update` on 1m).
- **Structural target pool (short)** = closed-session lows of the current trading day, running day
  low before the fill, PDL (long mirrors). "Room" = entry → nearest pool level in the trade
  direction, in R.

**Test edits:**
- **B1/B2:** CISD level = the corrected lowest-low definition everywhere; B2's limit rests AT the
  CISD level, stop `swing_entry` unchanged. Corrected before any run.
- **NEW B4 — Track A, market entry on the trigger close (engine):** fill at the open of the bar
  after the breakout candle (`entry_mode: "trigger_close"`), stop anchored on the protected swing
  (`stop_mode: "protected_swing"`), buffer = existing `swing_stop_ticks` (**3pt kept**, one change
  at a time). Rule E; tick months mandatory. Built in order #3 regardless of labels. Prior negative.
- **C3:** early threshold **30 → 20 min**; late → model trades C4, labelled only.
- **C2:** descriptive fields `prev1h_closure` ∈ {reversal_with, continuation_with, other} and
  `setup_vs_1h_open` (short: setup close above the forming 1h open).
- **NEW D3 — midnight-open side (label):** short only if setup close > midnight open, long only
  if below. Rule L. Expected dead (T26). The old "gap freshness" note becomes unnumbered.
- **NEW D4 — POI is a 5m FVG (label):** `fvg5_in` = setup close inside an unbroken directional 5m
  FVG. Rule L. Genuinely open.
- **E1 rewritten — 2R minimum / structural target:** E1a TP = flat 2R; E1b TP = nearest pool level
  if room ≥ 2R, else SKIP (label `room_2r`, Stage L in order #1). Adverse bar-path re-score; tick
  months for the engine stage. Kill: re-scored net ≥ actual in IS and HO, ≥ 5/7 years, both markets.
  Old [1R, 2R] band dropped.
- **E2:** step 2 = "E1a split by wick class" (no extra run).
- **NEW E4 — structural invalidation exit:** exit at the close of the first post-fill bar that
  closes beyond the protected swing, unless the stop fired first (same bar → the stop stands).
  Bar-exact re-score, then `exit_on_close_beyond`. Kill as E1; gain must come from saved losers.
  Prior negative (C5 breakeven law).
- **NEW E5 — displacement time-stop:** exit at the close of the 3rd completed bar after the fill
  bar if that close is not in the trade's favour vs the entry, unless stop/TP resolved. One param
  (3). Re-score, then a wired `max_hold_bars`-style option (RULE 2). Prior negative (C4).
- **NEW W1 — the model's own RTH windows (no build):** B0 with `session.mode: windows`
  `[["09:30","10:30"]]` and `[["12:00","13:00"]]`, `flatten: window`. A window is a lead only if
  gross R/t > 0 in IS and HO and ≥ 5/7 years. Not deployable without the trader (they excluded RTH).
- **Deferred:** continuation order blocks / nested continuations; 50%-retrace invalidation;
  the 1-2-tick protected-swing buffer (only after B4 passes at 3pt); C4 re-entry after a late C3.

**Run order:** Stage-L pass reads **C2, A1, B1, D4, A2, D1, D3, C3, D2, B3, E2-step1, room_2r,
F1, F2**; then E1a/E1b/E4/E5 re-scores (order #2); then C1 in-engine and B4 (order #3); W1 anytime.

**Pushbacks recorded:** SMT "mandatory" is still judged as a Rule-L test against the null (a 30-50%
trade cut must beat random skip); Track A uses our 3pt buffer, not the source's 1-2 ticks; the
time-stop threshold is fixed at "close not beyond the entry at bar 3" so it cannot be tuned later.

**Trader questions added:**
12. The source's NQ windows are 09:30-10:30 and 12:00-13:00 ET (RTH); you excluded 09:30-16:00.
    Rule or preference — would you trade this model there?
13. CISD level: lowest low of the up-close series, or the open of its first candle? Does the
    series include the sweep candle itself?
14. Stop: 1-2 ticks beyond the protected swing (source) or your 3pt?

## 8. Status (2026-10-02) — battery COMPLETE

Window 2020-01 → 2026-10, bars, defer; manager verdicts from work orders #1-#4 (details in
`research/IDEAS.md`, T27 sections). **24 pre-registered tests → 1 pass-as-research (C1), 1 lead
(A1), 22 fail or cancelled.** (This section supersedes a per-row verdict column in section 4.)

| test | verdict | plain-language |
|---|---|---|
| A1 key-level sweep | FAIL, **lead** | Sweeps of session highs/lows are the only trades with a positive gross edge, but ~60 a year, London only, too few to pass. By level: session H/L 324t WR 57.8% +39.4R; PDH/PDL 40t 53.8% +2.2R; day H/L 26t 40.0% -6.5R. |
| A2 equal highs/lows | FAIL | Carry no information. |
| A3 re-anchored setup | cancelled | Parent A1 did not pass. |
| B1 CISD at the trigger | FAIL | The deeper confirmation makes trades slightly worse (keeps losers). |
| B2 CISD-level entry | cancelled | Parent B1 failed. |
| B3 expansion trigger | FAIL | Helps a little in Asia only. |
| B4 Track A market entry | FAIL | Loses less overall but only in the holdout; in-sample worse by 48R; still a losing coin. |
| B4C1 (descriptive) | — | Floor 12 + 1h C2 with the market entry: -50.1R vs +55.2R with the retest — the retest does real work inside C1. |
| C1 1h C2 + 12pt floor | **PASS as research / LEAD for deployment** | +55R on 1,104 trades, 53.5% WR, positive both halves and 5/7 years, beats 25 random-thinning runs (p .038 pooled, marginal per half), agrees on the wick-gate config, stable at floors 10/14 — all of it in London / NY pre-open; Asia keeps 12-24 trades/yr. Research config `config/trader_ict_c2_floor12.yaml`, not deployed. |
| C2 trade the hour after a 1h C2 | FAIL | Worse than trading during the sweep hour. |
| C3 early in the hour | FAIL | Noise. |
| D1 FVG + BOS | FAIL | 67% of gaps already break a swing; cannot select. |
| D2 displacement | FAIL | Bigger moves behind the gap do not help. |
| D3 midnight-open side | FAIL | Sign flips between halves. |
| D4 5m FVG | FAIL | Adds nothing to the 1m gap. |
| E1a 2R target | FAIL | Wins a third of the time, ends slightly worse. |
| E1b structural target | FAIL | 20%-hit lottery, no net gain. |
| E2 wick class | FAIL | No information. |
| E3 trail | cancelled | The exit side is dead. |
| E4 close-beyond-swing exit | FAIL | Saves as many losers as it kills winners. |
| E5 3-bar time stop | FAIL | Costs ~290R. |
| F1 / F2 SMT vs ES | FAIL | Zero information over 6.7 years. |
| W1 RTH windows | FAIL | No positive gross edge across both halves. |
| G1 / G2 | no-op / FAIL | One survivor; too thin in the Asia killzone. |

**Post-hoc, descriptive only (not actionable, not pre-registered; side selection is a closed
axis):** C1 long +66.9R / short -11.7R.

**Method notes carried forward:** the year-stratified random null and the in-engine `skip_prob`
null caught what pooled WR gaps would have passed (A1, B3); an identity-replay check before any
re-score and a mechanics smoke test before any new entry mode (B4's caught a routing bug);
purchased tick data must be real files under `data/`.


## 9. Sweep 2 → `research/T31_sweep2.md`
The second sweep (per market, on the T29 base, every earlier closure re-opened) is written up there.
