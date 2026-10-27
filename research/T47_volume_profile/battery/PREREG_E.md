# T47 Wave E — pre-registration (volume-profile ideas in their own ENGINE roles, one at a time)

Written 2026-10-27 by the Fable work manager after Wave L (`VERDICTS.md` closing summary), before any Wave-E run.
Scope (user: "keep testing everything … take your time"): the E-stage ideas of `../TEST_IDEAS.md` in the roles the
source uses them — **E.1 VP10** target at fair value / the opposing node (exit), **E.2 VP13** standalone Asia balance
fade (new entry object), **E.3 VP11** stop behind a node (stop), **E.4** first tap of a prior value level with the
LEVEL as the entry (setup B). One entry at a time; each gets its own section filled before its first run, its own
MINOR version (default OFF, RULE 2 wiring, S6 identity proven) and its own work orders. Shared protocol from
`PREREG.md` §0-§1 applies (base, window, reserve, definition check by code on the user's behalf, verdict wording).
Only E.1 is fully pre-registered here; E.2-E.4 are outlined and will be completed, one by one, after E.1's verdict.

## E.0 Shared facts and the deployability question (checked 2026-10-27, read-only)

- **The engine's bars carry volume.** Backtest bars are `scripts/signal_scanner.Bar(dt,o,h,l,c,v)` (built by
  `scripts/bar_window.load_window` from the CSV `volume` column); the live adapter `scripts/paper_sim.Bar` sets `.v`
  from the IB bar's volume. `StateMachine.recent` keeps the last **4,096 completed bars** (≈ 2.8 trading days), which
  covers the developing (18:00 →) profile, the prior RTH session and the prior overnight — not the prior week.
- **Stop and target are decided at the FILL** (`StateMachine.entry_stop`, `stop_mode: swing_entry`, called with the
  completed bars before the entry candle; `tp = self._tp(line, r, side)`). The fill is therefore the causal point for
  any level-based target or stop: everything the engine can see there is ≤ the bar before the entry candle.
