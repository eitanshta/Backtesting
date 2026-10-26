# T46 Wave 3 — pre-registration. C6 in full (runs now); two RESERVE-ONLY tests pre-registered in writing (no run until the user's explicit go)

Written 2026-10-27 overnight by the Fable work manager (user away; instruction: keep testing, validate that the
tests were done properly). Conventions of `../wave1/PREREG.md` §0-§1 and `../wave2/PREREG.md` apply. Base = S6
(`config/current.yaml` = `config/trader_ict_asia_london.yaml`, combined Asia + London windows) and the per-market
cells, at HEAD (v0.49.1, every new option OFF; identity with S6 proved byte-for-byte in Wave 2). Window 2020-01-01
→ 2026-10-01; **the reserve (bars ≥ 2026-10-02) is NOT loaded by anything in §1 or §3; §2 is written only.**

## 1. Entry W3.1 = T46.C6 — window end: cancel the pending order, keep the position (`session.flatten: day` on S6 at 1R)

- **Role.** Exit / time-stop change → judged by **P2-X** on engine trades (no thinning null: an exit change re-times
  trades, it does not thin them). Lane C §C6. The only Wave-3 item with no dependency on a failed entry.
- **Source.** V04: unfilled orders are cancelled at 11:00 ("cancel our order … outside the 11:00 a.m. window");
  filled trades run ("it took to the next day to hit price target"; average trade 1 h 29 min). V06: killzones are
  where moves START, not where they must end.
- **Hypothesis.** S6 flattens a live position at the window close (Asia 00:00, London 09:30). ICT's reading is that
  the window gates ENTRIES only; a position opened inside the killzone is allowed to resolve to its stop or 1R
  target. On this base the only trades that change are the ones cut at the boundary: Asia 80 of 1044 (79
  `session_end` + 1 `session_gap`, 7.7 %), London 53 of 1053 (5.0 %), NY-c2 40 of 1772 — counted from `exit_kind`
  only, no net read.
- **Which current rule changes.** `session.flatten: "window"` → `"day"` (T25 option, v0.42+): entries stay confined to
  the windows; a live position runs through the dead hours with stop and target active; its forced exit moves to
  the trading-day end (`session.end_et`). `max_hold_bars 480` unchanged and **declared**: an Asia position opened at
  23:50 can now run to 07:50 at most (8 h), so the hold cap becomes a live parameter for the held trades — the
  cousin probes it. Nothing else changes (sweep, gap, line, retest, swing stop, 1R, floor, C2).
- **Cells and configs.**
  | cell | config | flatten day means | status |
  |---|---|---|---|
  | **Combined S6** | `config/current.yaml` + `--flatten day` (`end_et 09:30`) | an Asia position may run 00:00-09:30 and BLOCK London setups while open (one position) | **verdict cell** (the slot-occupancy truth) |
  | **Asia cell** | `config/t31_asia.yaml` + `--flatten day` (`end_et 09:30`) | the Asia position runs to stop / 1R / 09:30 / 480 bars | **verdict cell** |
  | London cell | `config/t31_london.yaml`, `end_et 09:30` already = window end → no change; row = `--flatten day --set end_et=16:00` is NOT available via `--set` (session key) → make a copy `config/t46_c6_london_hold.yaml` with `end_et: "16:00"`, flatten day | report row ("hold into NY") |
  | NY-c2 | day end 16:00 = window end → identical by construction | not run (identity) |
  OFF for each = the same config with `flatten: window` (= the base lists; re-run once at HEAD as the identity).
- **Free parameter.** None (the flag). **Cousin:** `max_hold_bars 240` under flatten day (same sign of ON − OFF in
  both halves, per cell). Report rows: `max_hold_bars 720`; the London hold-into-NY row above; the cut-trade subset's
  outcomes ON vs OFF (the only trades that differ).
- **Pass rule (P2-X, per verdict cell).** net_ON ≥ net_OFF in IS and HO (±3R) and better in one; the cut-trade
  subset (trades whose OFF exit is `session_end` / `session_gap`) net-better in BOTH halves; top 5 % of ON trades by
  R ≤ 50 % of the gain over OFF and the gain survives removing the best ON year; max drawdown per half ≤ 2 × OFF;
  slippage stress (`scripts/p2x_guards.py`: 2 ticks on stops, 4 on flattens) ON ≥ OFF in IS and HO; cousin
  (hold 240) same sign in both halves; ≥ 4/7 years not worse. **PASS = all of the above in BOTH verdict cells**
  (the combined run must not lose London trades to held Asia positions without paying for them). A PASS is a
  forward-test candidate only.
