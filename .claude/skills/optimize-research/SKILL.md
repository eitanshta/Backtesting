---
name: optimize-research
description: Run a pre-registered research sweep on the NQ strategy — test ideas one at a time against the current best config (docs/VERSIONS.md, latest S-version), per market (Asia / London / New York), with an in-engine random-thinning null and a holdout half. Use when the user wants to research, screen, test or sweep strategy ideas ("test this idea", "try X", "run the next batch", "can we improve", "re-open Y on the new base"). Failed tests are reported as "did not pass on this base", never as "closed".
---

# optimize-research

How a research sweep is run in this project (the way it was done in T27 and T31, Sweep 2).
Read `docs/START_HERE.md` first for the state of the project and the known traps; the strategy
and its results per version are in `docs/VERSIONS.md`. Ideas and results live in
`research/IDEAS.md` (ledger) plus one file per sweep (`research/T27_ict_test_cases.md`,
`research/T31_sweep2.md`). **NQ only.**

## Roles — Fable is the manager, main Claude executes

- A **Fable subagent is the work manager**: it designs the battery, pre-registers definitions and
  pass rules, picks the run order, issues ONE work order at a time, validates every result against
  the pre-registered rule, and writes the verdicts. Keep its context by continuing it with
  `SendMessage`; do not re-design on its behalf.
  Before a screen runs, its work order includes the definition sample and the power check
  (below); the main session runs both and relays the sample to the user.
- **Main Claude is the executor**: builds options (default OFF, RULE 2 wiring), bumps the version
  (RULE 1), runs, archives artifacts, and returns RAW numbers — never a verdict.
- **The user reads a plain-language report per test** (what was tested, result, verdict, what was
  not tried, what is next). The user does not choose the order or do the validation.

## The base and the yardstick

- Base = the current best S-version in `docs/VERSIONS.md` (now S6, `config/trader_ict_asia_london.yaml`)
  and its **single-market cells** (`config/t31_asia.yaml`, `t31_london.yaml`, `t31_ny_noc2.yaml`,
  `t31_ny_c2.yaml`). Markets do not overlap, so a per-market test runs the market's cell alone.
- Window 2020-01-01 → 2026-10-01 (RULE 4), `same_bar_tp: defer`, NQ costs, IS < 2023-06-01 ≤ HO,
  per year, three market rows (RULE 3). **Fresh reserve: bars from 2026-10-02 are never loaded**
  (`t27_c1.py` asserts it); they are the one-shot sign-check for an adoption candidate.
- Results before 2026-10-02 (2016+, `allow`/`guard`) are not comparable — re-run on the yardstick.

## Pre-registration (before the first run)

For each test: name, one-line hypothesis, exactly which current rule changes (config key / state-
machine step), the new rule defined causally (what is known at which candle close), **at most one
free parameter with its value fixed**, a **cousin** (neighbouring value or alternative wording) named
in advance, stage (label / re-score / engine), what is measured, the pass rule, the honest prior.
A second parameter value is a NEW numbered test. The battery counts its tests; expect ~1 false
stage-1 pass per 15-20 cells, which is what stage 2 is for.

Three more fields are mandatory — they guard against testing the wrong thing, a test too small to
see the effect, and a piece judged without its package:

- **Role of the idea.** What the source uses it for: **entry filter** (veto a setup), **selection**
  (which setup / which side), **sizing** (more or less risk), or **exit / target**. Test it in that
  role: an exit idea goes through the exit rules (P2-X, engine), a sizing idea is a size tilt, not a
  phantom veto. If it is tested in another role (cheaper, no engine code yet), say why — the verdict
  then covers only that role. (T44 took TTrades' "a small opposing HTF wick leaves room to expand",
  an expansion/target argument, and tested it as an entry veto.)
- **Definition check** — see the next section; its confirmation is recorded here.
- **Power statement.** Before the screen, run `scripts/power_check.py` on the base trade list with
  the planned flags (`--flags` / `--flagged`, or `--flag-frac` before a flag file exists). It reads
  only the flagged COUNT per half, never their outcomes, so it does not spend the test. Copy into
  PREREG.md, per market × ALL/IS/HO: noise SD of the gain, the **MDE** (gain above the null mean;
  the flagged-vs-rest gap in R/trade and ~WR pts; 80 % power, one-sided α .05) and the **positive
  control**: an effect of that size planted on random flag sets of the planned count, scored by the
  same null — shift 0 must fire ≈ 5 %, and the report gives the **full-rule MDE** (the gap the whole
  stage 1 + 2 rule finds 80 % of the time). A new harness that `power_check` does not cover plants a
  known effect in a copy of the base list (shift flagged net R, or flip a share of wins) and shows
  it is found before any real flag is scored. If the full-rule MDE is larger than any plausible
  effect (name the largest effect seen on this base as the yardstick), the test is labelled
  **"underpowered — a non-pass is uninformative"** up front; it may still run as a screen for a
  large effect or a sign. Calibration: T44/T45 London (~335 of 1053 flagged) — analytic MDE gap
  0.16 R/t (G +37R), full-rule MDE **0.24 R/t ≈ 12 WR pts ≈ +54R** on a +51R market; only an
  effect that doubles London would have been seen reliably. For an engine (skip) test use
  `--flag-frac q` as a floor — substitution adds noise, the real MDE is larger.

