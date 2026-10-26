# T46 Wave 2 — pre-registration (engine builds). B1 in full; C2 / C4 sketched, to be completed before their orders

Written 2026-10-27 by the Fable work manager, BEFORE any B1 run. Design: `../lane_B_entry_models.md` §0, §3 (B1 and
the stage-2 rule for a line / entry-price change), §7; PLAYBOOK §2 Wave 2. Protocol `.claude/skills/optimize-research/
SKILL.md`. Wave-1 conventions (`../wave1/PREREG.md` §0-§1) apply unless restated; Wave-1 result: 0/24, B2 and B4 did
not pass, so B1 is the lane's first test of the OB's PRICE (B2/B4 tested the raid depth and the OB's shape).

## 0. Base, yardstick, what changes

- **Base.** S6 per-market cells at the new version's default (`line_mode: setup_extreme`), which must reproduce
  `research/T45_range_used/runs/OFF_*.csv` byte-for-byte (Asia 1044t +72.3, London 1053t +51.4, NY-c2 1772t −38.4,
  NY-noc2 6450t −261.0). Window 2020-01-01 → 2026-10-01, IS < 2023-06-01 ≤ HO, `same_bar_tp: defer`, floor 12 ON,
  reserve ≥ 2026-10-02 never loaded, three market rows (RULE 3/4).
- **Stage = engine (ON vs OFF per market).** A changed line re-times the trigger and the entry of most trades, so
  no phantom identity exists; the verdict is on engine trades (skill: "exits/entries are judged in the engine").
- **Which current rule changes.** S6 step 3-4-5 (START_HERE §2): line = the setup candle's low (short) / high
  (long); trigger = a later close through it; entry = resting limit at it. B1 moves the LINE to the order block's
  opening price and lets the setup candle itself be the trigger. Steps 1-2 (sweep, gap gate), 6-8 (swing_entry stop
  + 12 ticks, 1R, floor 12), C2 in London, replace logic, hold cap are unchanged.

## 1. Entry W2.1 = T46.B1 — the order-block open as the line (CISD trigger + retest at the OB open)

- **Role.** Entry model (trigger level + entry price) — the source's own role, tested in that role in the engine.
- **Source.** Video 07: "when the opening price of this up closed candle or series of up closed candles gets closed
  below … that is when the change in state of delivery occurs"; "when there is more than one up closed candle … I
  use the opening price of the first candle"; "looking to retest the order block". Video 05: "my favorite is the
  opening price of this candle or series of candles". Video 10: "displace and close below the opening price of the
  single or series of up close candles".
- **Hypothesis.** S6 triggers and enters at one candle's wick (the setup low), an arbitrary point. The videos use the
  price where the last up-move STARTED (the OB open): a close through it ends the upward delivery and the retest to
  it is the order block being traded. That level should pick better triggers and better retest prices.
- **Definition (causal; short case, long mirrors).** At the close of the setup candle S compute the up-close run
  **U** per the engine's `_protected_swing` rule (if S.c > S.o the run ends at S, else if prev.c > prev.o it ends at
  prev, else no run; extend left while c > o; a doji ends the run). **OB_open = open of U's first (oldest) candle.**
  **line = OB_open if U exists, else Line_S6 (= S.l)** — the no-run setup trades exactly as S6 (the primary isolates
  the level). **Trigger:** the setup is armed when a 1m bar CLOSES below the line — **including S itself** (if
  S.c < OB_open the CISD has already happened: video 07 "price already closed below the opening price of that");
  otherwise the first later bar with c < line, exactly as S6's SETUP branch. **Entry:** the existing resting limit AT
  the line (`break_retest`), filled by the existing PENDING touch rule — **fill semantics unchanged**; the share of
  fills whose first pending bar OPENED beyond the line is reported as a bucket (`opened_through`), not changed.
  **Stop** `swing_entry` + 12 ticks, **TP 1R**, `min_r_pts 12` at the fill, replace logic / gap gate / C2 / sessions
  / `max_hold_bars 480` unchanged. *Interpretation choices and the alternatives not taken:* run rule = the engine's
  (alt: run may end at S−2; doji continues — BACKLOG Q21); the sweep candle may be the CISD (alt: a later bar only
  — Q20; report row); fallback to Line_S6 with no run (alt: do not install — confounds occupancy); level = first
  open (alt: lowest low = the cousin, Q12; alt: wick-to-open for small bodies — no number, not taken; alt: the
  mean threshold = B3, conditional).