- **Power (floor).** `power_check --flag-frac` at the cut share (Asia .077, London .050) — the changed set is tiny
  (~80 trades): the test can only see a LARGE per-trade change on the cut trades (≈ .4-.5 R/t); pre-labelled
  "underpowered — a non-pass is uninformative below that", which is fine for a one-flag ledger entry. Slot:
  `[[ MDE per cell ]]`.
- **Definition check.** A config flag, not a drawn object; the check is the **20-trade printout**: the first 20 Asia
  trades whose OFF exit was `session_end`, with their ON exit (kind, time, price, R) side by side; the main session
  confirms on the user's behalf that (a) no ON trade enters outside its window, (b) the held trades exit only at
  stop / TP / 09:30 / 480 bars, (c) a held Asia position blocks London setups in the combined run (count), (d) a
  stop gapped through over the 00:00-02:00 dead hours is booked at the gap (count; T31 found 1 of 704 — recount).
  Slot: `[[ … ]]`.
- **Prior.** Flat-to-negative ≈ 10 %: T25 (2026 only, 7 months, pre-S6 configs) found holding worse in 2 of 3
  windows ("the block worst to enter is worst to sit through"); T31.X1 under flatten day was a tail bet only
  without a target. Here because it has never been measured on S6 over 2020-26, costs one flag, and is the literal
  V04 window rule. Mechanism if positive: the cut trades are ≈ coin flips marked at the close; letting them reach
  1R / stop converts a 0R mark into ±1R with S6's ~54 % WR → ≈ +0.08 R per cut trade ≈ +6R Asia — i.e. the
  expected effect is BELOW the MDE; a non-pass will be "uninformative", a pass would need the held trades to do far
  better than the rest.
- **Novelty.** NEW VARIANT (T25 on 2026 only, not S6, not 2020-26). Role tested = the source's (exit timing).
- **Traps.** Exit change → engine, not re-score; no skip null; `max_hold_bars` declared; the combined run is the
  verdict for occupancy; the London cell is unchanged by construction (day end = window end) — do not report it as
  "no effect", report the hold-into-NY copy as the row; gap-through stops over the dead hours; `flatten: day`
  interacts with `session_gap` (a data gap flattens at the prior close — unchanged).
- **Not tried (named now).** Flatten at a fixed later clock time (e.g. 02:00) instead of the day end; hold only
  winners-in-progress (a path condition → T21 territory); hold with a breakeven stop; `flatten: day` with the
  no-target hold (T31.X1, tail bet).

## 2. Reserve-only tests — pre-registered in WRITING; nothing runs, no reserve bar is loaded, until the user says go

The reserve (bars from 2026-10-02) is the program's one-shot sign-check. Both tests below are single looks; each
spends the reserve for its family. They are ordered so that if the user approves only one, (ii) goes first (NY has
no accepted rule, so a reserve look there costs the S6 forward test nothing).

### (ii) W3.R1 — New York package: inverted-gap setups as the NY setup source
- **Object.** `config/t31_ny_c2.yaml` + `fvg_inversion: only` (the C2-only-NY row: 735t +23.8R, IS +18.9 / HO +5.0 on
  this base — the first full-rule NY cell positive in both halves). **Cousin** `fvg_inversion: or` (ON −22.8 on
  this base). **Package cousin (phantom, report)**: the A2 draw-state veto applied to the `only` stream (A2 flags
  rebuilt from reserve bars alone, same code as Wave 1 `features.py`).
- **Reserve window.** Bars 2026-10-02 → the last available bar at the time of the user's go (expected ≈ 4 weeks →
  ≈ 10-15 `only` trades; the rule below scales with n).
- **Pre-registered reading (one look).** Report n, WR, net, gross R/t, long/short. **"Sign confirmed"** only if
  net > 0 AND gross R/t > 0 with n ≥ 40; with n < 40 the look is recorded as "too early — sign +/−, n = …" and the
  reserve is NOT re-read for this family until n ≥ 40 accrues (one extra look allowed at that point; this is the
  only exception to one-look, declared now). "Not confirmed" if net ≤ 0 at n ≥ 40. Either way the NY C2 family is
  then spent on the reserve.