## Definition check (before any outcome is computed)

Correct code can still test the wrong idea (T44 used a clock-hour candle's open→extreme run; the
source meant the daily candle confirmed on the hourly, judged after a CISD). So, in PREREG.md:
1. **Definition block:** the rule in plain language; what the source says (quote or paraphrase, and
   where: video + timestamp, chart note, trader answer); **every interpretation choice made, each
   with the alternatives not taken** (which candle / timeframe and where it starts, when it is
   judged, which wick or run, absolute vs vol-relative). Name the trader questions it touches
   (`BACKLOG.md` Q10/Q16/Q18…); an unanswered one means the definition is a guess — say so.
2. **Sample:** `scripts/definition_sample.py` writes `research/T<id>/definition_sample.csv` — ~10
   flagged + ~10 unflagged base trades, columns `setup_dt, fill_dt, market, side, feature, value,
   threshold, flagged, matches_idea, note`, **no outcome columns**. The user opens each on the
   trade-review dashboard and marks `matches_idea` y/n.
3. **Gate:** the screen does not run until the user — or the main session on their behalf, saying so
   — confirms the sample matches the idea. Record who, when, how many of ~20 matched, and any
   definition change it caused (a change → a new sample). A "no" on a flagged example is a definition
   bug, not noise.

## Pieces or the whole model

Discretionary models (ICT, TTrades) are confluence packages: an element can fail alone and matter in
combination, or be meant as an exit while being tested as a filter.
- **Piece-by-piece** when the source claims the element works alone, or the elements are separable
  and one is cheap to screen while the package needs new engine code.
- **Whole model** when the source says the elements work together, or a piece failed and the source
  never claimed it works alone: pre-register the complete package as ONE hypothesis — one rule set
  with every element in its role (conditions as gates, target as the exit), one verdict, 2-3 named
  cousins on its weakest wording. Run power_check on the package's (smaller) flag count first.
- **Not a combination sweep:** no grid over subsets of elements (multiple testing, thin cells). One
  package + ≤ 3 cousins, counted in the battery. A failed piece does not refute the package, and a
  failed package does not refute a piece tested in its own role.

## Stage 0 — labels and re-scores (cheap; screen, never adopt)

- `scripts/t27_labels.py` labels an existing trade stream (causal features). Rule L: allowed vs
  forbidden ≥ +2 WR pts in IS and HO, ≥ 5/7 years, both markets, year-stratified random null p ≤ .05.
  A label cannot see substitution (one position: a dropped setup frees the slot) — it kills ideas,
  it does not promote them.
- `scripts/t27_rescore.py` / `t31_x1.py` / `t31_k6c.py` re-score exits on the same trades. Before
  trusting a re-scorer run its **identity replay** (stop + 1R must reproduce every recorded outcome,
  0 mismatches). Re-scores are DIAGNOSTIC (concentration, streaks, cousin shape, slippage):
  **exits are judged in the engine**, because holding longer occupies the slot and the engine takes
  fewer trades.

## Stage 1 — engine, ON vs OFF, per market (P2)

Run the cell runner (`scripts/t27_c1.py --config <cell> --keep-session --set k=v ...`) or
`scripts/test_idea.py`. A market cell passes stage 1 only if ALL hold:
1. net ≥ OFF in IS and HO (±3R tolerance) and strictly better in at least one;
2. ≥ 4/7 years not worse (cells are ~150 trades/market/yr — per-year WR gaps are too noisy to require);
3. gross R/trade of ON positive (otherwise it is a loss-reducer: "lead", not adopt).
New York: a cell counts only if it makes NY **net-positive in both halves** (NY has no accepted rule).

## Stage 2 — null and cousin (only for stage-1 passes)

- **In-engine random-thinning null:** `skip_prob q`, `skip_seed 1..25`, on the same cell with the
  option OFF. **q = 1 − installed_ON / installed_OFF** (the skip acts at the install step; a
  gate-filtered / candidates ratio overstates q when another gate sits downstream). When the null's
  trade count differs from the cell's by > 10% (gates that also change occupancy), run a
  **trade-matched q** as the decisive null and report both. Pass: p ≤ .05 pooled AND ≤ .10 in
  each half (p = (k+1)/(n+1), k = seeds ≥ the cell).
