# T46 Wave 2 — verdicts (Fable work manager; rules in `PREREG.md`)

### T46.B1 — the order-block open as the line (CISD trigger + retest at the OB open) — engine, scored 2026-10-27 (WO#9)

Definition D (PREREG §1): line = the open of the first candle of the up-close run ending at the setup candle or the
one before it (else S6's line); trigger = a close through it, the setup candle itself allowed; entry = the resting
limit at the line; stop / TP / floor / gate / C2 unchanged. Cousin = the run's lowest low (`cisd_low`, Q12's other
answer). Role tested: entry model (trigger level + entry price) — the source's own role, in the engine (v0.48.0+cc3a91c,
clean; identity of the default with S6 byte-for-byte; 257 tests green). Definition status: guessed from videos
05/07/10 (Q12 / Q20 / Q21 / Q23 open); sample 20/20 confirmed by the main session on the user's behalf, 2026-10-27.
ON installs ≥ OFF everywhere (ratio 1.004-1.010), so no thinning null was due.

- **T46.B1 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3, IS +32.8 / HO +39.4), window 2020-01 → 2026-10:
  ON `ob_open` 1178t, WR 51.9, **+22.1R (IS +32.6 / HO −10.6; Δ −0.2 / −50.0)**; years not worse 3/7; gross R/t
  +.036 (OFF +.086); dd HO 27.6 vs 15.2 (≤ 2×, ok); cousin `cisd_low` +25.0 (Δ −19.0 / −28.3, agrees); floor-14 arm
  Δ −10.5 / −40.8 (agrees); tail guard moot (gain −50, −58 without the best ON year). **Mechanism:** the loss sits in
  `line_deeper` (the 305 shared setups traded at the deeper OB open: OFF +63.2 → ON −0.5; Δ −56.4), and
  `line_shallower` is also negative (Δ −9.1); `no_run` / `line_eq` identical (0 mismatches, Δ +3.2 / +1.1 from
  occupancy only); ON's 510 trades from setups that were not base trades +11.0. Shorts −4.2 (OFF +8.7), longs +26.3
  (OFF +63.5). **Bar-bounded** (R < 12 at fill 4.6 % vs 1.0 %, +3.6 pp — the optimism works FOR ON, so the failure
  is robust). The effect is large enough to be informative: ≈ −.05 R/t over 1,178 trades, −50R in the holdout.
- **T46.B1 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4, +25.9 / +25.5): ON 1146t, WR 51.5, **+6.5R
  (IS +8.5 / HO −2.0; Δ −17.4 / −27.5)**; years 2/7; gross R/t +.022; **dd HO 33.9 vs 14.9 (> 2×, fails iv)**; cousin
  +23.2 (Δ −28.3 / +0.0, disagrees in HO); floor-14 Δ −6.5 / −27.4 (agrees). Mechanism: `line_deeper` Δ −56.5 (ON
  −29.5 vs OFF +27.0), `line_shallower` Δ −14.0; shorts −17.0 (OFF +23.4). Report row `ob_open` + the videos' stop
  on the manipulation high (`protected_swing`): −53.5R (IS −12.6 / HO −40.9) — K4's result again. R < 12 at fill
  +1.9 pp (just under the bar-bounded line).
- **T46.B1 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): ON 1786t −56.0 (Δ −1.2 / −16.5), NY rule
  fails; cousin −29.0 (Δ +13.1 / −3.7, disagrees); floor-14 disagrees. The one bucket that moves the ICT way is
  `line_shallower` (Δ +16.0) against `line_deeper` −34.0. NY no-c2 (report): ON −185.3 vs OFF −261.0 (Δ +26.5 /
  +49.2), cousin −145.3 (Δ +20.7 / +95.1), `line_shallower` Δ +84.5 — the OB line loses LESS where S6 loses and
  loses the edge where S6 has one: it is a different, more random trade population, not a better level.
