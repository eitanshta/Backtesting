# T48 — backlog leftovers B27 / B29 / B33: pre-registration

Written 2026-10-27 by the Fable work manager, BEFORE any flagged-trade outcome is computed. Scope = the three
untested TESTABLE-NOW items of `research/BACKLOG_RESEARCH.md` (B27 drift side filter, B29 London opex-week shorts,
B33 floor-relative stop cap). B34 is out of scope (waits on B24 confirmation data). Protocol:
`.claude/skills/optimize-research/SKILL.md`. Roles: Fable manages (this file, work orders, verdicts); the main
session executes and returns RAW numbers; the user receives a plain-language report per test.

Slots marked **[WO#1]** are filled from the WO#1 return before the first outcome is scored (definition confirmation,
power statement; §7 holds the gate record and ruling). Nothing in §2 may change after a slot is filled, except by a
new numbered entry. Every origin number below was measured on THIS base (S6 cells, v0.47.0) over THIS window, so no
re-derivation of the base is needed — WO#1 verifies that the T37 OFF lists and the T45 OFF lists are the same trades
and that HEAD (v0.53.0, with the T47 options at their OFF defaults) still reproduces one cell byte-for-byte.

---

## 0. Base, yardstick, what is unseen

- **Base.** S6 per-market cells, trade lists `research/T45_range_used/runs/OFF_{asia,london,ny_c2}.csv` (stamp
  `v0.47.0+8d45338`, clean): Asia 1,044t +72.3R (IS +32.8 / HO +39.4), London 1,053t +51.4R (+25.9 / +25.5), NY-c2
  1,772t −38.4R (−24.6 / −13.8). Configs `config/t31_asia.yaml`, `t31_london.yaml`, `t31_ny_c2.yaml` (verdict row for
  NY). Columns of the lists: `fill_dt, exit_dt, side, market, entry, stop, tp, r, rr, outcome, exit_kind, bars_held,
  vol24, setup_dt, net_rr`; `r` is the trade's final R (swing stop resolved at the touch), `vol24` is the engine's
  value at the fill bar (`sim_engine` fill record).
- **Window.** Bars 2020-01-01 → 2026-10-01 (RULE 4); IS = fill < 2023-06-01 ≤ HO; `same_bar_tp: defer`, NQ costs;
  three market rows always (RULE 3); **bars ≥ 2026-10-02 are never loaded** (fresh reserve). Look-back inputs
  (daily closes from 2019-12-01 for the drift warm-up; the opex calendar) may be read for the first days of 2020.
- **Stage of every entry = re-score (phantom identity).** All three rules are vetoes delivered through the engine's
  existing `filter_action: phantom` + `ext_flags_file` (v0.47.0): the flagged setup is installed, holds the slot,
  sends no order; the booked sequence equals the base; **G = −Σ net R of the flagged base trades**, ON = base + G.
  No engine change, no version bump in this battery (B33's engine option is conditional, §2.3). The only "config
  key" is the flag file. Phantom is the deployable form of a veto (rule of 2026-10-05; skip-form substitutes lose).
- **Scorer.** `research/T46_ttrades_playbook/wave1/score.py` unchanged (validated in T46: T45 reproduction exact,
  planted −0.30 R/t found 100 % stage 1 / 72 % stage 2). Null = **side-stratified trade-matched** (`--null strat`:
  per half × side, the same flagged count drawn from that stratum's base trades, 2,000 draws, seed 1). Side
  stratification matters here: B27's flag is correlated with side by construction (in a rising 20-day window
  "against" = short), and B29 flags shorts only — the null must ask "worse than random trades of the SAME side".
- **What is unseen until the gates are recorded.** Every WO#1 artefact (features, flag files, counts, definition
  samples, power checks, overlaps) is built from `setup_dt / fill_dt / side / market / r / vol24` and bars only.
  `power_check` reads the base net-R distribution and the flagged COUNT — never a flagged trade's outcome. The
  manager read `r` and `vol24` of the base lists on 2026-10-27 to fix B33's cap floor (§2.3, counts only, no
  outcome column). Scoring is WO#2+, one entry at a time in the order of §4.

