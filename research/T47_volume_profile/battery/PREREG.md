# T47 Wave L — pre-registration (volume-profile overlays on S6, label/phantom stage)

Written 2026-10-27 by the Fable work manager, BEFORE any flagged-trade outcome is computed. Candidates come from
`../TEST_IDEAS.md` (VP1-VP15) and the method from `../KNOWLEDGE_BASE.md`; the tool is `src/volume_profile.py`.
Protocol: `.claude/skills/optimize-research/SKILL.md`. Pipeline = T46 Wave 1 (`research/T46_ttrades_playbook/wave1/`),
reused script for script. Roles: Fable manages (this file, work orders, verdicts); the main session executes and
returns RAW numbers; the user receives a plain-language report per test. §7 lists where this document tightens or
departs from TEST_IDEAS and why.

Slots marked **[slot]** are filled from the WO#1 results before the first outcome is scored. Nothing in §2 may change
after a slot is filled, except by a new numbered entry.

---

## 0. Base, yardstick, what is unseen

- **Base.** S6 per-market cells, trade lists `research/T45_range_used/runs/OFF_{asia,london,ny_c2,ny_noc2}.csv`
  (stamp `v0.47.0+8d45338`; Asia 1,044t +72.3R (IS +32.8 / HO +39.4), London 1,053t +51.4R (+25.9 / +25.5),
  NY-c2 1,772t −38.4R (−24.6 / −13.8), NY-noc2 6,450t −261.0R). `git diff --stat 8d45338 HEAD -- src scripts config`
  at a6eb598 lists only `scripts/README.md`, `scripts/definition_sample.py`, `scripts/power_check.py`,
  `src/volume_profile.py` (research tools, no engine change), so the lists are valid at HEAD; WO#1 re-runs one cell
  at HEAD as the identity spot check. Configs `config/t31_asia.yaml` (20:00-00:00), `t31_london.yaml` (02:00-09:30,
  1h C2), `t31_ny_c2.yaml` (verdict row for NY), `t31_ny_noc2.yaml` (report row).
- **Window.** Bars 2020-01-01 → 2026-10-01 (RULE 4); IS = fill < 2023-06-01 ≤ HO; `same_bar_tp: defer`, NQ costs;
  three market rows always (RULE 3); **bars ≥ 2026-10-02 are never loaded** (reserve; assert and print the last bar).
  Bars from 2019-12-01 are loaded as look-back input only (the prior-week profile of the first January days);
  no base trade precedes 2020-01-01.
- **Stage of every phantom entry = re-score (phantom identity, T37/T44-T46).** The flagged setup is installed, holds
  the slot, no order is sent; the booked sequence equals the base. Cell gain **G = −Σ net R of the flagged base
  trades**, ON = base + G. **VP1 is a size tilt** (role: sizing), scored as an exact size-weighted re-score, not a
  phantom (§2.7). **VP12 / VP14 are stage-0 slices** (keep-only sets too small for a phantom), with a decision rule
  but no PASS (§2.8-2.9). No engine code changes in Wave L; no current rule changes; the only "config key" is the
  flag file.
- **What is unseen until the gates are recorded.** Every WO#1 artefact (features, flag files, counts, definition
  samples, power checks, overlaps) is built from `setup_dt / fill_dt / side / market / entry / r` and bars only.
  `power_check` reads the base net-R distribution and the flagged COUNT, never a flagged trade's outcome. Scoring is
  WO#2+, one entry at a time in the order of §4.

## 1. Shared protocol (applies to every entry unless the entry says otherwise)

1. **Levels.** `vp.Levels(bars, rolls=R)` on the stitched 1m bars (volume from the CSV), `alloc="uniform"`, tick
   rows, VA 70 % `tv`; `lv.at(S)` = the levels known at the **setup-candle close** (bar S is included). The roll
   calendar `R = vp.detect_rolls(bars)` is treated as known-in-advance data (a vendor roll is a calendar event); the
   prefix test passes `R[R.index ≤ S]`. The **hlc3 approximation cousin** = a second `Levels(alloc="hlc3",
   row_pts=1.0)` (single-price allocation at 1-pt rows, as measured in `../sample_levels.txt`); every POC-keyed rule
   (VP2, VP4, VP9) carries it (TEST_IDEAS' POC-fragility rule, binding). Hidden tool parameters, declared and NOT
   probed in Wave L: HVN smoothing σ = 2 pt, prominence ≥ 15 % of the smoothed POC, node edge = 50 % of the node
   peak; shape band 30 % (VP7's own parameter); VWAP on hlc3 anchored 18:00.
2. **Line and path.** The trade's **line** = `entry` (S6's limit sits AT the line = the setup candle's low (short) /
   high (long)); WO#1 asserts `entry == S.l` (short) / `S.h` (long) for every base trade. **R** = the `r` column
   (stop distance in points). **Declared: R is fill-time information** (the swing stop is set at the entry candle),
   so any rule phrased in R (VP2 path, VP3 distance, VP5 report row) uses a quantity not known at the setup close.
   It is not an outcome (it is the pre-fill swing), the phantom identity is unaffected, and live the gate would be
   evaluated at the fill; but a PASS of an R-phrased rule must also hold on its **fixed-point cousin** (§2) so the
   result does not rest on fill-time information. Rules phrased in levels only (VP1, VP4, VP6, VP7, VP8, VP9) use
   bars ≤ S and nothing else.
3. **Flag file** per cell: `start_et,end_et,side,label`, half-open, naive ET, **one row per flagged base setup,
   `[S, S+1min)`** (per-setup rows suffice: the phantom arm installs the same setup population as the base and a
   phantom setup lives on exactly like a real one, so booked = base minus flagged trade by trade — confirmed for the
   per-setup files of T46 B2/B4). No per-bar state file is needed in Wave L. Per-trade flag =
   `ExtFlags.match(side, setup_dt) is not None`, the lookup `power_check --flags`, `sweep_tools phantom-null` and the
   engine share. The features CSV's flag column must agree with it (0 mismatches).
4. **Leak / prefix test** before any outcome: recompute every per-setup feature with `Levels` built on bars
   truncated right after S (and `R[R.index ≤ S]`) at ≥ 300 random base setups (100 per market) + 100 random bars;
   0 mismatches, max |diff| 0 on every level and flag.
5. **Definition gate.** `scripts/definition_sample.py` → ~10 flagged + ~10 unflagged per primary entry, no outcomes;
   `note` pre-filled with the levels (POC / VAH / VAL / nodes / VWAP bands / shape and the line). The user asked not to
   do the validation and is away; **the main session checks the sample on the user's behalf, BY CODE** (an
   independent brute-force histogram re-derives POC/VA/VWAP for each sampled trade; the rule is read against the
   printed levels), **and records that it was a by-code check, not the user's TradingView visual check that
   TEST_IDEAS suggested** — the visual check stays open as a trader/user question. A "no" on a flagged row is a
   definition bug → fix → new sample. Recorded per entry: who, date, k/20 matched, any definition change.
