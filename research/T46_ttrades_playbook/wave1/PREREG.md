# T46 Wave 1 — pre-registration (flag-file screens of the TTrades playbook)

Written 2026-10-26 by the Fable work manager, BEFORE any flagged-trade outcome is computed. Designs come from
`../PLAYBOOK.md` and the three lane files (`../lane_A_bias_liquidity.md`, `../lane_B_entry_models.md`,
`../lane_C_timing_fvg.md`); §6 lists every place this document tightens or departs from them, with the reason.
Protocol: `.claude/skills/optimize-research/SKILL.md`. Roles: Fable manages (this file, work orders, verdicts);
the main session executes and returns RAW numbers; the user receives a plain-language report per test.

Slots were filled from the WO#1 results on 2026-10-26, before the first outcome was scored (definition
confirmation, power statement; §7 holds the gate record and ruling). Nothing in §2 may change after a slot is filled, except by a new numbered entry.

---

## 0. Base, yardstick, what is unseen

- **Base.** S6 per-market cells, trade lists `research/T45_range_used/runs/OFF_{asia,london,ny_c2,ny_noc2}.csv`
  (stamp `v0.47.0+8d45338`, clean; Asia 1,044t +72.3R (IS +32.8 / HO +39.4), London 1,053t +51.4R (+25.9 / +25.5),
  NY-c2 1,772t −38.4R (−24.6 / −13.8), NY-noc2 6,450t −261.0R). `git diff 8d45338 HEAD -- src scripts config` holds
  only `scripts/power_check.py` and `scripts/definition_sample.py` (new research tools, no engine change), so the
  lists are valid at HEAD; WO#1 re-runs one cell at HEAD as the identity spot check. Configs `config/t31_asia.yaml`
  (20:00-00:00, C2 off), `t31_london.yaml` (02:00-09:30, 1h C2 on), `t31_ny_c2.yaml` (09:30-16:00, C2 on; verdict
  row for NY), `t31_ny_noc2.yaml` (report row only).
- **Window.** Bars 2020-01-01 → 2026-10-01 (RULE 4); IS = fill < 2023-06-01 ≤ HO; `same_bar_tp: defer`, NQ
  costs; three market rows always (RULE 3); **bars ≥ 2026-10-02 are never loaded** (reserve). Look-back inputs
  (PD/PW levels, Dec-2019 bars) may be read for the first days of 2020 as T45 did; no trade before 2020-01-01.
- **Stage of every Wave-1 entry = re-score (phantom identity, T37/T44/T45).** The rule under test is a phantom
  veto delivered through the engine's existing `filter_action: phantom` + `ext_flags_file` — the flagged setup is
  installed, the slot is held, no order is sent; the booked trade sequence equals the base. So the cell gain is
  **G = −Σ net R of the flagged base trades**, ON = base + G. No engine code changes in Wave 1. **No current rule
  changes**; the only "config key" is the flag file.
- **What is unseen until the gates are recorded.** Every WO#1 artefact (features, flag files, counts, definition
  samples, power checks, overlaps) is built from `setup_dt / fill_dt / side / market` and bars only. `power_check`
  reads the base net-R distribution and the flagged COUNT — never a flagged trade's outcome. Scoring (G, nulls,
  cousins) is WO#2+, one entry at a time in the order of §4.

## 1. Shared protocol (applies to every entry unless the entry says otherwise)

1. **Flag file** per cell: `start_et,end_et,side,label`, half-open, naive ET, matched on the **setup-candle
   label** (`src/ext_flags.py`). A bar-level state becomes runs of consecutive flagged bars: `[t_first, t_last+1min)`.
   A per-setup feature becomes one row per flagged setup bar: `[S, S+1min)`. One file per (entry, cousin, market).
2. **Per-trade flag = `ExtFlags.match(side, setup_dt) is not None`** — the same lookup `power_check --flags`,
   `sweep_tools phantom-null --flags` and the engine use. The features CSV's own flag column must agree with it
   (0 mismatches) or the flag file is wrong.
3. **Leak / prefix test** before any outcome: recompute the state/feature on arrays truncated right after the
   setup bar at ≥ 300 random base setups (100 per market) + 100 random bars per entry; 0 mismatches required.
4. **Definition gate.** `scripts/definition_sample.py` → ~10 flagged + ~10 unflagged, no outcomes. The user has
   asked not to do the validation; **the main session checks the sample on the user's behalf and says so**; a "no"
   on a flagged row is a definition bug → fix → new sample. Recorded in the entry's slot: who, date, k/20 matched.