- **What it is not.** Not an adoption path (NY is not traded; a confirmed sign makes NY-`only` a forward-test
  candidate at most). The base-side numbers are already in `wave2/VERDICTS.md`; nothing on the base is re-run.

### (iii) W3.R2 — London P29 family: ONE keep-only wording on the reserve
- **The family** (all post-hoc on the same ~1,050 London trades): T44 London rel-q67 (large opposing hourly run:
  WR 57-59 % vs 52 %, 7/7 years, reverse p .039-.059), T45 ru20 (range used, monotone both halves, reverse p .036),
  Wave-1 reverse signs (B2 HO, C3 cousin IS, A3-C1 HO, A2 London, B4 London, A5 London), C4 (stale hour beats the
  fresh raid; best = raid 1-5 bars earlier). Its one pre-registered test on this base (A3 ACC) did not pass.
- **The one wording chosen now (anti-churn — no other member goes to the reserve):** **T44 London rel-q67** —
  the earliest, simplest member with 7/7 years in both halves: at the setup close the forming clock-hour candle's
  opposing run / vol24 ≥ 3.5743 (the IS q67 threshold, `research/T44_htf_wick/thresholds.json`, frozen). Keep-only =
  the flagged (large-run) trades; the complement (small-run) is the phantom set. C4's "1-5 bars after the raid"
  and A2-London are explicitly NOT taken to the reserve (they are the most post-hoc members).
- **Reserve reading (one look).** On the London cell over the reserve bars (T44 `features.py` on reserve bars,
  code unchanged): R/t and WR of large-run vs small-run trades. **"Sign confirmed"** only if large-run R/t >
  small-run R/t AND large-run WR ≥ 50 % with ≥ 30 trades in EACH group (≈ 3-4 months of London); below that,
  "too early" with the same one-extra-look rule as (ii). After the look the P29 family is spent on the reserve;
  a confirmed sign makes "London keep-only large-run" a forward-test shadow (never a rule from the backtest).
- **Cost to S6.** The S6 forward test reads the same bars; a London reserve look does not change S6 and does not
  bias the S6 forward test (S6 is not being selected on the reserve). It does spend the reserve for any FUTURE
  London filter idea from this family — stated so the user decides with that in mind.

## 3. Validation audit of Waves 1-2 (user's request: "validate that tests were done properly")
Pre-registered checks, run in WO#14 Part B by the executor with INDEPENDENT code (not `wave1/score.py`,
`features.py`, or the Wave-2 analysis scripts):
1. **Reserve never loaded:** every run JSON / log under wave1, wave2, `research/results/T46/` has `last_bar` <
   2026-10-02 and the reserve assertion line; list any exception.
2. **Stamps:** every cited run's `code_version` and whether it is clean; for the known `-dirty` Wave-1 engine
   confirmations, `git diff dbf0872 7845e55 -- src scripts config` is empty (re-verify now); the three Wave-2 version
   commits (cc3a91c, b2c66f3, 270e3c9) touched only the files named in their PREREG build specs (`git show --stat`).
3. **Scorer independence:** a from-scratch re-score (new script, no import from the wave folders) of B2-London,
   A2-NY (Wave-1 primaries) and C4-London from the OFF lists + flag files: n_flag, G per half, per-year G, kept
   gross/t must equal the recorded values exactly; a fresh side-stratified null with seed 7 must give p within ±.02
   of the recorded seed-1 p for ALL / IS / HO.
4. **Causality spot check from raw bars:** for 20 random FLAGGED London setups across A3 (package), A1, C3 and C4,
   recompute the state from the raw CSV bars (not the cached npz) with minimal hand-written logic reading only bars
   ≤ the setup label; 0 mismatches.
5. **Identity chain:** `cmp` of wave2 OFF lists (v0.48.0, v0.49.0/1 drivers) vs T45's; one Wave-1 engine
   confirmation (A2-NY: 770 phantoms −54.67, booked 1002t +16.26) re-run at HEAD v0.49.1 with all new options OFF
   must reproduce exactly (the later builds did not alter the phantom path).
6. **Power sanity:** every recorded shift-0 detection rate within 2-9 % (binomial noise at 300 reps around 5 %).
7. **Arithmetic:** for every Wave-1 cell, ON = base + G and G = −flagged net (recomputed from the results JSONs);
   for B1/C2, the occupancy reconciliations re-added.
Output `wave3/audit_waves12.json` + a short table; any discrepancy is reported as-is (no fixing in the same order).
