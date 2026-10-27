# T47 Wave L — verdicts (written by the Fable work manager, one entry at a time, in PREREG §4 order)

Base S6 per-market cells, window 2020-01-01 → 2026-10-01, phantom identity (G = −Σ net R of flagged trades), rules in
`PREREG.md` (§1 protocol, §2 entries, §7 gate record and rulings). Each verdict: `T47.<id> / MARKET: PASS | DID NOT
PASS | UNJUDGEABLE — definition D, base S6, window W: <numbers>. MDE: … Definition status: … Role: … Not tried: …
Next: …` + one plain sentence for the user. Never "closed / dead / nothing helps".

## Gate record (from WO#1, PREREG §7)

| entry | definition (who / date / k of 20) | power label (Asia / London / NY), full-rule MDE G | row type |
|---|---|---|---|
| VP2 | main session on the user's behalf, by code / 2026-10-27 / 20 — TradingView visual check not done | underpowered ×3 — 52.2R / 57.0R / n.r. | cells |
| VP7 | same / 20 | underpowered ×3 — 59.2R / 54.9R / n.r.; ≥ 50 % flagged | sign rows ×3 |
| VP8 | same / 20 | underpowered ×3 — 53.3R / 55.6R / n.r. | cells |
| VP9 | same / 20 | underpowered ×3 — 52.3R / 58.2R / n.r. | cells |
| VP4 | same / 20 | underpowered ×3 — 59.0R / 59.2R / n.r.; Asia ≥ 50 % and P31-restated (J .59) | Asia sign/P31 row; London, NY cells |
| VP6 | same / 20 | underpowered ×3 — 50.8R / 52.8R / n.r.; ≥ 50 % everywhere; Asia P31-restated (J .66) | sign rows ×3 |
| VP1 | same / 20 | underpowered by construction (n ≥ 2 < 5 %); δ80 .26-.32 R/t | sign rows ×3 |
| VP12 / VP14 | n/a | keep sets empty | UNJUDGEABLE (ruling §7a); any-touch = report row |

Ruling (PREREG §7): Wave L runs as a screen; non-passes are "uninformative below the MDE"; a stage-2 PASS stands.

## Verdicts

### T47.VP2 — don't trade into a node (phantom when a node lies on the path to the 1R target) — scored 2026-10-27 (WO#2)

Definition D: at the setup close, node set = developing-profile (18:00) HVN peaks ∪ {prior-RTH POC, prior-overnight
POC}; phantom when a node lies strictly inside the last 75 % of the path from the line to the 1R target (line ± 0.25R
… line ± R; R = the trade's stop distance, declared fill-time information). Cousins: fixed-point path 4-16 pt (VP2_f,
setup-time only), hlc3 allocation (VP2_h), prior VAH/VAL counted as nodes (VP2_a); report rows: strength ≥ .5 or
prior-POC only (n05), dev nodes only, exclusion start 0, VP3 "support under the short" (0.5R / 0.25R). Role tested:
entry filter (veto), phantom — the source's own role ("the trade would run into a node", V10/V17). Definition status:
the video's rule with our node parameters (HVN σ 2 pt, prominence .15, edge .5 — declared, not probed); sample 20/20
confirmed by the main session on the user's behalf BY CODE, 2026-10-27; the TradingView visual check was not done.
Null: side-stratified trade-matched, 2,000 draws, seed 1; `phantom-null` cross-check agrees (±.015).

- **T47.VP2 / ASIA: DID NOT PASS** — definition D, base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged
  286t (100 IS / 186 HO) +1.2R, WR 50.8 vs kept 56.0; **G −4.5 IS / +3.3 HO** (stage 1 fails: G_IS < −3; years ok
  3/7); p .085 / .27 / .10 (cross-check .069 / .28 / .097); cousin VP2_f (fixed 4-16 pt, 260t) G −5.2 / −7.7;
  VP2_h (hlc3, 498t) G −12.4 / −16.9; VP2_a G −5.9 / −1.8; n05 G −2.7 / −0.3 (years 4/7, p .14). Flagged R/t +.004
  vs kept +.094: the node-on-path trades are coin flips (flagged shorts 133t −4.8R, WR 48.8; longs +6.0R) — vetoing
  them neither gains nor costs. The one half-strength sign is the dev-nodes-only row in HO (G +10.4, p_HO .027) against
  G −11.9 in IS — a sign flip, noise-shaped. Node-kind split flips sign between halves too (prior-POC-only IS −.389 R/t
  on 19t vs HO +.285 on 25t). MDE: a gap of ≥ .25 R/t (~13 WR pts, ≈ 52R) would have been found 80 % of the time —
  **uninformative below that**.
- **T47.VP2 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 355t (154 / 201) +21.3R, WR 54.5 vs kept
  53.8; **G −0.8 IS / −20.5 HO**; years ok 2/7; p .62 / .20 / .85; VP2_f G −5.8 / −24.6 (reverse p HO .068); VP2_h
  G −1.6 / −26.1; VP2_a G −0.2 / −11.0; n05 G +2.9 / −25.9 (reverse HO .058). In the holdout the trades that run into a
  node are London's BETTER ones (HO flagged WR 56.2; prior-POC-first node 47t +.187 R/t, WR 61.4 — trading INTO a
  prior POC is good in London on a 47-trade cell). A London reverse sign → **charged to the P29/P32 family (PREREG
  §3.1), no lead booked**. MDE: ≥ .24 R/t (~12 WR pts, ≈ 57R) — uninformative below that.
- **T47.VP2 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 565t (273 / 292) −12.5R, WR 49.5;
  **G +19.3 IS / −6.8 HO**, ON −5.3 / −20.6 (NY rule fails: not net-positive), kept gross R/t −.007, years ok 5/7;
  p .49 / .19 / .79; VP2_f G +16.2 / −9.9 (disagrees); VP2_h G +15.4 / +11.2 (ON −9.2 / −2.7, p .41); VP2_a G +27.0 /
  −3.6. NY no-c2 (report): flagged 1662t −103.3R, G +51.3 IS / +52.0 HO, 7/7 years, p .16, ON still −157.7 — the ICT
  direction holds in the unfiltered NY stream without beating the null or making NY positive (the T46 pattern again).
  MDE: NY's full rule never reaches 80 % — uninformative.
- Descriptive (flagged trades): first-node strength buckets not monotone in any market (Asia .3-.5 −.111 / .5-.7
  +.118 / ≥ .7 −.025 R/t; London +.050 at ≥ .7, +.187 at prior-POC; NY all ≈ −.01 to −.06); node count on the path
  1 / 2 / 3+: Asia +.003 / +.038 / —, London +.052 / +.172 (17t) / —, NY −.007 / −.095 / +.266 (11t) — no shape.
  Exit kinds of flagged vs kept trades are the same mix (TP share .47-.51 both; SL .42-.49) — a node on the path does
  not change how S6 trades end. VP3 (support under the short, 0.5R) Asia 98t G −1.8 / −4.5, London 103t −4.0 / +1.5,
  NY 160t −0.4 / +11.0 (p .28); VP3_c (0.25R) 36-86t, nothing above noise (NY +9.6 / +2.0, p .14). VP3 is not promoted.
- Engine confirmation (Asia, pre-named): booked 758t +71.01 (IS +28.3 / HO +42.8) = ON; phantoms 286t +1.24 = the
  flagged set; trade-by-trade identity TRUE. Stamp `v0.49.1+dbb55dc`, clean tree (engine diff vs the base = T46
  Wave-2 options, default OFF; base lists byte-identical at v0.49.1).
- Cousin rule: VP2_f and VP2_h agree with the primary in sign in Asia and London (all negative) — the non-pass is not
  approximation- or fill-time-dependent; in NY the halves disagree in every wording.