## 1. Shared protocol (every entry unless its section says otherwise)

1. **Flag file** per cell: `start_et,end_et,side,label`, half-open, naive ET, matched on the **setup-candle label**
   (`src/ext_flags.py`). A per-trade feature becomes one row per flagged base setup: `[S, S+1min)` with the trade's
   own side. A calendar flag (B29) is the interval itself. One file per (entry, cousin / report, market).
2. **Flag/feature agreement**: for every base trade and every file, `ExtFlags.match(side, setup_dt)` equals the
   features column (0 mismatches) — adapt `wave1/check_agree.py`.
3. **Stage 1** (score.py, per judged market): G_IS ≥ −3 and G_HO ≥ −3 and one > 0; ≥ 4/7 years with G_year ≥ −0.5;
   kept gross R/t > 0; ≥ 20 flagged in each half. **New York**: additionally ON > 0 in both halves. **Stage 2**: p ≤ .05
   ALL and ≤ .10 in IS and in HO (p = (k+1)/(D+1)); **cousin** G > 0 in both halves. PASS = stage 1 + stage 2 + cousin.
   Report rows and non-judged markets are scored in the same order (they are free) but are never verdicts.
4. **Diagnostics reported with every verdict** (not gates): flagged vs kept R/t and WR, long/short split, gain by
   period IS | 2023-H2 | 2024 | 2025 | 2026 (≥ 80 % from 2025-26 → "forward-only"), top-5 % share of G, dd per half
   ON vs OFF, the post-hoc reverse p (named as post hoc).
5. **Power label** (from `scripts/power_check.py`, full-rule MDE G, yardstick = the largest effect seen on this base,
   T37.B +27R): ≤ 27R adequately powered; 27-54R "underpowered — a non-pass is uninformative", still run; > 54R or not
   reached → "sign row" (run, reported as a sign only).
6. **Definition check by code.** The user is asleep and the TradingView visual check is not available: the main
   session marks each definition sample on the user's behalf, by code (independent re-derivation of the feature for
   the 20 sampled trades), and every verdict carries the line "checked by the main session on the user's behalf, by
   code, <date>; the visual check was NOT done". A "n" on a flagged row is a definition bug → fix → new sample.
7. **Reserve.** Any stage-2 PASS is a research lead, **not** an adopt-candidate: all three ideas were seen on these
   same trades before this pre-registration (§3), so a pass here is confirmed only by the fresh reserve (bars ≥
   2026-10-02; thresholds per entry) — one sign look, pre-registered now, run only on the user's go.
8. **Verdict wording** (mandatory): `T48.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6,
   window W: <numbers>. MDE … Definition status … Role … Not tried … Next …` + one plain sentence. Never "dead" /
   "closed".

---

## 2. Entries

### 2.1 = T48.1 (B27) — phantom veto of trades AGAINST the NQ 20-day drift, London + New York

- **Hypothesis.** A setup whose side opposes the 20-day drift of NQ (long after a 20-day fall, short after a 20-day
  rise) earns less than a same-side setup with the drift; not taking it (phantom) raises net R in London and makes
  New York net-positive in both halves.
- **Origin.** T37.C4P (`research/T37/C_tilts/`): size 1.5× with / 0.5× against the 20-day drift as an exact re-score.
  London primary: stage 1 PASS (+6.1 / +20.0 normalised), stage 2 DID NOT PASS (block-shuffle p .041 / **.257** IS /
  .040; BOCPD cousin IS −1.5). **NY post-hoc report row**: +18.4 / +33.1 normalised, p .010 / .104 / .014, BOCPD
  cousin +24.0 / +13.2, NY still −6.1 in IS at that tilt. Same base (S6 cells), same window, same trade lists.
  BACKLOG B27: "a POST-HOC lead → exactly one pre-registered test, charged to the family".
