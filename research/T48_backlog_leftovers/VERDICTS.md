# T48 — verdicts (written by the Fable work manager, one entry at a time, in PREREG §4 order)

Base S6 per-market cells, window 2020-01-01 → 2026-10-01, phantom identity (G = −Σ net R of flagged trades), rules in
`PREREG.md`. Each verdict: `T48.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6, window W:
<numbers>. MDE: … Definition status: … Role: … Not tried: … Next: …` + one plain sentence for the user.

## Gate record (filled from WO#1 before any scoring)

| entry | definition confirmed (who / date / k of 20) | power label per judged market, full-rule MDE G | base / cross-checks |
|---|---|---|---|
| T48.1 B27 | main session on the user's behalf, by code / 2026-10-27 / 20 (NY) + 20 (London); visual check not done | London sign row (60.2R); NY sign row (not reached — planting design cannot move the kept set) | NY-c2 identity byte-exact at v0.53.0+1587e77; against20 ⇔ T37 size_raw 0.5 on 100 % |
| T48.2 B29 | same / 20 (London) | London underpowered (37.2R ≈ .34 R/t ≈ 17 WR pts) | flag rows identical to T37.D pooled.csv opex_short (81) |
| T48.3 B33 | same / 20 (London) + 20 (Asia); vol24 = 1,440 TRs ending AT the fill bar | Asia underpowered (46.8R); London underpowered (52.0R); NY sign row (not reached); cap24 Asia sign-only (IS k 16) | cap18 counts 9/9 as expected; Jaccard vs T37.A arm-time phantoms flag12 .93-.96, flag18 .50-.64 |

Ruling (PREREG §7): the battery runs as a screen. Sign rows and underpowered cells: a non-pass is uninformative below
the MDE; only a stage-2 PASS with its cousin counts, and then as a reserve lead. Base and T37 origin lists are the
same trades (0 differing rows, 6 pairs). No outcome was read in WO#1 (commit 3c4ee1c).

## Verdicts

### T48.1 (B27) — phantom veto of trades AGAINST the NQ 20-day drift — scored 2026-10-27 (WO#2)

Definition D: r20 = ln(close_D / close_{D−20}) of the 15:59 close, D = latest trading day before the session date;
flag = (long and r20 < 0) or (short and r20 > 0); phantom (slot held, no order). Cousin: the same on 10 days. Role
tested: selection (side veto), phantom form; the source's tilt form is a report row (reproduced T37.C4P within
±0.04R in all 9 cells — same trades, same data). Definition status: guessed (brainstorm definition, no trader
question); sample 20/20 NY + 20/20 London by code, main session on the user's behalf, 2026-10-27; visual check not
done. Null: side-stratified trade-matched, 2,000 draws, seed 1 (unstratified beside it). Power: London sign row
(full-rule MDE .23 R/t ≈ 11 WR pts ≈ 60R); NY sign row (MDE not reached by the planting design).

- **T48.1 / LONDON: DID NOT PASS** — definition D, base S6 London (1053t +51.4), window 2020-01 → 2026-10: flagged
  524t (241 IS / 283 HO) −1.0R, WR 51.0 vs kept 56.1; **G −6.3 IS / +7.3 HO** (stage 1 fails: G_IS < −3); years ok
  5/7; p_strat .047 / .244 / .059; cousin r10 G −15.9 IS / −5.6 HO (disagrees in both halves). Flagged R/t −.002 vs
  kept +.104: the against-drift London trades are coin flips, the with-drift ones carry London — which is also why the
  T37 tilt (+6.1 / +20.0 normalised) looked better than the veto: it rewards the with-trades rather than removing
  losers. MDE: a gap ≥ .23 R/t (~11 WR pts, ≈ 60R) would have been found 80 % of the time — **uninformative below
  that**; the observed gap (−.11 R/t) is half of it and in-sample it points the wrong way. Not tried: a dead band
  on |r20|, 40-day, one-sided wordings — the drift family's one re-test is spent (anti-churn). Next: nothing in
  London from this family on this base; the forward log records the drift sign anyway (START_HERE §0).
  Plain language: in London, trading against the 20-day trend is neither better nor worse than trading with it;
  vetoing it did not pay in 2020-23.
