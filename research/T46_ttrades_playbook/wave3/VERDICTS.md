# T46 Wave 3 — verdicts (Fable work manager; rules in `PREREG.md`)

### T46.C6 — window end: cancel the pending order, keep the position (`flatten: day` on S6 at 1R) — engine, P2-X, scored 2026-10-27 (WO#14 Part A)

Definition D (PREREG §1): entries stay inside the windows; a live position runs through the dead hours to its stop /
1R / the trading-day end (09:30) / `max_hold_bars 480` (declared; binds on 0 trades, 720 = 480 exactly). Only the
boundary-cut trades change (Asia 80, London 53 — London's day end equals its window end, so the London cell is
unchanged by construction; the "hold into NY" row uses a research copy with `end_et 16:00`). Role tested: exit /
time-stop change, in the engine (v0.49.1, every new option OFF; identity: the combined S6 run reproduces 2,097t
+123.68, IS +58.73 / HO +64.95, dd 14.7; Asia OFF = T45's list). Definition check = the 20-trade printout (12 TP /
8 SL among the first 20 cut Asia trades; non-cut trades identical in every cell, 0 mismatches), confirmed by the main
session on the user's behalf, 2026-10-27. No reserve bar loaded (last bar 2026-10-01 19:47 on every run).

- **T46.C6 / COMBINED S6: DID NOT PASS (P2-X)** — base +123.68 (IS +58.73 / HO +64.95): ON `flatten day` 2097t
  **+121.88 (IS +60.92 / HO +60.96; Δ +2.19 / −3.99)** — the HO change is beyond the −3R tolerance; the cut-trade
  subset (133t) goes from −5.46 to −7.26 (IS −1.95 → +0.24, HO −3.51 → −7.50: better in IS, worse in HO → fails
  "net-better in both halves"); gain −1.8, −4.3 without the best ON year; dd ratios 1.03 / 0.91 (ok); slippage
  stress IS ON +54.0 vs OFF +50.6, HO +51.7 vs +53.9 (fails HO); cousin `max_hold 240` Δ −0.04 / −3.99 (sign
  disagrees in IS); years not worse 4/7. **Held Asia positions displaced 0 London setups** (London list unchanged):
  the occupancy worry was empty on this base. 73 trades were held past 00:00 (+3.86R as held; 40 SL / 39 TP of the
  cut set — coin flips, as the prior said); one stop gapped through over the dead hours (75 dead-hour exits −4.24R).
- **T46.C6 / ASIA cell: DID NOT PASS (P2-X)** — base +72.25 (+32.81 / +39.45): ON 1044t **+70.46 (+35.00 / +35.46;
  Δ +2.19 / −3.99)**, identical deltas (London untouched); cut subset 80t −0.68 → −2.47 (IS +0.35 → +2.54 / HO −1.02
  → −5.01); dd HO 17.7 vs 15.2 (ratio 1.17, ok); stress fails HO; cousin disagrees in IS; years 4/7.
- **London hold-into-NY (report):** holding London positions to 16:00 instead of 09:30: 1053t +45.8 vs +51.4
  (Δ −1.19 / −4.43), the 53 cut trades −4.79 → −10.41 (31 SL / 21 TP), stress fails — the 09:30 cut is the better
  exit for London, as T25 found on 2026.
- **MDE:** the changed set is 80 trades; the test could only have found a change ≥ .46 R/t on them (≈ +34R Asia,
  ~23 WR pts); the observed change is −.02 R/t ALL (IS +.08, HO −.08) — **a non-pass uninformative for a small
  effect, but the sign is flat-to-negative in both verdict cells' holdout and the mechanism prediction (held
  coin-flips ≈ 54 % WR → ≈ +6R) did not materialise (39 TP / 40 SL, +3.9R held, −1.8R net after the lost
  marked-to-market credits).**