5. **Power statement.** `scripts/power_check.py --trades OFF_<m>.csv --flags <cell flag file> --save …` per
   primary cell. Recorded per market × ALL/IS/HO: n, k, noise SD of G, analytic MDE (G, gap R/t, ~WR pts), the
   shift-0 size check (p_ALL ≤ .05 must fire ≈ 5 %), and the **full-rule MDE** (gap and G). **Underpowered label:**
   a cell is "underpowered — a non-pass is uninformative" when its full-rule MDE total G exceeds **27R** (the largest
   effect ever seen on this base: T37.B, +99.2 vs +72.3 Asia). Calibration: T44/T45 London at ~1/3 flagged gave
   full-rule MDE 0.235 R/t ≈ 12 WR pts ≈ +54R. An underpowered cell still runs, as a screen for a large effect or
   a sign, and its verdict must say "uninformative below <MDE>".
6. **Stage 1 (per market).** G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4/7 years (2020-2026) with
   G_year ≥ −0.5; gross R/trade of the KEPT trades > 0; flagged n ≥ 20 in each half. New York (c2 cell):
   additionally ON net-positive in both halves.
7. **Stage 2.** Trade-matched phantom null: random flag sets with the same flagged count per **(market × half ×
   side)** stratum, drawn from that stratum of the base trades (side-stratified: Asia shorts are +8.7R of +72.3R,
   so any short-only veto "gains" by construction against an unstratified null), 2,000 draws, seed 1,
   p = (k+1)/(D+1), k = draws with G_null ≥ G. Need p_ALL ≤ .05, p_IS ≤ .10, p_HO ≤ .10. **Cousin** G > 0 in both
   halves. **PASS = stage 1 ∧ stage 2 ∧ cousin.** "Strong" PASS needs p_ALL ≤ .05 / m where m = the entry's number
   of verdict markets (3 → .0167; 2 → .025); otherwise "weak". A PASS is a forward-test / reserve candidate, never
   an adoption. Tool: `scripts/sweep_tools.py phantom-null --strata market,side,half` (plus the score script's
   per-year / per-side / kept-WR output).
8. **Reverse sign** (flagged trades BETTER than random) is a report row charged to this look, never a new cell.
   London reverse signs are charged to the **P29 family** (§3).
9. **Engine confirmation** of one pre-named cell per entry (named in §2) with `scripts/t27_c1.py --config <cell>
   --keep-session --set filter_action=phantom --set ext_flags_file=<flags> --phantoms-out …`: booked trades = base
   minus the flagged set trade by trade; phantoms = the re-score's flagged set, count equal and net within 0.1R.
10. **Verdict wording** (skill): `T46.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6,
    window 2020-01 → 2026-10: <numbers>. MDE: … Definition status: … Role: … Not tried: … Next: …` plus one plain
    sentence for the user. Never "closed / dead / nothing helps".

## 2. Entries

Conventions: NQ 1m bars labelled by OPEN minute, naive ET. **S** = the setup candle (label = `setup_dt`, closed
when the engine installs the setup); **prev** = the bar before S. **TD** (trading day) = 18:00 → 17:00 next day,
bar dt ∈ TD `date(dt + 6h)`; **PDH/PDL/PDC** = high/low/close of the previous COMPLETED TD with bars; **PD2H/PD2L**
= the TD before that; daily close = close of the TD's last bar (label ≤ 16:59). **Week** = Sunday 18:00 → Friday
17:00 (W-FRI period of dt + 6h); **PWH/PWL** = previous completed week. Decision time = S inclusive. Short case
stated, long mirrors.