6. **Power statement.** `scripts/power_check.py --trades OFF_<m>.csv --flags <cell flag file> --reps 300 --draws 2000
   --seed 1 --save …` per primary phantom cell. Recorded per market × ALL/IS/HO: n, k, noise SD of G, analytic MDE
   (G, gap R/t, ~WR pts), the shift-0 size check (≈ 5 %), the **full-rule MDE** (gap and G). **Underpowered label:**
   full-rule MDE G > **27R** (the largest effect seen on this base, T37.B) → "underpowered — a non-pass is
   uninformative below <MDE>"; the cell still runs as a screen and a stage-2 PASS stands (the null is exact).
   **Sign-row rule (new, from A4/A5):** a cell whose flagged share is **≥ 50 %** in a market is a **sign row** in that
   market — "UNJUDGEABLE (underpowered) — sign: …" unless the power check says it is powered; the definition is not
   narrowed to escape this. Expected sign rows: VP4, VP6 (≈ half / most of the trades flagged by construction).
   VP1 (tilt): `power_check` does not cover a size tilt; WO#1 plants a known effect (+δ R/t on the n ≥ 1 trades of a
   random weight assignment with the real n-distribution) in a copy of the base list and reports the detection rate
   of the tilt rule (§2.7) before any real weight is scored; if n ≥ 2 is < 5 % of a market's trades the tilt is
   "underpowered by construction" there (TEST_IDEAS).
7. **Stage 1 (per market).** G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4/7 years (2020-2026) with
   G_year ≥ −0.5; gross R/trade of the KEPT trades > 0; flagged n ≥ 20 in each half. New York (c2 cell):
   additionally ON net-positive in both halves.