- **T48.1 / NEW YORK (c2): DID NOT PASS stage 2 (narrowly) — stage 1 PASS** — base NY-c2 (1772t −38.4): flagged 853t
  (414 / 439) **−71.0R**, WR 46.7 vs kept 52.5; **G +30.6 IS / +40.4 HO, ON +6.0 IS / +26.6 HO** (NY net-positive in
  both halves — the stage-1 NY rule holds), years ok 6/7, kept gross/t +.049; **p_strat .0095 ALL / .1034 IS /
  .0095 HO** — the IS half misses the ≤ .10 clause by .003 (unstratified .009 / .106 / .017); cousin r10 G +43.4 IS /
  +5.6 HO (agrees in sign; its ON is −8.2 in HO). Concentration: the top 5 % (43 flagged losers) supply 63 % of G;
  49.7 % of G is from 2025-26 (2026 alone +25.8 of +71.0); dd IS 50.7 → 24.2, HO 39.1 → 12.2. **The long side carries
  it**: against-drift longs 358t −47.5R (WR 43.9; HO 155t −30.6R, WR 40.9), report row p_strat .0035 / .148 / .001;
  against-drift shorts 495t −23.5R, p .24. MDE: not measurable for NY by the planting design; the observed G is 3.4
  noise SD above the null mean, pooled p .0095. Overlap with T46.A2-NY (the other NY lead): Jaccard .30, ∩ 372 vs
  371 expected — **two near-independent NY vetoes, both net-positive in both halves, both failing one half's null**
  (A2 failed HO, this fails IS). Definition status guessed; role selection. Not tried: the 40-day window, a dead
  band, the long-side-only veto as a primary (seen post hoc, p .148 IS — not a pass either), the A2 ∪ drift package.
  **Next: lead P43 → the pre-registered reserve look (≥ 100 flagged NY-c2 trades from 2026-10-02, sign of G vs the
  same null); no adoption, no further variants on this data (anti-churn).**
  Plain language: in New York, trades against the 20-day trend lost 71R over 6.75 years and removing them would
  have made New York profitable in both halves — but the 2020-23 half does not quite beat random removal (p .103
  vs the .10 bar), the gain is concentrated in a few big losers and in 2026, and this is the same data the lead
  came from. It stays a lead to check on fresh data.