- **Role.** Selection (which side to trade given the regime). The source (brainstorm idea 4) frames it as a size tilt;
  T37 tested the tilt. Here the **veto form** is tested because (i) the deployable form of any filter is the phantom
  (2026-10-05 rule), (ii) the NY rule (net-positive in both halves) can only be met by removing the against trades
  entirely — the 1.5/0.5 tilt left NY at −6.1 IS, (iii) the exact side-stratified null exists for it. The verdict
  covers the veto; the tilt is a declared report row only.
- **Which rule changes.** None of S6's rules; a flag file. Deployable path: `ext_flags_file` written nightly from
  the 15:59 close (the same lag paper_sim reads for T37.B's VIX flags).
- **Definition (causal).** Daily NQ close = close of the 15:59 ET bar of trading day D (stitched `NQ_1m_10yr.csv` +
  `NQ_1m_oos.csv`, as T37; no roll adjustment — declared). `r20_D = ln(close_D) − ln(close_{D−20 trading days})`.
  Session date of a trade `sd = date(setup_dt + 6h)`; the trade uses the latest D < sd (Asia: that evening's close,
  known before 18:00; London and NY: the previous trading day's close). **Flag = against: (long and r20 < 0) or (short
  and r20 > 0).** r20 == 0 or missing → neutral, not flagged. Evaluated at the setup-candle time (engine convention).
  Interpretation choices and alternatives not taken: 15:59 close (not the 17:00 Globex settle, not the 16:00 bar);
  20 trading days (not calendar days); log return of the close (not the 20-day SMA distance of T38 — that idea
  phantoms by distance from the SMA and was 0/162 on this base; the drift is the SIGN of the 20-day change);
  sign only, no magnitude threshold (a dead band is a second parameter; not taken); D < sd (not an intraday
  reading); both sides judged symmetrically (a one-sided veto, e.g. only against-shorts, is a report row).
  Trader questions: none directly — the trader's model reads HTF structure, not a 20-day drift (BACKLOG "tiebreak
  by prevailing trend" is the closest, undefined); **the definition is the brainstorm's, not the trader's**.
- **Free parameter.** The window, **20 trading days**, fixed (inherited from T37.C4P). **Cousin: 10 trading days**
  (`r10`, same rule). Report rows (declared now, never verdicts): the T37 tilt 1.5/0.5 normalised on each market
  (must reproduce T37's numbers — a data check); against-shorts only; against-longs only; Asia row of the primary;
  `|r20| < 0.01` count (sign-fragile trades).
- **Stage / markets.** Re-score (phantom identity). **Judged: LONDON and NEW YORK (c2).** Asia: report row (C4P on
  Asia was −5.1 / −5.1 in T37; declared so the three rows exist).
- **Pass rule.** §1.3 (NY with the ON > 0 clause) + cousin r10 G > 0 both halves. Anti-churn: this is the drift
  family's one re-test; if it does not pass, no further drift wordings (10d / 40d, 1.25×, BOCPD, dead band, one-sided)
  in this program.
- **Honest prior.** NY: **weak-moderate** — the post-hoc tilt was the strongest T37 positive, the cousin agreed, but
  IS was the weak half (p .104), the veto removes about half of NY's trades, and these are the very trades the lead
  was read from (stage 1 is largely pre-determined; the new evidence is the side-stratified null and the r10 cousin).
  London: **low** — the tilt failed in-sample (p .257), its gain was HO-carried (the London holdout-only shape, seventh
  member of that family). Expected shape: NY passes stage 1, IS null decides.
- **Power statement [WO#1].** per market × ALL/IS/HO: n, k, noise SD(G), analytic MDE (G / gap R/t / WR pts),
  shift-0 rate, full-rule MDE, label (§1.5).
- **Definition sample.** `features_drift_<M>.csv` (setup_dt, fill_dt, side, market, sd, D, close_D, close_D20, r20,
  r10, against20, against10); `scripts/definition_sample.py --flag-col against20 --value-col r20 --n 10 --seed 1`
  on the NY list (and London); note pre-filled with side, D, close_D, close_{D−20}; by-code check = an independent
  plain loop over the 15:59 bars for the 20 rows (D < sd, D's bar earlier than setup_dt, the sign) + 100 % agreement
  with T37's `pertrade/C4P*.csv` `size_raw` column (0.5 ⇔ against; read ONLY setup_dt, side, size_raw of that file).
- **Reserve look (pre-registered, not run).** NY-c2 and London reserve trades ≥ 2026-10-02 with ≥ 100 flagged NY
  trades (≈ 0.75 yr) or ≥ 60 flagged London trades: sign of G in each market vs the same side-stratified null.
- **Definition status.** guessed (brainstorm definition, no trader question) — **[WO#1]** sample k/20.

### 2.2 = T48.2 (B29) — phantom veto of London SHORTS in the monthly options-expiration week

- **Hypothesis.** During the week of the monthly index-options expiration (dealer gamma pinning, short-vol flows)
  London short setups lose; vetoing them (phantom) raises London net R in both halves.
- **Origin.** T37.D pooled event calendar (`research/T37/D_events/`): the pooled flag DID NOT PASS; the post-hoc
  component **London opex-week shorts 124t −9.1R (IS −5.0 / HO −4.1), phantom-null p .062 / .081 / .195** was the one
  component with the same sign in both halves. Same base, same window, same trade lists (T37.D OFF London = 1053t
  +51.4). BACKLOG B29: "one pre-registered test; reserve for confirmation". NY-noC2 opex shorts INVERTED in T37
  (IS +30.6 / HO −7.3) — the effect, if any, is not market-general.
- **Role.** Entry filter (veto), the source's own role (brainstorm idea 8: "opex-week shorts veto").
- **Definition (causal, calendar-only, live-safe).** Monthly expiration day = the **3rd Friday of each calendar
  month** (if it is an exchange holiday the expiration moves to Thursday, but the week window is unchanged — not an
  interpretation that matters). **Opex week = [Sunday 18:00 ET before that Friday, that Friday 18:00 ET)**, half-open.
  **Flag = London cell setups with side short whose setup-candle time falls in the window** (the engine's setup-time
  convention; T37.D's primary). The flag file = the `opex_short` rows of `research/T37/D_events/flags/pooled.csv`,
  regenerated independently from calendar arithmetic and asserted identical (81 intervals 2020-01 → 2026-09; the last
  one's end clipped at 2026-10-02 as T37 did).
  Interpretation choices and alternatives not taken: monthly (not weekly Friday expiries, not quarterly-only); the
  whole week (not the expiration day only, not the week AFTER — the "post-opex unwind" week; not Wed-Fri); shorts
  only (the brainstorm's wording; both sides = report row); setup-time match (fill-time = T37.D's cousin, degenerate
  for a whole-week flag); London cell only as the verdict (Asia and NY-c2 = report rows).
  Trader questions: none (calendar idea, not the trader's model) — **the definition is the brainstorm's**.
- **Free parameter.** None (the calendar fixes everything). **Cousin: the NON-quarterly opex weeks** (Jan, Feb, Apr,
  May, Jul, Aug, Oct, Nov). Reason fixed now: the quarterly expiration (Mar/Jun/Sep/Dec) is also the NQ futures
  expiration — the stitched bars carry the roll jump in that week and the T37 daily features were not roll-adjusted —
  so if the sign lives only in the quarterly weeks it may be a roll artefact. Report rows: quarterly-only shorts;
  opex-week London LONGS (mechanism check: a pinning story should not hurt longs the same way; if longs are equally
  bad the effect is "opex week is bad", a different idea); Asia and NY-c2 opex shorts.
- **Stage / markets.** Re-score (phantom identity). **Judged: LONDON.** Asia, NY-c2: report rows.
- **Pass rule.** §1.3 + cousin (non-quarterly) G > 0 in both halves. Anti-churn: the event family's one stand-alone
  re-test; a non-pass ends the opex wordings (day-only, post-opex week, both sides, NY window) in this program.
- **Honest prior.** **Weak.** The same 124 trades gave p .062 / .081 / .195 in T37 with the same stratified null;
  this pre-registration adds the fixed definition, the cousin and the MDE — on this data it will most likely read
  DID NOT PASS by the HO clause. The value of running it now is the registered definition and flag file for the
  reserve (and for the forward log), at the cost of one cheap score.
- **Power statement [WO#1].** Expected k ≈ 124 (≈ 62 / 62): T46 calibration at this count was full-rule MDE ≈ 35-37R
  (≈ .33-.36 R/t) → expected label "underpowered — a non-pass is uninformative". Filled from power_check.
- **Definition sample.** `features_opex_LONDON.csv` (setup_dt, fill_dt, side, market, opex_friday, week_start,
  week_end, days_to_opex, in_opex_week, opex_short, quarterly); `definition_sample.py --flag-col opex_short
  --value-col days_to_opex`; by-code check = recompute the 3rd Friday and the window for the 20 rows with plain
  `datetime` arithmetic (no reuse of `build_calendar.py`).
- **Reserve look (pre-registered, not run).** London reserve shorts ≥ 2026-10-02 in opex weeks, ≥ 20 flagged
  (≈ 1.1 yr at ~18 / yr): sign of G vs the shorts-stratified null.
- **Definition status.** guessed (brainstorm; calendar mechanical) — **[WO#1]** sample k/20.

### 2.3 = T48.3 (B33) — floor-relative stop cap: phantom when R > max(18, 2.0 × vol24) at the fill

- **Hypothesis.** A swing stop that is wide relative to recent volatility marks a setup with ~zero edge; a cap that
  does NOT double as a quiet-night vol gate (the T37.A trap) removes losers and raises net R per market.
- **Origin.** T37.A (`research/T37/A_stopcap/`): `max_r_vol_mult` 2.0 (cousins 1.75 / 2.5), skip and phantom, at the
  ARM step (provisional swing R vs vol24 at the breakout bar): DID NOT PASS in every market, arm and k; the removed
  trades were net POSITIVE (+5.9R Asia / +9.0R London at 2.0); drawdown halved. Trap named there: when 2 × vol24 < 12
  every setup fails both the 12-pt floor and the cap (109/340 Asia, 227/562 London phantoms) — the lead was "a
  floor-relative cap max(12, k × vol24)". Same base, same window.
- **Manager's finding before any outcome (counts only, 2026-10-27).** As written the lead is vacuous: every base trade
  has R ≥ 12 (the floor), so `R > max(12, 2·vol24)` differs from the plain `R > 2·vol24` only for trades with R ≤ 12
  exactly — Asia 317 vs 332 flagged, London 538 vs 547, NY 1,321 vs 1,345. On quiet nights (2·vol24 < 12) a 12-pt cap
  floor still caps every trade. **To separate "wide stop" from "quiet night" the cap floor must sit ABOVE the entry
  floor.** Re-derived definition: **cap = max(18, 2.0 × vol24)** — on a quiet night only stops wider than 1.5 × the
  floor (= 3 × vol24 or more) are capped; on an ordinary night the cap is T37.A's 2 × vol24. Outcome-free counts at
  the fill (r > cap): Asia 170 (IS 49 / HO 121; 99 longs), London 297 (132 / 165; 156 longs), NY-c2 870 (410 / 460).
- **Role.** Entry filter (veto) — the source's own role (brainstorm idea 1); also a risk tool (T37.A's drawdown halving
  is recorded as a report, not a gate).
- **Definition (causal).** At the fill bar of a base trade: `R` = the trade's final R (swing stop resolved at the
  touch, `r` column) and `vol24` = the engine's mean 1m true range over the last 1,440 bars at the fill bar (`vol24`
  column, ≥ 200 samples, else 0 → the cap stands down). **Flag = R > max(18, 2.0 × vol24).** Both quantities are known
  at the fill, before the entry order is live-filled → causal; deployable as a decline-at-fill (phantom) rule.
  Interpretation choices and alternatives not taken: **fill-time** (T37.A used the ARM-time provisional R and vol24;
  the fill-time form was T37.A's first "not tried" item; the two sets overlap heavily — WO#1 reports the Jaccard vs
  T37.A's `PH_k200_*_ph.csv` phantom sets); `vol24` (24h incl. RTH; the session-only `tr120` / previous-day range are
  not taken); k = 2.0 inherited (1.75 / 2.5 showed a monotone London, non-monotone Asia response in T37.A; not
  re-swept); the cap floor in POINTS (not in R of the floor); strict `>`; the floor 18 = 1.5 × `min_r_pts`.
  Trader question: the trader decides the stop at the entry from the swing (Q13 is the tick offset); whether they
  ever decline a setup for a wide stop is unasked — **guessed**.
- **Can it be an exact phantom flag file? Yes.** The flag marks the base trade's own setup `[S, S+1min)` + side; the
  engine installs it as a phantom, the sequence is unchanged, G = −Σ flagged net R. No engine option is needed for the
  verdict. **Engine option (conditional, not built now):** only if the flag form passes stage 1 in any market, build
  `max_r_vol_floor` (cap = max(max_r_vol_floor, max_r_vol_mult × vol24), checked at the FILL in `entry_stop` with
  `filter_action phantom`; default 0 = off; read in `backtest_sim` AND `paper_sim` (RULE 2); MINOR version; S6
  identity at the default) as the in-engine confirmation and the deployable form. That build is its own work order.
- **Free parameter.** The cap floor, **18 pt**, fixed now. **Cousin: cap floor 24 pt** (= 2 × the entry floor;
  counts Asia 94 (16 / 78), London 157 (55 / 102), NY 560 (244 / 316) — the Asia cousin has < 20 IS flagged, so it is
  a sign check only there). Report rows: cap floor 12 (≈ T37.A's fill-time wording); the **difference set** (flagged
  at 12, not at 18 = the quiet-night narrow-stop trades the lead said were wrongly removed — the lead's mechanism is
  "these were good trades"); long/short split; the R-bucket table (R/vol24 in 0.5 steps) for shape.
- **Stage / markets.** Re-score (phantom identity). **Judged: ASIA, LONDON, NEW YORK (c2)** (NY with the ON > 0 rule).
- **Pass rule.** §1.3 + cousin (floor 24) G > 0 in both halves (sign only in Asia). Anti-churn: the stop-cap family's
  one re-test; a non-pass ends the cap wordings (touch-time R, tr120 / pdr, size reducer) in this program.
- **Honest prior.** **Low.** T37.A's removed set (a superset of this one, at the arm) was net positive in Asia and
  London; this subset is wider-stop still. The IS half is thin (Asia 49, London 132 flagged) because the wide-R trades
  cluster in the 2023-26 high-vol regime → expected label underpowered. It is run because the lead was named in
  T37.A's own verdict and the cost is one score; the dd report is useful for the risk-budget view either way.
- **Power statement [WO#1].** As §1.5.
- **Definition sample.** `features_cap_<M>.csv` (setup_dt, fill_dt, side, market, r, vol24, cap18, cap24, ratio =
  r/vol24, flag18, flag24, flag12); `definition_sample.py --flag-col flag18 --value-col r` on London (Asia too);
  note pre-filled with vol24, cap, ratio; by-code check = recompute vol24 at the fill bar for the 20 rows with an
  independent loop over the raw bars (TR with previous close, mean of the 1,440 bars ending at the fill bar or at the
  bar before — record which one matches the csv to ±0.01; that is documentation of the engine's window, not a
  definition change) and confirm the flag.
- **Reserve look (pre-registered, not run).** ≥ 30 flagged trades per market in the reserve: sign of G.
- **Definition status.** guessed (trader not asked) — **[WO#1]** sample k/20.

---

## 3. Families, charges, multiple testing

| entry | family (looks before this one) | this look | verdict cells | cousin cells |
|---|---|---|---|---|
| T48.1 B27 | T37.C4P: London primary (1), NY post-hoc row (1), BOCPD cousin | 1 pre-registered veto, London + NY | 2 | 2 (+ Asia report) |
| T48.2 B29 | T37.D: pooled primary ×3 markets, Arm B, fill cousin, component look | 1 stand-alone veto, London | 1 | 1 (+ Asia, NY report) |
| T48.3 B33 | T37.A: k 2.0 ×2 arms ×3 markets, cousins 1.75 / 2.5 | 1 fill-time floor-relative cap | 3 | 3 |

Battery count: **6 verdict cells, 6 cousin cells**; chance expectation ≈ 0.3-0.4 false stage-1 passes. Every entry
is the one anti-churn re-test of its family: a non-pass is "did not pass on this base" and ends that family's
wordings in this program (listed under "not tried" in the verdict, never "closed"). A stage-2 pass is a research
lead for the reserve (§1.7), not an adopt-candidate, because each idea was read from these trades before.

## 4. Run order (one work order at a time)

1. **WO#1** — base check, features, flag files, agreement, definition samples (by code), power statements, overlaps.
   **No outcomes.** The gate record (§7) is written from its return.
2. **WO#2** — score T48.1 (B27): London and NY verdict rows, Asia report, cousin r10, report rows. Verdicts written.
3. **WO#3** — score T48.3 (B33): three verdict rows, cousin 24, report rows (12, difference set, buckets).
4. **WO#4** — score T48.2 (B29): London verdict row, cousin non-quarterly, report rows.
5. Closing summary → `VERDICTS.md`, BACKLOG ledger line, POSITIVES entries if any sign row warrants one, START_HERE §0.
   Conditional WO: the B33 engine option (§2.3) only on a stage-1 pass.

## 5. WO#1 deliverables that fill the slots (see `WO1.md`)

Per entry: counts per market × half × side; agreement 0 mismatches; definition sample k/20 with the by-code line;
power table per judged market × ALL/IS/HO with the §1.5 label; T37 cross-checks (B27 size_raw agreement 100 %; B29
flag rows identical to `pooled.csv` opex_short; B33 Jaccard vs T37.A phantoms); base identity at HEAD.

## 6. Proposed Wave 2 (NOT started; from BACKLOG §T47 "Still open") — one-line priors

- **Broken-level retest (setup C):** entry at a prior VAH/VAL after it broke, on the first retest — low; T47's
  first-tap level entry (E.4) lost in every market, and the retest is its second touch.
- **Stacked-level A-rank fade (A):** fade only where ≥ 2 prior levels coincide — low; VP1 confluence weights showed no
  monotone R in Wave L.
- **Value-migration retest (H):** trade the retest of the migrating value edge — low-moderate; untested shape, but
  every value-edge object so far was a distance effect.
- **POC range fade (F):** fade the dev range edge back to POC — low; VP13 standalone balance fade lost.
- **Runner-to-node with a second slot:** blocked on X13 (second position slot build); moderate as a mechanism (T37.F
  showed the runner adds R on kept trades) — build decision first.
- **Moving POC target:** low; node targets were distance effects (random target as good).
- **"Reason dies" exit (flatten when the setup's level is reclaimed):** low-moderate; a structural bail-out failed on
  S3/S6 before, but this wording was never run in the engine.
- **Prior-week levels / 16:00 anchor for the profile:** low; every anchor in Wave L reproduced P31/P29, not a new sign.
- **TradingView visual check of the T47 definitions:** needs the user awake; no prior, a definition-status upgrade.
Recommended order if the user wants a Wave 2: "reason dies" exit (engine, P2-X), value-migration retest, then the
second-slot build decision.

## 7. Gate record and ruling (filled 2026-10-27 from the WO#1 return, commit 3c4ee1c, before any outcome)

**Base.** HEAD 1587e77, `src/scripts/config` clean, v0.53.0. NY-c2 identity re-run `v0.53.0+1587e77` (no `-dirty`):
1,772 trades, byte-identical to `OFF_ny_c2.csv`, last bar 2026-10-01 19:47. T37 C_tilts and A_stopcap OFF lists vs the
T45 lists: 0 differing rows in all 6 pairs — the origin numbers and this battery are on the same trades.

**Definition gates.** Samples 20/20 by code on the user's behalf (2026-10-27; TradingView NOT done) for B27 NY, B27
London, B29 London, B33 London, B33 Asia; no definition bug, nothing regenerated (`definition_review.md`). Cross-checks:
B27 `against20` ⇔ T37 `size_raw` 0.5 on 100 % of trades in all three markets; B29 flag rows identical to
`pooled.csv` opex_short (81 rows); B33 `flag12` vs T37.A arm-time phantoms Jaccard .93 / .95 / .96 (Asia / London /
NY) — the fill-time wording tracks the arm-time one; `flag18` Jaccard .50 / .53 / .64 (it is a proper subset, as
designed). ExtFlags agreement 36 files, 0 mismatches. Documentation finding: the csv `vol24` is the mean of the
1,440 true ranges ending AT the fill bar (variant A 20/20).

**Correction to §2.3** (no effect on the test): "every base trade has R ≥ 12" is false — the floor is enforced at
the ARM on the provisional stop and the final swing stop resolved at the touch is not re-checked, so r < 12 on 10 /
20 / 27 base trades (Asia / London / NY; min 5.25 / 5.0 / 4.5) and r == 12 on 51 / 33 / 31. The vacuity argument
stands (cap12 vs plain cap differ only on those trades); cap18 and cap24 counts are unaffected and matched the
manager's expected counts exactly (9 / 9).

**Counts (k IS / HO).** B27 against20: London 241 / 283, NY 414 / 439, Asia 158 / 330. B29 opex_short London 58 / 66
(124). B33 cap18: Asia 49 / 121, London 132 / 165, NY 410 / 460; cap24 Asia 16 / 78 (IS < 20).

**Power (full-rule MDE G, `results/power_table.md`; pooled null, so it is a floor — the side-stratified null is at
least as tight).**

| cell | noise SD(G) ALL | analytic gap R/t ALL | full-rule MDE | label (§1.5) |
|---|---|---|---|---|
| B27 London (judged) | 16.0 | .151 | .229 R/t ≈ 60R | **sign row** |
| B27 NY (judged) | 21.0 | .118 | not reached | **sign row** (see note) |
| B27 Asia (report) | 15.7 | .150 | 57.8R | sign row |
| B27 r10 cousin London / NY | 16.0 / 21.0 | .151 / .118 | 57.8R / n.r. | sign rows |
| B29 London (judged) | 10.3 | .234 | .341 R/t ≈ 37R | **underpowered — non-pass uninformative** |
| B29 non-q cousin London | 8.5 | .285 | 31.3R | underpowered |
| B33 cap18 Asia (judged) | 11.6 | .203 | .330 R/t ≈ 47R | **underpowered** |
| B33 cap18 London (judged) | 14.4 | .168 | .244 R/t ≈ 52R | **underpowered** |
| B33 cap18 NY (judged) | 21.0 | .118 | not reached | **sign row** |
| B33 cap24 cousins | — | — | Asia n.r. (IS k 16), London 44.2R, NY n.r. | Asia sign-only; London underpowered; NY sign |

Note on New York: every NY cell's full-rule MDE is "not reached" even with the ON > 0 clause removed. The reason is
the planting design, not the market: `power_check` plants the effect on the flagged trades and leaves the KEPT set
at its random-draw value, so the NY clauses that are about the kept set (ON > 0 in both halves, kept gross > 0) stay
at the base's negative values whatever is planted — the design cannot measure NY power. The NY verdict rule itself
is unchanged (stage 1 incl. ON > 0 both halves, on real data).

**Ruling.** The battery runs as pre-registered. Verdict cells: B27 London + NY, B29 London, B33 Asia + London + NY.
Every cell is below adequate power for any effect of the size seen on this base (27R): B27 and the NY cells are
**sign rows** (a non-pass says nothing; only a stage-2 PASS with the cousin counts, and then as a reserve lead), B29
and B33 Asia / London are **underpowered** (a non-pass is "uninformative below the MDE"). The pooled-null power table
is a floor for the side-stratified scorer — stated in each verdict. Deviations recorded, none material: the B29
Asia / NY power runs used the London calendar file (the flag is the calendar; fine), the PH_k200 `phantom` column
(a reason label) was read for membership, extra outcome-free artefacts were written. No outcome was read.
