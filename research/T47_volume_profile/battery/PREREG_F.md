# T47 Wave F — pre-registration (the leftovers of Waves L and E, one at a time)

Written 2026-10-27 by the Fable work manager after the Wave E closing summary (`VERDICTS.md`), before any Wave-F run.
HEAD a161404, engine v0.53.0 (T48's options included, default OFF). Shared protocol: `PREREG.md` §0-§1 (base = the S6
per-market cells / T45 OFF lists, window 2020-01 → 2026-10-01, reserve never loaded, definition check BY CODE on the
user's behalf with the TradingView visual check recorded as not done, verdict wording), `PREREG_E.md` §E.0 (in-engine
profiles from the engine's own bars, fill-time causality, P2-X for exits, rulings 1-4 incl. the mechanics gate:
marketable check, 20-fill exact re-derivation, OFF identities; exit-kind counts banned from gate orders). Excluded by
the user's standing instruction: fresh-reserve looks and the second-slot build (X13). Scope: **F.1 → F.2/F.3 → F.4**,
the verdict of each written before the next is run.

## F.0 Order, priors, versions

| entry | idea (source) | role | stage | prior | version |
|---|---|---|---|---|---|
| **F.1** | "exit early when the reason dies": price reclaims the developing POC against the trade [V13 05:36] | exit (early exit) | engine, P2-X | low-moderate (never run in this wording; T31's structural bail-outs and time-stops failed; S6's 1R hold is short, median ~20 bars) | v0.54.0 |
| **F.2** | value-migration retest (setup H) [V22 03:04-06:09, V24 03:04-05:37, V25 03:34-06:07] | selection (S6 overlay, keep-only) | L: count + slice on the S6 lists, no build | low-moderate on the source's weight, low on the count (a keep-only object on S6's 1m lines was empty for VP12) | none |
| **F.3** | broken level → retest from the other side (setup C) [V4 04:37-06:11, V13 02:32-04:34, V17 01:31-04:03] | selection (S6 overlay, keep-only) | L: count + slice, same order as F.2 | low (E.4's "other side already touched → flat" is the only hint) | none |
| **F.4** | POC range fade: fade the dev VAH / VAL repeatedly until the first loss (setup F) [V23 03:35-06:36] | new family variant | engine report run on the E.2 family (`vp_bal_stop_after_loss`) | low (E.2 −39R; this only caps the losers per night) | v0.55.0 |

Not in Wave F (low, and variants of entries already judged): a target that follows the developing POC, prior-week
levels (beyond `recent`), the 16:00 "CVP" anchor, the stacked-level fade (setup A — needs its own count check on a
level-entry family that just failed), runner-to-node (X13, needs the user's go), VP15 (tick data).

## F.1 = T47.VP-X1 — "reason dies" exit: flatten when a bar closes beyond the developing POC against the trade

- **Role.** Exit (early exit), in the source's own role: "exit early when the reason dies (price reclaims the
  developing POC against the trade)" [V13 05:36]; the POC is his "fair value" [V12 05:07]. Tested as an added exit on
  S6's trades (stop and 1R target unchanged; the early exit can only fire before either).
- **Engine option (MINOR v0.54.0, default OFF).** `vp_exit_mode: off | record | reclaim`, `vp_exit_confirm 1`,
  `vp_exit_wording: accept | recross`. While a position is open, at each completed bar b after the fill bar:
  dev profile from the completed `recent` bars since the Globex day's 18:00 up to and including b (the E.1 helpers;
  one build per bar held — ~150k builds over the base, minutes); `poc_b` = its POC.
  - **`accept` (primary): the reason has died when the POC sits on the STOP side of the entry and price has
    closed beyond it** — short: `poc_b > entry` and `close_b > poc_b`; long: `poc_b < entry` and `close_b < poc_b`
    ("the market has accepted above fair value against my short"). `vp_exit_confirm` consecutive closes required
    (1 = the primary; cousin (a) = 2).
  - **`recross` (cousin (b)): the POC sits on the TARGET side of the entry, price has traded through it since the
    fill (short: some bar low < poc) and then closes back on the entry side of it** (short: `close_b > poc_b`) — the
    rotation to fair value was reached and rejected.
  - `reclaim` fires the exit at `close_b` (booked as `flatten`, kind `vp_reclaim`, slippage like any flatten); the
    bar's own stop / target are checked FIRST (the engine's bar-order convention: SL, then TP, then the early exit at
    the close — never a same-bar exit at a better price than the bar allows). `record`: no exit; the would-be reclaim
    bar (first qualifying bar after the fill, or none) and `poc_at_fill`, `poc_side_at_fill` (target | stop | at) are
    recorded on the trade (`vpx_reclaim_dt`, `vpx_reclaim_px`, `vpx_bars_to_reclaim`, `vpx_poc_fill`, `vpx_poc_side`,
    `vpx_fired`) — columns in every trades.csv writer. RULE 2: the three keys in backtest_sim, backtest_hybrid
    (forward; the tick engine evaluates exits on bars it already has — if it cannot host a close-based early exit,
    refuse with a message) and paper_sim. Identity: OFF and `record` reproduce S6; `reclaim` with
    `vp_exit_confirm 10^6` reproduces S6.