- **Route chosen: in-engine, from the engine's own bars** — `src/volume_profile.build_profile` on the `recent` bars
  of the current Globex day (and, where an entry needs them, the prior RTH / overnight slice), computed at the fill.
  Backtest and live then run the SAME code on the SAME bar stream (RULE 2), no file is prepared in advance, and a pass
  would be **deployable as built** (paper_sim must prime `recent` with history back to the previous 18:00 at start-up —
  a mechanics check, WO#9 step 1). Rejected alternatives: (i) a per-setup override file (`ext_flags`-style) — exact and
  cheap for research but the developing profile cannot be prepared in advance, so the live path would not exist and
  a pass would be a research result only; (ii) a research hook injecting `Levels` — same problem. **Declared
  difference from the Wave-L tool:** the in-engine profile is NOT roll-adjusted (the engine has no roll calendar); on
  the ~4 roll evenings a year the 18:00-19:59 bars sit in the old contract, ~80-320 pt away, and can only add a far
  cluster. WO#9 measures the in-engine vs roll-adjusted level agreement on every base fill and reports the roll-evening
  cases separately.
- **Judged in the engine (P2-X).** Exit and stop changes re-time every trade and change the trade count (a closer
  target frees the slot earlier, a farther one holds it longer: T37.F's blocking cost), so no skip-null applies. The
  pre-registered null for a LEVEL-based exit is the **random-target re-score null** (E.1.6): is a node target better
  than a random target of the same distance on the same trades? It separates "a closer target wins more often"
  (mechanical) from "the node is a better place to exit". The engine ON − OFF is the decision; the re-score is the
  diagnostic and the null.
- **Small-R law.** Node targets of 0.7R on a 12-pt stop are 8.4 pt; `same_bar_tp: defer` stays on and the share of
  ON trades whose target is < 12 pt from the line is reported (a result carried by them is "bars-unjudgeable").

## E.1 = T47.VP10 — target at fair value / the opposing node (exit)

- **Role.** Exit / target, in the source's own role: "the first target is the developing POC ('never fight through
  point of control') or the opposing value level" [V12 05:07, V3 04:08]; "skip a fade whose distance to POC is too
  small to pay (≈ 6 pt on NQ in Asia)" [V11 11:09]. Tested as the target of S6's existing trades; the "too close →
  skip" piece is a report row (E.1.5), not part of the primary.
- **Engine option (MINOR version v0.50.0, default OFF).** `vp_tp_mode: off | record | node`:
  - at the fill, after `entry_stop` has fixed `line`, `stop`, `r`: build the developing profile from the completed
    `recent` bars with `dt ≥ 18:00 of the current Globex day` (the same bars `entry_stop` scanned — nothing from the
    entry candle), `alloc uniform`, tick rows, VA 70 % tv; **candidates** C = {dev POC} ∪ {the NEAR edge of every dev
    HVN (`Profile.hvns()`, σ 2 pt / prominence .15 / edge .5 — the Wave-L constants) that lies beyond the line in the
    trade's direction}; a candidate counts only if it lies beyond the line in the trade's direction (short: p < line);
  - `node`: **tp = the nearest candidate p with `0.7·r ≤ |p − line| ≤ 2.0·r`; none → tp = line ∓ r (the S6 1R
    target)**. `record`: tp unchanged (identity with S6), candidates recorded. Both modes record on the setup / trade:
    `vp_tp_src` (node | 1R | none), `vp_tp_px`, `vp_tp_r` (= |tp − line| / r), `vp_cand_r` (the nearest candidate's
    distance in R, even when outside the band), `vp_n_cand`.
  - `vp_tp_min_r 0.7`, `vp_tp_max_r 2.0`: config keys for transparency, **fixed** here (one band = the entry's one
    free parameter; the cousin is the band 0.5-3.0).
  - RULE 2: read in `backtest_sim`, `backtest_hybrid` (the tick engine calls `sm.entry_stop` → same code; it must
    forward the keys, not raise) and `paper_sim`; the hybrid's own TP check uses `p["tp"]` and needs no change.
  - Identity: OFF and `record` reproduce the S6 cells trade by trade (the anchor test and the four OFF lists);
    `node` with `vp_tp_min_r = vp_tp_max_r = 1.0` reproduces them too (a candidate exactly at 1R is the 1R target).
- **Definition.** Interpretation choices (alternatives not taken): the developing (18:00) profile (alt: the 16:00
  "CVP" variant — report run if time allows; the prior-RTH / overnight levels as candidates = cousin (c)); the near
  EDGE of a node, not its peak (the source exits before the node, "never fight through it"; alt: the peak — not taken);
  the POC itself as a candidate (its peak; the source's "first target is the POC"); nearest candidate inside the band
  (alt: the farthest inside the band — more R, fewer wins; not taken); the band 0.7-2R (lower bound from TEST_IDEAS,
  upper bound = "bigger targets only on A-rank trades" read as a cap); computed at the fill (alt: at the setup close —
  the Wave-L features; declared E.0). Trader questions: none (the trader does not use VP). Definition is the video's.
- **Free parameter.** The band [0.7, 2.0]·R. **Cousins (engine runs):** (a) band [0.5, 3.0]; (b) POC-only candidates
  (`vp_tp_cands: poc`); (c) prior-RTH VAH / POC / VAL as the candidate set (`vp_tp_cands: prior`, needs the prior-RTH
  bars from `recent`) — (c) runs only if (a)/(b) leave the sign ambiguous. Report rows: the band-boundary trades
  (candidates at 0.6-0.7R and 2.0-2.5R — where the fallback decides), and the "too close" skip row (E.1.5).
- **Cells.** Asia (`t31_asia`), London (`t31_london`), NY-c2 (`t31_ny_c2`, verdict only if net-positive in both
  halves), NY-noc2 (report). Each cell: OFF (= the T45 list, re-run once at v0.50.0 as identity), `record` (identity +
  candidates), `node`, cousins (a), (b).
- **Pass rule (P2-X, per market).** ALL hold: (1) ON net ≥ OFF in IS and HO (−3R tolerance) and strictly better in
  one; (2) ≥ 4/7 years not worse (−0.5R); (3) ON gross R/trade > 0; (4) top 5 % of ON trades by R supply ≤ 50 % of the
  gain over OFF, and the gain survives removing the single best year; (5) max drawdown of ON ≤ 2 × OFF in each half;
  max consecutive losses and the worst 3 months reported; (6) cousins (a), (b) monotone or plateau with the primary
  in BOTH halves (erratic → UNJUDGEABLE); (7) slippage stress (4 ticks on flattens, 2 on stops) still ≥ OFF; (8) the
  random-target re-score null (E.1.6): p ≤ .05 pooled and ≤ .10 in each half; (9) trade-count change reported; if the
  gain comes from the extra trades a shorter hold admits (substitution), it is reported as "slot effect", not "the
  target" — the split OFF-shared vs ON-only trades is mandatory (T37.F's method). NY: additionally net-positive in
  both halves. **PASS = all nine**; a PASS is a forward-test / reserve candidate, never an adoption.
- **Prior ~5-10 %.** 1R is the exit that survives on this base (T31: 2R, structural bail-outs, pool targets, K6/K6c
  level targets, partial / breakeven all failed on S3 and S6); T37.F's runner passed stage 1 then failed P2-X (tail,
  blocking); Wave L's VP2 found that a node on the path does not change how S6 trades end (same TP/SL mix, flagged
  trades are coin flips) — if nodes do not stop price, targeting them is just a closer or farther target. Mechanically
  a 0.7-1R target raises WR and lowers R per win; a 1-2R target does the reverse; the null (E.1.6) is built for that.
- **Mechanics checks (before any number is believed).** 20 `node` fills printed with line, stop, R, the dev POC, the
  HVN list with edges, the candidates in the trade direction, the chosen target and its distance in R — hand-checked
  against an independent brute-force histogram of the same bars (as Wave-L WO#1 step 3.3); the option fires on a
  known month (count of node vs 1R per market); OFF / `record` / `node@[1,1]` identities; paper_sim's `recent` priming
  depth at start-up stated (must reach the previous 18:00 or the live profile is truncated → documented as a
  deployment prerequisite); the in-engine (unadjusted) vs Wave-L `Levels` (roll-adjusted, at S) agreement on every base
  fill: dev POC and the candidate set, with the roll-evening fills listed separately.
- **E.1.5 Report row — "too close to pay" skip.** From the `record` run: base trades whose nearest candidate in the
  trade direction lies < 0.5R away (`vp_cand_r < 0.5`), phantom identity G = −Σ net R, side-stratified null as in
  Wave L; fixed-point cousin < 6 pt (the source's own number). Report only (R-phrased at the fill; a phantom at the fill
  is not an `ext_flags` object — an engine form would be a new option, pre-registered only if the row is strongly
  signed in both halves).
- **E.1.6 Diagnostic re-score + random-target null (before the engine verdict is read).** Re-scorer on the OFF trade
  list using the bars: (i) **identity replay** — stop + 1R must reproduce every recorded outcome (0 mismatches,
  `same_bar_tp: defer`, hold cap 480, window flatten); (ii) node-target re-score on the same trades (the engine's
  recorded `vp_tp_px` from the `record` run): per-trade ΔR vs 1R, net per half / year / side, WR, the TP/SL/flatten
  mix; (iii) **null**: 1,000 draws, seed 1 — the multiset of chosen target DISTANCES (`vp_tp_r` of the node trades) is
  reassigned at random to trades within (market × half × side) strata, each trade re-scored at its assigned distance
  (non-node trades keep 1R), p = (k+1)/(D+1) for ALL / IS / HO with k = draws whose net ≥ the node re-score's net.
  The re-score ignores the slot effect by construction — that is why the engine decides and the re-score only nulls.
- **Power statement [slot].** From (iii): the null's SD of the pooled net per market × half; analytic MDE G = 2.49 × SD
  (80 % power, one-sided .05) vs the 27R yardstick; label "underpowered" if the MDE exceeds it. The engine's extra
  variance (slot effect) makes the real MDE larger — stated.
  **Filled 2026-10-27 (WO#9, `results/E1/null_power.json`, 1,000 draws, seed 1, strata half × side):** random-target
  null mean / SD / MDE G — Asia ALL +72.68 / 7.97 / 19.8R, IS +34.36 / 4.26 / 10.6R, HO +38.31 / 6.97 / 17.4R → **powered**
  (MDE < 27R); London ALL +46.65 / 10.00 / 24.9R, IS 6.41 / 16.0R, HO 7.53 / 18.8R → **powered** (ALL just inside the
  yardstick); NY-c2 ALL SD 13.61 / 33.9R and NY-noc2 21.93 / 54.6R → **underpowered**. The engine's slot effect adds
  variance the re-score null does not see, so the engine MDE is larger than these — the first exit entry on this base
  that is not underpowered by construction, because a re-timed exit touches every trade rather than a flagged third.
  E.1.5 skip rows (phantom form): all underpowered (full-rule G Asia 45.8R / London 43.0R; < 6 pt 36.9R / 35.0R; NY > ceiling).
- **Definition slot.** Filled 2026-10-27: 20 `record` fills (5 would-be node + 5 out-of-band each from Asia and London,
  seed 1, `defsample/definition_sample_VP10.csv`) re-derived with the exact-Fraction histogram and an independent
  pure-Python smoothing / peak / edge search: max |diff| 0.0 on POC, VAH, VAL, HVN count, peaks and edges — **20/20,
  by code, on the user's behalf; the TradingView visual check was NOT done.** Engine self-consistency: the recorded vp
  fields are reproduced from the pre-fill bars on all 10,319 fills (0 mismatches). In-engine (unadjusted) vs Wave-L
  `Levels` (roll-adjusted): dev POC |diff| 0 and candidate sets equal on 100 % of non-roll fills; roll evenings /
  mornings: Asia 8 fills (POC exact 7/8, sets 6/8), London 9 (8/9, 4/9), NY-c2 17 (17/17, 16/17) — the declared
  difference is confined to those fills and is reported, not corrected.
- **Gate record (2026-10-27, after WO#9, before any `node` number).** Build v0.50.0 at 31b9df9 (clean stamp), 9 files,
  15 new tests, 273 pass, anchor green; RULE 2 wiring in backtest_sim / backtest_hybrid / paper_sim with the five
  `vp_*` columns in every trades.csv writer. **Identities:** OFF byte-identical to the four T45 lists; `record`
  identical on the old columns; `node` at band [1,1] on Asia identical to OFF (10 fills had a candidate exactly at 1R —
  the 1R price itself). **Firing (would-be node share):** Asia 27.0 % (IS 25.8 / HO 27.7), London 28.8 %, NY-c2 33.3 %,
  noc2 26.2 %; "none" (no candidate beyond the line) is common by construction — S6 fills sit at the extreme of the dev
  range, so a node straddling the line has its near edge on the STOP side (Asia 45 %, London 31 %); mean node target
  1.22-1.30 R (buckets .7-.8 / .8-1 / 1-1.5 / 1.5-2: Asia 28/60/134/60, London 33/50/124/96, NY 60/88/255/187), i.e.
  the node target is on average FARTHER than 1R — the test is mostly "1-2R at a node" vs "1R", with a quarter of the
  node trades below 1R. Node targets < 12 pt from the line: Asia 28 (9.9 % of node fills), London 30 (9.9 %), NY 25
  (4.2 %) — reported with the verdict (small-R law). **Deployability prerequisite (stated):** paper_sim primes `recent`
  with IB "2 D" (≈ 2,700 bars, logs COVERED / NOT covered for the previous 18:00); a start in the 17:00-18:00 halt builds
  tonight's profile from live bars; the pre-existing `_poll_bars` 3,600-s window means a disconnect > 1 h truncates the
  live profile — a known gap to fix before any live use of the option, not part of this test. **Ruling:** E.1 proceeds
  to the `node` runs as pre-registered; Asia and London are powered cells, NY rows underpowered.
- **Not tried (declared now).** Runner-to-node with a partial at 1R (T37.F's form — needs the no-block second slot);
  a target that MOVES with the developing POC after the fill (the source's "fair value is dynamic"); a VWAP target;
  the 16:00 anchor; exiting early when price reclaims the dev POC against the trade (the source's "exit when the
  reason dies" — a stop idea, E.3 territory).

## E.2 = T47.VP13 — standalone Asia balance fade (new entry family; pre-registered 2026-10-27 after E.1's verdict)

- **Role.** A complete setup in the source's own role (setup E, [V19 02:32-05:40, V29 01:01-03:02, V8 08:34]): "D-shaped
  developing profile: sell the dev VAH / buy the dev VAL, especially in thin Asian ranges; stop just outside the range;
  target the opposite edge". Tested as a standalone family in the Asia window; it competes for the Asia slot with S6
  (one position, both cannot run together without a second slot — not built), so the yardstick is the S6 Asia cell.
- **Engine option (MINOR version v0.51.0, default OFF).** `strategy_mode: vp_balance` (beside `default` / `iccisd`),
  with `vp_bal_band 0.30`, `vp_bal_min_bars 120`, `vp_bal_stop_pts 3.0`, `vp_bal_target: edge | 1r`,
  `vp_bal_orders: refresh | frozen`, `vp_bal_shift_frac 0.0` (the level-null knob, §E.2 null). Mechanics, per completed
  bar inside the window while FLAT:
  1. dev profile = `build_profile` of the completed `recent` bars since the Globex day's 18:00 (uniform, tick rows, VA
     70 % tv; the E.1 helpers); requires ≥ `vp_bal_min_bars` bars, else no orders;
  2. `shape = dev.shape(vp_bal_band)`; **shape ≠ D → no resting orders (cancel any)**;
  3. shape = D → two resting limits: **short at VAH, long at VAL** (shifted by `vp_bal_shift_frac × VA width` outward
     when the null knob is set); stop = dev range high + 3 pt (short) / dev range low − 3 pt (long); R = stop − entry;
     **R < 12 pt → that side's order is not placed** (`min_r_pts` floor as in S6); target = the opposite value edge
     (`edge`: short → VAL, long → VAH; cousin `1r`: entry ∓ R);
  4. `refresh`: while flat the two limits are re-placed every bar at the current VAH / VAL / stops (the profile
     develops — the source "draws the profile and waits at the level"); `frozen` (cousin): placed when shape first
     becomes D in the window and left until filled, cancelled by shape ≠ D, or the window end;
  5. fill = the first bar whose high ≥ VAH (short) / low ≤ VAL (long), pessimistic touch, fill price = the level;
     a bar touching both levels → no fill (ambiguous on 1m, counted); the other side's order is cancelled on a fill;
     fill-bar stop/TP per the engine's `same_bar_tp: defer` convention; exits = stop / target / window flatten (00:00)
     / hold cap 480 (declared); after an exit the family re-arms on the next bar while shape = D (the source's
     "repeatedly until the first loss" is NOT taken: no per-night cap, counted per night);
  6. stop and target are frozen at the fill (the source: "just outside the range").
  RULE 2: wired in backtest_sim, backtest_hybrid (forward or refuse with a clear message — the tick engine's touch
  logic for a two-sided resting pair is new; refuse if not built), paper_sim; `vp_balance` with S6's own setup keys
  ignored (asserted). Identity: `strategy_mode: default` unchanged (anchor, the four OFF lists).
- **Definition.** Interpretation choices (alternatives not taken): shape by POC position, 30 % band (VP7's rule; alt:
  VA width / range — not taken); the dev (18:00) profile (alt: 16:00 CVP — not taken); entry AT the value edge (alt:
  one tick inside — not taken; the touch convention is already pessimistic); stop beyond the RANGE edge, not the VA
  edge (the source "just outside the range"); target = opposite VA edge (the "full rotation"; alt 1R = the "base hit"
  = cousin); orders refreshed each bar (alt frozen = cousin); window 20:00-00:00 = S6's Asia cell (the source trades
  from 19:00 — 20:00 is the Tokyo-open catalyst he names; alt 19:00-00:00 — report run if cheap); min 120 bars of
  profile (the source waits ≥ 30 min after the open; at 20:00 the dev profile has 120 bars). Trader questions: none
  (the trader does not use VP); the definition is the videos'.
- **Free parameter.** The shape band, fixed at 30 %. **Cousins:** (f) frozen orders; (t) 1R target; (n) band 40 %.
  Report runs: window 19:00-00:00; hold cap 240.
- **Null (pre-registered, the level null).** The same mechanics with the entry levels shifted OUTWARD by 1/4 of the
  VA width (`vp_bal_shift_frac 0.25`: short at VAH + 0.25·W, long at VAL − 0.25·W, stops unchanged) and INWARD by 1/4
  (−0.25): if the value edge is a real level, the edge run beats BOTH shifted runs in both halves; if the three are
  monotone in the shift (farther entry = better, or closer = better) the result is a distance effect, not the level.
  No skip-null (a family, not a filter).
- **Cells.** Asia only (`t31_asia` windows, `strategy_mode: vp_balance`): primary, (f), (t), (n), shift +0.25, shift
  −0.25. London and NY rows: the family is Asia-specific by the source's own account; a London run (02:00-09:30, same
  mechanics) is a REPORT row for RULE 3, not a verdict cell; NY not run (the source uses the overnight profile there,
  a different object = E.4 territory).
- **Pass rule (per market = Asia).** ALL hold: (1) net > 0 in IS and HO; (2) ≥ 4/7 years ≥ 0; (3) gross R/t > 0;
  (4) P2-X tail guard: top 5 % of trades ≤ 50 % of the net, net > 0 without the best year; (5) max dd in each half
  ≤ 2 × the S6 Asia cell's (9.4 IS / 15.2 HO); (6) the level null: the edge run > both shifted runs in both halves;
  (7) cousins (f) and (t) net > 0 in both halves, (n) same sign; (8) slippage stress ≥ 0 in both halves; (9) ≥ 20
  trades per half. **PASS = all nine** → a standalone-family candidate for the reserve; its relation to S6 (shared
  slot, nights where both fire) is reported, never combined here.
- **Prior ~5 %.** The source's primary setup, with VP7's post-hoc sign behind it (D-shaped Asia longs are S6's best
  bucket, +.165 R/t) — but S6's edge lives in the sweep + gap selection, which this family does not use, and T31/T32's
  level-entry families (key-level setups, K1 on Asia) did not pass. Count risk: thin Asian ranges vs the 12-pt floor
  may leave few nights (counted before the verdict; < 20 trades per half → UNJUDGEABLE, the floor is not lowered).
- **Mechanics checks (before any number).** 20 fills printed (dt, shape, POC, VAH, VAL, range, entry, stop, R, target)
  re-derived by the brute-force histogram; orders-per-night and fills-per-night distributions; share of bars with
  shape = D in the window; R distribution and floor hits; both-sides-touched counts; `default` identity; `vp_balance`
  with `vp_bal_min_bars` huge → zero trades (sanity); the frozen vs refresh order-count difference.
- **Mechanics ruling 1 (2026-10-27, after WO#11, before any outcome) — the as-written fill rule mis-models a resting
  limit and is CORRECTED.** 84.3 % of the family's fills (4,161 of 4,934; cousins 81-90 %) were "marketable": the close
  of the bar before the fill was already at or through the level, because a level refreshed from the developing
  profile lands BEHIND price as volume builds toward it (e.g. 2020-04-30: sell at VAH 8838.5 while the fill bar traded
  8856.5-8859.5). A resting limit cannot be there; the booked price and R are fiction, and the object traded was
  mostly "price already outside value", the opposite of a fade into the edge. This is a definition bug caught by the
  mechanics check, not an outcome; the WO#11 build's fills are discarded (never a cell). **Corrected rule (step 3/4
  amendment, PATCH v0.51.1):** a side's order is placed or refreshed at the close of bar b only if that close is
  strictly INSIDE value for that side (short: `c_b < VAH_b`; long: `c_b > VAL_b`); otherwise the side is not placed
  (an existing order on that side is cancelled). A fill on bar b+1 then always comes from a limit that rested while
  price was inside value. Fill price: the level when the fill bar opens inside; **when the fill bar OPENS beyond the
  level (gap through), fill = the open** (pessimistic; counted as `vpb_gap_fill`). The alternative "treat a marketable
  order as a next-open market entry" is rejected: it turns the setup into an acceptance/breakout entry, the opposite of
  the source's fade. The corrected rule must leave 0 marketable fills (WO#12 verifies) and yields a new definition
  sample, new counts and a new power statement before the family runs.
- **Disclosure ruling 2.** The executor's first counts script printed the full exit-kind mix (TP / SL counts) of the
  as-written family runs; the executor saw them, stripped them, and neither the coordinating session nor the manager
  did. Exit-kind counts of a ~1:1 family approximate its win rate = a partial outcome look. Ruling: the look is
  recorded here; it does NOT compromise the corrected E.2 because the corrected rule removes ~84 % of those fills and
  re-prices the rest (a different trade set); the correction above was specified by the manager from the mechanics
  numbers alone. Safeguards from now on: gate orders may count exit kinds only as {flatten, max_hold, other} (target
  and stop merged into "other"); the executor who saw the mix proposes no further E.2 definition choices; the verdict's
  definition status carries this note.
- **Power statement [slot, WO#12].** Per-trade MDE = 2.49 × SD(net)/√n (R/t) and total MDE = 2.49 × SD(net) × √n (R)
  per half, SD from the S6 Asia list as the proxy (.968 IS / .972 HO); filled from the corrected rule's counts.
  (As-written counts, discarded: n 2,210 IS / 2,724 HO → total MDE 113 / 126R — a family with thousands of 1:1 trades
  needs a huge total to be seen; the corrected rule's n will be far smaller.)
  **Filled (WO#12, corrected rule):** P n 764 IS / 928 HO → per-trade MDE .087 / .080 R/t, total 66.6 / 73.7R; f 499/528
  → .108 / .105; t 816/1012 → .084 / .076; n 954/1131 → .078 / .072; sp (+0.25) 98/156 → .244 / .194 (thin — the
  outward leg of the level null is weak, declared); sm (−0.25) 905/982 → .080 / .077; London row 1288/1284 → .067 / .068;
  w19 767/955 → .087 / .078. n ≥ 20 per half everywhere → judgeable on count. **Label: underpowered for an S6-sized edge** —
  S6 Asia earns +.069 R/t and the family can see ≥ .08-.09 R/t (≈ 4 WR pts at 1:1) per half; a non-pass is uninformative
  below that, a pass stands. Total-R MDE (67-74R per half) exceeds the 27R yardstick, as every family with ~850 trades
  per half must; the per-trade figure is the one to read.
- **Gate record (2026-10-27, after WO#12, before any family net R).** Build v0.51.0 (4db2036) + PATCH v0.51.1 (c786f20),
  290 tests, anchor green; hybrid REFUSES `vp_balance` (no two-sided resting-order tick path — recorded, the bar engine
  is the judge); paper_sim wired. Identities OFF Asia / London byte-identical; min_bars huge → 0 trades. Corrected-rule
  counts: P 1,370 nights with an order, 32.8 orders/night (refresh re-placements), 1,692 trades (861 L / 831 S), share of
  D bars .319, R p10/50/90 13 / 20 / 45 pt, edge-target distance .73 / 1.28 / 2.53 R, flatten 509 / other 1,183; frozen
  cousin 1,027 trades; 1R cousin 1,828; band-40 2,085; shift +0.25 254; shift −0.25 1,887; London row 2,572. S6 overlap:
  400 of 1,007 family nights also have an S6 fill; 4.6 % of family fills sit inside an open S6 position (slot conflict
  small). Ruling: E.2 proceeds to the runs as pre-registered; verdict cell = Asia; London = RULE 3 report row.
- **Definition slot.** WO#11 (as-written rule): 20/20 by the rule as written, exact-Fraction re-derivation max |diff| 0 —
  but most fill bars sat far beyond the level (the mechanics issue) → the rule is corrected (ruling 1) and the sample
  is re-drawn after the patch. **WO#12 (corrected rule, v0.51.1+c786f20):** seed 2, 20 fills, exact-Fraction max |diff|
  0.0, pre-fill close inside value on every row, 19 fills at the level + 1 zero-point gap fill → **20/20 by code on the
  user's behalf, 2026-10-27**; marketable fills = 0 in every row (P 1,692 fills, 112 gap fills = 6.6 %, gap p50/p90
  .25/1.25 pt; post-gap floor rejects 4). Implementation detail accepted: the placement test is `c < VAH and c < line`
  (long mirror) — identical to the ruling at shift 0, the extra `line` term bites only for the shift cousins. TradingView
  visual check not done; the disclosure of ruling 2 applies to the DISCARDED as-written fills only.
- **Not tried (declared now).** The POC range fade (setup F: fade repeatedly until the first loss); a size tilt by range
  thinness (the source: "bigger size, small stop" in thin ranges); a 16:00 anchor; a Tokyo-open (20:00) first-tap
  wording; S6 + the family in two slots.

## E.3 = T47.VP11 — sandbag stop behind a node (stop; pre-registered 2026-10-27 after E.2's verdict)

- **Role.** Stop placement in the source's own role: "stops behind an HVN or behind the stacked levels; where there is
  no node, a fixed comfortable distance" [V5 05:07-06:08, V13 04:03, V20 04:06]. Tested as the stop of S6's existing
  trades (the swing stop is the trader's rule; the node stop replaces it when a node is near).
- **Engine option (MINOR v0.52.0, default OFF).** `vp_stop_mode: off | record | node`, `vp_stop_cap_r 2.0`,
  `vp_stop_pts 3.0`, `vp_stop_only: any | tighter`. At the fill, after `entry_stop` has fixed the swing stop (R_sw):
  dev profile from the completed `recent` bars since 18:00 (the E.1 helpers); **node candidates = dev HVNs whose OUTER
  edge (the edge away from the line, on the stop side) lies beyond the line on the stop side**; the node used = the one
  with the nearest outer edge; `stop_node = outer edge ± vp_stop_pts`, `R_node = |stop_node − line|`. **`node`: if
  `R_node ≤ vp_stop_cap_r × R_sw` → stop = stop_node, R = R_node, target = line ∓ R_node (1R on the new R), the 12-pt
  floor applied to R_node (R_node < 12 → the trade is rejected as S6 rejects a small swing stop); else the swing
  stop.** `record`: swing stop kept, fields recorded. Fields on the trade: `vp_stop_src` (node | swing | none),
  `vp_stop_px`, `vp_r_node`, `vp_r_swing`, `vp_r_ratio` (R_node / R_sw). Choices: outer edge (the source puts the stop
  "behind" the node, not inside it; alt: peak ± 3 — not taken); the NEAREST node on the stop side (alt: the node that
  contains the line — when a node straddles the line its outer edge is the nearest one anyway); 2× cap (the source:
  "a fixed comfortable distance" when the node is far; alt: no cap = cousin (a)); both tighter and wider node stops
  (alt: tighter-only = cousin (b) — the source's sandbag is usually WIDER than a tight structural stop, which is why
  (b) is a cousin, not the primary); target stays 1R of the new R (S6's exit; alt: 1R of the swing R — report run);
  computed at the fill (declared, as E.1). RULE 2 wiring in the three drivers; hybrid forwards (`sm.entry_stop`).
- **Free parameter.** The cap, fixed at 2 × R_sw. **Cousins:** (a) no cap; (b) tighter-only (`vp_stop_only: tighter`).
  Report run: target = 1R of the SWING R with the node stop (the stop moves, the target does not).
- **Cells.** Asia, London, NY-c2 (verdict; NY needs net-positive both halves), NY-noc2 report; each OFF / record /
  node / (a) / (b).
- **Pass rule (P2-X, per market).** As E.1's nine conditions with these substitutions: ⑧ the null = **random stop-distance
  re-score null**: the multiset of R_node / R_sw ratios of the node trades reassigned at random within half × side,
  each trade re-scored with its stop at the assigned ratio × its own R_sw (target 1R of the new R, floor applied),
  1,000 draws, seed 1, p = (k+1)/(D+1) ALL / IS / HO (p ≤ .05 / ≤ .10 / ≤ .10); ⑨ the trade-count and floor-rejection
  changes reported with the OFF-shared / lost / admitted split; plus (10) the per-trade R distribution (p10/50/90) and
  the share of node stops that are wider / tighter than the swing stop — a gain carried by wider stops alone is
  "wider stops", reported as such (the cousin (b) separates it).
- **Prior ~5 %.** Wave-L VP3 ("support under the short", a node near the line on the stop side) carried nothing; E.1
  showed the node adds nothing over distance for the target; T31's structural bail-outs failed; the trader's swing
  stop is the one rule re-confirmed in person. A wider stop lowers the loss rate and raises the floor pass rate
  mechanically — the null and cousin (b) are built for that.
- **Mechanics checks.** 20 `record` fills printed (line, swing stop, R_sw, the HVN list with edges, the node used,
  stop_node, R_node, ratio, would-be decision) re-derived by the brute-force histogram; firing counts per market ×
  half (node / swing / none; ratio histogram < .5 / .5-1 / 1-1.5 / 1.5-2 / > 2; floor rejections under `node`); OFF /
  `record` identities; `node` with `vp_stop_cap_r 0` → identity (no node stop can satisfy R_node ≤ 0).
- **Power statement.** Filled 2026-10-27 (WO#14, random stop-ratio null, 1,000 draws, seed 1; mean / SD / MDE G
  = 2.49 × SD): Asia ALL 55.95 / 15.97 / 39.8R, IS 25.54 / 9.20 / 22.9R, HO 30.42 / 13.07 / 32.5R; London ALL 23.22 /
  15.84 / 39.4R, IS 27.2R, HO 30.4R; NY-c2 ALL 52.4R; NY-noc2 95.0R. **Label: underpowered in every market on the
  pooled rule (MDE > 27R; the IS halves alone are inside the yardstick)**; the slot effect makes the engine MDE larger.
  Note the null's MEAN sits well below OFF (Asia 55.9 vs 72.3, London 23.2 vs 51.4): a random re-placement of the stop
  at the node ratios — which includes dropping the sub-12-pt draws — costs S6 ~16-28R by itself; the null therefore
  measures the node against "any stop at those distances", with the floor drop inside both arms.
- **Definition slot.** Filled 2026-10-27: 20 `record` fills (5 node-tighter / 5 node-wider / 5 cap-kept / 5 none, Asia +
  London, seed 1), exact-Fraction + pure-Python peak/edge search: max |diff| 0 on POC, HVN count, peaks, edges →
  **20/20 by code on the user's behalf; TradingView not done.** Engine self-consistency 0 mismatches in all four
  markets; engine vs roll-adjusted `Levels` outer edge equal on 100 % of non-roll fills (roll fills 62-80 %, listed).
  3 of the 5 tighter sample fills would be floor-rejected — the floor is a large part of what the rule does (ruling 3).
- **Ruling 3 (2026-10-27, after WO#14, before any node number) — floor placement and the filter component.** S6 enforces
  `min_r_pts` only at the ARM on the provisional swing stop; the fill-time swing stop is not re-checked (S6 itself
  carries 10 Asia / 20 London fills with R_sw < 12). The build applies the floor to R_node at the fill (as
  pre-registered: "R_node < 12 → rejected"), which drops **~1/6 of each market's S6 trades** (Asia 174 of which 170 had
  R_sw ≥ 12; London 183/179; NY-c2 210/205). VP11 as built is therefore a stop change PLUS a tight-node veto. Ruling:
  (i) deviation 1 is accepted as the pre-registered primary (the source's sandbag has no floor, ours does — S6's floor
  is a friction rule, kept); (ii) **a new cousin (c) is pre-registered and built as PATCH v0.52.1: `vp_stop_floor:
  reject | fallback` — under `fallback` a node stop below 12 pt is not taken and the trade keeps the SWING stop** (the
  pure stop-change arm, no veto); (iii) the verdict decomposes ON − OFF into the dropped trades' OFF net (the veto
  part), the ΔR of the stop-changed shared trades (the stop part) and the slot effect; (iv) **the PASS requires cousin
  (c) to agree in sign with the primary in both halves** — a gain carried by the veto alone is "a tight-node veto"
  (Wave-L VP3's object, which did not pass) and is reported as such, not as a stop result. Deviation 2 (vp_stop_px
  recorded under the cap) accepted. Null conventions accepted: tick-rounded stops, drawn stop < 12 → the trade is
  dropped (mirrors the primary), ratio multiset over every would-be node trade, non-assigned trades keep swing + 1R;
  for cousin (c) the null is re-run with drawn stops < 12 falling back to the swing stop (mirrors (c)).
- **Not tried (declared now).** The stop behind the PRIOR-RTH value edge; a stop that trails the developing node edge;
  "exit early when price reclaims the dev POC against the trade" (the source's reason-dies exit — a separate exit
  entry if ever wanted); node stops on the balance-fade family (E.2 did not pass).

## E.4 = T47.VP12-E — first tap of a prior value level with the LEVEL as the entry (setup B; pre-registered 2026-10-27 after E.3's verdict)

- **Role.** A complete setup in the source's own role (setup B, [V4 02:33-04:06, V5 07:08]: "first touch this session
  of a prior VAH / VAL — extremes are cleaner than the POC; fixed comfortable stop; 1:1 or rotation to the POC"), and
  for New York setup I ([V20 02:33-05:06]: the overnight profile's levels after 10:00). Wave-L VP12 / VP14 could not be
  defined on S6's line (empty keep sets); here the level IS the entry.
- **Engine option (MINOR v0.53.0, default OFF).** `strategy_mode: vp_level`, `vp_lvl_profiles: prior_rth,prior_on`
  (fixed), `vp_lvl_stop_pts 12.0`, `vp_lvl_target: 1r | poc`, `vp_lvl_touch_pts 0.0`, `vp_lvl_shift_frac 0.0` (null
  knob), `vp_lvl_first_only: true`. Mechanics, per completed bar inside the market's window while flat:
  1. levels from the completed `recent` bars: the most recent complete prior-RTH session (09:30-15:59, ≥ 60 bars,
     ended before this Globex day's 18:00 — for an NY-window bar: yesterday's RTH) and the most recent complete prior
     overnight (18:00-09:29) — VAH and VAL of each (POC as cousin (p)); prior week not available in `recent` (declared,
     not used); the levels are FIXED for the Globex day (no refresh problem: they are completed profiles);
  2. a level is "touched" once any bar of the current Globex day (from 18:00, or from 09:30 for the NY window = the
     source's "first tap after the open") has traded through it (`high ≥ level` for a VAH-type short level, `low ≤
     level` for a VAL-type long level); **touched levels are dead for the rest of the day** (`first_only`);
  3. orders: short = a resting limit at the NEAREST untouched VAH-type level ABOVE the last close (prior-RTH VAH or
     prior-ON VAH); long = at the nearest untouched VAL-type level BELOW the last close; a level is placed only while
     the last close is on its inside (short: `c < level`; long: `c > level`) — the E.2 ruling-1 rule from the start;
     the two sides rest together, the first fill cancels the other; a bar touching both → no fill, both levels die;
  4. fill by touch on a later bar; fill price = the level if the bar opens inside, else the OPEN (gap, pessimistic,
     counted); stop = fill ± `vp_lvl_stop_pts` (the source's own NQ number, [V12 04:36]; R = 12 pt, the floor by
     construction; cousin (s): stop = 0.5 × that profile's VA width, min 12 pt); target = 1R (`1r`, the "base hit";
     cousin (t) `poc`: rotation to the same profile's POC, if it lies beyond the entry, else 1R);
  5. exits as the engine's (stop / target / window flatten / hold cap 480); after an exit the family re-arms on the
     remaining untouched levels of the day.
  RULE 2: three drivers; hybrid refuses (as E.2) unless the two-sided resting path exists — state which.
  Identity: `default` unchanged. Windows = the S6 cells (Asia 20:00-00:00, London 02:00-09:30, NY 09:30-16:00 with
  orders only from 10:00 — `vp_lvl_ny_from 10:00`, the source's rule).
- **Definition.** Choices (alternatives not taken): VAH / VAL only (the source: extremes are cleaner; POC = cousin);
  the two most recent completed profiles (alt: prior week — not in `recent`); touch = wick through the level (alt:
  within 2 pt — not taken: the level IS the order price); first touch of the Globex day / of the RTH session for NY
  (the source's words); fixed 12-pt stop (the source's NQ number; alt: behind the level by a VA fraction = cousin);
  1R target (alt: POC rotation = cousin); no shape / regime condition (alt: only in balance — not taken; VP7/E.2
  showed shape carries nothing here).
- **Free parameter.** The stop, fixed at 12 pt. **Cousins:** (s) stop 0.5 × VA width (min 12); (t) POC-rotation target;
  (p) POC added as a level. **Level null:** entries shifted ±0.25 × that profile's VA width (outward: farther from
  value; inward), as E.2.
- **Cells.** Asia, London (verdict), NY-c2 window (verdict only if net-positive in both halves; the S6 NY C2 filter does
  not apply to this family — the NY row is the 09:30-16:00 window with orders from 10:00), each: P, (s), (t), (p),
  shift ±0.25.
- **Pass rule.** E.2's nine conditions (net > 0 both halves; ≥ 4/7 years; gross > 0; tail guard; dd ≤ 2 × the market's
  S6 cell; the level null — P above both shifts in both halves; cousins (s) and (t) > 0 both halves, (p) same sign;
  slippage stress; ≥ 20 trades per half). A PASS = a standalone-family candidate for the reserve.
- **Prior ~3-5 %** (lowest of the four: a resting limit at a visible prior level is the most crowded object on NQ; T27 /
  T31 key-level setups failed; Wave-L VP12 any-touch rows were negative in London and NY and a 49-trade sign in Asia).
- **Mechanics checks.** 20 fills printed (dt, profile, level kind, level, pre-fill close inside, fill bar o/h/l, fill,
  stop, R, target) with the levels re-derived by the brute-force histogram; the marketable check = 0; first-touch
  sanity (no level fills twice in a day); counts per market × half (levels per day, orders, fills, n, side split, gap
  fills, VA-width distribution for (s), exit kinds only as {flatten, max_hold, other}); S6 overlap (nights both fire;
  family fills inside an S6 position).
- **Power statement.** Filled 2026-10-27 (WO#16; SD = the market's S6 per-trade net; per-trade MDE / total MDE,
  IS | HO): P Asia .178 / 32.6 | .183 / 32.1 (n 183 / 176); London .133 / 44.2 | .134 / 45.8 (332 / 342); NY .102 / 59.9 |
  .104 / 59.2 (585 / 567); cousins and shifts within ±.01 of their market's P (addpoc lower: .135 / .106 / .084).
  n ≥ 20 per half everywhere → judgeable on count. **Label: underpowered for an S6-sized edge in every market** (the
  family can see ≥ .10-.18 R/t ≈ 5-9 WR pts per half; S6 earns +.05-.07 R/t); a non-pass is uninformative below that,
  a pass stands.
- **Definition slot.** Filled 2026-10-27: 20 P fills pooled across the three markets (seed 1,
  `defsample/definition_sample_VP12E.csv`), level and VA width re-derived (max |diff| 0), untouched before the fill,
  close inside, nearest live level, fill bar touched, NY ≥ 10:00, R = 12, 1R target → **20/20 by code on the user's
  behalf; TradingView not done.** Marketable fills 0 in all 18 runs; no level filled twice in a day.
- **Ruling 4 (2026-10-27, after WO#16, before any family net R).** Deviation 2 — `vp_lvl_touch_pts` not built, touch
  tolerance 0: **accepted and made the definition** (§E.4 choice "touch = wick through the level" already said the
  level IS the order price; a tolerance would have been a second parameter). Deviation 3 — the NY window starts inside
  RTH so its touched set runs from 09:30 and "touched before the window" is 0 by construction, orders from the 09:59
  close: accepted (the source's "first tap after the open"). Deviations 1, 4-8 accepted (naming, shift semantics on
  the shifted price with targets on the unshifted profile, both-touch via the touched set, None levels, NY overlap vs
  S6 NY-c2). Counts: P Asia 359 trades (4 levels/day, 42 % already touched before 20:00 — Asia fades mostly the
  prior-RTH VAH/VAL: 243 of 359), London 674, NY 1,152 (the source's own NY object has the most trades); fills per day
  mostly 0-1; the va_half stop cousin has R p50 45-49 pt (VA widths ≈ 97 pt — a very wide stop, declared), the POC
  target cousin's target sits 3.5-3.8R away (p50) — both cousins are far from the primary's 12-pt / 1R geometry, so
  their sign is read loosely (a different trade, not a neighbour). S6 overlap tiny (3-18 fills inside an S6 position).
  Ruling: E.4 proceeds to the runs; verdict cells Asia, London; NY verdict only if net-positive in both halves.
- **Not tried (declared now).** The broken-level retest from the other side (setup C); the stacked-level A-rank fade
  (setup A: ≥ 3 overlapping levels — Wave-L VP1 found n ≥ 2 on 1-2 % of S6 lines; as a standalone family it would need
  its own count check); value-migration retests (setup H); the prior-week levels (needs more than `recent`).

## Run order and versions

E.1 (v0.50.0, this document) → verdict → E.2 (v0.51.0) → E.3 (v0.52.0) → E.4 (v0.53.0). One MINOR version per option,
default OFF, anchor green, the four OFF lists byte-identical at each version before its ON runs. Each entry's verdict
is written before the next entry's PREREG section is completed.