- **Geometry to know before any result.** If U ends at S (S green), OB_open = S.o ≥ S.l → the line is at or ABOVE
  Line_S6: an earlier trigger, a higher (better) short entry, a **smaller R** (more floor rejections). If U ends at
  prev, the line can sit either side of S.l. **Mechanism buckets** (keyed on setup_dt + side, from a bars-only
  features pass): `no_run` (identical by construction), `line_eq`, `line_above_S6`, `line_below_S6`; plus
  `trigger_at_S` and `opened_through` flags. Counts, net, WR, median R, ON vs OFF per bucket.
- **Build (one MINOR version, default OFF).** `line_mode: "setup_extreme" | "ob_open" | "cisd_low"` (default
  `setup_extreme`; `cisd_low` reuses `cisd_level`); `_protected_swing()` returns `ob_open` (= run[0].o, None with no
  run); in the default-strategy install block, after `st` is built, override `st["line"]` per `line_mode` and record
  `line_s6`, `ob_open`, `line_src ∈ {s6, ob_open, cisd_low}`, `trigger_at_setup`; if the setup close is already
  beyond the new line in the trade direction, arm immediately through the SAME code path the SETUP-breakout branch
  uses (refactor it into a helper; no second copy of the stop / R-gate logic) with `breakout_dt = S.dt`. Assert
  `line_mode == "setup_extreme"` unless `strategy_mode == "default"`. Constructor kwarg through `PaperSimEngine` →
  `StateMachine`; config key `strategy.line_mode`; read in `backtest_sim.py`, `paper_sim.py` AND `backtest_hybrid.py`
  (RULE 2). `trades.csv` columns unchanged. RULE 1: `STRATEGY_VERSION` 0.47.0 → **0.48.0**, committed before any run.
- **Mechanics checks before any number is believed (skill).** (1) anchor test green; (2) **identity**: the four OFF
  cells at v0.48.0 with the default reproduce T45's `OFF_*.csv` byte-for-byte, clean stamp; (3) **20 printed trades**
  (London `ob_open`, one month): S.o, S.l, run_len, line_s6, line, trigger bar, trigger_at_setup, fill, stop, R,
  outcome — 5 hand-checked against bars; (4) `trigger_at_setup` fires on a known month and the count is reported;
  (5) `setup_filtered` / `rejected` reasons by cell (floor rejections ON vs OFF) and `installed` ON vs OFF (for q).