- **Cousin agrees** in sign in both halves. A collapse at the neighbouring value = a point peak.
- Then: reserve sign-check, trader question if the rule touches their definitions, the other
  base's agreement if one exists (e.g. the wick-gate variant), and only then "adopt-candidate".
- Adopting means: option default OFF in the engine, ON in the yaml, RULE 2 wiring verified, anchor
  green, version bump, **new S-version in `scripts/version_report.py` and `docs/VERSIONS.md` (RULE 5)**,
  forward test before deployment.

## Exit changes — the tail guards (P2-X)

A changed exit re-times EVERY trade, so no skip-null applies; the risks are different:
- top 5% of trades by R must not supply > 50% of the gain over base, and the gain must survive
  removing the single best year;
- max drawdown in each half ≤ 2× base; report max consecutive losses and the worst 3 months;
- cousins (e.g. TP 3R / 5R / none) monotone or plateau in both halves — erratic = unjudgeable;
- slippage stress (4 ticks on flattens, 2 on stops) still ≥ base;
- judged on ENGINE trades (⑦); re-scores only for the diagnostics;
- path-dependent exits (trailing) need `trail_mode adverse` and `lagged` to agree in sign, else
  "unjudgeable on bars" (needs tick data).

## Mechanics checks before any number is believed

- New entry/stop mode: print 20 trades (fill price, stop, the levels it used) and check them by
  hand; verify the option actually fires on a known month; confirm the identity run (option at its
  default) reproduces the base exactly. (`trigger_close` was once routed into the wrong branch —
  the smoke test caught it before a single number was quoted.)
- New filter: `setup_filtered` counts by gate and `installed` ON/OFF (for q).
- Every run: clean stamp (no `-dirty`), reserve assertion printed, three market rows, dd for IS and
  HO, per-year net, long/short split.
- Archive cited JSONs to `research/results/` (`reports/` is git-ignored).

## Verdict template (mandatory wording)

`T<sweep>.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base B, window W:
<numbers>. Not tried: … Next: …` plus one plain-language sentence for the user.
Every verdict also states the **definition status** (confirmed by <who> <date> / guessed — Q<n> open)
and the **role** tested. A non-pass states the **MDE**: "a gap of ≥ X R/trade (~Y WR pts, ≈ Z R per
market) would have been found 80 % of the time" — so the reader knows what size of effect was ruled
out and what was simply too small to see. An underpowered test's non-pass says "uninformative".

**No premature closure.** A failed test says only that THIS definition, on THIS base, over THIS
window did not pass. Never write "dead", "closed", "nothing helps", "stop exploring", or "the axis
is closed". Every negative summary lists what was NOT tried and what to try next. Older "CLOSED"
findings are "failed under that base" and are re-testable when the base changes — T31 re-ran the
earlier scrapped families on S6 for exactly that reason. The guardrails above protect against luck;
they are not a reason to stop looking. State confidence in proportion to the test.

## Lessons that shape the design (not laws)

- Filters change WHICH coin-flips are taken; on a losing base (S3, 49% WR) no filter made money and
  T27's 15 labels all failed there — several behaved differently on S6. Judge ideas on the best base.
- Effects are per market: the hourly-sweep (C2) filter helps London and hurts Asia; the "right-side
  gap" rule helps neither on S6; the small-wick gate helps London and hurts Asia.
- The C2 edge is specific to the clock-hour candle (shifting the boundary 15/30/45 min decays it
  monotonically to −80R) — a real hour-anchored effect and a thing to watch forward.
- Friction ratio: ~$5.4 per trade; in R it is 0.043 at 8pt, 0.029 at 12pt, 0.020 at 17pt. A 12-point
  floor is a friction lever, not a signal. MNQ costs are ~the same $ per trade on 1/10 the point
  value, so MNQ makes the ratio 10× worse — size with NQ, or accept it.
- Same-bar TP credit is a function of R (13-20% at 2-5pt, ~0 at 17pt); use `defer` on bars and
  ticks for small stops (tick months currently lost — see START_HERE).
- 1R is the exit that survives on this base: 2R, structural bail-outs, time-stops, pool targets,
  partial/breakeven all failed on S3 and on S6; the no-target hold is a tail bet (forward-only).
- Hidden parameters exist: `max_hold_bars` 480 silently shaped every result until 2026-10-02.
  When a result depends on a default, declare it and probe its neighbourhood.
- Worktrees: stale checkout, no `.venv`/`data` — sync tracked files, symlink data INTO the worktree,
  use the absolute interpreter, reproduce the base before trusting a variant number.