8. **Stage 2.** Side-stratified trade-matched phantom null (`wave1/score.py`, `--null strat`): random flag sets with
   the same flagged count per (market × half × side) stratum, 2,000 draws, seed 1, p = (k+1)/(D+1); need p_ALL ≤ .05,
   p_IS ≤ .10, p_HO ≤ .10; `scripts/sweep_tools.py phantom-null --strata market,side,half` cross-check (±.01).
   **Cousins:** every named cousin must have G > 0 in both halves; the hlc3 cousin (POC-keyed rules) and the
   fixed-point cousin (R-phrased rules) must agree in sign in both halves or the verdict is
   **"UNJUDGEABLE — approximation-dependent"** / **"— fill-time-dependent"** (not a pass, not a fail).
   **PASS = stage 1 ∧ stage 2 ∧ cousins.** "Strong" needs p_ALL ≤ .05 / m (m = the entry's verdict markets);
   otherwise "weak". A PASS is a reserve / forward-test candidate, never an adoption.
9. **Reverse sign** (flagged trades BETTER than random; post-hoc reverse p reported) is a report row charged to this
   look, never a new cell. **London** reverse signs are charged to the **P29/P32 family** (§3.1); **Asia** reverse
   signs of a premium/discount wording (VP4, VP6, VP9) are charged to the **P31 family** (§3.2). No new lead is
   booked from a reverse sign in Wave L.
10. **Engine confirmation** of one pre-named cell per phantom entry (§2) with `scripts/t27_c1.py --config <cell>
    --keep-session --set filter_action=phantom --set ext_flags_file=<flags> --phantoms-out …` and
    `wave1/engine_confirm.py`: booked = base minus flagged trade by trade; phantoms = the flagged set (count equal,
    net within 0.1R). Clean stamp, or a documented doc-only dirt.
11. **Verdict wording** (skill): `T47.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6,
    window 2020-01 → 2026-10: <numbers>. MDE: … Definition status: by-code check on the user's behalf <date>,
    TradingView visual check not done … Role: … Not tried: … Next: …` + one plain sentence. Never "closed / dead".

## 2. Entries

Conventions: NQ 1m bars labelled by OPEN minute, naive ET; **S** = the setup candle (label = `setup_dt`); **line** =
`entry`; **R** = `r`; **dev** = the developing profile from 18:00 at S; **pRTH** / **pON** / **pW** = the previous
completed RTH / overnight / week profiles known at S (`vp.window`); **POC/VAH/VAL** per profile; **HVN** = `dev.hvns()`
nodes (peak price, lower/upper edge, strength = peak / POC volume). Short case stated, long mirrors. Cells: Asia,
London, NY-c2 (verdict rows), NY-noc2 (report row) for every entry.

### L.1 = T47.VP2 — don't trade into a node (phantom when a node lies on the path to the 1R target)
- **Role.** Entry filter (veto) in the source's own role → phantom. KNOWLEDGE_BASE §6 "when he skips a fade: the
  trade would run into a node" [V10 06:38-07:38, V17 04:33]; "never fight through point of control" [V12 05:07].
- **Definition.** Node set N(S) = {price of every dev HVN peak} ∪ {pRTH.poc, pON.poc}. Short: **flag when some
  p ∈ N(S) satisfies `line − R < p < line − 0.25·R`** (strictly inside the last 75 % of the path to the 1R target).
  Long: `line + 0.25·R < p < line + R`. Interpretation choices: the node's PEAK price (alt: its edges — a node whose
  edge touches the path = cousin (a)'s territory via VAH/VAL; not taken as primary); the dev profile's nodes plus the
  two prior POCs (alt: prior-week POC too — too far in most cases; alt: dev nodes only — report row); the path
  starts at 0.25·R so a node at the entry itself (the source's own "enter at the node edge" setup G) is not a
  flag (alt: 0 — report row); the 1R target as the path end (S6's own target). Trader questions: none (the trader
  does not use VP); the definition is the video's, measured with our node parameters (§1.1).
- **Free parameter.** The exclusion start, fixed at 0.25·R. **Cousins:** (h) hlc3 allocation for the same rule;
  (f) fixed-point path `line − 16 < p < line − 4` (16 pt = the base's median R, 4 = 0.25 × 16; setup-time only);
  (a) nodes ∪ {pRTH/pON/pW VAH, VAL} (the "levels are nodes too" wording). **Cousin family VP3** ("support under the
  short"): flag shorts when a dev HVN's **upper edge** lies in `[line − 0.5·R, line)` (a node building just under
  the level), cousin 0.25·R — a report row of this entry, promoted to a primary only if VP2 is null and the user
  asks (TEST_IDEAS). Report rows: dev-nodes-only; exclusion start 0; strength buckets of the first node on the path.
- **Pre-registered power fallback.** If the primary's flagged share is ≥ 50 % in a market, the judged cell there is
  the **narrow wording N₀.₅** = nodes with strength ≥ 0.5 or a prior POC (same path), the primary becomes a report
  row — decided from counts only.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **Asia primary**.
- **Pass rule.** §1.7-1.8; PASS needs (h) and (f) to agree in sign in both halves. **Prior ~15 %** (the cleanest S6
  fit; T37.F runners and every target change failed, but a path veto has never been tested); London prior lower
  (a node on the path is also "price has moved" — P29 territory).
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power slot.** k = Asia 286/1044 (27.4 %; IS 100 / HO 186), London 355/1053 (33.7 %; 154 / 201), NY-c2 565/1772 (31.9 %; 273 / 292). Asia 14.0 / 34.8 / .168 / 8.4 | .057 | .252 / 52.2R; London 15.1 / 37.6 / .160 / 8.0 | .047 | .242 / 57.0R; NY-c2 19.6 / 48.6 / .126 / 6.3 | .043 | not reached (ON > 0 clause). Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: underpowered in every market (full-rule G > 27R)** — a non-pass is uninformative below the stated gap; a stage-2 PASS stands. Flagged share < 50 % everywhere → **the N₀.₅ fallback is NOT triggered** (N₀.₅ shares .237 / .303 / .298; full-rule G Asia 50.8R, London 53.7R — a report row). Cousin shares: VP2_h .477 / .477 / .573 (hlc3 flags many more trades — the hlc3 POC/nodes differ from uniform in about half the cases, as sample_levels.txt predicted), VP2_f .249 / .305 / .262 (J with the primary .685 / .690 / .590), VP2_a .343 / .403 / .442, VP3 .094 / .098 / .090, VP3_c .035 / .046 / .049 (VP3 cells thin). Dev-profile depth at S p10/p50 bars: Asia 136/203, London 528/708, NY 948/1078.

### L.2 = T47.VP7 — balance regime: fade in balance, not in a one-sided profile (phantom when dev shape ≠ D)
- **Role.** Entry filter (regime veto) → phantom. [V29 01:01-02:32, V6 01:31]; setup E (balance fade of a D-shaped
  developing profile).
- **Definition.** `shape = dev.shape(mid_band=0.30)` at S: D if the dev POC sits in the middle 30 % of the dev range,
  P above, b below. **Flag `both` sides when shape ≠ D.** Choices: POC position in the range (alt: VA width / range,
  or a kurtosis — ours would be as arbitrary); the dev (18:00) profile (alt: dev4 from 16:00 — report row); both sides
  flagged (alt: only the side that fades the one-sided profile's direction — P/b carry a direction: P = volume at the
  highs, b at the lows; the directional wording "flag shorts in P, longs in b" is cousin (d)). Trader questions: none.
- **Free parameter.** The band, fixed at 30 %. **Cousins:** (c) band 40 %; (d) directional wording. Report rows:
  dev4 profile; shape × side table.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **Asia primary**.
- **Pass rule.** §1.7-1.8 with (c) and (d) G > 0 both halves. **Prior:** Asia ~15 % (thin balanced Asian ranges are
  the source's own use case; the S6 Asia stream already buys discount well, T38); **London reversed prior** (P29/P32:
  London's one-sided, stretched setups are its better ones) — the source direction is still the hypothesis; a
  London reverse is charged to P29 (§3.1), not booked. NY low.
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power slot.** k share ALL = Asia .563, London .594, NY .566 (both sides flagged). Asia 15.6 / 38.7 / .151 / 7.6 | .070 | .231 / 59.2R; London 15.7 / 39.0 / .154 / 7.7 | .040 | .217 / 54.9R; NY-c2 not reached. Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: ≥ 50 % flagged in every market → SIGN ROW ×3 (UNJUDGEABLE unless powered; underpowered by the 27R yardstick as well).** The directional cousin VP7_d (.268 / .286 / .302; full-rule G Asia 51.3R, London 53.4R) is < 50 % and is the entry's one cell-shaped wording — it stays a cousin (no fallback was pre-registered for VP7; promoting it now would be a post-hoc choice). VP7_c (40 %) .430 / .472 / .441. London overlap with T45 ru20: 243 ∩ (J .337) vs 201 expected — VP7-London flags the big-range-used setups more than chance (§3.1).

### L.3 = T47.VP8 — acceptance outside prior value → don't fade it (phantom fades against acceptance)
- **Role.** Selection (side/context veto) → phantom. [V19 02:32-03:34 "a strong move outside prior value that builds
  volume there is accepted; don't fade it", V26 07:44-08:45].
- **Definition.** Over the last 120 loaded bars ending at S inclusive (by index; may span the 17:00-18:00 halt for
  20:xx Asia setups — declared), with closes shifted into S's contract: `n_above = #(close > pRTH.vah)`,
  `n_below = #(close < pRTH.val)`. **Flag `short` when n_above ≥ 60; flag `long` when n_below ≥ 60.** Choices: the
  prior-RTH value area (alt: prior-overnight VA — for London/Asia the RTH is the source's reference; pON is cousin
  (o)); time-in-acceptance (alt: volume built outside — the source's words, but volume-outside-value is what the
  dev profile already measures; report row = dev POC outside the pRTH VA); 60 of 120 minutes (alt: 30/120 = cousin).
- **Free parameter.** The count, fixed at 60/120. **Cousins:** (c) 30/120; (o) prior-overnight VA. Report row: dev
  POC outside the pRTH VA on the trade's side.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London primary**.
- **Pass rule.** §1.7-1.8 with (c) and (o) G > 0 both halves. **Prior:** Asia ~10 %, **London reversed prior**
  (P29: trend/big-move vetoes are reversed in London; charged to P29 if so), NY ~10 % (the ICT direction held in NY
  in T46 without paying).
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power slot.** k share ALL = Asia .274, London .365, NY .400. Asia 14.0 / 34.8 / .168 / 8.4 | .023 | .257 / 53.3R; London 15.4 / 38.3 / .157 / 7.9 | .037 | .228 / 55.6R; NY-c2 not reached. Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: underpowered in every market.** Counts are almost always 0 or 120 of 120 (price is either fully outside the prior VA or not), so the 30/120 cousin (.315 / .392 / .448) moves few trades — declared; VP8_o (pON VA) .379 / .457 / .351. London overlap with T44/T45 at chance (J .232 / .257).

### L.4 = T47.VP9 — the prior POC as the compass (phantom longs below both POCs, shorts above both)
- **Role.** Selection (side) → phantom. [V13 01:00-02:02, V17 01:31, V25 02:03, V26 03:06-04:40]: price holding
  below the prior POC → look for shorts; above → longs.
- **Definition.** **Flag `long` when `line < pRTH.poc` AND `line < dev.poc`; flag `short` when `line > pRTH.poc`
  AND `line > dev.poc`.** Equality → no flag. Choices: the line (alt: S's close — the line is S6's decision price);
  both POCs must agree (alt: dev POC alone = VP4's opposite sign — see the note); the prior RTH POC (alt: weekly POC
  = cousin (w)). **Note (pre-registered):** VP9 and VP4 are opposite-sign readings of the same dev-POC axis — VP4
  vetoes longs ABOVE the dev POC (buy discount), VP9 vetoes longs BELOW it (trade with value). They cannot both pass
  on the same trades; WO#1 measures the overlap of their flagged sets; a pass of one is evidence against the other's
  mechanism and the verdicts say so. The source holds both (context vs entry location): "yesterday's fair value is
  today's discount" is his reconciliation — not testable without his discretion.
- **Free parameter.** None. **Cousins:** (w) prior-WEEK POC instead of pRTH; (h) hlc3. Report row: "agrees with the
  pRTH POC only" (dev POC ignored).
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. Engine confirmation: **London primary**.
- **Pass rule.** §1.7-1.8 with (w) G > 0 both halves and (h) agreeing in sign. **Prior ~10 %** (T41: side is not
  predictable from daily/flow features on this stream; T46 A1/A2 side-selection failed). Asia: the long-side veto
  will remove discount longs (T38: Asia's best) → Asia prior reversed on the long branch.
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power slot.** k share ALL = Asia .275, London .392, NY .392. Asia 14.0 / 34.8 / .168 / 8.4 | .057 | .251 / 52.3R; London 15.6 / 38.8 / .155 / 7.8 | .053 | .233 / 58.2R; NY-c2 not reached. Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: underpowered in every market.** VP9 vs VP4 flagged sets are DISJOINT (J 0, every market) as pre-registered; VP9-Asia vs A4-Asia J .053 (42 ∩ vs 149 expected — fewer than chance): VP9's Asia row is independent of P31. Cousins VP9_w .242 / .321 / .326, VP9_h .267 / .372 / .395.

### L.5 = T47.VP4 — premium / discount by the developing POC (phantom shorts below the dev POC, longs above it)
- **Role.** Entry filter (location veto) → phantom. [V21 04:05-07:09]; "sell premium (above value), buy discount".
- **Definition.** **Flag `short` when `line < dev.poc`; flag `long` when `line > dev.poc`.** Equality → no flag.
  Choices: the dev (18:00) POC as "fair value" (alt: pRTH POC = cousin (p); VWAP = VP6's report row); the line
  (alt: S's close). This is the volume answer to **T26** (range-based premium/discount dead on three range
  definitions, 2016-26, old base) and to **P31** (T46.A4: "sell above the 18:00 open" strongly REVERSED in S6's
  Asia window). **Overlap ruling (pre-registered):** WO#1 measures Jaccard between VP4-Asia's flagged set and the
  A4-Asia flagged set (`wave1/flags/A4_ASIA.csv`), outcome-free. If **J ≥ 0.5**, VP4-Asia is declared **"P31 restated"**
  before scoring: its Asia row is then a P31-family report row (an Asia reverse sign there is P31 again; an Asia
  source-sign pass there would contradict P31 and is reported as "disagrees with P31 on a .5-Jaccard set — reserve
  only"). If J < 0.5 the Asia row is an independent sign row / cell per §1.6.
- **Free parameter.** None. **Cousins:** (p) pRTH POC as the line; (h) hlc3 dev POC. Report rows: **VP5** "fade only
  the extremes" (phantom unless `line ≥ dev.vah − 0.1·R` for a short / `≤ dev.val + 0.1·R` for a long; R-phrased,
  declared); distance quintiles (line − dev POC) / dev VA width × side.
- **Cells.** Asia, London, NY-c2 — **expected sign rows** (≈ 50 % flagged by construction); verdict only if the power
  check says powered. Engine confirmation: **Asia primary** (identity only).
- **Pass rule.** §1.7-1.8 with (p) G > 0 both halves and (h) agreeing. **Prior ~5 %**: T26 dead, P31 reversed; Asia
  longs below the 20-day SMA are S6's best (T38) is the one supporting sign (a multi-day discount, not the same object).
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power / overlap slot.** k share ALL = Asia .539, London .406, NY .407. Asia 15.7 / 38.9 / .150 / 7.5 | .050 | .227 / 59.0R; London 15.7 / 39.1 / .154 / 7.7 | .063 | .233 / 59.2R; NY-c2 not reached. Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: Asia ≥ 50 % → SIGN ROW; London and NY are cells (< 50 %), underpowered.** **Overlap ruling (§2.5): VP4-Asia (563) ∩ A4-Asia (542) = 412, Jaccard .5945 ≥ .5 (expected 292 if independent) → VP4-Asia is declared "P31 RESTATED" before scoring: its Asia row is a P31-family report row; an Asia reverse sign there is P31 again, an Asia source-sign gain there is "disagrees with P31 on a .59-Jaccard set — reserve only".** Cousins VP4_p .527 / .442 / .426, VP4_h .542 / .417 / .425; VP5 report row flags .761 / .721 / .789 (keep-only extremes ≈ 25 % kept).

### L.6 = T47.VP6 — VWAP-band location (phantom fades inside the ±1 sd band)
- **Role.** Entry filter (location veto) → phantom. [V1 05:34-08:39]: fade only beyond the VWAP band; VWAP = dynamic
  fair value. The one level with no allocation assumption.
- **Definition.** `vw, sd` = `vwap_bands` of the 18:00-anchored session at S. **Flag `short` when `line < vw + 1·sd`;
  flag `long` when `line > vw − 1·sd`.** Choices: 1 sd (alt: 0.5 sd = cousin; 2 sd — too few kept); hlc3 VWAP
  from 18:00 (alt: 16:00 anchor — not taken); the line (alt: S's close).
- **Free parameter.** The band, fixed at 1 sd. **Cousin:** (c) 0.5 sd. Report row: **VWAP side** (flag shorts below
  VWAP / longs above it — VP4's VWAP wording).
- **Cells.** Asia, London, NY-c2 — **expected sign rows** (most lines sit inside ±1 sd). Engine confirmation:
  **London primary** (identity only).
- **Pass rule.** §1.7-1.8 with (c) G > 0 both halves. **Prior ~5 %** (the same premium/discount object as VP4/P31;
  Asia reverse → P31 family).
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done.
- **Power slot.** k share ALL = Asia .740, London .679, NY .703. Asia 13.8 / 34.2 / .171 / 8.5 | .047 | .253 / 50.8R; London 14.9 / 37.1 / .162 / 8.1 | .057 | .230 / 52.8R; NY-c2 not reached. Format = noise SD(G) / analytic MDE G / gap R/t / ~WR pts | shift-0 rate | full-rule MDE gap / G (300 reps, 2,000 draws, seed 1, `power/`). **Label: ≥ 50 % in every market → SIGN ROW ×3.** VP6-Asia (773) ∩ A4-Asia = 523, Jaccard .660 (expected 401) — by the same reading as §2.5 (a declared extension, decided outcome-free) **VP6-Asia is also "P31 restated"**. Cousin VP6_c .611 / .531 / .532 (still ≥ 50 %); VP6_rep_side .532 / .405 / .385.

### L.7 = T47.VP1 — grade by confluence → size tilt (sizing, exact re-score)
- **Role.** Sizing in the source's own role [V14 05:08-06:11, V13 07:07]: C / B / A = 1 / 2 / 3+ overlapping levels
  → 25 / 50 / 100 % size. Tested as a size tilt (T34.D4 / T37.C method), NOT a phantom.
- **Definition.** `n = |confluence(lv.at(S), line, tol=2.0)|` over the 12 levels {pW, pRTH, pON, dev} × {VAH, POC,
  VAL}. **Weight w = 0.5 (n = 0), 1.0 (n = 1), 1.5 (n ≥ 2)** — a fixed map, not fitted (the source's 25/50/100 has
  no n = 0 class because he only trades at levels; S6 trades everywhere, so n = 0 is the "no confluence" half size).
  Weights renormalised to mean 1.0 over the market's trade list (size-neutral); tilt net = Σ w·net; **gain
  = tilt − base** per ALL/IS/HO and per year. Null: the same weights shuffled within (year × side) strata, 1,000
  draws, seed 7, p = (k+1)/(n+1). Choices: ±2 pt (alt: 4 pt = cousin; vol-relative — not taken, the source's levels
  are absolute); levels counted with multiplicity across profiles (alt: distinct prices — a POC and a VAH 1 pt apart
  count twice; declared); the dev profile included (alt: prior profiles only — report row).
- **Free parameter.** The tolerance, fixed at 2 pt. **Cousin:** 4 pt. Report rows: prior profiles only; n histogram.
- **Cells.** Asia, London, NY-c2 (verdict); NY-noc2 report. No engine confirmation (no size option exists; the
  re-score is exact for a one-contract-equivalent position).
- **Pass rule (tilt).** gain_IS ≥ 0 and gain_HO ≥ 0 and one > 0; ≥ 4/7 years gain ≥ −0.5; drawdown of the tilted
  stream ≤ 1.5 × base in each half; p ≤ .05 ALL and ≤ .10 each half; cousin (4 pt) gain > 0 both halves. **Prior
  ~10 %**: T37.C's two tilts each failed one half; TEST_IDEAS expects n = 0 for most S6 lines — if n ≥ 2 is < 5 % of
  a market's trades the cell is "underpowered by construction" (sign row).
- **Definition slot.** confirmed by the main session on the user's behalf, BY CODE (independent exact-Fraction histogram re-derivation, no vp call), 2026-10-27 (London sample, 10 flagged + 10 unflagged, seed 1, `defsample/`, `definition_review.md`): **20/20 matched**, no "n" on a flagged row, no definition change. The TradingView visual check (TEST_IDEAS step 1) was NOT done. (sample flag = n ≥ 1).
- **Power slot (planted effect).** n-histogram 0 / 1 / 2 / 3+: Asia 836 / 194 / 14 / 0 (n ≥ 2 = 1.34 %), London 881 / 161 / 11 / 0 (1.04 %), NY-c2 1499 / 243 / 29 / 1 (1.69 %), noc2 5584 / 772 / 89 / 5 (1.46 %). **n ≥ 2 < 5 % in every market → "underpowered by construction" → SIGN ROWS ×3**; the 1.5× class is empty in practice, so the tilt is effectively 0.5× (n = 0) vs 1.0× (n ≥ 1, 13-20 % of trades). `tilt_power.py` (200 reps, 300 in-loop shuffles): full-rule detection at δ = 0 / .10 / .20 / .30 R/t = Asia .015 / .135 / .42 / .76 (δ₈₀ .320), London .025 / .095 / .385 / .75 (.305), NY-c2 .025 / .125 / .61 / .95 (.258), noc2 .005 / .47 / .985 / 1.0 (.148); size at δ = 0 (p_ALL ≤ .05) .06 / .07 / .07 / .04. Only a ≥ .26-.32 R/t edge on the confluence trades would be seen.

### L.8 = T47.VP12 — first tap of a prior value level (stage-0 slice)
- **Role.** Entry filter / selector in the source's role (setup B: "first touch this session of a prior VAH/VAL");
  keep-only, so a phantom would flag ~95 % → **stage-0 slice**, no PASS (as T46 C1-s0).
- **Definition.** Keep set K = base trades whose line is within 2 pt of any of {pRTH, pON, pW} × {VAH, VAL} AND no
  earlier bar of the same Globex day (18:00 → S−1) had `low − 2 ≤ level ≤ high + 2` for that level (first tap).
  Measured: n, WR, gross and net R per half / year / side, vs the rest of the market. Cousin: "any touch" (the
  first-tap condition dropped). **Decision rule:** net < 0 in both halves → **DID NOT PASS (stage 0)**; net ≥ 0 in a
  half → "proceed" (a named follow-up: a size tilt on K, pre-registered separately). Power: a slice sees only a
  gross edge ≥ ~.15-.2 R/t; recorded from the count.
- **Cells.** Asia, London, NY-c2 rows + NY-noc2.
- **Count slot.** **Keep set EMPTY in every market** (0 / 0 / 0 / 0). Any-touch cousin: Asia 49 (23 IS / 26 HO), London 38 (15 / 23), NY-c2 92 (49 / 43), noc2 331. Diagnostic (`vp12_diagnostic.json`): the last touch of the level is at S−1 in 29/49 Asia, 28/39 London, 64/94 NY, within 3 bars of S in 46/49, 35/39, 83/94 — the S6 line is the setup candle's far extreme, so the bars just before S always trade within 2 pt of a level that is within 2 pt of the line. **Ruling §7(a).**

### L.9 = T47.VP14 — New York: overnight-profile first tap after 10:00 (stage-0 slice, the RULE 3 NY row)
- **Role.** NY cell (setup I). **Definition.** Keep set = NY-c2 base trades with `setup_dt ≥ 10:00` whose line is
  within 2 pt of pON.{VAH, POC, VAL}, first tap since 09:30 (same touch rule as VP12). Cousin: any touch. Decision
  rule as VP12 (NY needs net > 0 in both halves to "proceed"). Rows: NY-c2, NY-noc2.
- **Count slot.** **Keep set EMPTY** (NY-c2 0, noc2 0); any-touch NY-c2 50, noc2 194. Same structural cause as VP12. Ruling §7(a).

## 3. Families with a known prior sign — coordinated once

1. **P29/P32 London "ICT-vetoed trades are London's better ones."** Any London reverse sign in VP2, VP7, VP8, VP9,
   VP4, VP6 is a report row charged to this family; no lead is booked and no re-test is allocated (the family's one
   pre-registered test on this base, T46 A3-London ACC, did not pass; the next honest step is a reserve test). WO#1
   measures the Jaccard between the VP7-London / VP8-London flagged sets and the T44 rel-q67 / T45 ru20 London sets
   (`research/T44_htf_wick/runs/ENGINE_london_rel_q67_phantoms.csv`, `research/T45_range_used/runs/PH_london_phantoms.csv`,
   join `fill_dt + side`), outcome-free, so a reverse there can be read as "the same stretched-setup signal" or not.
2. **P31 Asia "longs above / shorts below the 18:00 open are the best" (T46.A4 reverse).** VP4, VP6 and VP9 are
   premium/discount or value-side wordings on an intraday anchor; an Asia reverse sign in any of them is charged
   to P31, no lead booked. The VP4-Asia Jaccard ruling is in §2.5; WO#1 also measures VP6-Asia and VP9-Asia vs the
   A4-Asia set (and VP4 vs VP9, for the §2.4 note).
3. **T26 (range premium/discount dead, 2016-26, S3 base).** VP4/VP6 re-open the object with a volume definition on
   S6; a non-pass extends T26 to the volume definition on this base, a pass is "the volume definition differs" and
   needs the reserve.

## 4. Family count, multiple testing, run order

- **Primary verdict cells: 21** = VP2 (3) + VP7 (3) + VP8 (3) + VP9 (3) + VP4 (3) + VP6 (3) + VP1 (3). VP12 / VP14
  are stage-0 slices (no PASS), cousins and report rows are not cells. Expect **~1.0-1.4 false stage-1 passes** by
  chance; stage 2 (null + cousins, both halves) is the defence.
- **Corrections reported beside every p:** (i) per-entry Bonferroni ("strong" vs "weak", §1.8); (ii)
  Holm-Bonferroni over the 21 primary p_ALL values of the battery (reported in the closing summary); (iii) a
  Romano-Wolf step-down over the 18 phantom cells is run only if ≥ 1 cell reaches stage 2 (joint null draws over
  the cells, seed 1). **Anti-churn:** a cousin that beats its primary gets at most one pre-registered re-test as a
  primary, then that family is done for this program.
- **Run order** (scoring one entry at a time; the verdict is written before the next is scored):
  1. VP2 → 2. VP7 → 3. VP8 → 4. VP9 → 5. VP4 → 6. VP6 → 7. VP1 → 8. VP12 + VP14 slices.
  Engine confirmations are batched after the re-scores (six pre-named cells, ~7 min each), plus any cell that
  reaches stage 2 in another market.
- **E-stage (VP10, VP11, VP13)** only after this battery, one at a time, each with its own PREREG section and a
  MINOR version (RULE 1/2). VP15 blocked (tick data). VP5 is a VP4 report row, not a cell (user's scope).

## 5. WO#1 deliverables that fill the slots (see `WO1.md`)

`features.py` (per-setup levels + features + flags, no outcome column read), `flags/` (one CSV per cell / cousin /
report row × market), `features_<MARKET>.csv`, `counts.json`, `agreement.json`, `leak_test.json`,
`line_identity.json`, `definition_sample_<ENTRY>.csv` (reviewed, `matches_idea` filled) + `definition_review.md`,
`power/power_<ENTRY>_<MARKET>.json` (+ `tilt_power.json` for VP1), `overlap.json`, `base_check.json`.

## 6. Tightenings and departures from TEST_IDEAS (stated, with reasons)

1. **R is declared fill-time information** (§1.2) and every R-phrased rule carries a fixed-point cousin that must
   agree; TEST_IDEAS phrased VP2/VP3/VP5 in R without noting that the stop is set at the entry.
2. **Per-setup flag rows** (no per-bar file): the phantom identity makes them sufficient (T46 B2/B4).
3. **VP4 × P31 overlap ruling fixed at Jaccard ≥ 0.5** before any outcome; VP9's opposite-sign relation to VP4 is
   stated so neither can be read as confirming the other.
4. **Sign-row rule at ≥ 50 % flagged** written once (from T46 A4/A5); VP4/VP6 are expected sign rows.
5. **VP2 power fallback** (narrow wording N₀.₅ when ≥ 50 % flagged) is a fixed rule decided from counts.
6. **VP3 is VP2's cousin family** (TEST_IDEAS' own suggestion), VP5 a VP4 report row (user's scope), VP12/VP14
   stage-0 slices (a keep-only rule flags almost everything, so a phantom cell would be meaningless).
7. **VP1 null stratified by year × side** (T34.D4 stratified by year only) because Asia longs/shorts differ in every
   T46 table; a planted-effect check replaces `power_check` for the tilt.
8. **Definition check is by code, on the user's behalf**, recorded as such; the TradingView visual check TEST_IDEAS
   suggested is NOT done (user away) and stays an open item in every verdict's definition status.
9. **Roll calendar treated as known data** in the prefix test (§1.1) — the alternative (re-detecting rolls on a
   truncated stream) would make the month's roll pick depend on later bars.
10. Hidden tool parameters (HVN σ / prominence / edge, VA method) are declared and not probed; a result that would
    depend on them is "approximation-dependent", not a pass.

## 7. Gate record and ruling (2026-10-27, after WO#1, before any outcome)

- **Base:** WO#1 ran at HEAD cc3a91c (v0.48.0); HEAD is now 270e3c9 (v0.49.1, T46 Wave-2 engine options, default
  OFF). The four OFF lists are byte-identical at v0.48.0+cc3a91c (cmp vs T45) and at v0.49.1 (four identity runs by the
  Wave-2 stream), so they remain the Wave-L base; the Asia identity re-run of WO#1 step 0 was cited from those runs,
  not repeated. Last bar 2026-10-01 19:47. Rolls: 18 (the extra 2019-12-15 +26.25 comes from loading Dec-2019; no
  window starts before 2019-12-29 18:00 → no effect). No roll jump detected 2020-03 → 2022-06 (near-zero carry; the
  stitched series is effectively continuous there — harmless, as KNOWLEDGE_BASE §8 says).
- **Checks:** line identity 0 mismatches × 4 lists; flag/feature agreement 124 files, 326,014 checks, 0 mismatches
  (re-checked independently by the coordinating session); prefix/leak test 400 points × both allocations, 41,450
  value checks, 0 mismatches, window-end violations 0; independent exact-Fraction re-derivation 140 trades × 16
  levels + VWAP: all to the tick except one pON VAH/VAL (ruling (b)); VWAP max |diff| 4e-11.
- **Definition gate:** every primary entry 20/20, by code, on the user's behalf; the TradingView visual check was not
  done and is recorded as open in every verdict.
- **Power ruling.** By the 27R yardstick EVERY Wave-L cell is underpowered (full-rule MDE G 50.8-59.2R; NY never
  reaches 80 % under its ON > 0 clause). Wave L proceeds **as a screen**: scoring order and rules unchanged; a cell
  meeting stage 1 + stage 2 + cousins is a PASS regardless of the label; every non-pass states "uninformative below
  a gap of X R/t (~Y WR pts, ≈ Z R)". **Sign rows (≥ 50 % flagged):** VP7 × 3, VP6 × 3, VP4-Asia, and VP1 × 3
  (underpowered by construction, n ≥ 2 < 5 %). **Verdict cells remaining:** VP2 × 3, VP8 × 3, VP9 × 3, VP4-London,
  VP4-NY = 11 cells (+ 10 sign rows); expected false stage-1 passes ≈ 0.6-0.7 among the cells. VP2's N₀.₅ fallback is
  not triggered.
- **Ruling (a) — VP12 / VP14: UNJUDGEABLE on S6 (empty by construction).** The "first tap" condition cannot hold at
  S6's line: the line is the setup candle's far extreme and the bars immediately before S trade within 2 pt of every
  level that is within 2 pt of the line (last touch at S−1 in 59-68 % of any-touch trades, within 3 bars in ~90 %).
  The definition is not widened. The pre-named any-touch cousin (Asia 49, London 38, NY-c2 92 trades) is scored at
  the end of the battery as a **descriptive report row only** (no "proceed" can be earned by a cousin; analytic gap
  .27-.41 R/t — a sign at best). A first-tap wording would need a different entry object (the level, not S6's line)
  — an E-stage idea (VP13 territory), not a Wave-L cell.
- **Ruling (b) — VA tie-break float defect in `src/volume_profile.py`:** `value_area` grows one side on an exact
  volume tie because `np.cumsum` noise breaks the tie (and the POC tie-to-middle rule is exposed the same way).
  Whole-base impact: 26 rows of pON VAH/VAL (Asia 2, London 5, NY-c2 1, noc2 18), VP8_o counts on 9 rows, **no primary
  flag changes**, one cousin flag (VP2_a, noc2 report list). Ruling: **proceed on the files as built**; the exact-tie
  re-derivation is the reference and the affected rows are listed in `tie_impact.json`; the entry verdicts that use
  pON levels (VP8_o cousin, VP2_a cousin, VP1/VP12 levels) say "to the tool's tie-break". `src` is NOT edited during
  the battery (a tool change mid-battery would re-define cousins already pre-registered); a fix (exact-rational or
  rounded-tie comparison in `value_area`, + a tie test) is a separate commit after Wave L, with the 26 rows as its
  regression check.
- **Ruling (c) — VP4-Asia is "P31 restated"** (Jaccard .5945 ≥ .5; 412 of 563 VP4-Asia flags are A4-Asia flags vs 292
  expected). Its Asia row is a P31-family report row, scored but carrying no independent verdict; the same reading
  applies to VP6-Asia (J .660). VP9-Asia is independent of P31 (J .053, below chance). VP4 vs VP9 disjoint everywhere,
  as pre-registered. VP7-London overlaps the T45 ru20 set above chance (J .337, 243 vs 201) — a VP7-London reverse
  sign would be the P29 big-move signal in profile-shape clothing.
- **Nothing in §2 changed** after the slots were filled; VP5 remains a VP4 report row; the run order of §4 stands.