- **Definition gate.** Bars-only `features_b1.py` → one row per base trade: run_len, ob_open, line_s6, delta =
  ob_open − line_s6 (signed in the trade direction), bucket, trigger_at_setup; prefix test at 300 setups (0
  mismatches). `definition_sample.py` → 10 run-exists + 10 no-run London setups with pre-filled notes (S.o, S.l,
  run candles' o/c, OB_open); the main session checks on the user's behalf: **is the drawn OB the one the videos
  would draw** (the up-close candles that made the high, first candle's open)? Recorded here before the runs:
  confirmed by the main session on the user's behalf, 2026-10-27 (London, 10 line-differs + 10 not, seed 1, independent candle walk S−4..S): **20/20 matched**, no change. Ambiguity noted for the trader (Q23): long up-close runs give far lines (e.g. 2026-06-12 05:22 short, 11-candle run, OB open 53.5 pt below the S6 line) — the first-candle-open rule is followed literally; `definition_review_b1.md`..
- **Power floor.** `power_check.py --trades OFF_<m>.csv --flag-frac f` with f = the share of base setups whose
  line DIFFERS from S6 (bucket ≠ no_run and ≠ line_eq), per market — a FLOOR only (an entry change re-times
  trades, the real MDE is larger). Expected f ≈ 0.8 (B4 measured no-run 14-17 %). Recorded: (floor, `power_b1_<M>.json`) f = Asia .796 / London .814 / NY .838 (line-differs share). Asia: analytic MDE G +31.5 / gap .186 R/t / 9.3 WR pts (IS .316, HO .229), shift-0 4 %, full-rule .278 R/t = +47.2R (~14 WR pts); London: +31.0 / .194 / 9.7 (IS .291, HO .260), shift-0 4 %, full-rule .306 R/t = +48.9R (~15 WR pts); NY-c2: +38.5 / .160 / 8.0, full rule beyond the search ceiling. **Label: underpowered for a small effect in every market (floor); a non-pass is uninformative below ≈ .3 R/t on the re-timed trades.**. The cell is labelled underpowered-for-a-small-effect up front;
  what it CAN see is a change of order ≥ 0.1 R/t on the re-timed trades (≈ 5 WR pts) — the size lane B predicts if
  the level is real ("higher WR at a smaller R").
- **Cells.** Asia, London, NY-c2 (verdict, 3); NY-noc2 (report). ON = `line_mode: ob_open`, OFF = S6 default,
  same cell config otherwise. **Primary** `ob_open`; **cousin** `cisd_low` (the cheat-sheet reading — BACKLOG Q12's
  other answer; never run standalone in-engine: T31.K1 wrapped it in the HTF sequence). **Report rows** (not cells):
  `ob_open` + `stop_mode: protected_swing` (the videos' stop; K4 says expect worse); `ob_open` with the
  later-bar-only trigger (`trigger_at_setup` off — one sub-option, default on); `ob_open` at `min_r_pts 14` (the
  R-floor bound, also stage-2 (v)).
- **Stage 1 (per market).** net_ON ≥ net_OFF in IS and HO (±3R) and strictly better in one; ≥ 4/7 years not worse;
  gross R/trade of ON > 0; NY: ON net-positive in both halves.
- **Stage 2 (lane B §3, line-change rule).** (i) cousin `cisd_low` agrees in sign (ON − OFF) in both halves; (ii)
  **mechanism split**: the gain sits in the line-differs buckets — a gain in `no_run` / `line_eq` is a bug (those
  setups are identical up to occupancy; report occupancy-only differences separately); (iii) tail guard: top 5 % of
  ON trades ≤ 50 % of the gain over OFF and the gain survives removing the best year; (iv) max drawdown per half ≤
  2 × OFF; (v) **R-floor bound**: both arms at `min_r_pts 14` keep the sign in both halves; (vi) if ON installs
  ≥ 10 % fewer trades than OFF: 25-seed `skip_prob` null on the OFF cell at q = 1 − installed_ON / installed_OFF
  (trade-matched q as the decisive null if trade counts differ > 10 %), p ≤ .05 pooled and ≤ .10 per half.
  **PASS = stage 1 ∧ (i)-(vi) ∧ Bonferroni over the entry's 3 markets (3 × p_pooled ≤ .10 where a p exists).**
  A PASS is a forward-test / reserve candidate; never adopted from the test. Then: reserve sign-check, trader
  question Q12/Q20/Q21 (the definition is a guess until answered).
- **Expected sign and mechanism.** Prior ~15 %. Every DEEPER confirmation tested (lowest-low CISD label T27.B1,
  trigger body, embargo) kept losers; the OB open is usually a SHALLOWER level — the untested direction — and it is
  the single most repeated mechanical rule in the four videos. Prediction: the gain, if any, is in `line_above_S6`
  (higher WR at a smaller R); a gain in `line_below_S6` would be the deeper-confirmation story again (read with
  T27.B1 in mind). Costs: smaller R → more friction per R (0.029 at 12 pt → 0.043 at 8 pt) and more floor
  rejections → fewer trades; report the share of ON trades with R < 17 pt vs OFF.
- **Novelty.** NEW VARIANT of T27.B1/B2 (level = first open instead of lowest low; engine, not label; S6 base; the
  sweep candle may itself be the CISD). Not covered by T31.K1 (HTF reversal + T-spot + lowest-low line).
- **Traps.** Lookahead: U, OB_open and trigger_at_setup use bars ≤ S only (prefix test). Same-bar: smaller R → more
  fill-bar TP ambiguity; `defer` + the floor-14 arm bound it. Marketable limit (the first pending bar opens beyond
  the line): fill semantics unchanged, counted in `opened_through`. One change at a time: the stop, TP, floor and
  gate are S6's.
- **Trader questions touched.** Q12 (first open vs lowest low — answered numerically by primary vs cousin), Q20
  (sweep candle as the CISD), Q21 (doji), Q13 (stop — unchanged here). Definition status: guessed from the videos.

## 2. Sketches (to be pre-registered in full before their orders)

- **W2.2 = T46.C2 — inverted FVG as a gating zone** (lane C §C2): new option `fvg_inversion: off | or | only` with
  one free parameter `fvg_inversion_max_age_min 240`; a broken gap flips role (broken up-gap → resistance for
  shorts, broken down-gap → support for longs); directional by construction; setup installs if `fvg_in OR ifvg_in`.
  Verdict cells Asia, London; NY-c2 report. Stage 1 standard + the ADDED trades (`gate_source = ifvg`) net > 0 and
  gross R/t > 0 in both halves; stage 2 = added-trade bootstrap (5,000 draws from OFF, p ≤ .05 pooled, ≤ .10 per
  half), cousins `only` mode, age 120, `any`-side wording. Definition sample from a features pass (10 ifvg-only +
  10 fvg setups); power via `--flag-frac` = measured ifvg share. Prior ~15 %. MINOR version, RULE 2 wiring.
- **W2.3 = T46.C4 — London C2-strict (setup = the hour's FIRST sweep of the previous hour's extreme)** (lane C §C4):
  phantom the "stale" setups (the hour already exceeded prevH before the setup bar); cousin: stale only if the first
  bar beyond prevH is > 5 bars before the setup; London verdict cell, Asia / NY report rows; family pair with C3
  (2 × p ≤ .10); **its reverse sign is pre-charged to the P29 family** (Wave 1 found the London reverse in six
  wordings). Flag-file screen, same scorer as Wave 1; definition sample + power first.
- **Wave-2 family:** B1 (3) + C2 (2) + C4 (1) = 6 primary cells; Wave-1 + Wave-2 = 30 cells in the program.

## 3. Work orders
WO#8 (build, identity, smoke, definition sample, power floor — no verdict run) → WO#9 (the B1 runs: ON / cousin /
report rows / floor-14 / null if needed) → verdict → C2 PREREG + build → C4 screen.

## 4. Gate record (2026-10-27, after WO#8, before any full-window ON run)

- **Build:** v0.48.0, commit cc3a91c (HEAD before a6eb598, clean). `line_mode` wired in backtest_sim, backtest_hybrid,
  paper_sim; `_arm_on_break` helper shared by the SETUP branch and the trigger-at-setup path; 257 tests green.
- **Identity:** the four OFF cells at v0.48.0 are byte-identical to T45's lists (cmp); installed Asia 15,058,
  London 5,004, NY-c2 4,062, NY-noc2 20,205 (the OFF `installed` for q).
- **Smoke (London 2024-03):** 13 `ob_open` trades printed with their run candles, 5 hand-checked correct, incl. one
  trigger-at-setup (03-22 03:55 L); counts: 49 installed in every mode; trades 11 (S6) / 13 (ob_open) / 15
  (cisd_low); below-floor rejections 31 / 21 / 19 — the new lines are more often DEEPER (larger provisional R).
- **Features:** bucket shares (no_run / line_eq / line_above_S6 / line_below_S6) Asia .169/.035/.395/.401, London
  .147/.039/.416/.398, NY .138/.024/.432/.406; trigger_at_setup ≈ .13; |delta| median 3-4.75 pt, p90 11.5-17.5,
  max 53-160 pt; prefix test 0/300 mismatches; engine cross-check 47 setups 0 mismatches.
- **Pre-registered clarification (no outcome seen):** the buckets `line_above_S6` / `line_below_S6` are PRICE-based
  and mean opposite depths for the two sides (a short's line above S.l is SHALLOWER — nearer the sweep high; a
  long's line above S.h is DEEPER). WO#8 found the OB open is usually deeper for BOTH sides (longs mostly
  line_above, shorts mostly line_below; ≈ 2/3 deeper, 1/3 shallower). The mechanism split is therefore stated in
  DEPTH terms: **`line_shallower`** = short ∧ line_above_S6 ∪ long ∧ line_below_S6; **`line_deeper`** = the rest of
  line-differs. The §1 prediction reads: a gain, if any, sits in `line_shallower` (higher WR at a smaller R); a gain
  in `line_deeper` is the deeper-confirmation story (T27.B1 kept losers that way). Both bucketings are reported.
- **Pre-existing S6 behaviour, declared (not B1's):** the 12-pt floor is checked on the PROVISIONAL swing_entry stop
  at the break; the stop is re-resolved at the touch without a floor re-check, so the base lists already hold
  trades with R < 12 at the fill (Asia 10/1044, London 20/1053, NY-c2 27/1772; min 4.5-5.25 pt). A line mode that
  pushes more fills below 12 pt inherits more same-bar-credit optimism: WO#9 reports "R < 12 at fill" and "R < 17"
  counts ON vs OFF, and the floor-14 bound (stage-2 v) is the guard. If ON's R<12-at-fill share exceeds OFF's by
  more than 2 percentage points in a market, that market's verdict is additionally labelled "bar-bounded".
- **Definition status:** guessed from the videos (Q12 / Q20 / Q21 / Q23 open); the sample matched 20/20.

## 5. Entry W2.3 = T46.C4 — London C2-strict: the setup candle is the hour's FIRST sweep of the previous hour's extreme (pre-registered in full 2026-10-27, before any outcome)

- **Role.** Entry filter (veto the "stale-sweep" setups) → phantom, flag-file screen on the Wave-1 pipeline
  (`wave1/score.py`, side-stratified trade-matched null 2,000 draws seed 1, `phantom-null` cross-check). Lane C §C4.
- **Source.** V04: "sit back and wait for a stop raid to occur below this low or above this high … then I look for
  an entry"; "I like to see a lower time frame sweep … not just this" (a stale hour-level sweep is not enough);
  V06: killzone pivots are the levels that get raided.
- **Hypothesis.** S6's London C2 accepts any setup inside an hour that has ALREADY swept the previous hour's extreme
  at an earlier bar. The Silver Bullet reading is that the trade is the reversal off THE raid: the setup candle
  should itself be the bar that takes the level; setups in an hour swept minutes ago and now grinding further are
  trend hours. Phantom the stale ones.
- **Definition (causal; short, long mirrors).** For a setup bar with label t in clock hour H (ET, :00 boundary =
  the engine's `htf_c2_tf_min 60`, anchor 0): `prevH = max high of the bars labelled [H−60, H)`; `pre = max high of
  the bars labelled [H, t)` (the hour's bars BEFORE the setup bar; empty → −∞). C2 guarantees for London base
  trades `max(pre, S.h) > prevH` and `S.c < prevH`. **Flag "stale" = `pre > prevH`** (the hour exceeded the
  previous hour's high before the setup bar). Fresh = not stale (the setup bar is the first bar of the hour above
  prevH). Side-specific (the trade's own side). Bar-level flag file: every bar × side in the London window where
  the bar WOULD be stale as a setup of that side; per-trade flag = `ExtFlags.match(side, setup_dt)` (Wave-1 §1.2).
  Interpretation choices / alternatives: clock hour (alt: a rolling 60-min window — K7 showed the :00 anchor is
  the edge); "exceeded" by the high (alt: by a close — not the sweep rule); the previous hour's bars only (alt: the
  previous TWO hours); first bar of an hour → `pre` empty → fresh by definition (counted separately, descriptive).
- **Free parameter.** None in the primary. **Cousin:** stale only if the first bar above prevH is **more than 5
  bars** before the setup (a raid within the last 5 minutes still counts as fresh — the "lower time frame sweep"
  wording). Report rows: stale by age buckets of the first exceedance (1-5 / 6-20 / 21+ bars before S), the
  `pre` excess in points (how far the hour had run beyond prevH: the T44 object, descriptive only).
- **Cells.** **London = the verdict cell** (C2 lives there). Asia (C2 off): the same feature has three classes —
  fresh / stale / "hour never above prevH" — Asia's row is a **report row** (stale vs the rest; T28/T29 showed C2
  itself cuts Asia +72 → +16). NY-c2 report row; NY-noc2 report row. Engine confirmation: London primary.
- **Pass rule.** Wave-1 §1.6-1.7 (stage 1; stage 2 side-stratified null p_ALL ≤ .05, halves ≤ .10; cousin G > 0 both
  halves); **family pair with C3: 2 × p_pooled ≤ .10**. One verdict market → "strong" = p_ALL ≤ .05.
- **P29 (written now, as PLAYBOOK §3 and lane C said).** T44 (large opposing hourly run) and T45 found London's
  flagged trades are the BEST ones; a stale-sweep short means the hour ran well above the previous hour's high and
  pulled back — a large opposing run. Wave 1 then found the London reverse sign in six more wordings. So the ICT
  direction of C4 likely points the wrong way, and **its reverse is a near-cousin of P29: if the stale trades are
  the better ones it is charged to the P29 family (already spent), reported as "the raided hour, not the raid
  candle, carries London", and booked as NO new lead.** C4 is still worth its near-zero cost because it is the one
  C2 wording that comes straight from the Silver Bullet rule and it tells the trader which of the two carries London.
- **Prior** for the ICT direction ≈ 10 %. **Novelty:** NEW VARIANT of C2 (T27.C1 / T29); `htf_c2_filter` tests the
  forming hour including earlier bars; the strict "setup is the sweep bar" wording has not been run (T27.A1's
  `key_sweep` used that shape on PDH / session levels and excluded the previous hour's high).
- **Trader questions.** Q10 / Q16 (where the trader's 1h candles start — clock hours assumed, as the Silver Bullet
  uses); Q22 (what counts as a sweep). Definition status: guessed from the video.
- **Gates (WO#10, no outcome):** flag files + per-trade features (`stale`, `first_exceed_age_bars`, `pre_excess_pts`,
  `fresh_first_bar`), prefix/leak test (300 setups + 100 bars, 0 mismatches), flag/feature agreement 0 mismatches,
  consistency check that every London base trade satisfies `max(pre, S.h) > prevH` and `S.c < prevH` (C2 identity —
  a violation = a boundary bug), definition sample (10 stale + 10 fresh London setups, main session on the user's
  behalf), power (`power_check --flags`, 27R yardstick label). Slots: `[[ definition ]]`, `[[ power ]]`,
  `[[ C2 identity ]]`.
- **Traps.** Hour boundary = clock hour; the first bar of an hour is fresh by construction (count it); bars in the
  previous hour that belong to the 00:00-02:00 dead hours still count for `prevH` at 02:xx (the engine's C2 does
  the same — verify on the identity check); no outcomes read.

C2 (inverted FVG, build) is pre-registered in full after the C4 verdict (sketch in §2 stands).

### 5a. C4 gate record and ruling (2026-10-27, from counts only, before any outcome)

- **Gates:** C2 identity 1053/1053 London, 1772/1772 NY-c2 (0 violations); prefix test 0/400; flag/feature
  agreement 0 mismatches; definition 20/20 (main session on the user's behalf, independent re-scan).
- **Counts:** stale is the London NORM — 981 of 1053 (93.2 %; IS 429/456, HO 552/597); fresh = 72 (27 IS / 45 HO),
  of which 40 are the hour's first bar. Cousin (age > 5) 853 (81 %). Asia stale 378/1044 (36 %), NY-c2 1704/1772.
- **Power (London):** analytic gap .300 R/t (15 WR pts), full-rule MDE beyond the search ceiling; ≥ 50 % flagged.
- **Ruling.** The pre-registered phantom of the stale setups is, in substance, "keep only the 72 fresh London
  setups"; a PASS would require London's whole +51R to sit in 72 trades. It stays the scored object (the rule is
  not changed after the counts), but **C4-London is re-labelled a SIGN ROW** (as Wave 1 did for A4/A5 — W1.9's
  "≥ 50 % flagged → sign screen" clause): verdict wording UNJUDGEABLE (underpowered) with the fresh-vs-stale gap,
  unless stage 2 is met outright, in which case it is a PASS of a 72-trade slice flagged "forward-only". The
  cousin is scored the same way. **The informative output is pre-registered as descriptive:** fresh (72) vs stale by
  age of the first exceedance (1-5 / 6-20 / 21+ bars) and by excess quartile, R/t and WR per half — the trader's
  question "the raid candle or the raided hour?" is answered by that table, not by a cell. If the older / larger-
  excess buckets are the better ones, that is the P29 family's reverse sign (already spent) — no lead booked.
  Family pair with C3 stands (2 × p ≤ .10) for the record. Asia / NY rows remain report rows.

## 6. Entry W2.2 = T46.C2 — inverted fair value gap (IFVG) as a gating zone (pre-registered in full 2026-10-27, before any run)

- **Role.** Selection — a new setup SOURCE OR-ed with the existing gap gate; adds trades (slot occupancy changes),
  so it is judged in the engine. Lane C §C2.
- **Source.** V09: "when a fair value gap fails or price closes through it this fair value gap can then be used as
  support or resistance … if it does return to this old SIBI use it as support … this doesn't need to occur back to
  back … can occur later on after a period of consolidation".
- **Hypothesis.** S6's gap gate (its one real selector) discards a gap the moment price closes through it. ICT says a
  broken gap flips role; a sweep candle that closes inside such an inverted gap is a second, ICT-faithful setup
  population S6 never installs. Wave 1's C3 (a gap already closed past its CE still gates ordinary trades) is the
  flip side and did not pass; C2 asks about the gap AFTER it is broken.
- **Definition (causal; new engine option, default OFF).** Gap tracking as today (`_fvg_advance`): `fvg_down`
  (zone [c3.h, c1.l]) broken on a close `> hi`; `fvg_up` (zone [c1.h, c3.l]) broken on a close `< lo`. **New state,
  one slot per kind:** at the bar whose close first breaks `fvg_up` copy it to `inv_res = {lo, hi, inv_dt, kind up}`
  (resistance → gates SHORTS); at the bar that first breaks `fvg_down` copy it to `inv_sup` (support → gates
  LONGS). A newer broken gap of the same kind overwrites the slot. An inverted zone **dies** when (a) a later bar
  closes back through it on its original side (`inv_res`: close `> hi`; `inv_sup`: close `< lo`) — re-inverted; or
  (b) `bar.dt − inv_dt > fvg_inversion_max_age_min` (**240**, the one free parameter). **Gate at the setup candle**,
  judged against state that PREDATES it (the existing `_fvg_features` → `_fvg_update` order, extended): short
  `ifvg_in = inv_res alive and inv_res.lo ≤ S.c ≤ inv_res.hi`; long mirrors with `inv_sup`. **Directional by
  construction** (a broken up-gap gates shorts only); the breaking candle itself cannot be the setup (it closes
  outside the zone). `fvg_inversion: "off" | "or" | "only"` — `or` (primary): the setup installs if `fvg_in OR
  ifvg_in` (every other gate — sweep, swing, floor, C2, sessions — unchanged); `only` (cousin a): `ifvg_in` alone.
  Sub-option `fvg_inversion_side: "directional" | "any"` (default directional; `any` = cousin c: the most recent
  alive inverted zone of either kind, as S6's `fvg_side_mode any` does for gaps). Record on every setup / armed
  event: `ifvg_in, ifvg_lo, ifvg_hi, ifvg_size, ifvg_age_min, gate_source ∈ {fvg, ifvg, both}`; `setup_filtered`
  `why="no_gap"` split by source (so `installed` ON vs OFF is known). Line / trigger / entry / stop / floor / 1R
  unchanged. *Interpretation choices / alternatives:* the far-edge break defines inversion (alt: a CE close — that is
  C3's rule, failed); zone = the whole old gap (alt: its CE only); dies on a close back through (alt: never —
  "later on after a period of consolidation" — the 240-min cap is the stand-in; cousin b = 120); directional (alt:
  `any` = cousin c); the inverted zone is NOT also required to be unbroken-as-a-gap (by definition it is broken).
- **Build (MINOR, default OFF).** `STRATEGY_VERSION` 0.48.0 → **0.49.0**; kwargs `fvg_inversion`,
  `fvg_inversion_max_age_min`, `fvg_inversion_side` through `PaperSimEngine` → `StateMachine`; read in
  `backtest_sim.py`, `backtest_hybrid.py`, `paper_sim.py` (RULE 2); trades.csv columns unchanged; assert
  `fvg_inversion == "off"` unless `fvg_filter` and `fvg_mode == "close_in"` and `strategy_mode == "default"`.
  Identity: `off` reproduces the four OFF lists byte-for-byte. Lookahead: the inversion slots are advanced AFTER the
  current bar's features are judged (the same ordering-bug class as the old single-slot gap).
- **Mechanics checks.** Anchor green; identity ×4; **20 printed `ifvg`-sourced setups** (one month, London): the
  original gap (lo/hi/kind/dt), the breaking bar, inv_dt, the setup's close inside the zone, age, gate_source, then
  the trade; 5 hand-checked; counts of `gate_source` by month; `installed` ON vs OFF.
- **Definition gate.** Bars-only replica (extend Wave 1's validated C3 gap replica with the two inversion slots)
  → per bar × side `ifvg_in`; features pass over the base setups AND over all candidate sweep bars in each market
  window: counts of `ifvg_in` setups per market × half and the share that are NOT already `fvg_in` (the added set).
  Replica vs engine events on the smoke month: 0 mismatches on `ifvg_lo/hi/inv_dt`. `definition_sample.py` on a
  features file of the smoke-month + two more months' installed setups (`gate_source`): 10 `ifvg`-only + 10 `fvg`
  setups; the main session checks on the user's behalf that the ifvg ones sit inside a gap that was closed through
  earlier and that price is coming back into it from the other side. Slot: `[[ … ]]`.
- **Power.** `power_check --trades OFF_<m>.csv --flag-frac f` with f = (expected added-set count) / n_OFF per market
  from the features pass — the MDE of the added-set test (floor). Slot: `[[ … ]]`.
- **Cells.** Asia (`t31_asia.yaml`) and London (`t31_london.yaml`, C2 on) = verdict cells; NY-c2 report row;
  NY-noc2 report row. ON = `fvg_inversion: or`; OFF = S6.
- **Stage 1 (ON `or` vs OFF, per market).** Standard (net_ON ≥ net_OFF ± 3R in IS and HO, better in one; ≥ 4/7
  years not worse; gross R/t ON > 0) **and the ADDED trades (`gate_source = ifvg`) have net R > 0 and gross R/t > 0
  in BOTH halves on their own** (a loosening that adds coin-flips fails here even if the pooled cell squeaks by).
  Report the base trades LOST to occupancy (present in OFF, absent in ON) with their net.
- **Stage 2.** No thinning null (a loosening). **Added-trade bootstrap:** draw the added set's count per half from
  the OFF list, 5,000 draws seed 1; p = share of draws with net ≥ the added set's; need p ≤ .05 pooled, ≤ .10 per
  half (the new trades must be at least as good as S6's own). Cousins: (a) `only` mode net > 0 in both halves;
  (b) `fvg_inversion_max_age_min 120` agrees in sign (ON − OFF) in both halves; (c) `fvg_inversion_side any` agrees
  in sign. Tail guard (iii) and dd ≤ 2× OFF per half (iv) as for B1; floor-14 bound not required (the entry
  geometry is S6's). **PASS = stage 1 ∧ bootstrap ∧ (a)(b)(c) ∧ Bonferroni 2 × p_pooled ≤ .10.** Then reserve
  sign-check; a PASS is a forward-test candidate only.
- **Expected sign and mechanism.** Prior ≈ 15 %: the mechanism (a failed gap flips role) is the same "price returns
  to an inefficiency and the sweep is the rejection" logic as `close_in`, and S6 found the gap's ORIGINAL direction
  does not matter (`any` beat `directional`). Against: every loosening of the base (T6 OR gate, gap off, wick-test)
  admitted losers, and Wave 1's C3 showed a disrespected gap still gates ordinary trades. Expect 5-15 % extra setups.
- **Novelty.** NEW: no prior test uses a broken gap as a zone (T26 "gap intact until the fill" is about breaks after
  the setup). Trader questions: the trader's FVG rule is "pending" (memory) — the inversion is the video's.
- **Traps.** Ordering (judge before advance); the breaking candle is not a setup; identity with `off`; the added
  trades change occupancy — report lost base trades; same-bar unchanged (S6 geometry).

Wave-2 family stands at 6 primary cells (B1 3, C4 1, C2 2); program total 30.

### 6a. C2 gate record and cousin ruling (2026-10-27, before any full-window ON run)

- **Build:** v0.49.0 commit b2c66f3 (clean); 257 tests green; RULE 2 wiring in the three drivers; K1-5m path untouched.
- **Identity:** `off` reproduces the four OFF lists byte-for-byte; installed and gate counts unchanged.
- **Smoke (London 2024-01..03, engine fed from 2020-01):** off 186 installed / 29 armed / 27 trades; `or` 240 / 41
  (fvg 27, both 2, ifvg 12) / 37; `only` 72 / 14 / 14; 5 ifvg setups hand-checked correct on raw candles. Added
  share at trade level ≈ 29 % of armed setups — a LARGE loosening; occupancy accounting (lost base trades) is
  mandatory in WO#13.
- **Replica:** 14/14 and 14/14 zone matches vs engine events; prefix 0/30. Expected added share (candidate bars,
  directional): Asia .369, London .396, NY .458; `any` side .573 / .621 / .693.
- **Definition:** 20/20 (main session on the user's behalf). Observation recorded before outcomes: inverted zones
  are used YOUNG (age 1-35 min, median ≈ 6) — mostly a minutes-later retest of a just-broken gap, rarely the video's
  "later on after a period of consolidation".
- **Power (floor, `--flag-frac` = added share):** Asia MDE gap .155 R/t (full-rule .242 = +58.9R), London .154
  (full-rule .220 = +55.3R), NY beyond ceiling; shift-0 7-8 % (slightly liberal at this k). **Label: underpowered
  for a small effect; what the added-set test can see is ≈ .15-.25 R/t on the added trades.**
- **Cousin ruling.** Cousin (b) `max_age 120` is VACUOUS: the replica gives identical candidate counts to 240 in
  every market (zones die on a close back through long before the cap). It is dropped — running it would be a
  free "agreeing cousin". **Substitute cousin (b′), pre-registered now from the age observation and the video's own
  wording ("can occur later on after a period of consolidation"): a minimum zone age — the setup counts as `ifvg_in`
  only if `ifvg_age_min ≥ 10`** (one new option `fvg_inversion_min_age_min`, default 0 → identity; PATCH bump to
  v0.49.1 with the usual identity check). It bites exactly where the observation says the definition is loosest
  (the instant retest) and asks the video's question. Pass still needs (a) `only` > 0 both halves, (b′) same sign
  as the primary in both halves, (c) `any` same sign.
- **Added-set definition for scoring:** added = ON trades with `gate_source == "ifvg"`; `both` counts as base-like.
  Lost = OFF trades (setup_dt + side) absent from ON; shared = present in both (must be identical unless a
  replacement / occupancy event intervened — count those).