- **Q12 answered numerically on S6:** neither the first candle's open (+22 / +6 / −56) nor the run's lowest low
  (+25 / +23 / −29) beats the setup candle's own extreme (+72 / +51 / −38) in any market. The deeper line triggers
  later and enters further from the sweep — the deeper-confirmation story (T27.B1) in its engine form.
- **MDE / power:** the power floor said "uninformative below ≈ .3 R/t"; the observed change is a large NEGATIVE one
  in both traded markets (−50R Asia HO, −45R London), so this non-pass is informative: the OB-open line is worse,
  not merely unproven.
- **Not tried:** the OB open as the ENTRY only, keeping S6's trigger at the setup extreme (rest the limit at the OB
  open when it is shallower — the one composition the buckets hint at: `line_shallower` is the least-bad bucket in
  every market); excluding the case where the OB is the setup candle itself (run ends at S); the run allowed to
  end at S−2 / doji continues (Q21); 2m / 5m order blocks; wick-to-open for small-body OBs; the later-bar-only
  trigger (no option; the trigger-at-setup trades were 37-39 per market, ≈ flat). **Consequences for Wave 3:** B3
  (mean-threshold entry) needed a B1 stage-1 pass → not built, one report row only if the user asks; **B5 (the A+
  package) needed a B1 or B2 stage-1 pass → not built** unless the user asks for the whole model explicitly.
  **Next:** C4 (screen), then C2 (inverted FVG, build).

Plain language: moving the trigger and the entry to the "order block's opening price" the videos teach makes S6
worse in every market — the trades it changes go from +63R to break-even in Asia and from +27R to −30R in London,
because that level is usually deeper than S6's and gets in later and further from the sweep. The cheat-sheet's
"lowest low" level is no better. S6's own line (the sweep candle's extreme) stays.

### T46.C4 — London C2-strict: the setup candle is the hour's FIRST sweep of the previous hour's extreme — SIGN ROW, scored 2026-10-27 (WO#11)

Definition D: "stale" = the clock hour had already exceeded the previous hour's extreme before the setup bar;
fresh = the setup bar is the first bar of its hour beyond it; phantom the stale setups (= keep the 72 fresh London
trades). Cousin: stale only if the first exceedance is > 5 bars before S. Role: entry filter, phantom. Definition
status: guessed from V04/V06 (Q10/Q16/Q22 open); C2 identity 1053/1053; sample 20/20 confirmed by the main session on
the user's behalf, 2026-10-27. Re-labelled a sign row from counts (PREREG §5a: 93 % flagged).