- **Not tried:** node EDGES (rather than peaks) as the path object; the path to the STOP (a node behind the stop —
  VP11's object, E-stage); the dev4 (16:00) or prior-RTH node set; node strength as a size tilt instead of a veto;
  the source's own use of the node as a TARGET (VP10: take profit at the node rather than skip — the exit role,
  E-stage, P2-X rules); London "trade into a prior POC" keep-only wording (post-hoc, P29 family, reserve only);
  VP3 as a primary on a base with more trades near nodes. **Next:** VP7 (WO#3).

Plain language: in S6, having a volume shelf (a high-volume node or yesterday's POC) between the entry and the
1R target makes no difference — in Asia those trades break even (removing them neither helps nor hurts), in London
they are slightly BETTER in the holdout (the same "London likes the harder-looking trade" pattern as T46), and in New
York the sign flips between halves. Only a very large effect could have been seen on this base.

### T47.VP7 — balance regime: phantom when the developing profile is one-sided (shape ≠ D) — SIGN ROWS, scored 2026-10-27 (WO#3)

Definition D: at the setup close the 18:00-anchored developing profile's POC position in its range; D if in the middle
30 %, else P (volume at the highs) or b (at the lows); phantom BOTH sides when shape ≠ D. Cousins: 40 % band (VP7_c),
directional wording short-in-P / long-in-b (VP7_d); report row dev4 (16:00 anchor). Role tested: entry filter (regime
veto), phantom — the source's role ("fade in balance, not in a one-sided profile", V29/V6). Definition status: the
video's idea with OUR shape rule (POC position; the source reads shape by eye); sample 20/20 confirmed by the main
session on the user's behalf BY CODE, 2026-10-27; TradingView visual check not done. Pre-registered as sign rows
(≥ 50 % flagged in every market, PREREG §7): no PASS / DID NOT PASS verdict; stage 1/2 computed and reported.
Null side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T47.VP7 / ASIA: UNJUDGEABLE (underpowered, 56 % flagged) — sign: against (flat).** flagged 588t (212 IS / 376 HO)
  +39.9R, WR 54.2 vs kept 55.1; G −29.3 IS / −10.6 HO; years ok 2/7; p .39 / .82 / .18; reverse p .61; VP7_c G −20.3 /
  −9.1; VP7_d G −16.6 / −1.8 (p .54); dev4 G −16.4 / −18.5. The one-sided-profile trades earn the same per trade as
  the balanced ones (+.068 vs +.071 R/t) — the shape carries nothing for Asia as a veto. Shape × side (post-hoc,
  not a cell): D-shaped LONGS are Asia's best bucket (203t +.165 R/t, WR 60.0) while D-shaped shorts are flat
  (−.004) — the source's "buy the balance-profile discount" reads true for longs only, which is the Asia-longs-good /
  shorts-weak pattern of every T46 table, not a VP finding. Band sensitivity 20 → 50 %: G scales with the flagged
  share (−53.9 → −13.2) — no structure. MDE: ≥ .23 R/t (~12 WR pts, ≈ 59R).
- **T47.VP7 / LONDON: UNJUDGEABLE (underpowered, 59 % flagged) — sign: strongly REVERSED.** flagged 625t (258 / 367)
  +60.5R, WR 56.2 vs kept 49.9; G −15.5 IS / −45.0 HO; ON −9.1 (vetoing the one-sided profiles leaves London
  net-negative, kept gross R/t −.005); p .97; **reverse p .026 ALL / .46 IS / .007 HO**; VP7_c reverse .0135 (HO .017);
  dev4 reverse HO .039; G ≈ −57 to −66 at every band 20-50 % (the reverse sign is not band-dependent). The trades the
  rule would keep — "fade the balanced profile" — are London's WORST bucket: D-shaped longs 209t −.047 R/t (WR 48.8;
  HO 113t −.178, WR 42.3), while P-shaped longs are its best (208t +.185, WR 61.1; HO +.257, WR 64.2). Where the sign
  lives (pre-registered split, PREREG §7): the VP7-London flags inside the T45 ru20 "much of the day range used" set
  earn +.192 R/t (243t, WR 61.0, both halves) vs +.036 outside it (382t) — **this is the P29 big-move signal in
  profile-shape clothing; charged to the P29/P32 family (seventh wording), no lead booked**. MDE: ≥ .22 R/t
  (~11 WR pts, ≈ 55R).
- **T47.VP7 / NEW YORK (c2): UNJUDGEABLE (underpowered, 57 % flagged) — sign: flat.** flagged 1003t −3.0R; G +14.2 IS
  / −11.2 HO; ON −35.4; p .81; VP7_c G +16.8 / −14.0; dev4 G +4.7 / −19.9 (reverse p .036). VP7_d (directional) is the
  one ICT-signed NY row: G +15.3 / +16.1, ON −9.3 / +2.3 (not positive in IS), p .16 — the T46 "NY points the right
  way without paying" pattern once more. NY no-c2 (report): G +105.1 / +50.6, ON −105.3, p .40.
- Descriptive: POC-position deciles are not monotone in any market; dev4 and dev shapes disagree on 42 % of Asia
  setups (31 % London, 10 % NY) — the shape label itself is anchor-dependent in Asia (two hours of volume at S).
- Engine confirmation (Asia, pre-named, identity): booked 456t +32.35 = ON; phantoms 588t +39.91 = the flagged set;
  identity TRUE. Stamp `v0.49.1+f6b745b`, clean (the commit since dbb55dc is a T46.C6 research config, no engine change).
- **Not tried:** a shape rule from the VA width / kurtosis instead of the POC position; the shape judged only after
  N bars of the session (Asia profiles at 20:xx hold ~2-3 h); the directional wording VP7_d as a primary (its NY row
  is the only ICT-signed cell; anti-churn: one pre-registered re-test, reserve); the London keep-only "one-sided
  profile" wording (post-hoc, P29 family — the same lead as T44/T45, to be judged on the reserve only); the balance
  fade as the source meant it — a limit at the dev VAH/VAL of a D-shaped profile (VP13, E-stage, a new entry object).
  **Next:** VP8 (WO#4).

Plain language: refusing to trade when the night's volume is piled at one end of the range does not help S6 — in
Asia those trades earn exactly what the others earn, and in London they are the BEST trades (and the "balanced
profile" trades the rule would keep are the worst), which is the same "London likes a stretched session" signal T44,
T45 and T46 already found, now in a seventh wording. New York is flat either way.

### T47.VP8 — acceptance outside prior value → don't fade it (phantom fades against acceptance) — scored 2026-10-27 (WO#4)

Definition D: at the setup close, ≥ 60 of the last 120 one-minute closes beyond the prior-RTH value area on the fade
side (above VAH → phantom shorts; below VAL → phantom longs). Cousins: 30/120 (VP8_c), prior-overnight VA (VP8_o, to
the tool's tie-break); report row: dev POC beyond the prior VA on the trade's side. Role tested: selection (side /
context veto), phantom — the source's role ("a strong move outside prior value that builds volume there is accepted;
don't fade it", V19/V26). Definition status: the video's idea measured as time-in-acceptance (declared alternative:
volume built outside = the devpoc row); sample 20/20 confirmed by the main session on the user's behalf BY CODE,
2026-10-27; TradingView visual check not done. Counts are bimodal (only 18-27 % of trades have a count strictly
between 0 and 120), so the 60/120 parameter mostly reads "price is outside the prior VA". Null side-stratified, 2,000
draws, seed 1; cross-check agrees.

- **T47.VP8 / ASIA: DID NOT PASS** — definition D, base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged 286t
  (99 IS / 187 HO) +23.7R, WR 55.4 vs kept 54.2; **G −4.8 IS / −18.9 HO**; years ok 2/7; p .53 / .22 / .75; reverse
  p .47; VP8_c G −7.6 / −29.6 (reverse HO .085); VP8_o G −7.8 / −18.2; devpoc G −7.4 / −24.4. Fading an accepted move
  is slightly BETTER than average in Asia (+.083 vs +.064 R/t), carried by the longs (166t +18.3R: buying after price
  has been accepted below yesterday's value = the T38 "Asia longs in a multi-day discount" trades again); flagged
  shorts +5.3R. Every wording negative in both halves. MDE: ≥ .26 R/t (~13 WR pts, ≈ 53R) — **uninformative below that**.
- **T47.VP8 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 384t (163 / 221) +6.1R, WR 51.8 vs kept
  53.8; **G −7.9 IS / +1.8 HO** (stage 1 fails: G_IS < −3); years ok 3/7; p .20 / .45 / .16; VP8_c G −7.7 / −5.0;
  VP8_o G +1.6 / −8.6; devpoc G −11.9 / +13.2 (p_HO .03 alone, IS opposite — a half flip). Flagged R/t +.016 vs kept
  +.054: the against-acceptance trades are London's slightly weaker ones (the ICT sign, small, no null beaten), with
  the usual London split underneath: inside the T45 ru20 set the flagged trades earn +.129 R/t (148t, WR 57, both
  halves), outside it −.055 (236t, WR 48.4) — the P29 signal again decides which flagged trades are good; no reverse
  sign to charge here (the flagged set as a whole is weaker). MDE: ≥ .23 R/t (~11 WR pts, ≈ 56R) — uninformative
  below that.
- **T47.VP8 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 708t (352 / 356) −29.6R, WR 48.7;
  **G +19.8 IS / +9.8 HO (ICT sign both halves)** but ON −4.8 / −4.0 (NY rule fails: not net-positive), kept gross
  R/t +.005, years ok 5/7; p .25 / .26 / .38; VP8_c G +19.4 / +11.4 (ON −5.2 / −2.4; cousin_ok TRUE); VP8_o G +15.0 /
  +14.8 (ON −9.6 / +1.0); devpoc G +17.2 / +13.7 (ON −7.4 / −0.1). Every wording points the ICT way in NY and none
  beats the null or makes NY positive — the T46 NY pattern (A3, A2, VP2-noc2, VP7_d) in its sixth form; NY no-c2
  G +59.6 / +42.3, 7/7 years, p .38, ON −159. MDE: NY's full rule never reaches 80 % — uninformative.
- Descriptive: time since the first close outside the prior VA is not monotone (Asia < 60 min +.183 on 54t, 60-180
  +.129, 180-480 +.029 — "fresh acceptance" fades are the better Asia trades, pre-registered as nothing; London
  flat; NY the 26-trade "never outside" bucket −.323). Flagged trades with n ≥ 100 vs 60-99 differ by nothing
  consistent. VP8 ∩ VP7 vs VP8-only: Asia +.045 vs +.136, London +.059 vs −.051 — no joint structure.
- Engine confirmation (London, pre-named): booked 669t +45.34 (IS +18.1 / HO +27.3) = ON; phantoms 384t +6.09 = the
  flagged set; identity TRUE. Stamp `v0.49.1+f6b745b`, clean.
- Cousin rule: VP8_c and VP8_o agree with the primary in sign in Asia (negative) and in NY (positive); London is
  mixed across wordings and halves — no wording reaches stage 1 anywhere.
- **Not tried:** acceptance measured by VOLUME built outside value (the source's words; the devpoc row is a proxy);
  acceptance relative to the prior-WEEK VA; the with-acceptance keep set as a size tilt (NY's ICT direction has now
  appeared in six wordings without paying — a pre-registered NY package on the reserve is the only honest next step,
  not another screen); a "re-acceptance back inside value" wording; the 1-sd VWAP distance as the acceptance measure
  (VP6 territory). **Next:** VP9 (WO#5).

Plain language: avoiding a fade when price has spent the last two hours accepted beyond yesterday's value does not
help S6 — in Asia those fades are slightly better than average (mostly longs bought in a discount), in London they
are slightly weaker but not enough to matter, and in New York the rule points the right way yet still leaves New
York losing.

### T47.VP9 — the prior POC as the compass (phantom longs below both the prior-RTH and the dev POC, shorts above both) — scored 2026-10-27 (WO#5)

Definition D: at the setup close, the line's side of the prior-RTH POC and of the developing (18:00) POC; a long whose
line is below both is phantomed ("price is holding below value → look for shorts"), a short above both likewise.
Cousins: prior-WEEK POC + dev POC (VP9_w), hlc3 allocation (VP9_h); report row: prior-RTH POC alone. Role tested:
selection (side), phantom — the source's role ("the prior POC is the compass", V13/V17/V25/V26). Definition status:
the video's rule; sample 20/20 confirmed by the main session on the user's behalf BY CODE, 2026-10-27; TradingView
visual check not done. Pre-registered relation: VP9 and VP4 are opposite-sign readings of the dev-POC axis (flagged
sets disjoint, J 0). Null side-stratified, 2,000 draws, seed 1; cross-check agrees (±.012).

- **T47.VP9 / ASIA: DID NOT PASS** — definition D, base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged 287t
  (92 IS / 195 HO) +4.0R, WR 51.7 vs kept 55.7; **G +7.5 IS / −11.5 HO** (stage 1 fails: G_HO < −3); years ok 3/7;
  p .098 ALL / **.012 IS** / .48 HO (cross-check .087 / .0085 / .49); VP9_w G −10.9 / −19.1 (p .73); VP9_h G +2.0 /
  −19.0; prth-only G −5.1 / −20.8. An in-sample-only sign (IS flagged WR 46.5 on 92 trades; HO 54.1 on 195) that the
  holdout and every cousin contradict — noise-shaped. Flagged longs +8.2R (buying below both POCs still pays in Asia
  — T38's discount longs), flagged shorts −4.2R. Post-hoc quadrant note (not a cell): Asia shorts whose line is below
  the prior-RTH POC but above the dev POC are the worst Asia bucket (101t −.128 R/t, WR 44.7) — an Asia short-side
  veto wording again (T37.B holds that slot). MDE: ≥ .25 R/t (~13 WR pts, ≈ 52R) — **uninformative below that**.
- **T47.VP9 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 413t (165 / 248) +26.1R, WR 54.1 vs kept
  53.8; **G −24.5 IS / −1.5 HO**; years ok 2/7; p .66 / .94 / .21; reverse p IS .063; VP9_w G −18.9 / −2.5; VP9_h
  G −19.6 / −5.5; prth-only G −20.6 / −14.1. The with-value-side trades the compass would remove are London's better
  ones in IS (WR 59.2) — a London reverse sign → **charged to the P29/P32 family, no lead booked**. MDE: ≥ .23 R/t
  (~12 WR pts, ≈ 58R) — uninformative below that.
- **T47.VP9 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 695t −15.9R; **G +18.3 IS / −2.4 HO**,
  ON −6.3 / −16.2 (NY rule fails); years ok 5/7; p .47 / .28 / .69; VP9_w G +11.7 / −0.1; VP9_h G +16.3 / −1.0;
  prth-only G +20.9 / +4.7 (ON −3.6 / −9.1). ICT sign in IS only; NY no-c2 G +44.3 / +46.9, ON −170, p .39.
  Uninformative (NY power).
- Descriptive: |line − prior POC| buckets not monotone (Asia 0-10 pt −.257 on 21t, > 100 pt +.057; London 25-50 pt
  +.237 on 45t, the rest ≈ +.03-.05); in VA-width units flat. The 20-day drift (T38's object) splits the Asia flagged
  set: with-drift 140t −.090 R/t vs against-drift 147t +.113 (HO −.079 vs +.199) — the compass trades that lose in
  Asia are the ones that agree with the 20-day trend, i.e. the T38 reading "Asia's good trades are the counter-trend
  discount longs" once more; NY the opposite (+.070 vs −.136). Post-hoc, not cells. hlc3 changes the flag on 15-17 %
  of trades; the approximation-sensitive trades are not systematically different (Asia −.014 vs +.141 on ~90t each,
  London +.079 vs +.087).
- Engine confirmation (London, pre-named): booked 640t +25.36 (IS +1.4 / HO +24.0) = ON; phantoms 413t +26.07 = the
  flagged set; identity TRUE. Stamp `v0.49.1+f6b745b`, clean.
- Cousin rule: VP9_w negative in both halves everywhere (fails); VP9_h agrees with the primary in sign per half in
  every market — the non-pass is not approximation-dependent.
- **Not tried:** the compass judged on the CLOSE above/below the POC with a hold time (the source's "holds above …
  and buyers defend it" has a reaction component); the prior POC's REACTION (first touch rejected vs accepted) as the
  compass rather than the side; the dev POC alone (= VP4 reversed; WO#6 covers the VP4 axis); an Asia short-only
  wording "line below the prior POC but above the dev POC" (post-hoc, T37.B family); the compass as a size tilt.
  **Next:** VP4 (WO#6).

Plain language: using yesterday's and tonight's point of control as a compass ("below value → shorts only") does not
help S6 — in Asia it looked promising in the first half and reversed in the second (and the longs it would remove are
the discount longs that keep working), in London the trades it would remove are the better ones, and in New York it
points the right way only in the first half.

### T47.VP4 — premium / discount by the developing POC (phantom shorts below the dev POC, longs above it) — scored 2026-10-27 (WO#6)

Definition D: at the setup close, the line's side of the developing (18:00) POC; a short below it ("selling discount")
or a long above it ("buying premium") is phantomed. Cousins: prior-RTH POC as the line (VP4_p), hlc3 allocation
(VP4_h); report rows: VP5 "fade only the extremes" (phantom unless the line is within 0.1R of the dev VAH/VAL on the
fade side; R-phrased, declared), the T26 range read (line vs the midpoint of the Globex-day range). Role tested: entry
filter (location veto), phantom — the source's role (V21). Definition status: the video's rule; sample 20/20 confirmed
by the main session on the user's behalf BY CODE, 2026-10-27; TradingView visual check not done. Row types (PREREG
§7c): **Asia = sign row and "P31 restated"** (Jaccard .59 with the T46 A4-Asia set); London and NY = cells. Null
side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T47.VP4 / ASIA: UNJUDGEABLE (underpowered, 54 % flagged; P31 RESTATED) — sign: strongly REVERSED.** flagged 563t
  (193 IS / 370 HO) +65.0R, WR 57.0 vs kept 51.8; G −28.7 IS / −36.3 HO; **ON +7.2** (the veto would remove 90 % of
  Asia's profit); years ok 1/7; p .97; **reverse p .036 ALL / .08 IS / .11 HO**; VP4_p G −27.7 / −19.7; VP4_h G −15.2 /
  −49.8 (reverse HO .013); VP5 G −37.8 / −30.8 (reverse IS .036). Both sides carry it (flagged longs 263t +40.1R, WR
  59.0; shorts 300t +24.9R, WR 55.2). The pre-registered P31 split: VP4 ∩ A4 412t +.128 R/t (both halves), VP4-only
  151t +.080, A4-only 130t +.078 — **the volume definition adds nothing beyond the 18:00 open; this is P31 (T46.A4)
  restated, charged to the P31 family, no new lead**. The T26 range read on this base says the same (day-range
  midpoint flag: G −58.0, Jaccard .705 with VP4): in S6's Asia window the open, the night's POC and the night's
  midpoint are all momentum lines — longs above / shorts below them are the good trades — and "sell premium / buy
  discount" is reversed on every anchor tried. The source's claim that the VOLUME definition is what makes
  premium/discount work is not supported here. Distance quintiles not monotone. MDE: ≥ .23 R/t (≈ 59R).
- **T47.VP4 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 427t (182 / 245) +8.8R, WR 52.6 vs kept
  54.3; **G +4.8 IS / −13.6 HO** (stage 1 fails: G_HO < −3); years ok 3/7; p .23 / .061 / .63; VP4_p G −5.3 / −11.4;
  VP4_h G −2.7 / −17.4; VP5 G −8.7 / −12.7. An in-sample-only sign that the holdout and every cousin contradict. Post-hoc
  (not a cell): the trades ≥ 0.1R beyond the dev VA on the fade side — the deep extremes — earn +.138 R/t in London
  (263t, WR 57.7, IS +.142 / HO +.134) vs +.049 for London overall: the source's "fade the extremes" direction, but a
  line far beyond the night's value area is also a stretched session, i.e. the P29 object; charged to P29/P32 as a
  consistent-with-lead row, reserve only. T26 range flag G −9.3 / −21.5 (J .58). MDE: ≥ .23 R/t (~12 WR pts, ≈ 59R)
  — uninformative below that.
- **T47.VP4 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 721t −13.3R; G −2.8 IS / +16.1 HO,
  ON −27.4 / +2.3 (NY rule fails in IS); years ok 3/7; p .55; VP4_p G +3.6 / +9.1 (ON −20.9 / −4.7); VP4_h G −3.6 /
  +14.4. **VP5 report row, NY: phantom all but the extremes → 1399t flagged, G +25.4 IS / +25.9 HO, ON +0.8 / +12.1
  (net-positive in both halves), years ok 6/7 — stage-1-shaped, but p .118 ALL / .31 IS / .109 HO: a random
  1,399-of-1,772 veto does as well one time in eight.** Kept set 373t (longs 193t −0.4R, shorts 180t +13.3R). A
  report row, not a cell; recorded as a NY lead weaker than T46.A2-NY (which had p .03 pooled). NY no-c2 G +55.7 /
  +44.4, ON −161, p .84. Uninformative (NY power).
- Engine confirmation (Asia, pre-named, identity): booked 481t +7.25 = ON; phantoms 563t +65.00 = the flagged set;
  identity TRUE. Stamp `v0.49.1+f6b745b`, clean.
- Cousin rule: VP4_h agrees in sign with the primary in Asia and London per half → the non-pass is not
  approximation-dependent; VP4_p negative in both halves in Asia and London (fails), NY mixed.
- **Not tried:** premium/discount against the prior-WEEK value area (a multi-day anchor — T38's 20-day SMA is the
  only multi-day discount that has shown a sign, for Asia longs); a hold/acceptance condition ("price holds above
  value") instead of the line's instantaneous side; the reverse (momentum) wording as a pre-registered Asia test —
  it is P31's slot (one new numbered test, reserve); VP5 as a NY package element (with A2-NY) on the reserve; the
  extremes keep set as a size tilt. **Next:** VP6 + VP1 (WO#7).

Plain language: "sell above tonight's point of control, buy below it" is flatly reversed in S6's Asia window — the
trades it would veto make 90 % of Asia's profit — and the split against the T46 "18:00 open" test shows the volume
anchor adds nothing: in Asia the open, the night's POC and the night's midpoint are all the same momentum line. In
London it looked mildly good in the first half and reversed in the second; in New York the opposite. The one hopeful
row is New York: keeping only trades at the extremes of the night's value area leaves New York slightly positive in
both halves, but a random veto of the same size does as well one time in eight — a lead to log, not a rule.

### T47.VP6 — VWAP-band location (phantom fades inside the ±1 sd band of the 18:00 VWAP) — SIGN ROWS, scored 2026-10-27 (WO#7)

Definition D: z = (line − 18:00-anchored VWAP) / volume-weighted sd at the setup close; phantom shorts with z < +1 and
longs with z > −1 (fade only beyond the band). Cousin 0.5 sd (VP6_c); report row "VWAP side" (short below / long above
VWAP). Role tested: entry filter (location veto), phantom — the source's role (V1). Definition status: the video's
rule, no allocation assumption; sample 20/20 confirmed by the main session on the user's behalf BY CODE, 2026-10-27;
TradingView visual check not done. Pre-registered sign rows (68-74 % flagged); VP6-Asia also "P31 restated" (J .66
with the A4-Asia set, PREREG §7c). Null side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T47.VP6 / ASIA: UNJUDGEABLE (underpowered, 74 % flagged; P31 RESTATED) — sign: REVERSED.** flagged 773t (270 IS /
  503 HO) +65.7R, WR 55.3 vs kept 52.4; G −36.5 / −29.3; ON +6.5; years ok 2/7; p .83; reverse p .17 ALL / .053 IS;
  VP6_c G −26.8 / −30.6; VWAP-side row G −21.4 / −40.1 (reverse .063). The P31 split: VP6 ∩ A4 523t +.129 R/t (both
  halves) vs VP6-only 250t −.007 — the inside-the-band trades that pay are exactly the A4 (momentum-side) trades; the
  VWAP band adds nothing. z × side: Asia longs earn +.10-.19 R/t in every band from −2 to +2 sd; shorts are good only
  below the VWAP (−2..−1 sd +.151) and lose above it (0..2 sd −.07 to −.09) — the Asia short-side weakness in VWAP
  clothing (post-hoc; T37.B's slot). MDE: ≥ .25 R/t (≈ 51R).
- **T47.VP6 / LONDON: UNJUDGEABLE (underpowered, 68 % flagged) — sign: against.** flagged 715t +33.5R, WR 53.7 vs
  kept 54.3; G −9.2 / −24.3; ON +17.9; p .46; VP6_c G −4.9 / −13.3; side row G −3.5 / −20.3. Kept set (beyond ±1 sd):
  longs 171t +.004, shorts 167t +.104. Nothing monotone in z; the > 2 sd tails (11-13t) are negative both sides.
  MDE: ≥ .23 R/t (≈ 53R).
- **T47.VP6 / NEW YORK (c2): UNJUDGEABLE (underpowered, 70 % flagged) — sign: flat.** G +7.5 / +9.7, ON −17.1 /
  −4.1, p .69; VP6_c G −19.9 / +3.5 (reverse .049 ALL / .0195 IS); side row G −26.5 / −0.3 (reverse .025 ALL /
  .011 IS) — in New York the WITH-VWAP-side trades (shorts below VWAP, longs above) are the better ones in IS, i.e. a
  momentum reading like Asia's, IS-only. NY no-c2 G +124.0 / +63.2, ON −73.8, p .62.
- Engine confirmation (London, pre-named, identity): booked 338t +17.94 = ON; phantoms 715t +33.49 = the flagged set;
  identity TRUE. Stamp `v0.49.1+f6b745b`, clean (the later commits are docs/research only).
- Jaccard VP6 vs VP4: .70 / .58 / .55 — the VWAP band and the dev POC flag mostly the same trades; VP6 is not an
  independent look at the location question.
- **Not tried:** the 16:00- or 09:30-anchored VWAP; the 2 sd band (tails too thin on this base: 8-27 trades); VWAP
  slope as a direction filter (a momentum wording — P31's slot in Asia); the band as a TARGET (VP10's "runner to
  VWAP", E-stage). **Next:** VP1 below.

### T47.VP1 — grade by confluence → size tilt (0.5× / 1.0× / 1.5× for 0 / 1 / ≥ 2 levels within 2 pt of the line) — SIGN ROWS, scored 2026-10-27 (WO#7)

Definition D: n = number of the 12 value levels (prior-week, prior-RTH, prior-overnight, developing × VAH / POC / VAL)
within 2 pt of the line at the setup close; weight 0.5 / 1.0 / 1.5 for n = 0 / 1 / ≥ 2, renormalised to mean 1 per
market (size-neutral); gain = tilted net − base net; null = weights shuffled within year × side strata, 1,000 draws,
seed 7. Cousin: tolerance 4 pt; report rows: prior profiles only, 2-class map (0.5 / 1.0). Role tested: SIZING in the
source's own role (C / B / A grades, V14/V13), exact re-score, not a phantom. Definition status: the source's grades
with our tolerance (ours); sample 20/20 confirmed by the main session on the user's behalf BY CODE, 2026-10-27;
TradingView visual check not done. Pre-registered sign rows: n ≥ 2 is 1.0-1.7 % of trades in every market, so the
1.5× class is empty and the tilt is effectively "half size when no level is within 2 pt" (n = 0: 80-85 % of trades);
planted-effect power δ80 .26-.32 R/t on the n ≥ 1 trades.

- **T47.VP1 / ASIA: UNJUDGEABLE (underpowered by construction) — sign: with the source, stage-1-shaped, no null
  beaten.** base +72.25 → tilt +82.50: gain +10.25 (IS +9.35 / HO +0.90), years ok 5/7, dd IS 9.4 → 13.9 (1.47×,
  inside the 1.5× bound), HO 15.2 → 15.5 → **stage 1 (tilt) TRUE**; p .138 ALL / .126 IS / .35 HO → stage 2 fails;
  cousin 4 pt gain +7.66 (+12.13 / −4.47; stage 1 fails, p .26); prior-only +7.15 (+8.04 / −0.89; p .145, IS .047);
  2-class +7.36 (+8.29 / −0.93). The whole gain is in-sample; the holdout gain is +0.9R on 687 trades. n-class × side:
  n = 1 longs +.128 vs n = 0 longs +.111; n ≥ 2 7 longs +.676 / 7 shorts −.023 (14 trades). Prior-level confluence
  (69t) +.167 vs dev-level (139t) +.084, with the prior-level edge IS-only (+.350 / +.041). A sizing tilt on 20 % of
  the trades at this gap cannot be seen on this base (δ80 .32 R/t). MDE: the tilt rule finds a gap ≥ .32 R/t on
  the n ≥ 1 trades 80 % of the time — uninformative below that.
- **T47.VP1 / LONDON: UNJUDGEABLE (underpowered by construction) — sign: REVERSED.** +51.43 → +30.46: gain −20.97
  (IS −3.26 / HO −17.71), years ok 1/7, dd HO 14.9 → 19.3; p .98; **reverse p .02 ALL / .015 HO**; cousin 4 pt −30.38
  (reverse .007); 2-class −19.06 (reverse .026); prior-only −6.69. Sizing UP the trades at a value level and DOWN the
  rest loses in London because the at-level trades are London's worst: n = 1 longs 74t −.163 R/t (WR 41.8), n ≥ 2
  shorts 6t −.469, while the "no confluence" trades (n = 0, 881t) earn +.07-.09. The source's A/B/C grading is
  reversed on S6 London. A London reverse sign → **charged to the P29/P32 family** (a line AT a prior/dev value level
  is the un-stretched setup; a line far from every level is the stretched one — the same object again).
- **T47.VP1 / NEW YORK (c2): UNJUDGEABLE — sign: against.** −38.42 → −48.82: gain −10.40 (−5.63 / −4.77), years 3/7,
  p .79; cousin −14.16; prior-only −3.13; 2-class −4.90. n = 1 splits by side (longs 113t +.173, WR 59.3; shorts 130t
  −.184, WR 41.5) — a side effect, not a confluence effect. NY no-c2 (report): gain +34.37 (+12.81 / +21.56), stage 1
  TRUE as a row, p .135 — nothing above the shuffle null.
- Level mix: the developing POC is the level most often within 2 pt (58-69 of the n ≥ 1 trades per market); prior
  levels 4-23 each — on S6's 1m lines "confluence" is mostly "the line sits on tonight's POC", which is the source's
  own "don't enter at a POC" (setup F) — the grade and the skip rule point in opposite directions at the same price.
- **Not tried:** confluence counted on DISTINCT prices (a POC and a VAH 1 pt apart count twice here); a tolerance in
  sd or vol24 units; the grade with the dev POC excluded (the source's A-grade stacks PRIOR levels); the tilt on the
  n = 0 trades only (the class the data has) as a pre-registered test; the at-level trades as a London veto
  (post-hoc, P29 family, reserve). **Next:** VP12 / VP14 any-touch rows + Holm + closing summary (WO#8).

Plain language (VP6 / VP1): fading only when the entry sits more than one standard deviation from the night's
volume-weighted price does not help — in Asia the trades inside the band are the same momentum trades the T46 open
test found good, in London it costs, in New York it is flat. Sizing trades by how many volume levels sit at the entry
is reversed in London (the "A-grade" trades at a level are London's worst) and in Asia shows a small in-sample gain
that the holdout does not repeat; with only 1-2 % of trades at two or more levels the grading scheme cannot be tested
properly on this strategy.

### T47.VP12 / VP14 — first tap of a prior value level — UNJUDGEABLE (ruling §7a); any-touch report rows, scored 2026-10-27 (WO#8)

Definition D: keep only S6 lines within 2 pt of a prior-RTH / prior-overnight / prior-week VAH or VAL that was NOT
touched earlier in the Globex day (VP14: overnight VAH / POC / VAL, NY setups after 10:00, first tap since 09:30).
Role: entry filter / selector (setup B / I), stage-0 slice. **The first-tap keep set is EMPTY in every market**: S6's
line is the setup candle's far extreme, and the bars just before the setup always trade within 2 pt of a level that
is within 2 pt of the line (last touch at S−1 in 59-68 % of the any-touch trades, within 3 bars in ~90 %). The
definition is not widened; **T47.VP12 / ALL MARKETS and T47.VP14 / NEW YORK: UNJUDGEABLE on S6 (empty by
construction).** The pre-named any-touch cousin is a descriptive row only (no "proceed" can be earned by a cousin):

- Asia any-touch 49t +11.2R, WR 63.6 (+.228 R/t vs +.061 for the rest; IS 23t WR 68.2 / HO 26t WR 59.1), keep set
  better than random p .12 (IS .12 / HO .34); years mixed (4 of 7 negative as G, i.e. the set gains in 3 years only
  after sign). A 49-trade set with a one-in-eight chance level — a sign at best. By level: prior-RTH VAH taps (16t)
  −.296 vs prior-RTH VAL (9t) +.617, prior-overnight VAH/VAL (6t each) +.66 — thin cells.
- London any-touch 38t −1.9R, WR 47.2 (−.049 vs +.052); NY-c2 92t −5.2R, WR 47.8 (longs 45t +10.5R / shorts 47t
  −15.7R, WR 34.0 — a side split on 92 trades); NY no-c2 331t −14.7R; VP14 NY-c2 50t +0.5R, noc2 194t −0.3R. Nothing.
- MDE: analytic gaps .27-.41 R/t at these counts — a slice this thin sees only a doubling.
- **Not tried:** the first tap with S6's line replaced by the LEVEL as the entry (the source's own setup B — a new
  entry object, E-stage); first tap measured on 5m bars (fewer spurious touches); a tolerance in sd units; the Asia
  any-touch set as a size tilt (post-hoc). **Next:** closing summary.

Plain language: "the first time price touches yesterday's value edge" cannot be tested on S6 as it stands — by the
time S6's sweep candle has formed, the level has always been touched already. Trading at such a level at all
(first touch or not) shows a hopeful but tiny Asia row (49 trades, 64 % win rate, one-in-eight chance level) and
nothing in London or New York.

---

## Wave L — closing summary (2026-10-27)

**Tally: 21 primary entries × markets scored (11 verdict cells + 10 pre-registered sign rows) plus 2 stage-0
slices — 0 PASS, 0 stage-1 passes among the phantom cells (the one stage-1-shaped row is the VP1 Asia size tilt,
p .138, an in-sample-only gain). Holm over the 11 cells: smallest adjusted p .93 (VP2-Asia). Every cell was
underpowered by the pre-registered 27R yardstick (full-rule MDE 51-59R; NY never reaches 80 %); every non-pass is
"uninformative below ≈ .22-.26 R/t (11-13 WR pts)". No cell adopted, no config changed, no engine code written
(src unchanged; the one tool defect is ruled §7b); 6 engine confirmations (VP2 / VP7 / VP4 Asia, VP8 / VP9 / VP6
London), all exact identities, stamps v0.49.1 clean.**

What the screen did show (post-hoc signs, not rules — every one a restatement of a lead already on file):
1. **London — the reverse sign, now in eight wordings.** VP7 (one-sided profile → flagged trades are London's BEST,
   reverse p .026 ALL / .007 HO; the kept "balanced-profile" longs are its worst bucket, WR 42 in HO), VP1 (at-level
   "A-grade" trades worst, reverse p .02), VP2 HO, VP9 IS, the VP4 deep-extremes row (+.138 R/t both halves). The
   pre-registered split shows where it lives: VP7-London's sign sits inside the T45 ru20 "big range used" set (243t
   +.192 R/t vs +.036 outside). Volume profile has added no new London signal — it has re-measured P29/P32 (the
   session has already moved far; the line sits away from value). Charged to the P29/P32 family; the only honest next
   step remains ONE pre-registered keep-only London wording judged on the reserve (≥ 2026-10-02).
2. **Asia — premium/discount is reversed on every anchor.** The 18:00 open (T46.A4), the night's POC (VP4, J .59 with
   A4, reverse p .036), the VWAP band (VP6, J .66) and the night's midpoint (T26's object on S6, G −58, J .705) flag the
   same trades, and those trades make ~90 % of Asia's profit. The source's claim that the VOLUME definition of value is
   what makes "sell premium / buy discount" work is not supported on S6: the volume anchor adds nothing beyond the open
   (VP4-only trades +.080 vs ∩A4 +.128). P31 restated; one pre-registered momentum wording on the reserve is the slot.
   Underneath it, Asia's shorts are weak in every VP state (VP6 shorts above VWAP −.07..−.09; VP9 below-prior/above-dev
   shorts −.128, WR 44.7; VP1 n = 1 shorts flat) and the longs good in every state — T37.B's short-veto slot, unchanged.
3. **New York — the ICT/VP direction holds without paying, in seven wordings** (VP2 no-c2, VP7_d, VP8 every wording,
   VP9 IS, VP4 HO, VP6, and the VP5 "fade only the extremes" row: ON +0.8 / +12.1 net-positive in both halves, p .12 —
   the second NY phantom row ever to leave NY positive in both halves after T46.A2-NY, p .03). None beats the null. A NY
   rule set stays unaccepted; VP5-NY and A2-NY are the two NY leads for ONE pre-registered NY package on the reserve.
4. **Nodes on the path (VP2), acceptance (VP8), the compass (VP9), confluence sizing (VP1)** carry no information on
   S6 in the markets it trades; VP1's 1.5× class is empty (n ≥ 2 = 1-2 % of trades) and "confluence" on S6's lines is
   mostly "the line sits on tonight's POC". VP12/VP14 cannot be defined on S6's line (empty keep sets).

**Method notes carried forward.** (i) R-phrased rules (VP2/VP3/VP5) use the stop set at the entry — fill-time
information; the fixed-point cousin agreed in sign everywhere, so no verdict rests on it, but a future engine form
of any path rule must gate at the FILL. (ii) The hlc3 cousin flipped 15-17 % of POC-keyed flags and never changed a
sign — the POC fragility measured in `sample_levels.txt` did not decide anything here; it would matter for a rule
keyed to an exact POC price (VP10/VP11 targets and stops). (iii) `src/volume_profile.py` `value_area` breaks exact
volume ties by float noise (ruling §7b): 26 pON rows, no primary flag affected; fix after the battery with
`tie_impact.json` as the regression list. (iv) The definition check was by code on the user's behalf; the TradingView
visual check TEST_IDEAS suggested is still open for every VP definition.

**What remains untested (not closed):** the E-stage ideas in the source's own roles — VP10 target at the dev POC /
opposing node (exit, P2-X rules), VP11 stop behind a node (changes R and the floor), VP13 the standalone Asia balance
fade (a new entry object at the dev VAH/VAL with a 12-pt floor), the first-tap entry at the LEVEL (VP12 as setup B);
each needs its own PREREG section, a MINOR version with RULE 2 wiring, and one at a time. VP15 (absorption / delta)
stays blocked on tick data. Every Wave-L verdict says only that THIS definition, on THIS base (S6), over THIS window
did not pass; the tool and the flag files stay usable on the next base.

---

# Wave E — engine-role verdicts

### T47.VP10 (E.1) — target at the developing POC / the opposing node's edge (exit, in the engine) — scored 2026-10-27 (WO#10)

Definition D: at the fill, candidates = the developing (18:00) profile's POC and the near edges of its HVNs beyond
the line in the trade's direction; target = the nearest candidate at 0.7-2.0R, else S6's 1R. Option `vp_tp_mode:
node` (v0.50.0, default off, RULE 2 wired in all three drivers, identities OFF / record / band-[1,1] proven). Cousins:
band 0.5-3R (a), POC only (b), prior-RTH levels (c); report runs: band [0.7, 1] (closer only), [1, 2] (farther only).
Role tested: exit / target — the source's own role. Definition status: the video's rule with our node constants;
20/20 by code on the user's behalf (exact-Fraction + independent peak search, max |diff| 0); TradingView visual check
not done. **Powered cells (first on this base): Asia MDE 19.8R, London 24.9R** (random-target re-score null); NY
underpowered. Null = the chosen target-distance multiset reassigned at random within half × side, re-scored on the same
trades, 1,000 draws, seed 1; the re-score reproduces the engine's shared trades exactly (0 mismatches, net diff 0.00).

- **T47.VP10 / ASIA: DID NOT PASS (P2-X ④ tail guard and ⑧ null)** — base S6 Asia (1044t +72.2, IS +32.8 / HO +39.5),
  window 2020-01 → 2026-10: ON 1040t +83.0 (IS +39.5 / HO +43.5), **gain +10.8 (+6.7 / +4.1)**, years not worse 5/7,
  ON gross R/t +.096, dd ratio .96 / 1.05 / 1.00, max consecutive losses 8 = 8, slippage stress gain +10.4, slot
  effect none (shared 1040 trades Δ +12.7, 4 lost, 0 admitted — the target, not the slot). Fails: ④ the top 5 % of ON
  trades by R supply +28.9 = 2.7× the gain (> 50 %: the gain IS the tail of the 1.5-2R node targets), and ⑧ the
  random-target null p .061 ALL / .116 IS / .155 HO (re-score +84.9 vs null 72.7 ± 8.0). Survives removing the best
  year (+5.1). Cousins: band .5-3R +87.8 (+45.7 / +42.1), POC-only +77.2 (+36.0 / +41.2), prior levels +78.2 (+37.8 /
  +40.5), [1, 2] only +86.9 (+42.9 / +44.0), [0.7, 1] only +67.9 (+30.8 / +37.1) — every farther-target wording is
  above OFF in both halves and the closer-target wording below it in both: **monotone in the target distance, not in
  the node**. ΔR on the shared node trades by target distance: .7-.8R −1.1, .8-1R −3.1, 1-1.5R +8.2, 1.5-2R +8.8.
  Node targets < 12 pt: 27 trades −6.1R (bars-unjudgeable, small). MDE: a gain ≥ 19.8R (IS 10.6 / HO 17.4) would have
  been found 80 % of the time; the observed +10.8R is below it — a non-pass that is informative at the 20R level.
- **T47.VP10 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): ON 1051t +30.0 (+19.2 / +10.7), **gain −21.5
  (−6.7 / −14.8)**, years 1/7, dd HO 1.43×, stress −21.9; null p .97; every cousin below OFF in both halves (band .5-3R
  +27.0, POC-only +43.9, prior +42.9, [1, 2] +34.8, [0.7, 1] +48.9); ΔR by distance: 1.5-2R −17.1 on 96 trades. London
  loses with ANY farther target (T31's "1R is London's exit" again; the node adds nothing). MDE 24.9R; the loss is
  signed, not a power question.
- **T47.VP10 / NEW YORK (c2): DID NOT PASS** — ON −44.9 (−17.8 / −27.1), gain −6.4 (+6.8 / −13.2), NY negative both
  halves; null p .81; cousins −53.6 / −31.5. NY no-c2 (report): gain +47.2 (+11.0 / +36.2), 7/7 years, null p .030 ALL /
  .26 IS / .025 HO, tail 3.9× — the farther-target gain again, on a stream still at −214R.
- **E.1.5 report rows (skip when the nearest candidate is < 0.5R ahead; phantom form).** Asia 165t G −3.6 / 0.0 /
  −3.7 (p .24) — nothing. **London 179t: G +18.3 (+3.7 IS / +14.7 HO), flagged WR 45.6, p .011 ALL / .153 IS / .019 HO
  — stage 1 true, stage 2 fails (IS), 6-pt cousin +11.5 (−1.0 / +12.5, cousin fails IS).** The first London row in the
  SOURCE's direction in the whole T47 program, holdout-carried; a report row, not a cell — logged as a weak London lead
  ("too close to pay": a node within half an R ahead of a London fade marks a weak trade), eligible for one
  pre-registered re-test on the reserve only. NY-c2 +8.4 (−0.4 / +8.8); noc2 +32.8 (+12.8 / +20.0), p n.s.
- Deployability (recorded): the option runs live as built; prerequisites = paper_sim priming to the previous 18:00
  (logged COVERED / NOT covered) and the pre-existing > 1 h reconnect gap — moot, nothing is adopted.
- **Not tried:** a runner to the node with a partial at 1R (T37.F's form, needs a second slot); a target that follows
  the developing POC after the fill; the 16:00 anchor; VWAP as the target; a plain 1.25R / 1.5R target on Asia as the
  mechanical control the cousin shape points at (T31 tested 2R and found it worse — the 1-2R band here is a new
  neighbourhood; a pre-registered `tp_r_mult 1.25 / 1.5` Asia test with the same null would say whether the node adds
  anything over a fixed farther target — the honest next step for this lead); the London skip row as a cell (reserve).
  **Next:** E.2 (VP13, standalone Asia balance fade) — PREREG section completed, build order WO#11.

Plain language: taking profit at the night's volume shelf instead of a fixed 1R gives Asia about +11R over six years
(both halves positive, five of seven years), but all of it comes from the trades where the shelf was FARTHER than 1R
— a farther target on the right nights — and a random target at the same distances does nearly as well (one chance in
sixteen); it also fails the "not just a few big winners" guard. London loses with any farther target, New York stays
negative. The one new London sign points the source's way: fades with a volume shelf less than half an R ahead are
London's weak trades — holdout-carried, a lead to re-test on fresh data, not a rule.

### T47.VP13 (E.2) — standalone Asia balance fade (new entry family, in the engine) — scored 2026-10-27 (WO#13)

Definition D (corrected rule, v0.51.1): in the Asia window, while flat and the developing (18:00) profile (≥ 120 bars)
is D-shaped (POC in the middle 30 % of its range), resting limits short at the dev VAH / long at the dev VAL placed
only while the last close is inside value; fill by touch (gap-through at the open); stop = dev range edge ± 3 pt
(12-pt floor), target = the opposite value edge; orders refreshed each bar; flatten 00:00. Cousins: frozen orders (f),
1R target (t), 40 % band (n); level null = entries shifted ±0.25 × VA width (sp outward, sm inward); report rows:
London 02:00-09:30, window 19:00. Role tested: a complete setup in the source's own role (setup E). Definition status:
the videos' rule with our shape constants; the as-written fill rule was a modelling bug (84 % marketable fills) caught
by the mechanics check and corrected before any outcome (PREREG_E §E.2 rulings 1-2; the executor's exit-kind look
applied to the discarded fills only); corrected sample 20/20 by code on the user's behalf; TradingView visual check
not done. Yardstick: the S6 Asia cell (+72.2; IS +32.8 / HO +39.5; dd 9.4 / 15.2).

- **T47.VP13 / ASIA: DID NOT PASS** — definition D, window 2020-01 → 2026-10: 1,692 trades (764 IS / 928 HO), WR 40.1,
  gross −12.1, **net −39.0 (IS −7.0 / HO −32.0)**, R/t −.023, years ≥ 0: 3/7, dd 45.4 IS / 55.8 HO (vs 2 × S6 = 18.8 /
  30.4), worst months −13.7 / −9.9 / −9.6, slippage stress −65.2. Fails (1) (2) (3) (5) (8); the tail guard is moot
  (the top 5 % of trades make +209.9R on a −39R total: the family is a few big rotations and many small losses — WR 40
  with a 1.5R mean target). Every cousin negative in both halves: frozen −62.7 (−26.8 / −36.0), 1R target −54.0
  (−23.8 / −30.2; WR 48.6 — the "base hit" does not pay either), band 40 % −42.0. **Level null fails:** the edge entry
  beats the inward shift in IS only (−7.0 vs −13.0) and the outward shift in IS only (−7.8); in HO the outward shift is
  the best of the three (+14.9, but 254 trades and +24.5R of it in 2026 alone — a one-year row). WR is monotone in the
  shift (inward 55 → edge 40 → outward 37) with net flat: the level is a distance effect in win rate and nothing in
  money. Descriptive: the FIRST fill of a night loses (1,007t −.059 R/t, both halves), later fills are flat / slightly
  positive; targets > 2.5R earn +.164 R/t on 177 trades at WR 19.8 (the rotations); shorts −.071 R/t vs longs +.023
  (Asia's short weakness again); shape-position buckets not monotone. S6 interaction: on the 400 nights both fire the
  family makes −21.6R on 748 trades while S6 makes +75.3R on 718 — the balance fade adds nothing to S6's nights and
  loses on its own 607 nights (−17.3R). MDE: a family edge ≥ .08-.09 R/t (≈ 4 WR pts) per half would have been seen;
  the family is NEGATIVE in both halves, so the non-pass is signed, not a power question.
- **London (RULE 3 report row, not a cell):** 2,572t, WR 38.6, net −69.1 (−19.4 / −49.8), dd 117.7, stress −93.6; vs S6
  London +51.4. Window 19:00-00:00 (report): 1,722t −45.1 (−9.2 / −35.9). New York not run (the source uses the
  overnight profile there — a different object, E.4).
- Mechanics recorded: hybrid refuses the family (no two-sided resting-order tick path); the family holds the slot on
  4.6 % of its fills inside an S6 position — moot.
- **Not tried:** the POC range fade (setup F, repeated until the first loss); a size tilt by range thinness; the 16:00
  anchor; a confirmation entry (the source's own "no confirmation" rule was kept); the family on 5m bars; a first-fill
  veto (post-hoc: the first fill of the night is the losing one — a new numbered test if anyone wants it, low prior).
  **Next:** E.3 (VP11, stop behind a node) — PREREG section completed, build order WO#14.

Plain language: the source's own Asia setup — sell the top of tonight's balanced volume profile, buy the bottom, stop
outside the range, target the other side — loses money on NQ 1-minute bars over six years (win rate 40 %, −39R, worse
in the second half), with every variant (frozen orders, 1R target, wider shape band) also negative, and the level
itself carries no edge beyond a win-rate/distance trade-off. It also adds nothing on the nights S6 trades.

### T47.VP11 (E.3) — sandbag stop behind the nearest developing-profile node (stop, in the engine) — scored 2026-10-27 (WO#15)

Definition D: at the fill, the dev HVN with the nearest outer edge beyond the line on the stop side; stop = that edge
± 3 pt when R_node ≤ 2 × the swing R, target 1R of the new R, the 12-pt floor applied to R_node (below → the entry is
declined). Option `vp_stop_mode: node` (v0.52.0 / PATCH v0.52.1, default off, RULE 2 wired, identities proven).
Cousins: (a) no cap, (b) tighter-only, (c) `vp_stop_floor: fallback` (sub-12 node stops keep the swing stop — the pure
stop-change arm, PREREG_E ruling 3); report run (r) node stop with the target at 1R of the swing R. Role tested: stop
placement — the source's own role. Definition status: the video's rule with our node constants; 20/20 by code on the
user's behalf; TradingView not done. Null = random stop-ratio re-score null (1,000 draws, seed 1; a fallback-convention
null for (c)); re-scores reproduce the engine's shared trades exactly. Power: underpowered on the pooled rule (MDE G
Asia 39.8R, London 39.4R, NY 52.4R; IS halves 23-27R). As built the rule is a stop change PLUS a tight-node veto
(~1/6 of S6's trades dropped), so the verdict decomposes the gain (veto / stop / slot).

- **T47.VP11 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.2, IS +32.8 / HO +39.5): NODE 864t +78.7 (IS +31.4 /
  HO +47.3), WR 55.8, **gain +6.5 (IS −1.4 / HO +7.9)**; fails ② years not worse 3/7, ④ the gain does not survive
  removing the best year (2026 +9.9 → −3.4 without it), ⑧ null p .080 ALL / .267 IS / .103 HO, and the cousin-(c)
  sign rule ((c) +3.0 = IS +4.0 / HO −1.0: opposite half pattern to NODE's IS −1.4 / HO +7.9). Passes ① ③ ⑤ (dd ratio
  .81 / .82 / 1.16) ⑦ (stress +9.0). **Decomposition:** veto part +3.1 (the 174 dropped sub-12-node trades net −3.1 in
  OFF — IS −7.0 / HO +10.1, a half flip), stop part +1.0 over 510 re-placed trades (tighter 174 +8.6, wider 336 −7.6),
  slot +0.6 — nothing in any part; ΔR by ratio bucket: .5-1 +8.6, 1-1.5 −4.5, 1.5-2 −3.1 (wider node stops cost,
  tighter ones gain a little). Cousin shape IS / HO: (b) tighter-only 34.3 / 53.4, NODE 31.4 / 47.3, (a) no cap 25.6 /
  50.3, (c) 36.8 / 38.4, (r) 37.5 / 53.2 — not monotone in the cap; the two rows above OFF in both halves are (b)
  tighter-only (+15.4 = IS +1.5 / HO +13.9) and (r) swing-R target (+18.4 = IS +4.7 / HO +13.7, WR 58.0): both
  holdout-carried, both post-hoc report rows → **Asia lead row: "tighter node stops only" (= the tight-node veto + a
  tighter stop on 174 trades), HO-carried, one pre-registered re-test on the reserve at most**. MDE: ≥ 39.8R pooled
  (22.9R IS) — the observed +6.5R is far below; uninformative below that.
- **T47.VP11 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): NODE 870t +11.5 (−5.1 / +16.6), **gain −39.9
  (IS −31.1 / HO −8.9)**, years 2/7, stress −38.3; veto part −6.0 (IS −13.4 / HO +7.4), stop part −36.0 (tighter −6.5,
  wider −29.5); (a) −1.0, (b) +41.7, (c) +18.5 (gain −32.9, years 0/7), (r) +36.0; null p .82. London loses with any
  node stop, mostly through the WIDER ones (a wider stop in London is a bigger loss per stop-out, and London's 1R
  target then sits farther away). Signed, not a power question.
- **T47.VP11 / NEW YORK (c2): DID NOT PASS** — NODE −74.1 (−30.1 / −44.0), gain −35.7, dd 1.44×; veto −15.5, stop
  −20.3 (wider −17.7); (c) −61.6; null p .97. NY no-c2 (report): gain +30.1 (+9.1 / +21.1), the wider stops +35.1, best
  year 2022 +62.0 and −31.9 without it — a one-year row.
- Mechanics recorded: node stops fire on 56-68 % of fills; R_node p10 8 pt vs R_sw 12.5 — the dev nodes sit close to
  S6's line (the sweep extreme is usually inside or at a node), which is why the floor does so much of the work.
- **Not tried:** the stop behind the PRIOR-RTH value edge; a trailing node-edge stop; the "reason dies" exit (price
  reclaims the dev POC against the trade); a tighter-only wording as a pre-registered primary (the lead row above; it
  is mostly the floor veto = Wave-L VP3's object in a new wording); node stops combined with the node target (asserted
  apart). **Next:** E.4 (first tap of a prior value level with the level as the entry) — PREREG section completed,
  build order WO#16.

Plain language: moving S6's stop to just beyond the nearest volume shelf instead of the nearest swing makes Asia about
+6R over six years (second half only, and gone without 2026), London −40R and New York −36R; the only wording above
the base in both halves in Asia is "use the shelf only when it is TIGHTER than the swing" (+15R, second-half-carried) —
a lead to check on fresh data, not a rule. The wider shelf stops lose money everywhere.

### T47.VP12-E (E.4) — first tap of a prior value level with the level as the entry (new entry family) — scored 2026-10-27 (WO#17)

Definition D: a resting limit at the nearest untouched prior-RTH / prior-overnight VAH (short, from inside) or VAL
(long, from inside) on its first touch of the Globex day (NY: of the RTH session, orders from 10:00); stop = fill
± 12 pt (the source's NQ number), target 1R; `strategy_mode: vp_level` (v0.53.0, default off, identities proven,
hybrid refuses). Cousins: stop = half the VA width (s), rotation to the profile's POC (t), POC added as a level
(addpoc); level null = shifts ±0.25 × VA width. Role tested: a complete setup in the source's own role (setup B;
setup I for NY). Definition status: the videos' rule; 20/20 by code on the user's behalf; TradingView not done.
Power: underpowered for an S6-sized edge (sees ≥ .10-.18 R/t per half); a signed negative is informative anyway.

- **T47.VP12-E / ASIA: DID NOT PASS** — 359 trades (183 IS / 176 HO), WR 48.3, gross −10.7, **net −19.1 (IS −8.7 /
  HO −10.5)**, R/t −.053, years ≥ 0 3/7, stress −11.4 / −13.2; cousins (s) −10.0 (+5.3 / −15.3), (t) −28.8 (WR 18.2),
  addpoc −7.2 — all negative pooled. **Level null fails**: the edge is BELOW the inward shift in both halves (sm +14.3
  IS / +9.8 HO vs P −8.7 / −10.5; the inward run is the only family cell positive in both halves — 362t +24.1, WR 54,
  dd 16.6) and below the outward shift in IS: entering a quarter of the value area INSIDE the prior edge beats entering
  at the edge — the level itself is the worst place of the three, i.e. no "first-tap-of-the-level" edge, and the
  inward run is a post-hoc row (its own test would be a new numbered family on the reserve; prior low — it is "fade
  before the level", a geometry, not a level). Breakdowns: the first fill of the day carries the loss (328t −21.3),
  longs −20.3 vs shorts +1.1, fills while the other side's level is still untouched −22.0 (150t, −.146 R/t) vs +2.8
  when it was already touched, and the nights S6 also fires −26.4 (153t) vs +7.3 on S6-free nights — the family loses
  most exactly where S6 wins. MDE: ≥ .18 R/t per half would have been seen; the family is negative in both halves.
- **T47.VP12-E / LONDON: DID NOT PASS** — 674t, WR 45.5, **net −74.7 (IS −25.9 / HO −48.8)**, R/t −.111, years 1/7, dd
  HO 54.5 > 2 × S6 (29.7), stress −29.7 / −53.1; cousins (s) −31.6, (t) −87.9 (31 consecutive losses), addpoc −96.4;
  level null: P between the shifts in IS (sm −19.5, sp −37.9), below the outward shift in HO — no level edge. Every
  profile × kind bucket negative (prior-overnight levels worst: −24.6 / −28.8).
- **T47.VP12-E / NEW YORK: DID NOT PASS** — 1,152t (the source's own NY object), WR 47.0, **net −93.6 (−52.8 / −40.8)**,
  R/t −.081, years 1/7, dd 105.9; cousins (s) +11.4 (−16.2 / +27.6; a 45-pt stop, a different trade), (t) −65.2, addpoc
  −158.9; level null: the outward shift beats the edge in both halves (−17.8 / −25.7 vs −52.8 / −40.8) — farther from
  value is less bad, the level is not a turning point. NY not net-positive in either half.
- Mechanics recorded: 4 levels per day, 42-49 % already touched before the Asia / London window opens (the "first
  tap" often happened in the dead hours or the prior session); fills mostly 0-1 per day; max_hold 0; gap fills 1-2.
- **Not tried:** the broken-level retest from the other side (setup C — the breakdown "other side already touched →
  flat" hints that levels behave differently after a break, post-hoc); the stacked-level A-rank fade (setup A); the
  value-migration retest (setup H); prior-WEEK levels; the inward-shift geometry as its own family (post-hoc); a
  5-minute touch definition; the family on ES.

Plain language: selling the first touch of yesterday's (or last night's) value-area edge and buying the first touch
of its bottom loses in all three markets on NQ 1-minute bars (Asia −19R, London −75R, New York −94R over six years);
entering a quarter of the way INSIDE the edge does better than the edge itself in Asia, which says the level is not
a turning point. The family also loses most on the nights S6 wins.

---

## Wave E — closing summary (2026-10-27)

**Tally: 4 engine-role entries, 11 verdict cells (E.1 ×3, E.2 Asia, E.3 ×3, E.4 ×3 + report rows) — 0 PASS.**
Builds v0.50.0 → v0.53.0 (four MINOR versions + two PATCHes), every option default OFF, S6 identities byte-exact at
each version, anchor green throughout (313 tests at v0.53.0); the hybrid tick engine forwards the stop/target options
and REFUSES the two resting-order families (no two-sided tick path). Nothing adopted, no config changed.

| entry | role | verdict (Asia / London / NY) | what was learned |
|---|---|---|---|
| E.1 VP10 node target | exit | DNP / DNP / DNP | Asia +10.8R (both halves) is a FARTHER-target effect (monotone in distance, not in the node; random-target null p .06; tail guard fails); London loses with any farther target; **powered cells** (MDE 20-25R) — the first on this base |
| E.2 VP13 balance fade | new family | DNP (Asia) / London row −69 | −39R, WR 40, every cousin negative; the level is a WR/distance trade-off; the as-written fill rule was a modelling bug (84 % marketable) caught by the mechanics gate and corrected before any outcome |
| E.3 VP11 node stop | stop | DNP / DNP / DNP | Asia +6.5R is 2026 and the floor veto; wider node stops lose everywhere; London −40R |
| E.4 VP12-E level entry | new family | DNP / DNP / DNP | −19 / −75 / −94R; the inward shift beats the edge in Asia (no level edge); loses most on S6's winning nights |

**Leads logged (post-hoc rows, each eligible for ONE pre-registered re-test on the reserve, none a rule):**
1. Asia: a 1-2R target on the ~quarter of trades whose node sits beyond 1R (E.1: +10.8R both halves, p .06, tail-carried)
   — the honest control is a plain `tp_r_mult 1.25 / 1.5` Asia test with the same random-target null (does the node
   add anything over a fixed farther target?). T31 found 2R worse; the 1-2R band is a new neighbourhood.
2. London: "skip when a node is < 0.5R ahead" (E.1.5: G +18.3, p .011 ALL / .153 IS / .019 HO, HO-carried) — the one
   London row in the SOURCE's direction in all of T47.
3. Asia: "tighter node stops only" (E.3 (b): +15.4, IS +1.5 / HO +13.9) — mostly the tight-node floor veto.
4. Asia: the inward-shift geometry of E.4 (+24.1 both halves, 362t) — a "fade a quarter inside the prior value edge"
   family; post-hoc, the lowest-prior of the four (geometry, not a level).

**Method notes carried forward.** (i) The mechanics gate (marketable-fill check, exact-Fraction re-derivation,
identity runs) caught one real modelling bug (E.2) before any outcome and is now part of every family build;
(ii) exit-kind counts are banned from gate orders (ruling 2); (iii) the random-target / random-stop re-score nulls
are the right nulls for level-based exits and stops — they showed that "a target at a node" and "a stop behind a
node" are distance effects; (iv) deployability prerequisites for any VP option: paper_sim priming to the previous
18:00 and the > 1 h reconnect gap (moot: nothing adopted).

**What remains untested (not closed):** the broken-level retest (setup C), the stacked-level fade (setup A), the
value-migration retest (setup H), the POC range fade (setup F), a runner-to-node with a second slot, a target that
follows the developing POC, the "reason dies" exit (reclaim of the dev POC), prior-WEEK levels (beyond `recent`),
the 16:00 "CVP" anchor, VP15 (absorption / delta — tick data, blocked). Every verdict above says only that THIS
definition, on THIS base (S6) or as THIS family, over THIS window did not pass; the four options stay in the engine,
default OFF, usable on the next base.

---

# Wave F — leftovers (PREREG_F.md)

### T47.VP-X1 (F.1) — "reason dies" exit: flatten when a bar closes beyond the developing POC against the trade — scored 2026-10-27 (WO#19)

Definition D: with a position open, after the bar's own stop / target checks, exit at the close of the first bar whose
close lies beyond the developing (18:00) POC on the stop side of the entry (`accept`, confirm 1); cousins: confirm 2
(a), the `recross` wording (the POC on the target side was visited and price closes back on the entry side) (b);
report row: POC frozen at the fill (f). Option `vp_exit_mode` (v0.54.0, default off, RULE 2 wired; hybrid refuses
when on; identities OFF / record / huge-confirm exact). Role tested: exit (early exit) — the source's own role.
Definition status: the video's one sentence, read literally; 20/20 by code on the user's behalf; TradingView not
done; declared: the primary fires mostly on trades whose POC already sat 1-3 pt on the stop side at the fill, on a
1-pt adverse close within ~5 bars. **Powered cells (MDE 20-26R, the best of the program)**; null = random early exits
at the fired trades' bar offsets, 1,000 draws; re-scores reproduce the engine's fired trades exactly (0 mismatches).

- **T47.VP-X1 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.2, IS +32.8 / HO +39.5): RECL 1057t +62.5 (IS +30.0 /
  HO +32.5), WR 58.4 (the exit converts 174 trades into small flattens), **gain −9.7 (IS −2.8 / HO −7.0)**, years 2/7,
  stress −15.1, dd ratio .93 / 1.04 / .97; null p .67 (the reclaim exit does WORSE than random early exits at the same
  times, whose mean is +65.9); cousins (a) −1.7, (b) −12.7 (IS −9.1 / HO −3.6; p .77), (f) −9.4 — all negative in
  both halves. The fired trades: 169 in OFF went 50 target / 97 stop / 22 flatten = −53.8R; with the exit −64.3R — the
  exit cuts the 50 that would have reached the target (ΔR q05 −1.42) and saves little on the 97 stops (most of the
  loss is already booked by a 1-pt adverse close at R ≈ 16-20 pt); by POC side at the fill the stop-side firings (130)
  lose −28.3 → −52.1 while the target-side ones (39) gain −25.5 → −12.2 — the only sub-row in the source's direction,
  39 trades. Next-open (live) fill makes it worse (+61.8 → +57.9). MDE: a gain ≥ 20.5R (IS 12.4 / HO 16.1) would have
  been found 80 % of the time; the observed gain is negative in both halves — a signed non-pass.
- **T47.VP-X1 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): RECL +33.3 (+23.8 / +9.5), **gain −18.1 (−2.1 /
  −16.0)**, years 3/7, stress −22.8, dd HO 1.19×; null p .94; (a) −14.4, (b) −15.1 (−8.3 / −6.8), (f) −15.8. Fired 148:
  OFF −49.8 → −67.9. Next-open +27.2. Signed.
- **T47.VP-X1 / NEW YORK (c2): DID NOT PASS** — RECL −41.3 (**IS −9.4 / HO −31.9**), gain −2.9 (+15.2 IS / −18.1 HO),
  NY negative both halves; null p .40 ALL / **.019 IS** / .95 HO — an in-sample-only sign that the holdout reverses
  (the T46 NY pattern); (b) −21.1; (f) +4.8. noc2 −286 (gain −25.2).
- Slot effect: none (0 lost trades; admitted 3-17 trades, ±1R) — the result is the exit's own.
- **Not tried:** the reclaim as a stop-tightening (move the stop to the POC) instead of a flatten; a partial exit;
  a reclaim measured on the prior-RTH POC or VWAP; a time-limited version (only after N bars, which would remove the
  1-5-bar firings that carry the loss); the target-side-only sub-row as a pre-registered wording (39 Asia trades —
  too thin on this base). **Next:** F.2 + F.3 (WO#20).

Plain language: exiting S6 trades early when price closes back across the night's point of control against them
loses money in every market (Asia −10R, London −18R, New York −3R with the second half −18R): the exit fires within
a few bars on a one-point adverse close and throws away about a third of the trades that would have reached the
target, while saving almost nothing on the ones that stop out; it is also worse than exiting at random at the same
moments. Filling at the next bar's open (as live would) makes it worse still.

### T47.VP-H (F.2) value-migration retest and T47.VP-C (F.3) broken-level retest — S6 keep-only overlays, L-stage — scored 2026-10-27 (WO#20)

Definitions D: F.2 keep = a long S6 line within 2 pt of a prior-RTH / prior-overnight VAH that was first closed
above ≥ 30 min earlier in the Globex day AND the developing VAL at S within 2 pt of it ("yesterday's premium is
today's discount"); F.3 keep = a short line within 2 pt of a prior VAL / POC first closed below ≥ 30 min earlier,
the setup closing on the broken side (longs mirror). Cousins 15 min / 4 pt; report rows: F.2 break-only (no
migration), F.3 VA-only. Role: selection (keep-only) on S6 — stage-0 slices, no PASS by rule. Definition status: the
videos' setups H and C as S6 overlays; samples (where ≥ 10 keeps) 20/20 by code on the user's behalf; TradingView
not done; agreement 61,914 checks and prefix 0 mismatches (features to the tie-fixed tool; 0 flags differ).

- **T47.VP-H (F.2) / ASIA, LONDON, NEW YORK: UNJUDGEABLE (empty by construction).** Keep sets 2 / 0 / 2 (noc2 3);
  cousin 2 / 0 / 2 (7). A prior VAH is broken ≥ 30 min before 57-98 % of setups, but the developing VA has
  "migrated" onto it in only 0.75-2.2 % of those — on S6's 1m lines the three coincidences never meet. Not
  widened. The break-only report row (migration dropped) clears 20 per half only in NY-noc2: 122t +9.7R, WR 54.6,
  +.079 R/t vs −.043 for the rest, IS +10.0 (WR 60) / HO −0.3, keep-better-than-random p .097 ALL / .054 IS / .40 HO,
  longs 64t +11.2 — an in-sample sign on the unfiltered NY stream, nothing in HO; a report row, not a cell.
- **T47.VP-C (F.3) / ASIA, LONDON, NEW YORK: UNJUDGEABLE (below 20 per half).** Keep sets 3 / 8 / 9 (noc2 30);
  cousin (15 min / 4 pt) 20 / 16 / 33 (noc2 116) — only the noc2 cousin is scorable: 116t −13.4R, WR 44.7, −.115 R/t;
  IS −17.1 (WR 36.2, keep-worse-than-random p .024) / HO +3.7; shorts 58t −13.1. A retest of a broken level from the
  other side is, if anything, a WORSE S6 setup in-sample on the unfiltered NY stream (post-hoc; the T46 "NY points
  the ICT way" family again, here as a bad keep set). VA-only report sets 1 / 3 / 2 / 12 — empty.
- MDE (noc2 only): a gap ≥ .23 R/t would have been seen; the full rule never reaches 80 %.
- **Not tried:** the setups as their OWN entries (a limit at the broken level's retest / at the migration overlap —
  families, each needing a PREREG and a build; E.4's level-entry family just failed, so the prior is low); a 5m
  break definition; a tolerance in VA-width units; the break-only NY long row as a pre-registered NY cell (reserve
  only). **Next:** F.4 (WO#21).

Plain language: the "value migration" and "broken level retest" setups almost never coincide with an S6 setup
(0-9 trades per market over six years), so they cannot be judged as S6 overlays; the one scorable variant — S6
setups right after a prior level was broken, on the unfiltered New York stream — is slightly good for longs in the
first half and nothing in the second, and the broken-support retest shorts are worse than average there.

### T47.VP-F (F.4) — POC range fade: the Asia balance-fade family with "no new orders after the first loss of the night" — scored 2026-10-27 (WO#21)

Definition D: the E.2 family (corrected rule) with `vp_bal_stop_after_loss 1` (v0.55.0, default 0 = off; cousin k = 2).
Role: the source's setup F ("fade the dev VAH / VAL repeatedly, 1:1, until the first loss"). Definition status: the
video's rule on E.2's mechanics; identity k = 0 ≡ E.2 P byte-exact; cap verified (no fill after a night's first loss;
max losses per night 1 / 2); a loss = gross rr < 0 (declared). A report run of a family that did not pass.

- **T47.VP-F (F.4) / ASIA: DID NOT PASS** — k1 1,297 trades (617 IS / 680 HO), WR 40.5, gross −39.6, **net −60.7 (IS
  −17.8 / HO −42.9)**, years ≥ 0 1/7, dd 46.4 / 60.1 (vs 2 × S6 18.8 / 30.4), stress −27.7 / −52.5; cousin k2 −45.8
  (−1.8 / −44.0), years 2/7. The cap only removes trades: the 395 trades it removes netted +21.7R in the uncapped family
  (IS +10.8 / HO +10.9) — the fills AFTER the night's first loss were the family's better ones (E.2 already showed the
  FIRST fill of a night is the losing one), so stopping after the first loss makes the family worse, not better; the
  source's rule is backwards on this stream. Level null inherited from E.2 (failed there). MDE per trade .097 / .093
  R/t — the family is negative in both halves, signed.
- **Not tried:** the mirror cap "stop after the first WIN" (the source's "lock the account after a good win", V30 —
  E.2's later fills being the better ones argues against it too); a per-night max-trades cap; the cap on the level-entry
  family (E.4, which also loses). **Next:** none in Wave F — closing summary below.

Plain language: telling the balance-fade family to stop for the night after its first loss makes it lose MORE (−61R vs
−39R), because the trades it would skip — the later fills of the night — were its better ones; the first fade of the
night is the bad one, which is the opposite of the source's rule.

---

## Wave F — closing summary (2026-10-27)

**Tally: 4 entries — F.1 ×3 verdict cells (DID NOT PASS ×3, powered, signed negative in every market), F.2 / F.3
UNJUDGEABLE on S6 (keep sets 0-9 trades per market — the setups never coincide with an S6 setup), F.4 DID NOT PASS
(the cap removes the family's better trades). 0 PASS. Builds v0.54.0 (`vp_exit_mode`) and v0.55.0
(`vp_bal_stop_after_loss`), default OFF, identities exact, anchor green (326 tests), hybrid refuses the new exit when on.**

What Wave F adds to the program's reading:
1. The "reason dies" exit is the best-powered test in all of T47 (MDE 20-26R) and is signed negative everywhere: on
   S6 an adverse close across the developing POC is not a reason to leave — it fires on a one-point adverse close
   within a few bars and cuts the trades that would have reached the target. A close-based early exit of any kind
   is worse than exiting at random at the same moments; a next-open fill (live) is worse still.
2. The source's level-based setups (H, C, B, E, F) cannot be judged as S6 overlays (they do not coincide with S6
   setups) and, when built as their own families (E.2, E.4, F.4), lose in every market on NQ 1m bars.
3. The one NY row with a sign (F.2 break-only longs on the unfiltered stream, IS only) joins the T46/T47 "NY points
   the ICT/VP way without paying" family — eight-plus wordings, no pre-registered NY cell has passed.

**Program totals (T47 Waves L + E + F):** 21 + 11 + 4 verdict cells, 0 PASS; 6 engine options (v0.50-0.55) default
OFF; 4 leads logged in the Wave E summary (Asia 1-2R node target vs a plain farther target; London "node < 0.5R
ahead" skip; Asia tighter-node stops; Asia inward-shift fade geometry) — each eligible for ONE pre-registered
reserve test with the user's go; nothing adopted.

**Still untested (not closed):** setup A stacked-level fade (own count check), a runner-to-node (X13, second slot,
user's go), a target that follows the developing POC, prior-week levels (beyond `recent`), the 16:00 "CVP" anchor,
the reclaim as a stop-tightening, the "stop after the first win" cap, VP15 absorption / delta (tick data). Every
verdict above is "did not pass under THIS definition, on THIS base / as THIS family, over THIS window".

---

# Wave G — the last cheap leftovers (PREREG_G.md)

### T47.VP-X2 (G.1) — reclaim as stop-tightening (stop to the reclaim bar's extreme ± 1 tick) — re-score screen, scored 2026-10-27 (WO#22)

Definition D: on F.1's `accept` fired trades, from the reclaim bar onward the stop moves to that bar's adverse
extreme ± 1 tick (never farther than the original stop), target unchanged, rr on the original R. Cousins: (a) stop
at the developing POC ± 1 tick; (b) the recross fired set with the primary rule; report rows: fast (≤ 5 bars) only,
3-pt buffer. Role: post-fill stop management; stage = re-score screen (no PASS possible). Definition status: 20/20
by code on the user's behalf; TradingView not done; identity replay 0 mismatches. Null = random-tighten null
(1,000 draws, seed 1; MDE G Asia 15.2R, London 13.7R, NY-c2 17.5R — powered).

- **Ruling on cousin (a) (marketable stops).** Every (a) stop sits at or past the reclaim bar's close by construction
  (a reclaim IS a close through the POC), so the walker books those exits at an unreachable price; the "as booked"
  gains (+8.1 / +1.5 / +47.5 / +127.5) are an artefact and are **struck from the record**. Reported instead: (a)
  with the executor's sensitivity fix (exit at the next bar's open): Asia −10.0 (−0.9 / −9.1), London −18.2, NY-c2
  +2.3 (+15.7 / −13.5), noc2 −3.5 — the same sign as the primary everywhere. The pre-registered null had the same
  flaw on ~10 % of its placements; the mkt-fixed null is the one quoted below (both are in `results/G/`).
- **T47.VP-X2 / ASIA: DID NOT PASS (screen)** — base S6 Asia +72.2 → ON +66.0 (IS 32.8 → 33.0 / HO 39.5 → 33.1),
  **ΔR −6.3 (+0.1 / −6.4)** on 169 fired trades (168 moved; the tightened stop sits at 25-75 % of the original R for
  most), years ok 4/7, p .77 ALL / .47 IS / .84 HO (mkt-fixed null; pre-registered .87); (a) −10.0; (b) −5.5 (−4.9 /
  −0.6); fast-only −8.1; 3-pt buffer −2.2 (−0.4 / −1.9). Tightening after an adverse close across the POC still cuts
  the target-reachers (the stop at the reclaim bar's extreme is hit by the next wiggle) and saves little on the full
  stops. MDE 15.2R — a signed non-pass.
- **T47.VP-X2 / LONDON: DID NOT PASS (screen)** — +51.4 → +32.5 (21.6 / 11.0), **ΔR −18.9 (−4.4 / −14.6)**, years 3/7,
  p .995; (a) −18.2; (b) −13.9; fast −9.6; buffer −8.9. Every wording negative in both halves.
- **T47.VP-X2 / NEW YORK (c2): DID NOT PASS (screen)** — −38.4 → −36.3, **ΔR +2.1 (+15.2 IS / −13.1 HO)**, p .47 ALL /
  .001 IS / .99 HO — the F.1 pattern again (an in-sample-only NY sign reversed in the holdout); NY negative in both
  halves either way; buffer +9.7 (+10.4 / −0.7), fast +7.0. noc2 −4.9. Holm over the three p_ALL: 1.0 everywhere.
- **Not tried:** the engine form (not warranted by the screen); a tightening that waits N bars after the reclaim; a
  breakeven move instead of the bar extreme; a tightening on the prior-RTH POC reclaim.

### T47.VP-A (G.2) — stacked-level fade (setup A): the E.4 level-entry fills with ≥ 2 value levels within 2 pt — count + slice, scored 2026-10-27 (WO#22)

Definition D: E.4 P fills whose entry level has ≥ 2 of the 12 value levels (pW / pRTH / pON / dev × VAH / POC / VAL,
roll-adjusted, at the bar before the fill) within 2 pt (cousin 4 pt; report n ≥ 3). Role: selection inside a family
that lost; stage 0 (count, slice where ≥ 20 per half). Counts keep / cousin (IS / HO): Asia 22 / 16 (below 20 →
UNJUDGEABLE, not scored), London 31 / 22, NY 58 / 53; n ≥ 3: 0 / 0 / 5.

- **T47.VP-A (G.2) / ASIA: UNJUDGEABLE (below 20 per half).**
- **T47.VP-A (G.2) / LONDON: no decision (stage 0: not negative in both halves, no sign above noise)** — keep 53t +3.4R
  (IS +0.3 / HO +3.0), WR 53.8 vs 44.8 for the rest of a family at −74.7R; keep-better-than-random p .105 / .25 / .11;
  cousin (4 pt) 101t +5.2 (+4.7 / +0.5), p .034 / .083 / .14; shorts +6.0, longs −2.6. A stacked level is a less bad
  place for the level entry than a single level (the family loses −.11 R/t elsewhere), but the A-rank subset earns
  ~+.06 R/t on 53 trades — a family built on it would need to beat S6 London's +.05 R/t on 1,053 trades; not built.
- **T47.VP-A (G.2) / NEW YORK: no decision** — keep 111t −2.2 (−3.3 / +1.0), p .25; cousin 194t +4.6 (−7.5 / +12.2,
  p .060 / .46 / .019 — HO-carried); n ≥ 3: 5t. Nothing.
- **Not tried:** the stacked-level family as its own entry with the stack's outer edge as the stop (setup A's own
  stop rule); a stack definition in VA-width units; stacks on the balance-fade family.

Plain language (Wave G): moving the stop closer after price closes across the night's point of control against the
trade loses in Asia and London and flips sign between halves in New York — tightening is no better than the flatten
F.1 tested; the "stop at the POC" variant turned out to be unfillable by construction and was struck. Entries at a
level where two or more value levels overlap are a less bad subset of a level-entry family that loses everywhere
(London +3R on 53 trades) — not a strategy.

---

## Wave G — close (2026-10-27)

**2 entries, 0 PASS; the primary of G.1 is signed negative in Asia and London (powered, MDE 14-15R) and IS-only in NY;
G.2 is a count that stays below 20 per half in Asia and shows nothing above noise in London / NY.** Method note: a
stop placed at a level that price has ALREADY closed through is marketable — the re-scorer must exit such trades at
the next open; the cousin-(a) "as booked" numbers are struck, and `rescore_vpx2.py` keeps the fix as the default.
**With Wave G the on-disk, no-go-needed T47 list is exhausted.** Program totals (Waves L + E + F + G): 39 verdict
rows + slices, 0 PASS; six engine options v0.50-0.55 default OFF; four reserve-only leads (Wave E summary). Waiting
on the user: X13 (second slot: runner-to-node, the F2-style runner), the reserve looks for the four leads, VP15 (tick
data). Every row says only that THIS definition, on THIS base / as THIS family, over THIS window did not pass.