- **T48.1 / ASIA (report row, not a verdict):** flagged 488t +44.3R (WR 55.4), G −44.3 (IS −20.6 / HO −23.7), years
  ok 1/7, reverse p .36 — the against-drift Asia LONGS are Asia's best trades (279t +44.0R, WR 58.7), the shorts
  neutral (+0.3). Consistent with T38 (Asia longs below the 20-day SMA are S6's best) and the P24/P28 "post-stress
  dip-buy" family; not a new lead, not significant, no entry booked.

Ledger: T48.1 — 2 verdict cells, 1 stage-1 pass (NY), 0 full passes. Lead booked: **P43** (NY against-drift veto,
long side; reserve only).

### T48.3 (B33) — fill-time floor-relative stop cap, phantom when R > max(18, 2.0 × vol24) — scored 2026-10-27 (WO#3)

Definition D: at the fill, R = the trade's final swing R, vol24 = the engine's mean 1m TR of the 1,440 bars ending at
the fill bar; flag = R > max(18, 2.0 × vol24); phantom. Cousin: cap floor 24. Report rows: cap floor 12 (≈ T37.A's
wording at the fill), diff1218 (flagged at 12 and not at 18 = the quiet-night narrow stops). Role tested: entry
filter (veto), phantom form — the source's role; the risk-tool reading (dd) is a report. Definition status:
guessed (the trader was not asked whether they decline a wide stop); samples 20/20 London + 20/20 Asia by code,
main session on the user's behalf, 2026-10-27; visual check not done. Null: side-stratified trade-matched, 2,000
draws, seed 1. Power: Asia and London underpowered (full-rule MDE 47R / 52R), NY sign row (not measurable by the
planting design). Fill-time vs T37.A's arm-time sets: cap12 Jaccard .93-.96 (the same object), so the arm-vs-fill
timing is not what changed; the cap FLOOR is.

- **T48.3 / ASIA: DID NOT PASS** — definition D, base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged 170t
  (49 IS / 121 HO) +1.6R; G −0.6 IS / −0.9 HO (stage 1 fails: neither half > 0); years ok 4/7; p_strat .169 / .246 /
  .241; cousin 24 G +0.2 IS / −1.1 HO (sign-only there, IS k 16). The capped Asia trades are average (R/t +.009 vs
  kept +.081), not losers; diff1218 (147 quiet-night narrow stops) +10.8R — the lead's mechanism ("those were good
  trades") holds in Asia, but removing the wide ones gains nothing. Risk-tool row: dd IS 9.4 → 7.9, HO 15.2 → 13.0 at
  a cost of +0.6 / +0.9R — a small, cheap drawdown trim, not an edge. MDE: a gap ≥ .33 R/t (~16 WR pts, ≈ 47R) would
  have been found 80 % of the time — **uninformative below that**. Not tried: tr120 / pdr as the vol measure, the
  arm-time floor-relative cap (needs `max_r_vol_floor`), a size reducer — the stop-cap family's one re-test is spent
  (anti-churn). Next: nothing in Asia from this family on this base.
  Plain language: in Asia, trades whose stop is wide for the night's volatility are ordinary trades; skipping them
  neither helps nor hurts.
- **T48.3 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 297t (132 / 165) +4.1R; G +0.0 IS / −4.2 HO
  (stage 1 fails: G_HO < −3); years ok 4/7; p_strat .242 / .207 / .395; cousin 24 G +3.4 IS / −8.6 HO. IS splits by
  side (flagged longs +9.7, shorts −9.7) — noise-shaped. cap12 G −3.6 (p .077 / .151 / .161 — T37.A's "below average,
  not negative" again); diff1218 G +0.6. Risk-tool row: dd 22.8 → 22.1 IS, 14.9 → 13.7 HO at 0.0 / +4.2R cost. MDE:
  ≥ .24 R/t (~12 WR pts, ≈ 52R) — **uninformative below that**. Not tried / next: as Asia.
  Plain language: in London the wide-stop trades are slightly positive; capping them costs a little in 2023-26.
- **T48.3 / NEW YORK (c2): PASS on 2020-26 under the pre-registered rule — research lead, confirmation on the fresh
  reserve only; NOT an adopt-candidate** — base NY-c2 (1772t −38.4, IS −24.6 / HO −13.8): flagged 870t (410 / 460)
  **−86.3R**, WR 45.6 vs kept 53.6; **G +47.7 IS / +38.6 HO, ON +23.1 IS / +24.7 HO** (NY net-positive in both
  halves), **7/7 years** not worse, kept gross/t +.071; **p_strat .0005 ALL / .007 IS / .016 HO** (unstratified .0005 /
  .0075 / .021); **cousin cap24 G +14.1 IS / +33.2 HO — same sign in both halves (the pre-registered cousin clause
  holds)**, though the cousin itself does not make NY positive in IS (ON −10.5, p .293). Both sides lose when
  flagged (longs 465t −32.5, shorts 405t −53.8; HO shorts −36.9 vs kept +25.0). dd IS 50.7 → 14.8, HO 39.1 → 12.1.
  Family-wise: p .0005 survives the 6 verdict cells of T48 and the T37.A family (~14 looks) by any correction.
  **Honest caveats, written now:** (i) the gain sits in ONE width bucket — R 18-24 pt flagged 404t −43.2R (IS −34.2),
  while 24-30 / 30-36 / 36-42 / 42+ are −6.6 / −7.9 / −17.3 / +0.7, and the R/vol24 shape is NOT monotone (4.0+
  397t +6.9); the cousin halves for exactly that reason (it un-flags 18-24). So the finding may be "NY stops of
  18-24 pt lose", a point-width effect, rather than "wide for the night's vol". (ii) The top 5 % (44 losers) supply
  52 % of G; 38 % of G is from 2025-26. (iii) diff1218 (451 quiet-night narrow stops) is **+38.6R, WR 55.3, reverse
  p .005** — the lead's mechanism is real in NY: T37.A's arm-time 2.0 cap vetoed those winners (arm-only set +42.5R),
  which is why T37.A's NY row was weaker. (iv) NY is not traded; NY cells have inverted on neighbouring wordings
  before (T46, T47). (v) The reserve has no NY trades logged yet. MDE: not measurable for NY (design); the observed
  G is 4.1 noise SD above the null mean. Definition status guessed; role entry filter.
  Not tried (post-hoc report rows ordered in WO#4 before the lead is booked): an ABSOLUTE 18-pt cap (R > 18 regardless
  of vol — the confound named in (i)); the vol-only wording (R > 2·vol24 with no floor = cap12, G +47.7 but p .149 —
  weaker, so the floor matters); the engine phantom identity (booked = base − flagged) via the existing
  `ext_flags_file` path (no code). Not tried and deferred: the arm-time floor-relative cap (`max_r_vol_floor` option)
  — only needed for a live NY deployment, which is not on the table; a separate numbered test if it ever is.
  **Next: lead P44** → (1) WO#4 confirmation rows; (2) the pre-registered reserve look (≥ 30 flagged NY-c2 trades
  from 2026-10-02, sign of G vs the same null; NY must be run on the reserve explicitly since it is not traded);
  (3) if the reserve agrees AND the absolute-cap row shows the vol-relative part adds something, a NY package
  pre-registration (cap18 ∪ A2 ∪ drift are three near-independent NY vetoes — overlap with B27 at the independence
  expectation, ∩ 413 vs 419) for a forward shadow — not before.
  Plain language: in New York, trades whose stop is wider than 18 points and wider than twice the recent 1-minute
  range lost 86R over 6.75 years; skipping them would have turned New York from −38R into +48R, every year not
  worse, and random removal of the same number of trades matches it fewer than 1 time in 1,000. It is the first
  New York rule to pass every pre-registered gate — but the gain comes almost entirely from stops of 18-24 points,
  which is a narrower and stranger claim than "wide for the volatility", half of it from 44 big losers, and it was
  measured on the same history every other New York idea failed on. It is a lead to confirm on fresh data, not a
  rule.

Ledger: T48.3 — 3 verdict cells, 1 stage-1 pass (NY), **1 full pass (NY, unconfirmed; lead P44)**.

#### T48.3 / NEW YORK — confirmation rows (WO#4 Part A, post hoc, 2026-10-27) and the final P44 note

- **Engine phantom identity: exact.** `t31_ny_c2` + `filter_action phantom` + `ext_flags_file flags/B33_cap18_NEWYORK.csv`
  at `v0.53.0+2e623f0` (clean): booked 902t +47.87 (IS 443t +23.15 / HO 459t +24.72), phantoms 870t −86.29, all
  `ext_flag:B33_cap18`; booked ∪ phantoms = the base list, 0 differing rows. The scorer's number is the engine's.
- **Absolute-cap confound (abs18 = R > 18 pt regardless of vol):** 990 flagged −76.9R, G +45.2 IS / +31.6 HO, ON +20.6 /
  +17.8, 7/7 years, p_strat .004 / .017 / **.056**; abs24 G +10.1 / +21.4 but ON −14.4 IS. The 120 trades that abs18 flags
  and cap18 does not (wide in points, normal for the vol) are mild winners (+9.4R, WR 54.6, reverse p .13). **Reading: the
  bulk of P44 is "NY stops wider than 18 points lose" (+76.9 of +86.3); the vol-relative clause adds +9.4R by keeping
  120 winners and tightens HO from p .056 to .016.** The vol clause is a real but second-order refinement; the
  simpler wording would also have passed the rule (abs18 p .004 / .017 / .056 — HO at the edge of the ≤ .10 clause).
- **Width buckets by half (all NY-c2 trades):** 12-18 pt +27.5 IS / +12.4 HO (R/t +.074 / +.035); 18-21 −21.6 / −5.9
  (IS R/t −.18, WR 41); 21-24 −13.5 / −4.4; 24-30 +1.4 / −8.4; 30+ −11.5 / −13.0. The IS gain comes from 18-24, the HO
  gain from 24+ — the carrying bucket moves between halves, so "wide stops lose in NY" is the consistent statement,
  "18-24 pt" is not. Per-year cap18 share .39-.57, no trend; the 18-24 share is .17-.26 every year.
- **New caveat (method law, START_HERE §5):** the kept set is the SMALL-stop set (12-18 pt, 58 % of NY-c2's trades) —
  exactly the R range where bar-level fills are least trustworthy (same-bar credit is a function of R; `defer` is on,
  but the "judge small-R configs on ticks" law applies). A NY rule whose profit lives in 12-18-pt stops needs the
  tick months, which are lost and not to be re-bought for now (user, 2026-10-05). **P44's status is therefore: PASS on
  bars under the pre-registered rule; reserve sign-look pre-registered (both wordings, cap18 and abs18, as sign rows,
  ≥ 30 flagged NY-c2 trades from 2026-10-02); tick-exactness BLOCKED; not a deployable rule.**

### T48.2 (B29) — London opex-week shorts, phantom veto — scored 2026-10-27 (WO#4)

Definition D: monthly opex = the 3rd Friday; week = [Sunday 18:00 ET before, Friday 18:00); London shorts whose
setup-candle time falls in the week; phantom. Cousin: the non-quarterly months only. Role tested: entry filter
(veto), the source's role. Definition status: guessed (brainstorm, calendar-mechanical); sample 20/20 by code, main
session on the user's behalf, 2026-10-27; visual check not applicable. Null: side-stratified trade-matched (shorts
drawn from shorts), 2,000 draws, seed 1. Power: underpowered (full-rule MDE .34 R/t ≈ 17 WR pts ≈ 37R).

- **T48.2 / LONDON: DID NOT PASS (stage 2)** — definition D, base S6 London (1053t +51.4), window 2020-01 → 2026-10:
  flagged 124t (58 IS / 66 HO) **−9.1R**, WR 46.5 vs kept 54.6 — reproduces T37.D's component exactly; **G +5.0 IS /
  +4.1 HO, ON +30.9 / +29.6** (stage 1 holds: 6/7 years, kept gross/t +.081); **p_strat .0605 ALL / .0815 IS / .2214
  HO** (the pooled clause misses .05, HO misses .10); cousin non-quarterly G +4.0 IS / **−0.2 HO** (disagrees). The
  top 5 % (7 losers) supply 80 % of G; opex-week LONGS are average (+6.8R, G +2.0 / −8.8) so the effect, if any, is
  short-specific as the brainstorm said; by weekday Monday is the worst (20t, WR 36.8) — too few to read. Asia report
  row G −3.4 (p .57), NY-c2 G +3.2 (p .57): nothing elsewhere. MDE: a gap ≥ .34 R/t (~17 WR pts, ≈ 37R) would have
  been found 80 % of the time; the observed gap is .14 R/t — **uninformative below the MDE**, and it is the same 124
  trades the lead came from. Not tried: the expiration day only, the post-opex week, weekly expiries, the NY window
  from 08:30 — the event family's one stand-alone re-test is spent (anti-churn). Next: the flag file is registered
  for the forward log; a reserve look only if ≥ 20 flagged London shorts accrue (≈ 1.1 yr) and nothing better is
  pending — low priority.
  Plain language: London shorts in options-expiration weeks lost 9R over 6.75 years, but seven trades make up most
  of it and random removal of 124 shorts matches it about 1 time in 16 — too small and too thin to act on.

Ledger: T48.2 — 1 verdict cell, 1 stage-1 pass, 0 full passes.

---

## Closing summary (2026-10-27)

**T48: 6 verdict cells (+ 6 cousins, 13 report rows), 3 stage-1 passes (B27-NY, B33-NY, B29-London), 1 full pass (B33-NY,
unconfirmed).** Two of the three stage-1 passes were post-hoc leads re-scored on the trades they came from (B27-NY,
B29), so their stage 1 was pre-determined; the new information was the side-stratified null and the cousin, and both
failed one clause (B27-NY IS p .103, B29 HO p .22 + cousin). B33-NY is the one genuinely new result: a cap floor above
the entry floor turned T37.A's NY row (phantom 2.0: IS +7.4 / HO −2.1, not positive) into a cell that passes every
pre-registered gate (p .0005 / .007 / .016, 7/7 years, cousin same sign, engine identity exact). Its honest shape:
mostly "NY stops wider than 18 pt lose" (abs18 +76.9 of +86.3), the vol clause a +9.4R refinement; concentrated (top
5 % = 52 % of G); the kept set is the small-stop set (bars-unjudgeable without ticks); NY is not traded and has no
accepted rule; same history as every failed NY idea. **S6 unchanged. 0 adoptions.**

Pattern worth recording (not a verdict): New York now has three near-independent phantom vetoes, each net-positive in
both halves on the NY-c2 cell — T46.A2 (against the day's PD draw; failed HO null), T48.1 (against the 20-day drift;
failed IS null by .003), T48.3 (wide stop; passed) — pairwise overlaps at the independence expectation. The obvious
next pre-registration is a NY package, but it would be built from three looks at the same 1,772 trades; the reserve
(NY run explicitly, since it is not traded) and tick data are the only arbiters. Not before.

What was NOT tried (per family, for a later base): drift — dead band, 40-day, long-side-only primary, A2 ∪ drift;
opex — day-only, post-opex week, weekly expiries, NY 08:30 window; stop cap — tr120 / pdr vol measure, arm-time
`max_r_vol_floor` option, size reducer, cap on NY scoped with the other NY vetoes, ticks.

### Lines to apply (main session)

**`research/BACKLOG_RESEARCH.md`** — TESTABLE-NOW rows:
- B27 status → `T48.1: London DID NOT PASS (G −6.3 / +7.3, p .047 / .244 / .059, cousin r10 negative); NY stage-1 pass (ON +6.0 / +26.6), DID NOT PASS stage 2 (IS p .103), lead P43 (reserve). Family spent.`
- B29 status → `T48.2: DID NOT PASS stage 2 (p .0605 / .0815 / .221, cousin HO −0.2); underpowered (MDE 37R); 7 losers = 80 % of G. Family spent; flag file registered for the forward log.`
- B33 status → `T48.3 (fill-time flag form, floor 18 — max(12,…) shown vacuous): Asia / London DID NOT PASS (G ≈ 0); **NY PASS on 2020-26 (G +47.7 / +38.6, ON +23.1 / +24.7, p .0005 / .007 / .016, 7/7 yrs, cousin 24 same sign, engine identity exact) — lead P44, unconfirmed; mostly an absolute 18-pt cap (+76.9 of +86.3); kept set = 12-18-pt stops → ticks needed.** Family spent.`
- Ledger row: `| T48 | 6 (B27 L+NY, B29 L, B33 A+L+NY; + 6 cousins, 13 report rows) | 3 (B27-NY, B33-NY, B29-L) | **1 (B33-NY — unconfirmed; bars-only, reserve + ticks)** |` and the total line → 62 / 17 / 2 (both unconfirmed).

**`research/POSITIVES.md`** — new rows:
- `| P43 | T48.1 | **NY-c2: phantom trades AGAINST the NQ 20-day drift** (r20 of the 15:59 close, D < session date) | flagged 853t −71.0R (WR 46.7); ON +6.0 / +26.6 vs −24.6 / −13.8, 6/7 yrs; carried by against-drift LONGS (358t −47.5, WR 43.9); cousin r10 same sign | side-stratified null p .0095 / **.103 IS** / .0095; top-5 % = 63 % of G; half of G from 2025-26; Jaccard .30 with A2-NY (independent) | **moderate-weak** — stage 1 pass, IS null missed by .003; reserve only (≥ 100 flagged NY trades) |`
- `| P44 | T48.3 | **NY-c2: phantom when the stop at the fill is > max(18, 2·vol24)** (fill-time floor-relative cap) | flagged 870t −86.3R (WR 45.6); **ON +23.1 / +24.7 vs −24.6 / −13.8 (+47.9 vs −38.4), 7/7 yrs**, dd 50.7 → 14.8 / 39.1 → 12.1; cousin floor 24 same sign; engine phantom identity exact | side-stratified null **p .0005 / .007 / .016**; absolute 18-pt cap alone +76.9 (p .004 / .017 / .056) — the vol clause adds +9.4R; top-5 % = 52 % of G; IS carried by 18-24-pt stops, HO by 24+; kept set = 12-18-pt stops (bars-unjudgeable) | **moderate** — the first NY cell to pass stage 1 + 2 + cousin; unconfirmed (same history, NY untraded); reserve sign-look (cap18 and abs18) + ticks before any package |`
- `| P45 | T48.3 | Asia / London / NY: the quiet-night NARROW-stop trades T37.A's arm-time cap vetoed are winners (diff1218: NY 451t +38.6R rev p .005; Asia 147t +10.8; London +0.6) | the lead's mechanism confirmed in NY and Asia | post hoc; it is why T37.A's cap under-performed | **weak** — explains T37.A, no rule |`

**`docs/START_HERE.md` §0** — new bullet after T47:
`- **T48 (2026-10-27 overnight, backlog leftovers B27 / B29 / B33, `research/T48_backlog_leftovers/`):** three phantom re-scores on S6 with side-stratified nulls, 6 verdict cells, 0 adoptions. B27 drift veto: London DID NOT PASS, NY stage-1 pass / IS null .103 (lead P43). B29 London opex-week shorts: DID NOT PASS, underpowered. B33 floor-relative stop cap: the backlog wording max(12, k·vol24) is vacuous (every base trade is ≥ the floor); re-derived as max(18, 2·vol24) at the fill — Asia / London DID NOT PASS, **NY PASS on 2020-26 (ON +23.1 / +24.7 vs −24.6 / −13.8, p .0005 / .007 / .016, 7/7 yrs, engine identity exact) — lead P44, unconfirmed**: mostly an absolute 18-pt cap, its kept set is 12-18-pt stops (needs ticks), NY untraded. NY now has three near-independent vetoes positive in both halves (A2 draw, drift, wide stop) — a NY package is the next pre-registration, judged only on the reserve (run NY explicitly) and ticks. Verdicts `T48_backlog_leftovers/VERDICTS.md`.`

### Proposed Wave 2 (not started; needs the user's go) — PREREG §6, updated

1. **NY package on the reserve (new):** cap18 (and abs18 as its sign cousin) ∪ A2 draw ∪ drift veto on NY-c2 — reserve
   only; prior moderate-weak (three same-data looks; small-stop kept set). Build the NY reserve run (not traded) first.
2. "Reason dies" exit (engine, P2-X) — low-moderate; never run in this wording.
3. Value-migration retest (H) — low-moderate; untested shape.
4. Second-slot build decision (runner-to-node, non-blocking runner B32) — mechanism moderate, cost a MINOR version.
5. Broken-level retest (C), stacked-level fade (A), POC range fade (F), moving POC target, prior-week / 16:00 anchors —
   low each (every T47 level object was a distance effect or a P29/P31 restatement).
6. TradingView visual check of the T46/T47/T48 definitions — needs the user; a definition-status upgrade, no prior.