- **T46.C4 / LONDON: UNJUDGEABLE (underpowered, 93 % flagged) — sign: REVERSED.** Base S6 London (1053t +51.4):
  stale 981t +56.2R (WR 54.1); the fresh slice **72t −4.8R, WR 46.4 (IS 27t +5.0 / HO 45t −9.8, WR 40.0)**; G −21.0 /
  −35.3; years ok 2/7; p .84 / .24 / .96, reverse p HO .039; cousin G −18.8 / −21.0 (kept 200t +11.6). The raid candle
  itself is the WORST London setup: fresh-and-first-bar-of-the-hour 40t −.092 R/t; stale with the raid 1-5 bars
  earlier 128t +.128 R/t (WR 57.7, HO +.196) is the BEST bucket; 6-20 bars +.025; 21+ bars +.059. By the hour's
  excess beyond the previous hour: Q1 −.002, Q2 +.080, Q3 +.126, Q4 +.024 — not monotone (the largest runs are not
  the best; T44's "large opposing run" is a middle-quartile effect here). **Answer to the trader's question: in
  London it is the raided HOUR, not the raid candle, that carries S6; the best trades come a few minutes after the
  raid, not on it.** A London reverse sign → charged to the P29 family (spent); no lead booked. Engine confirmation:
  booked 72t −4.81 = ON, phantoms 981t +56.24 = flagged, identity TRUE (v0.48.0+cc3a91c clean).
- **Asia (report):** stale 378t +15.8R (G −8.8 / −6.9), fresh 666t +.085 R/t, p .20 — nothing; stale shorts −15.1.
- **New York (report):** NY-c2 stale 1704t −51.6R, **fresh 68t +13.2R, WR 60.3, net-positive in both halves (IS +7.5 /
  HO +5.7)**; stage 1 TRUE; p .030 / .062 / **.133 HO → stage 2 fails**; cousin (age > 5) G +27.5 / +5.9 but its
  ON −5.0 (disagrees). First-bar-of-the-hour fresh NY setups 32t +.240 R/t. The program's second NY stage-1 row
  (after A2-NY) — a 68-trade slice; recorded as a NY lead (POSITIVES-grade), eligible for one pre-registered re-test
  on fresh data, not a rule. NY-noc2: stale G +74 / +59, ON −128.
- Family pair C3 + C4 (2 × p ≤ .10): not reached by either.
- **Not tried:** "fresh" with a tolerance (the raid 1-5 bars earlier counts as fresh — that bucket is London's best,
  post-hoc; a keep-only wording would be a new numbered test on the reserve); the previous TWO hours as the level;
  the NY fresh-raid slice as a pre-registered NY cell; the same feature on a 15m / 30m hour (K7 says the :00 anchor
  matters). **Next:** C2 (inverted FVG, build; WO#12).

Plain language: in London the "Silver Bullet" idea that the trade is the candle that raids the previous hour's high
is backwards for S6 — those 72 candles lose (40 % win rate in the holdout); the money is in the hour that has
ALREADY raided, best of all a few minutes after the raid. In New York the raid candle looks good (68 trades, 60 %)
but the second half does not beat random — a lead to watch.

### T46.C2 — inverted fair value gap (IFVG) as a second gating zone — engine, scored 2026-10-27 (WO#13)

Definition D (PREREG §6): a gap first broken on a close through its far edge becomes an inverted zone (broken
up-gap → resistance for shorts, broken down-gap → support for longs) until a close back through its original side
or 240 min; `fvg_inversion: or` installs a setup if the sweep candle closes inside the live gap OR inside the
inverted zone of its side; everything else S6. Cousins: (a) `only` (inverted zones alone), (b′) zone age ≥ 10 min,
(c) `any` side. Role tested: selection (a new setup source), engine (v0.49.1+270e3c9, clean; `off` identity with
S6 byte-for-byte; 257 tests). Definition status: the video's (the trader's FVG rule is pending); sample 20/20
confirmed by the main session on the user's behalf, 2026-10-27, with the pre-outcome note that zones are used young
(median age ≈ 6 min). Occupancy reconciliation exact; shared trades 0 mismatches.

- **T46.C2 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3, IS +32.8 / HO +39.4): ON `or` 1242t, WR 54.2,
  **+76.2R (IS +40.3 / HO +35.8; Δ +7.5 / −3.6)**; years not worse 3/7; gross R/t +.078 (OFF +.086). The **added
  trades (306, inverted-zone-only) earn −0.2R, WR 51.1, gross +.017 R/t — IS +3.1 / HO −3.4 (gross −.0002)**: the
  added set fails the pre-registered "net > 0 and gross > 0 in both halves" condition; bootstrap vs random S6 draws
  of the same count p .90 (reverse p .10 — the added trades are WORSE than S6's own, null mean +21.5R); lost base
  trades 115 (−2.3R, immaterial). Cousins: `only` +7.1 (+5.5 / +1.6) > 0 both halves; min-age-10 Δ −2.5 / +2.9
  (sign disagrees); `any` Δ +9.2 / −9.0 (added 430t −9.2, reverse p .025). The IS gain is the base's own trades
  re-timed by occupancy (fvg-sourced +34.6 vs OFF IS +32.8) plus coin-flip additions; without the best ON year the
  gain is −1.7. MDE: the added-set test could see ≈ .24 R/t (≈ 59R) — uninformative for a small positive effect;
  the sign of the added set is flat-to-negative.
- **T46.C2 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): ON 1273t +37.9 (Δ +0.1 / **−13.6**); years 1/7;
  gross +.046; **added 279t −7.4R, WR 49.6, gross −.010 (IS −1.3 / HO −6.0)**; bootstrap p .89; lost 61 base trades
  +8.1R (the added trades also displace good ones). Cousins: `only` −11.0 (−2.6 / −8.4) negative both halves;
  min-age-10 Δ −0.6 / −0.3; `any` +23.8 (Δ +7.4 / −35.0, dd HO 37.1 > 2×, added 510t −26.2, reverse p .011). MDE
  ≈ .22 R/t (≈ 55R) — uninformative below that; sign negative.