- **Definition.** Choices (alternatives not taken): the developing (18:00) POC recomputed every bar (the source's
  "developing" — alt: frozen at the fill = report row (f), cheaper and the one a live trader might use);
  close-based (alt: wick — not taken, the source says "reclaims"); the `accept` wording as primary because it is the
  literal reading of "reclaims the POC against the trade" (the POC is above the short); `recross` as the cousin
  because a short entered above the POC can only have the POC "reclaimed" after price has visited it; 1 close
  (cousin 2). Trader questions: none (not the trader's rule). Hidden parameters declared: HVN constants are not used
  (POC only); roll evenings as E.0.
- **Free parameter.** `vp_exit_confirm`, fixed at 1. **Cousins:** (a) confirm 2; (b) `recross`. Report rows: (f)
  POC frozen at the fill (`vp_exit_poc: frozen`), and the split of the primary by `vpx_poc_side` at the fill.
- **Cells.** Asia, London, NY-c2 (verdict; NY needs net-positive both halves), NY-noc2 report; OFF / record /
  reclaim / (a) / (b) / (f).
- **Pass rule (P2-X, per market).** E.1's nine conditions with ⑧ = the **random-early-exit re-score null**: on the
  OFF list, the multiset of `vpx_bars_to_reclaim` of the trades that would fire is reassigned at random to trades
  within half × side; each assigned trade is re-scored with an exit at the close of that bar offset if it is still
  open then (else unchanged); 1,000 draws, seed 1; p = (k+1)/(D+1) with k = draws whose net ≥ the reclaim re-score's
  net (ALL / IS / HO; ≤ .05 / ≤ .10 / ≤ .10). This separates "exiting early helps" (mechanical: cuts both winners and
  losers, frees the slot) from "exiting at the POC reclaim helps". ⑨ the slot effect (an earlier exit admits trades)
  reported with the OFF-shared / lost / admitted split; the shared-trade ΔR is the exit's own effect.
- **Prior ~10 %.** T31: every structural bail-out and time-stop failed on S3 and S6; T39: "after weak stretches the
  next trades are better" (contrarian) — an early exit on adverse acceptance is a loss-cutter, and S6's losses are
  mostly full stops reached quickly (median hold ~20 bars); the exit can only help if adverse POC acceptance predicts
  the stop better than the 1R target. Mechanism check in the record run: among fired trades, the share that went on
  to hit the stop vs the target (outcome-free? NO — that is an outcome; it is read only in the scoring order).
- **Mechanics checks (before any number).** 20 `record` trades with a would-be reclaim (10 `accept`, 10 `recross`;
  Asia + London) printed: fill, entry, stop, target, POC at the fill and at the reclaim bar, the reclaim bar's close,
  bars to reclaim — the POC re-derived at both bars by the exact-Fraction histogram (max |diff| 0); firing counts per
  market × half (fired / not; bars-to-reclaim histogram; `vpx_poc_side` at the fill: target / stop / at); identities
  OFF / record / reclaim-with-huge-confirm; the bar-order convention verified on a synthetic bar where the stop, the
  target and the reclaim all occur (stop wins); the per-bar profile cost (seconds per cell).
- **Power statement.** Filled 2026-10-27 (WO#18; random-early-exit null, 1,000 draws, seed 1; mean / SD / MDE G):
  Asia ALL 65.92 / 8.22 / 20.5R, IS 30.78 / 4.98 / 12.4R, HO 35.14 / 6.45 / 16.1R; London ALL 45.68 / 7.87 / 19.6R, IS
  13.6R, HO 14.5R; NY-c2 ALL 25.5R (17.5 / 18.8); NY-noc2 41.6R. **Powered in Asia, London and NY-c2 (MDE < 27R) — the
  best-powered entry of the program**; the slot effect adds engine variance (declared). The null means sit 6-6.4R below
  OFF in Asia / London: random early exits at the fired trades' bar offsets cost the base by themselves, so the test
  asks whether the reclaim exit beats "exiting early at those times".
- **Definition slot.** Filled 2026-10-27: 20 `record` trades (10 `accept` + 10 `recross`, Asia + London, seed 1),
  POC at the fill and at the reclaim bar re-derived with exact Fractions (max |diff| 0), no earlier qualifying bar →
  **20/20 by code on the user's behalf; TradingView not done.** Sample notes (declared, not changed): many `accept`
  fills have the POC within 1-3 pt of the entry (the dev POC often sits at S6's line — the "stop side" test then
  fires on a 1-pt adverse close, 3 bars after the fill: 53 % of Asia firings are within 5 bars), and the dev POC can
  switch sides after the fill (a `recross` fired 47 bars later). Implementation notes accepted: the option lives in
  `PaperSimEngine._walk_one` after SL / TP / BE / trail and before the hold cap; `recross` "traded through" = running
  extreme since the fill vs `poc_b` (a wick suffices); the record cannot see a would-be reclaim on the SL/TP bar
  (matches the bar order); the bar-order check read 3 trades' exit kinds (recorded). Hybrid refuses the option when
  on. **Live note for the verdict:** the exit fills at the CLOSE of the deciding bar; live it would be the next bar's
  open — WO#19 adds a next-open stress row (exit at the next bar's open, with its stop/target checked first).
- **Gate record / firing.** Fired share `accept`: Asia 16.2 % (IS 18.5 / HO 15.0), London 14.1 %, NY-c2 14.6 %, noc2
  12.2 %; `recross` 11.4 / 12.4 / 11.7 / 7.8 %; bars to fire p50 Asia 5, London 6, NY 3 (half within 5 bars); POC side
  at the fill: Asia target .44 / stop .56, London .56 / .44; fired share on the stop side .22-.28 vs target side
  .04-.09 (`accept`) — the primary fires mostly on trades whose POC was ALREADY on the stop side at the fill (a 1-3 pt
  adverse close), i.e. it is largely a very early adverse-close stop on about one trade in six. Identities OFF / record /
  huge-confirm exact; identity replay 0 mismatches; the `--exit-at` path 0 mismatches with no exits. Ruling: proceed.
- **Not tried (declared now).** A reclaim measured on the prior-RTH POC; a VWAP reclaim; a partial exit (half) at
  the reclaim; the reclaim as a stop-tightening (move the stop to the POC) instead of a flatten; a time-limited
  version (only within N bars of the fill).

## F.2 = T47.VP-H — value-migration retest (setup H) as an S6 keep-only overlay (L-stage count + slice)

- **Role.** Selection (which S6 setups sit in the source's "migration overlap"); the source's own object is an entry
  at the overlap; as an S6 overlay it is keep-only → a stage-0 slice (no PASS), as VP12 was.
- **Definition (bars ≤ S; from the Wave-L features + one new per-setup scan, no engine).** For a long S6 setup at S
  (short mirrors): a prior VAH-type level L ∈ {pRTH.vah, pON.vah} was BROKEN upward earlier in the Globex day (some
  bar before S closed above L, and the first such close is ≥ 30 min before S — fixed parameter, cousin 15 min), AND
  the developing VAL at S has migrated up to it: `|dev.val_S − L| ≤ 2 pt` ("yesterday's premium is today's
  discount"), AND the line is at the overlap: `|line − L| ≤ 2 pt`. Keep set K; cousin: tolerance 4 pt on both
  distances (one tolerance, two uses — declared). Report: the break-only set (the dev VAL condition dropped).
- **Measured.** |K| per market × half; if ≥ 20 per half: n, WR, gross, net per half / year / side vs the rest of the
  market, plus the stratified "keep set better than random" p (score.py, as VP12). Decision rule: < 20 per half →
  UNJUDGEABLE (empty by construction, as VP12), the definition is not widened; net < 0 both halves → DID NOT PASS
  (stage 0); otherwise "a sign; a family build (entry at the overlap) would need its own PREREG" — not built in
  Wave F.
- **Prior low on the count** (VP12's first-tap keep set was empty on S6's line; this object needs three coincidences).

## F.3 = T47.VP-C — broken level → retest from the other side (setup C) as an S6 keep-only overlay (same order)

- **Definition.** For a short S6 setup at S: a prior level L ∈ {pRTH.val, pRTH.poc, pON.val, pON.poc} was broken
  DOWNWARD earlier in the Globex day (first close below L ≥ 30 min before S; cousin 15), and the line is within 2 pt
  of L from below (`L − 2 ≤ line ≤ L + 2`, with the setup's close below L) — the retest of a broken support from the
  other side. Long mirrors with VAH / POC broken upward. Keep set K; cousin: 4 pt; report: VAH/VAL only (no POC).
- **Measured / decision rule / prior:** as F.2 (prior low; E.4's "other side already touched → flat" is the only hint
  and it was flat, not positive).

## F.4 = T47.VP-F — POC range fade: the E.2 family with "stop after the first loss of the night" (report run)

- **Engine key (MINOR v0.55.0, default OFF): `vp_bal_stop_after_loss 0`** (0 = off; 1 = no new orders after the
  first losing exit of the night; the source: "repeatedly, until the first loss"). Runs on the E.2 Asia cell
  (corrected rule v0.51.1 semantics): P + stop_after_loss 1; cousin: stop after the first WIN too (`… 2`?) — no: the
  cousin is `vp_bal_stop_after_loss 2` (two losses). Measured as E.2 (nine conditions) — but as a **report run of a
  family that did not pass**: a PASS is possible only if the capped family clears all nine on its own; the prior is
  low (E.2's first fill of the night was the losing one, so the cap removes later, better fills).
- **Mechanics:** OFF identity; the cap verified on a printed month (no order after the first loss); counts per night.

## Multiple testing and family count

Verdict cells: F.1 ×3 (+ noc2 report), F.4 Asia (report-run verdict), F.2 / F.3 slices (no PASS). Holm over the F.1
p_ALL values is reported beside each. Anti-churn as before.