- **Executor error, disclosed and corrected before any number was used:** the first research copy of the London
  hold config kept `start_et 16:00` with `end_et 16:00` (an empty trading day), which flattened every trade two bars
  after the fill (1086t, WR 0); the executor's median-bars / exit-kind check caught it, the copy was fixed (commit
  f6b745b, `start_et 18:00`), its OFF re-proved byte-identical to T45's London list, and the row re-run. Only the
  London report row was affected. Recorded here as the kind of trap the mechanics checks exist for.
- **Not tried:** a fixed later flatten time (e.g. 02:00) instead of the day end; hold only winners-in-progress
  (path condition, T21 territory); a breakeven stop on held trades; `flatten: day` with the no-target hold (T31.X1
  tail bet, forward-only). **Next:** the audit record (WO#14 Part B) and the user's morning decision (PREREG §2).

Plain language: letting an Asia trade that is still open at midnight run on to its stop or target instead of
closing it at the window end changes 80 trades over six years and loses about 2R overall (slightly better in the
first half, worse in the second); it never blocked a London trade, and the 8-hour cap never bound. Holding London
trades into the New York session is clearly worse. S6's window-close exit stays.

---

## Validation audit of Waves 1-2 — record (WO#14 Part B, independent auditor agent, 2026-10-27)

Code: `wave3/audit_waves12.py` (imports only `src/ext_flags.py` and `scripts/bar_window.load_window`; nothing from
wave1/wave2; one engine run; no reserve bar). Detail: `wave3/AUDIT.md`, `audit_waves12.json`. Pre-registered checks
(PREREG §3) and outcomes, recorded as returned:

| # | check | compared | result |
|---|---|---|---|
| 1 | reserve never loaded | 101 run JSONs, 56 engine logs, 192 CSVs; raw data on disk | **PASS** — every last_bar 2026-10-01 19:47, newest CSV datetime 2026-10-01 16:00. Logging gap: the 20 C2 logs (`wave2/c2/runs2/*.log`) lack the printed "last bar loaded" line (run_c2.py asserts the cutoff silently; last_bar is in the JSON) |
| 2 | stamps and version footprints | 101 stamps; 3 version commits | **PASS** — 7 `-dirty` = the known Wave-1 engine confirmations at 7845e55 (engine diff vs dbf0872 empty); 93 clean (0.48.0 ×49, 0.49.0 ×4, 0.49.1 ×40), each matching version.py at its commit; cc3a91c / b2c66f3 / 270e3c9 each touched exactly the files the build specs name |
| 3 | independent re-score, seed-7 null | B2-London, A2-NY, C4-London | **PASS** — n_flag, G per half, per-year G, years_ok, kept gross/t exact (one ≤ .01R rounding tie); Δp (seed 7 − seed 1) within ±.0170 on every ALL/IS/HO (20,000-draw supplement agrees) |
| 4 | causality from raw CSV bars | 20 flagged + 20 unflagged London setups (A3, A1, C3, C4) | **PASS** — 0 mismatches |
| 5 | identity chain + engine re-run | 8 OFF lists vs T45; 4 v0.49.1 lists; A2-NY confirmation at HEAD v0.49.1+f6b745b | **PASS** — byte-identical / column-identical; A2-NY re-run reproduces 1002t +16.26, 770 phantoms −54.67 byte-for-byte |
| 6 | power shift-0 rates | 37 cells | **PASS** — all within 2-9 % (min .020 C4-NY on the bound, max .080) |
| 7 | arithmetic identities | 36 results files, 8 engine confirmations, C1 slice, B1 buckets, 16 C2 occupancy splits | **PASS** — exact except two ≤ .01R rounding ties |

Not verifiable (stated): the content of the Wave-1 `-dirty` tree beyond `M research/BACKLOG_RESEARCH.md` (the
empty engine diff and the byte-identical A2-NY re-run bound its effect to nil); the Wave-1 HEAD identity run at
dbf0872 kept only `base_check.json` (every later identity run covers the claim). Out of scope: nulls re-run for 3
cells only; leak tests and definition samples not re-judged. Two documentation points, accepted: (a)
`results_b1.json` records non-zero no_run / line_eq mismatches for the `cisd_low` COUSIN (Asia 8, London 8, NY 15,
noc2 44) — VERDICTS claims 0 only for `ob_open` (true); the cousin's `line_eq` bucket is defined by ob_open = S6
line, which cisd_low can still move, and no_run setups can differ through occupancy — expected, not a bug;
(b) Wave-2 PREREG §4 wrote "cc3a91c (HEAD before a6eb598)"; git order is a6eb598 (adds the un-imported
`src/volume_profile.py`) then cc3a91c — a wording slip with no effect.

**Audit verdict: the Waves 1-2 record reproduces under independent code; no number cited in a verdict changed; the
reserve was never touched; every engine result is stamped and identity-chained to S6.**

---

## Wave 3 and program closing note (2026-10-27)

**Ledger.** 33 primary verdict cells across Waves 1-3 (Wave 1: 24; Wave 2: 6; Wave 3: 2 + the C6 London report
row) — **0 PASS, 1 stage-1 pass (A2-NY, failed stage 2 in the holdout)**, which is below the ~1.6-2.2 false stage-1
passes 33 cells would produce by chance. Every PLAYBOOK entry without a failed dependency has been run: B2, C3, A3,
A1, A2, C1-s0, B4, A5, A4 (Wave 1); B1, C4, C2 (Wave 2); C6 (Wave 3). Not built, with the pre-registered reason:
B3 (needed a B1 stage-1 pass), B5 (needed B1 or B2), C1 engine / C1-PM / C1w (stage 0 negative in both halves),
A6 (gate met for NY only; exit change on an untraded market, not recommended), C5 (no support after C2). Three
engine versions were added (0.48.0 `line_mode`, 0.49.0 `fvg_inversion`, 0.49.1 min-age), all default OFF, each
identity-proved against S6 byte-for-byte; **S6 is unchanged and remains the current best.** The audit above found
the record sound.

**What the program says in plain language.** None of the ten TTrades / ICT rules tested improves S6 on 2020-26
under its pre-registered definition: the raid-depth, OB-shape, OB-price, CE-invalidation, inverted-gap, daily-bias,
PD-draw, AMD-state, Silver-Bullet-hour, weekly-bias, open-as-line and hold-through-the-close readings all failed or
were uninformative at the sizes they could see. Three things were learned on the way: (1) **London's edge sits in
the hour that has already raided, not in the raid candle, and in setups the ICT filters would veto** — a shape seen
in nine wordings, all post-hoc (the family's one pre-registered test did not pass); (2) **Asia's edge is its
longs; its shorts are weak in every state** — the T37.B VIX short veto remains the one lead aimed at that;
(3) **New York throws stage-1-grade signs** (A2 draw veto, C4 fresh raid, C2 inverted-gap-only — the first full-rule
NY cell positive in both halves) that never beat their holdout null — small, unrelated, on the market where S6's own
gate is worst.

**Morning decisions for the user (PREREG §2; nothing runs until a go):**
- (ii) NY reserve look: `t31_ny_c2` + `fvg_inversion: only` (cousin `or`; A2 veto as a report row) — one look,
  "confirmed" only at n ≥ 40 with net > 0 and gross R/t > 0.
- (iii) London P29 reserve look: T44 rel-q67 keep-only, frozen threshold — one look, ≥ 30 trades per group.
- Recommendation unchanged: return to the S6 forward test (`paper_sim.py`); take (ii)/(iii) as reserve-only
  sign-checks once 1-3 months of post-2026-10-02 bars exist. If the user wants one more backtest-side item, the
  only unbuilt entries are conditional ones whose gates failed; re-opening any needs a trader answer (Q10/Q16/Q12/
  Q20-Q23) that changes a definition, which would make it a new numbered test.

Wording reminder (skill): every entry "did not pass under THIS definition, on THIS base, over THIS window";
none is closed.