- **New York (report rows, not verdict cells):** NY-c2 ON −22.8 vs −38.4 (Δ +18.5 / −2.8; ON < 0 both halves);
  **the added trades are NY's best population: 565t +35.0R, WR 53.7, gross +.075 R/t (IS +26.8 / HO +8.2),
  bootstrap p .022 (IS .017 / HO .22)**; `only` 735t **+23.8R (IS +18.9 / HO +5.0), dd 16 / 19, net-positive in both
  halves on inverted-gap setups alone** (shorts +34.0, longs −10.2); `any` added 974t +27.9 (p .06); min-age-10 kills
  it (ifvg 136t −4.9). NY-noc2: `only` 3448t −24.8 (vs −261 for S6's own gate), `or` −285.7. **This is the third NY
  stage-1-grade row of the program (after A2-NY and C4-fresh-NY) and the first NY cell that is net-positive in both
  halves on a full rule set (`only`, 735 trades); the HO half is +5.0R (p .38 against random S6 draws) — a lead,
  not a rule.** Recorded as a NY lead (POSITIVES-grade): "inverted-gap setups in New York", eligible for ONE
  pre-registered test as a NY primary (C2-NY `only`, cousin `or`) on this base with the reserve as the sign-check —
  not re-run here (anti-churn; NY is a report row in this entry).
- **Not tried:** a minimum zone AGE as the primary (the video's "after a period of consolidation" — the min-age-10
  cousin removes 70-80 % of the inverted setups and is flat in Asia/London, negative in NY); the inverted zone's CE
  instead of the whole zone; inversion defined by a CE close (C3's rule); the zone surviving a close back through
  (never dies); a breaker block (lane B §5) which is the same object at the swing scale; C2 × B1 (OB open inside the
  inverted zone). **Next:** Wave-2 closing summary below; C5 (volume imbalance) stays unbuilt (PLAYBOOK: after C2's
  verdict; prior ≈ 5 %, tiny zones) unless the user asks.

Plain language: letting S6 also trade sweeps that close inside a gap price had already broken through adds about
30 % more trades in Asia and London — and those extra trades are coin flips (Asia −0.2R on 306, London −7.4R on 279)
that also push a few good base trades out of the way. The idea does nothing for the two traded markets. In New York,
where S6 loses, the inverted-gap setups alone are slightly profitable in both halves (735 trades, +24R) — the best New
York number the program has produced, still a lead and not a rule.

---

## Wave 2 — closing summary (2026-10-27)

**Tally: 6 of 6 primary cells scored (B1 Asia / London / NY, C4 London, C2 Asia / London) — 0 PASS; 0 stage-1
passes among the verdict cells.** Program total after Waves 1-2: 30 primary cells, 0 PASS, 1 stage-1 pass (A2-NY,
Wave 1). Two MINOR + one PATCH engine versions (0.48.0 `line_mode`, 0.49.0 `fvg_inversion`, 0.49.1
`fvg_inversion_min_age_min`), all default OFF, identity with S6 proved byte-for-byte at each; S6 unchanged.

What Wave 2 established:
1. **The OB-open line is worse than S6's line in every market (B1)**, informatively so (−50R Asia HO, −45R London):
   the videos' level is usually deeper and gets in later and further from the sweep; the cheat-sheet's lowest-low
   line is no better (Q12 answered numerically). The videos' stop on the manipulation high is worse again (K4).
2. **London is carried by the raided hour, not the raid candle (C4):** the 72 "fresh raid" setups lose (WR 46, HO
   40); the best London bucket is a setup 1-5 bars AFTER the hour's raid (+.128 R/t, WR 58). Together with Wave 1's
   six reverse signs this is the P29 family's shape: London likes setups inside an hour that has already moved —
   mid-sized excess, not the largest. **Still post-hoc; the family's one pre-registered test (A3 ACC) did not pass.**
3. **The inverted gap adds coin flips in Asia and London (C2)** and displaces a few good trades; zones are used
   within minutes, not after consolidation.
4. **New York keeps producing stage-1-grade signs without a pass:** A2-NY (draw-state veto, ON +15.5 / +0.7),
   C4-fresh-NY (68t +13.2, both halves > 0), **C2 `only`-NY (735t +23.8, IS +18.9 / HO +5.0, the first full-rule NY
   cell positive in both halves)**, A3's direction (both halves, ON still < 0). None beats its HO null. The honest
   reading: NY is where S6's own gate is worst (no-c2 −261R), so almost any different selector looks better there;
   the three leads are unrelated mechanisms (draw side, raid freshness, inverted zone) and small. If the user wants a
   NY line of work it should be ONE pre-registered NY package (e.g. C2 `only` as the NY setup source, with A2's
   draw-side veto as its cousin) judged on the reserve — not three separate re-runs on this base.

**Wave 3 (conditional, PLAYBOOK §2) after Waves 1-2:** B3 (mean-threshold entry) — gate not met (B1 failed) → not
built; B5 (A+ package) — gate not met (B1 and B2 failed) → not built unless the user asks for the whole model
explicitly; C1 engine / C1-PM / C1w — not built (stage 0 negative both halves); A6 (bias-draw target) — gate met for
NY only (A2-NY stage 1), recommendation: do not build; C6 (`flatten: day` on S6) — never gated on anything, one
flag, P2-X, low prior: the only Wave-3 item with no dependency, runnable if the user wants the ledger complete;
C5 (volume imbalance) — after C2's verdict it has no support (same code path, tiny zones) → not proposed.

**Trader questions now carrying numbers:** Q12 (first open vs lowest low vs setup extreme: +22 / +25 / +72 Asia,
+6 / +23 / +51 London), Q22 (one-tick sweeps trade like the rest), "raid candle or raided hour" (the hour, London).
Open and definition-changing if answered: Q10/Q16 (session ranges and levels), Q20/Q21/Q23 (CISD / doji / OB series),
the trader's own FVG invalidation rule.

**Recommended next steps for the main session** (not work orders): commit `wave2/` (PREREG, VERDICTS, WO8-13, the
analysis scripts and results JSONs; run CSVs are large — keep those already archived under `research/results/T46/`);
START_HERE §0 line for T46 Waves 1-2 (30 cells, 0 passes; the London "raided hour" shape; the three NY leads);
IDEAS.md / POSITIVES.md entries (B1 negative result is itself a finding; C2-only-NY and C4-fresh-NY as NY leads);
BACKLOG Q20-Q23 + the numbers for Q12/Q22. Then ask the user: (i) C6 for ledger completeness, (ii) a single
pre-registered NY package on the reserve, (iii) a single pre-registered London keep-only wording for the P29 family on
the reserve, or (iv) stop here and return to the forward test of S6 — my recommendation is (iv), with (ii)/(iii) as
reserve-only sign-checks that cost nothing until 2026-10-02+ data has accumulated.

Wording reminder (skill): every entry "did not pass under THIS definition, on THIS base, over THIS window"; none is closed.