### W1.1 = T46.B2 — a one-tick sweep is not a raid (phantom when sweep depth ≤ 1 tick)
- **Role.** Entry filter (veto) in the source's own role → phantom form. Lane B §B2.
- **Source.** Video 02 (A+ checklist): "we did go a tick below this low but I do not count that personally".
- **Definition.** `depth_ticks = round((S.h − prev.h) / 0.25)` for the trade's side (short; long:
  `round((prev.l − S.l) / 0.25)`). S6's `reject_high` guarantees depth ≥ 1. **Flag when depth_ticks ≤ 1.**
  Interpretation choices: depth against the PREVIOUS 1m candle (S6's swept level; alt: a swing/pool — lane A);
  absolute ticks (alt: relative to vol24 or S's range — the quote is absolute); "a tick" = exactly one tick
  (alt: "≤ 2 ticks" — that is the cousin's neighbourhood). Side-specific by construction (the depth is the trade's
  own sweep). Trader questions: **Q22 (new)** — what excess counts: 2 ticks, 1 pt, a close beyond? Definition is a
  guess from the video until answered.
- **Free parameter.** The threshold, fixed at 1 tick. **Cousin:** depth_ticks ≤ 3 (require ≥ 1.0 pt). Report row
  (not a cell): depth deciles × net R/t, WR.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **Asia primary**.
- **Pass rule.** §1 (6-7). **Prior ~10 %.** Setup-candle geometry has never moved the odds (T16); mechanism if
  real: one-tick excursions are feed ties, not raids → flagged WR ≈ 50 %. If the flagged share is < 5 % in a market,
  "underpowered" applies regardless of §1.5.
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 60/64 of 1044 (11.9 %), London 53/62 of 1053 (10.9 %), NY 57/52 of 1772 (6.2 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 25.1 / .233 / 11.6 | .047 | .327 / 35.3R; London 24.8 / .242 / 12.1 | .080 | .363 / 37.2R; NY-c2 25.1 / .245 / 12.3 | .043 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact). Flagged share ≥ 5 % everywhere, so the §2 "< 5 %" clause does not apply. Depth histogram (London, 1..8 ticks): 115/97/102/82/81/68/56/42.

### W1.2 = T46.C3 — the gating gap was already CE-invalidated by an earlier candle (phantom)
- **Role.** Entry filter (veto) → phantom. Lane C §C3.
- **Source.** Video 09 (FVG): "when we start to close over the consequent encroachment or outside of the fair
  value gap price is not respecting that … this is when I will invalidate a fair value gap."
- **Definition.** The gating gap `g = {lo, hi, kind, t3}` is the gap the engine judged S against: a bars-only
  **replica of `StateMachine._fvg_advance` / `_fvg_feat_from` in `fvg_side_mode: any`**, run over every loaded bar
  from 2020-01-01 in order (the engine updates gaps on every bar, in and out of session, and never resets them):
  at bar b, judge against the gaps standing BEFORE b; then (i) an unbroken down-gap is broken if `b.c > hi`, an
  unbroken up-gap if `b.c < lo`; (ii) with `c1 = recent[-3]`, `c3 = b`: `c3.h < c1.l` → new down-gap
  `[c3.h, c1.l]` replaces the down slot; `c3.l > c1.h` → new up-gap `[c1.h, c3.l]` replaces the up slot. `any`
  mode: `g` = the slot with the later `dt` among non-None slots; if `g` is None or broken → no gap (even if the
  other slot is alive); `fvg_in = lo ≤ b.c ≤ hi`. **Identity check (mandatory, before outcomes):** for every base
  trade the replica's `g` at S must equal the engine's `fvg_lo/fvg_hi/fvg_kind` from the setup's `armed` event,
  and `fvg_in` must be True — 0 mismatches. `CE = (lo + hi)/2`. Over bars `t3 < t < S` (strictly between candle 3
  and S): `n_ce` = bars whose close is beyond CE in the gap's own kind (down-gap: `close > CE`; up-gap:
  `close < CE`); `n_in` = bars with `lo ≤ close ≤ hi`. **Flag when n_ce ≥ 1.** Side-symmetric (both sides
  flagged; the rule is about the gap). S's own depth (`fvg_eaten`, T31.R7b) is NOT part of the flag.
  Interpretation choices: close beyond CE (alt: close beyond the far edge = the engine's own lenient rule, already
  the base); counted from candle 3 (alt: from the first re-entry); any earlier bar (alt: the last N bars — no N
  given); the engine's gating gap in `any` mode (alt: the directional gap — not S6).
- **Free parameter.** n_ce threshold, fixed at 1. **Cousin (a):** n_ce ≥ 2. **Report row (b):** n_in ≥ 1 ("not
  the first presentation"). Trader questions: none directly (FVG respect is the video's rule); BACKLOG Q-FVG rule
  "pending" per memory — definition is the video's, not the trader's.
- **Cells.** Asia, London (verdict); NY-c2 and NY-noc2 report rows (as lane C wrote). Engine confirmation:
  **London primary** (flag file = every bar × side whose gating gap has n_ce ≥ 1, from the replica).
- **Pass rule.** §1; family pair with C4 (Wave 2): 2 × p_pooled ≤ .10 when C4 is scored. **Prior ~10 %**; the
  reverse sign is as plausible (a prior close deep in the gap may be T44/T45's "big move" signal) → a London
  reverse sign is a P29-family report row (§3).
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 88/173 (25.0 %), London 117/157 (26.0 %), NY 229/253 (27.2 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 33.8 / .173 / 8.6 | .047 | .262 / 51.2R; London 34.9 / .172 / 8.6 | .063 | .256 / 51.8R; NY-c2 46.5 / .132 / 6.6 | .033 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact).
- **Replica identity slot.** replica gating gap (lo/hi/kind) = engine `armed` event and `fvg_in` True for Asia 1044/1044, London 1053/1053, NY-c2 1772/1772 — 0 mismatches (`c3_identity_*.json`); per-trade vs bar-level C3 flags 0 mismatches.

### W1.3 = T46.A3 — Power of 3 / AMD session state (package: phantom inside accumulation + against distribution)
- **Role.** Selection (side/context veto) in the source's own role → phantom. Whole-model package per the skill
  (the video presents A-M-D as one structure). Lane A §A3.
- **Source.** Video 08: "accumulation of the Asia range, London manipulation and then distribution into the New
  York open"; "if we fail to displace back into the range we're likely to go lower"; "when we displace back into
  this range we enter a new accumulation manipulation distribution".
- **Definition.** Accumulation range R = high/low of the bars of the clock window, complete before the state
  start; state evaluated over bars from the state start to S inclusive:

  | cell | R primary | R cousin C1 | state start | flag window emitted |
  |---|---|---|---|---|
  | Asia | 16:00-19:59 same TD | previous NY RTH 09:30-15:59 | 20:00 | [20:00, 00:00) |
  | London | 20:00-23:59 same TD | 18:00-01:59 (full overnight) | 00:00 | [00:00, 09:30) |
  | NY | 02:00-09:29 | 18:00-09:29 | 09:30 | [09:30, 16:00) |

  Most recent bar b ≤ S with `b.h > R.hi` (side "hi") or `b.l < R.lo` (side "lo"); a bar doing both takes the
  larger excursion in points, exact tie → "lo" if `b.c < (R.hi+R.lo)/2` else "hi". No such bar → **ACC → flag
  `both`**. Else with `c = S.c`: side lo: `c > R.lo` → dir +1 (manipulation down, distribute up), `c ≤ R.lo` → dir
  −1; side hi: `c < R.hi` → dir −1, `c ≥ R.hi` → dir +1. **Flag `short` when dir +1, `long` when dir −1.** Nested
  AMD (P8) is automatic (the latest excursion decides). Run-length encode per bar over the flag window only.
  A missing window (holiday: no bars in R) → no state → no flag that session (counted). Interpretation choices:
  fixed clock ranges (alt: a detected consolidation — ≥ 2 free params, not taken); re-entry judged on the CLOSE
  (alt: "aggressive" magnitude — unquantified); latest excursion decides (alt: first excursion only — report row);
  00:00 state start for London (alt: 02:00 — rejected, dead-hours moves are price action). Trader questions:
  **Q10/Q16** (which session levels/ranges the trader marks) — the ranges are guesses from the video's daily
  example; unanswered.
- **Free parameter.** None beyond the clock windows above (fixed from the video's own example). **Cousins:** C1 =
  the package on the alternative range; **C2 (piece)** = directional phantom only (ACC setups allowed). Report
  rows: ACC-only phantom; first-excursion-only; long/short split; package × A1 agreement (phantom only when both
  say "against").
- **Cells.** London (primary market), Asia, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London
  primary**.
- **Pass rule.** §1 on the primary AND C1 and C2 both G > 0 in both halves (a package carried only by the ACC
  piece is reported as "the ACC piece", not the model). **Pre-registered power fallback:** if the London primary's
  flagged share is ≥ 50 % or its full-rule MDE total > 27R, **C2 (directional piece) becomes the judged London cell**
  and the package/ACC rows are report rows — decided from counts and power only, before any outcome.
- **Prior.** London moderate for the ACC piece (mechanism-consistent with P29: ACC setups are the no-move ones),
  low-moderate for the directional piece; Asia low, sign uncertain; NY low. **P29-informed** (§3): a London pass
  is "consistent with the T44/T45 post-hoc lead" and needs the reserve, not a new discovery.
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. Implementation note (no definition change): London primary state runs from 00:00; the London C1 cousin's state starts at 02:00 because its R runs to 01:59; Asia C1 = the latest RTH 09:30-15:59 on or before the evening.
- **Power slot.** Package k = Asia 248/439 (65.8 %), London 295/380 (64.1 %), NY 555/573 (63.7 %); C2 (directional piece) k = Asia 134/244 (36.2 %), London 251/321 (54.3 %), NY 437/450 (50.1 %). Package: power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 37.0 / .158 / 7.9 | .043 | .267 / 62.4R; London 38.2 / .158 / 7.9 | .073 | .226 / 54.9R; NY-c2 50.2 / .123 / 6.1 | .037 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact). C2: Asia 37.5 / .156 / 7.8 | .053 | .236 / 56.8R; London 39.6 / .152 / 7.6 | .037 | .220 / 57.6R; NY 52.2 / .118 / 5.9 | .050 | not reached. **Fallback triggered (London primary 64.1 % ≥ 50 %): the judged London cell is C2 (directional piece); package and ACC-only are London report rows.** Asia and NY keep the package as the judged cell (the fallback was pre-registered for London only); C2 is their cousin. State shares ACC/+1/−1: Asia .296/.341/.363, London .098/.467/.435, NY .136/.446/.418.
- **Overlap slot.** London, join fill_dt+side, [expected if independent]: A3-ACC (103) ∩ T44 rel-q67 (333) = 20 [32.6], Jaccard .048; ∩ T45 ru20 (339) = 25 [33.2], J .060 — the ACC set is nearly DISJOINT from the big-move sets (fewer than chance), consistent with "ACC = the no-move setups". A3-dir (572) ∩ T44 191 [180.9] J .268; ∩ T45 194 [184.1] J .271; package (675) ∩ T44 211 [213.5], ∩ T45 219 [217.3] (= chance). C3 (274) ∩ T44 98 [86.6] J .193; ∩ T45 94 [88.2] J .181 (slightly above chance).

### W1.4 = T46.A1 — daily bias from the previous day's closure (phantom counter-bias trades)
- **Role.** Selection (side) in the source's own role → phantom. Lane A §A1.
- **Source.** Video 01: "we take our previous high but we can't close over it we fall back in … my bias would be
  short"; "we closed above it so I would like to see price move higher".
- **Definition.** At the close of TD P (the last completed TD with bars before TD D), with P2 the TD before it:
  `bias = +1 if PDC > PD2H; −1 if PDC < PD2L; else −1 if H_P > PD2H and L_P ≥ PD2L; +1 if L_P < PD2L and
  H_P ≤ PD2H; 0 otherwise` (inside day, or both swept and closed inside). Applies to the whole of TD D:
  interval `[D_start 18:00, D_end 17:00)`; **flag `short` when bias = +1, `long` when bias = −1**, no row when 0.
  Levels from 1m bars (TD boundary under control); Monday's P is Friday; a TD without bars is skipped. Choices:
  18:00-anchored TD (alt: RTH day 09:30-16:00 — most retail NQ charts show the CME day); wick for "take", close
  for "displace" (alt: body-based); no persistence through inside days (alt: carry — D5 says re-evaluate daily).
  Trader questions: none specific (the trader's daily-bias rule was never asked) — guess from the video.
- **Free parameter.** None. **Cousin:** failure-to-displace states only (D3; closure-outside days → 0). Report
  row: closure-only states (D2). Sizing form (1.5×/0.5×) is a named follow-up only after a stage-1 pass.
- **Cells.** Asia, London (primary), NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London primary**.
- **Pass rule.** §1. **Prior** low-moderate London, low/possibly reversed Asia (T38: Asia longs below the 20-day
  SMA are S6's best — a bearish-bias long veto will likely hurt Asia). Long-tilt confound (index tripled): the
  side-stratified null is the defence.
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. Bias ≠ 0 on 83.8 % of TDs.
- **Power slot.** k = Asia 150/276 (40.8 %), London 197/273 (44.6 %), NY 361/354 (40.3 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 38.4 / .152 / 7.6 | .037 | .231 / 58.2R; London 39.5 / .152 / 7.6 | .047 | .216 / 56.2R; NY-c2 51.2 / .120 / 6.0 | .033 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact).

### W1.5 = T46.A2 — intraday draw-on-liquidity state (which PD level has been consumed today)
- **Role.** Selection (side) → phantom. Lane A §A2.
- **Source.** Video 01 chart walk-through; video 03 L2/L5: "we take previous day low don't close outside the
  range so now I would want to see a move higher"; "price takes out this high so now I'm not worried about buy
  side liquidity here".
- **Definition.** Over the bars of the current TD with label ≤ S (from 18:00): `TH = max(high) > PDH`,
  `TL = min(low) < PDL`, `c = S.c`. `draw = 0 if TH == TL`; TL only: `+1 if c > PDL` (rejected → draw = PDH), `−1 if
  c ≤ PDL`; TH only: `−1 if c < PDH`, `+1 if c ≥ PDH`. **Flag `short` when draw = +1, `long` when −1.**
  Bar-by-bar over the whole TD, run-length encoded. Choices: PD levels of the previous completed TD (alt: running
  day — forbidden); inclusive of S (the setup may be the raid); "both taken → 0" (alt: the LAST side taken decides —
  report row). Trader questions: Q10/Q16 (which levels the trader marks) — guess.
- **Free parameter.** None. **Cousin:** the same rule on PW levels (PWH/PWL; take measured over the current
  week's bars up to S; week boundary Sunday 18:00). **This cousin is the same cell as A5's cousin — built once,
  cited in both.** Report row: "last side decides".
- **Cells.** Asia, London (primary), NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London primary**.
- **Pass rule.** §1. **Prior** low Asia (few flags; T31.K2's version did not pass), low-moderate London (T27.A1
  label: PD/session-level sweeps were London's only positive-gross label).
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 84/146 (22.0 %), London 151/192 (32.6 %), NY 376/394 (43.5 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 32.3 / .181 / 9.0 | .050 | .274 / 49.0R; London 37.3 / .161 / 8.1 | .050 | .222 / 51.3R; NY-c2 51.7 / .119 / 5.9 | .030 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact).

### W1.6 = T46.C1-s0 — Silver Bullet 10:00-11:00 slice of the NY-C2 list (stage 0)
- **Role.** Time filter (entry window) in the source's role; stage 0 is a free slice, not a phantom (no cell gain
  — it is a different window). Lane C §C1 stage 0.
- **Source.** Video 04: "the only time I will take entries is if it appears between 10 and 11 a.m."; unfilled
  orders die at 11:00; filled trades are held.
- **Definition.** Subset of `OFF_ny_c2.csv` with `10:00 ≤ setup_dt < 11:00` AND `fill_dt < 11:00` (bar labels).
  Measured: n, WR, gross and net R, per half, per year, long/short. Differences from the engine cell (declared):
  substitution only (a 09:30-10:00 position can block a 10:xx setup in the base; the SB cell would have slightly
  MORE trades); exits are S6's (1R, flatten at 16:00 vs the base's day end — identical for NY).
- **Free parameter.** None (the hour is the video's). **Report rows:** neighbour slice 10:30-11:30 (a point peak
  at 10:00 is a warning); the presenter's own window 2023-07-03 → 2023-08-18 (descriptive, his 10W/5L ≈ +44R at
  1 %); London 03:00-03:59 slice of `OFF_london.csv` (ICT canon, not in the transcripts).
- **Decision rule (stage 0 has no PASS).** If the slice's net R < 0 in BOTH halves → **T46.C1 / NY: DID NOT PASS
  (stage 0)**, the engine cell and C1w are not built. If net R ≥ 0 in at least one half → "proceed to the engine
  cell" (Wave 3), no verdict yet. Gross R/t > 0 in at least one half is required for C1w to be considered.
- **Prior ~10 %** (NYW 09:30-11:00 −35.7R; W1 09:30-10:30 failed; NY-c2 −38.4R). Power: `power_check --flag-frac`
  with the measured share (expected ~0.15 → ≈ 250-300 trades; SE ≈ 0.06 R/t; sees only ≥ ~0.15 R/t ≈ 7 WR pts).
- **Count slot.** 121 IS / 128 HO = 249 of 1772 (14.1 %; long 121 / short 128). Neighbour 10:30-11:30: 104 / 129. London 03:00-03:59 slice: 40 / 69 (109). NY-noc2 10-11: 558 / 558.
- **Power slot.** `--flag-frac .1405`: analytic MDE G 36.3 / gap .170 R/t / 8.5 WR pts | shift-0 .063 | full rule not reached (NY ON>0 clause). As a slice it sees only a gross edge ≥ ~0.15-0.17 R/t (≈ 7-8 WR pts): a screen for the large effect the video claims.

### W1.7 = T46.B4 — OB quality: the up-close run must contain a full-bodied candle (phantom)
- **Role.** Entry filter (veto) → phantom. Lane B §B4.
- **Source.** Video 05: "high probability order blocks … with large candle bodies and small wicks"; "why not this
  little candle"; video 10: "the lowest body down close candle".
- **Definition.** Up-close run **U** per the engine's `_protected_swing` rule on bars ≤ S (short: if `S.c > S.o` the
  run ends at S; else if `prev.c > prev.o` it ends at prev; else no run; extend left while `c > o`; a doji ends the
  run; long mirrors). `body_max = max over U of |c − o| / (h − l)` (h == l → 0). **Flag when U does not exist OR
  body_max < 0.5.** Cousin: 0.6. Report rows: "no run" alone; first candle of U's body ratio < 0.5. Choices: ratio
  of range (alt: points or vs vol24 — the video speaks of shape); max over the run (alt: the first candle — report
  row); run per the engine (alt: run may end at S−2; doji continues — Q21). Trader questions: **Q21 (new)** doji;
  **Q23 (new)** which candle of a series. Guess until answered.
- **Free parameter.** The ratio, fixed at 0.5. **Cousin** 0.6.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London primary**.
- **Pass rule.** §1. **Prior ~10 %.** Coverage watch: if "no run" is 30-40 % of setups the gate is mostly a no-run
  veto — the two components are reported separately.
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 147/289 (41.8 %), London 165/252 (39.6 %), NY 411/406 (46.1 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 38.5 / .152 / 7.6 | .063 | .220 / 55.9R; London 38.9 / .155 / 7.7 | .047 | .225 / 56.4R; NY-c2 52.0 / .118 / 5.9 | .040 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact).
- **Coverage slot.** no-run share: Asia .169, London .147, NY .138 — the gate is mostly the body-ratio piece, not the no-run veto.

### W1.8 = T46.A5 — weekly bias (previous week's H/L, daily-close confirmation) — sign screen
- **Role.** Selection (side) → phantom. Lane A §A5.
- **Source.** Video 01 D7: "Monday we swept previous week's low and formed a nice bullish reversal candle this
  leads me to believe that we're heading for previous week's high".
- **Definition.** For TD D in week W, over the COMPLETED TDs of W before D: `WH = max high`, `WL = min low`,
  `C = close of the last completed TD`. `wbias = 0 if (WH > PWH) == (WL < PWL)`; WL < PWL only: `+1 if C > PWL`,
  `−1 if C ≤ PWL`; WH > PWH only: `−1 if C < PWH`, `+1 if C ≥ PWH`. Monday (no completed TD in W) → 0. Flag the
  whole TD D: `short` when +1, `long` when −1. Choices: daily-close confirmation (alt: bar-level = the cousin);
  previous COMPLETE week; holiday Monday → Tuesday is the first TD (still 0).
- **Free parameter.** None. **Cousin:** the bar-level PW rule = **A2's cousin (one cell, cited in both)**.
- **Cells.** Asia, London, NY-c2 — **sign-screen rows**: a verdict (PASS / DID NOT PASS) is written only if the
  power check says the cell is not underpowered; otherwise the row is "UNJUDGEABLE (underpowered) — sign: …".
  Flagged n ≥ 20 per half may fail in Asia → reported as underpowered, the definition is NOT widened.
- **Prior** low-moderate on the long branch only (T37.C3W's PWL-sweep long tilt, 7/7 years, weak null).
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 104/190 (28.2 %), London 133/167 (28.5 %), NY 236/266 (28.3 %) — ≥ 20 per half everywhere. power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 35.1 / .166 / 8.3 | .050 | .255 / 53.8R; London 35.9 / .167 / 8.4 | .050 | .233 / 49.9R; NY-c2 47.0 / .131 / 6.5 | .050 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact). Sign-screen row: no PASS / DID NOT PASS verdict (§2); the stage-2 rule is still computed and reported.

### W1.9 = T46.A4 — daily-candle open as the premium/discount line — sign screen
- **Role.** Selection (side) → phantom. Lane A §A4; re-open of T27.D3 (London) on S6, new Asia anchor.
- **Source.** Video 08 P2/P10: "this manipulation above midnight open will form the wick of the daily candle";
  video 01 D9: "mark out midnight opening price".
- **Definition.** Anchor open O per cell: Asia = open of the TD's 18:00 bar (first bar ≥ 18:00 if missing);
  London = open of the 00:00 bar (first bar ≥ 00:00 of the TD if missing); NY = 09:30 open. **Flag `short` when
  `S.c < O`, `long` when `S.c > O`**; equality → no flag. Bar-by-bar, run-length encoded. Choices: 18:00 anchor for
  Asia (alt: the previous midnight — D3's, 20 h stale); the open of the bar (never a close).
- **Free parameter.** None. **Cousin:** the session open as the line (Asia 20:00, London 02:00, NY 08:30).
- **Cells.** Asia, London, NY-c2 — **sign-screen rows** (≈ 50 % flagged → expected underpowered as a rule);
  verdict only if not underpowered, else "UNJUDGEABLE (underpowered) — sign: …". Also requires the flagged-vs-kept
  gap ≥ the power check's MDE gap to be called anything but uninformative.
- **Prior** low (T27.D3 flipped sign between halves).
- **Definition slot.** confirmed by the main session on the user's behalf, 2026-10-26 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change.
- **Power slot.** k = Asia 184/358 (51.9 %), London 182/228 (38.9 %), NY 320/370 (38.9 %). power_check 300 reps / 2,000 draws, seed 1 (`power/`): Asia 39.0 / .150 / 7.5 | .037 | .234 / 61.0R; London 38.8 / .155 / 7.7 | .037 | .225 / 56.4R; NY-c2 50.9 / .121 / 6.0 | .050 | not reached. Format = analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G. **Label: underpowered in every market (full-rule MDE G > 27R; NY never reaches 80 % under its ON>0 clause)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands (the null is exact). Sign-screen row, as A5.

## 3. P29 London "big-move" family — coordinated once

Members: T44 London reverse (large opposing hourly run → better), T45 London reverse (high range-used → better),
**A3 London ACC piece** (no excursion from the Asia range yet → phantom; ICT sign = P29 sign), C4 London reverse
(Wave 2: stale-sweep setups better), C3 London reverse if it appears. Rules fixed now:
1. The family's **one pre-registered test on this base is A3-London** (the only member whose ICT direction
   coincides with P29). Its verdict carries the label "P29-informed": T44/T45's post-hoc London finding was known
   when the design was written, so a London PASS is consistent-with-lead, not independent evidence; confirmation
   is the reserve (≥ 2026-10-02) only.
2. Any other London reverse sign in Wave 1/2 (C3, C4, B2, B4, A1, A2) is a **report row charged to the family**;
   no new lead is booked and no re-test is allocated.
3. WO#1 measures the overlap (Jaccard, counts) between the A3-London ACC-flagged setups and the T44 rel-q67 /
   T45 ru20 London flagged sets — outcome-free — so the verdict can say whether A3 is the same signal or a third one.

## 4. Family count, multiple testing, run order

- **Primary verdict cells in Wave 1: 24** = B2 (3) + C3 (2) + A3 (3) + A1 (3) + A2 (3) + C1-s0 (1) + B4 (3) +
  A5 (3) + A4 (3). Expect **~1.2-1.6 false stage-1 passes** by chance (skill: ~1 per 15-20 cells); stage 2 (null +
  cousin, both halves) is the defence. Cousins and report rows are not cells.
- **Corrections reported beside every p:** (i) per-entry Bonferroni (§1.7 "strong" vs "weak"); (ii) lane family
  Bonferroni over the lane's Wave-1 primary cells (A: 15, B: 6, C: 3); (iii) Wave-level note: with 24 cells a single
  PASS at p_ALL ∈ (.0167, .05] is reported as weak and waits for the reserve. **Anti-churn:** a cousin that beats
  its primary gets at most one pre-registered re-test as a primary, then that family is done for this program.
- **Run order** (PLAYBOOK §2; scoring is one entry at a time, verdict written before the next is scored):
  1. B2 → 2. C3 → 3. A3 → 4. A1 + A2 (same scan) → 5. C1-s0 → 6. B4 → 7. A5, A4.
- **Work-order schedule.** WO#1 (this document's §5): base check, shared bar scan, features, flag files, leak
  tests, replica identity, definition samples, power checks, overlaps — **no outcome of a flagged set**. WO#2…: one
  scoring order per entry in the order above; each returns raw numbers; Fable writes `VERDICTS.md`. Engine
  confirmations are batched after the re-scores of the entries that reach stage 2 (plus the pre-named cells).

## 5. WO#1 deliverables that fill the slots (see `WO1.md`)

`features.py` (bars-only states + per-trade features, no outcome column read), `flags/` (one CSV per cell),
`features_<MARKET>.csv`, `counts.json`, `leak_test.json`, `c3_replica_identity.json`, `definition_sample_<ENTRY>.csv`
(reviewed, `matches_idea` filled), `power_<ENTRY>_<MARKET>.json`, `p29_overlap.json`, `base_check.json`.

## 6. Tightenings and departures from the lane files (stated, with reasons)

1. **C3 gating gap from a validated replica**, not from recorded columns: the OFF lists carry no `fvg_*` fields and
   Wave 1 makes no engine/script change; the replica is validated against the engine's `armed` events (0 mismatches)
   — stronger than a recorded column, and it is needed anyway for the bar-level engine-confirmation flag file.
2. **A3 power fallback is now a fixed rule** (lane A left it as "may be"): judged cell = C2 when the London primary
   is ≥ 50 % flagged or full-rule MDE > 27R, decided from counts/power before any outcome.
3. **Underpowered yardstick fixed at 27R** (T37.B), the number lane A named; applied uniformly to every cell.
4. **A4 / A5 get a verdict only if powered**; otherwise "UNJUDGEABLE (underpowered) — sign". Lane A called them
   sign screens without saying when a verdict may be written.
5. **C1 stage 0 has no PASS** — only "DID NOT PASS (stage 0)" or "proceed". Lane C implied this; made explicit.
6. **A2's cousin = A5's cousin, one cell** — as lane A noted; counted once.
7. **P29 family rules** (§3) written once, as PLAYBOOK §3 asked; A3-London is the family's one test on this base.
8. **Definition confirmation by the main session on the user's behalf**, recorded as such (user's instruction
   2026-10-26); genuinely ambiguous samples go to the user.
9. Nothing else in the lane definitions was changed. C4, B1, C2 (Wave 2) and the conditional entries are not
   pre-registered here; they get their own PREREG section when their wave starts.

## 7. Gate record and ruling (2026-10-26, after WO#1, before any outcome)

- **Base:** HEAD dbf0872; London re-run at HEAD stamp `v0.47.0+dbf0872` clean, 1053t +51.4 (IS +25.9 / HO +25.5),
  byte-identical to T45's `OFF_london.csv`; the four T45 OFF lists are the Wave-1 base. Last bar 2026-10-01 19:47.
- **Checks:** flag-file vs feature-column agreement 92 files × all base trades, 0 mismatches; prefix/leak test 400
  points × 29 state arrays = 11,600 checks, 0 mismatches; C3 replica identity vs engine events 3,869/3,869.
- **Definition gate:** every primary cell 20/20, confirmed by the main session on the user's behalf (user's
  instruction); nothing was referred to the user. The definitions are still the videos' (guessed where §2 says so).
- **Power ruling.** By the pre-registered 27R yardstick EVERY Wave-1 cell is underpowered (lowest full-rule MDE
  G: B2 Asia 35.3R; NY never reaches 80 % because of its ON>0 clause). Wave 1 therefore proceeds **as a screen**:
  (i) scoring order and rules unchanged; (ii) a cell that meets stage 1 + stage 2 + cousin is a PASS regardless of
  the label (power concerns false negatives; the null is exact); (iii) every non-pass verdict states "uninformative
  below a gap of X R/t (~Y WR pts, ≈ Z R)" with the cell's full-rule numbers; (iv) A4/A5 remain sign rows.
  `power_check`'s null is not side-stratified (tool limitation); stratification can only lower the null SD, so the
  stated MDEs are slight over-estimates — no re-run; the stage-2 null stays side-stratified per §1.7.
- **A3 fallback triggered:** London judged cell = C2 (directional piece, itself 54.3 % flagged, full-rule MDE
  57.6R). Asia / NY: package judged (as pre-registered), C2 cousin.
- **P29:** the A3-ACC London set is nearly disjoint from the T44/T45 big-move sets (Jaccard .05-.06, below chance)
  — if ACC phantoming gains in London it is the complement-side reading of the same lead, not a third signal.
