# T46 Wave 1 — verdicts (written by the Fable work manager, one entry at a time, in PREREG §4 order)

Base S6 per-market cells, window 2020-01-01 → 2026-10-01, phantom identity (G = −Σ net R of flagged trades),
rules in `PREREG.md`. Each verdict: `T46.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6,
window W: <numbers>. MDE: … Definition status: … Role: … Not tried: … Next: …` + one plain sentence for the user.

## Gate record (filled from WO#1 before any scoring)

| entry | definition confirmed (who / date / k of 20) | power label per market (Asia / London / NY), full-rule MDE G |
|---|---|---|
| B2 | main session on the user's behalf / 2026-10-26 / 20 | underpowered / underpowered / underpowered — 35.3R / 37.2R / not reached |
| C3 | same / 20 | underpowered ×3 — 51.2R / 51.8R / n.r. |
| A3 | same / 20 | underpowered ×3 — package 62.4R / C2 (judged London cell) 57.6R / n.r. |
| A1 | same / 20 | underpowered ×3 — 58.2R / 56.2R / n.r. |
| A2 | same / 20 | underpowered ×3 — 49.0R / 51.3R / n.r. |
| C1-s0 | n/a (slice) | underpowered — analytic gap .170 R/t, full rule n.r. |
| B4 | same / 20 | underpowered ×3 — 55.9R / 56.4R / n.r. |
| A5 | same / 20 | sign row — 53.8R / 49.9R / n.r. |
| A4 | same / 20 | sign row — 61.0R / 56.4R / n.r. |

Ruling (PREREG §7): Wave 1 runs as a screen; non-passes are "uninformative below the MDE"; a stage-2 PASS stands.

## Verdicts

### T46.B2 — a one-tick sweep is not a raid (phantom when sweep depth ≤ 1 tick) — scored 2026-10-26 (WO#2)

Definition D: depth = S.h − prev.h (short; mirror long) in ticks at the setup close; phantom when ≤ 1 tick; cousin
≤ 3 ticks. Role tested: entry filter (veto), phantom form — the source's own role. Definition status: guessed
from video 02 (BACKLOG Q22 open: what excess counts); sample 20/20 confirmed by the main session on the user's
behalf, 2026-10-26. Scorer validated (T45 reproduction exact; planted −0.30 R/t found 100 % stage 1 / 72 % stage 2).
Null: side-stratified trade-matched, 2,000 draws, seed 1 (cross-checked with `sweep_tools phantom-null`).

- **T46.B2 / ASIA: DID NOT PASS** — definition D, base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged
  124t (60 IS / 64 HO) +3.5R, WR 53.3 vs kept 54.7; G −5.4 IS / +1.9 HO (stage 1 fails: G_IS < −3); years ok 4/7;
  p .27 / .47 / .23; cousin (≤ 3 ticks, 338t) G −4.6 IS / −12.3 HO. Flagged R/t +.028 vs kept +.075 (ALL) — the
  one-tick sweeps are ordinary S6 trades, slightly better than the rest in IS. MDE: a gap of ≥ .33 R/t (~16 WR
  pts, ≈ 35R) would have been found 80 % of the time — **uninformative below that**.
- **T46.B2 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 115t (53 / 62) +14.7R; G +4.2 IS /
  **−19.0 HO**; years ok 2/7; p .83 / .13 / .99; cousin G +3.1 IS / −21.8 HO. The halves disagree: IS flagged WR
  45.7 % (ICT sign), HO 66.7 % (reverse; post-hoc reverse p HO .0105, ALL .17). A sign flip between halves is
  noise-shaped, not a lead; the HO reverse sign is a London reverse → **charged to the P29 family (PREREG §3),
  no lead booked**. MDE: ≥ .36 R/t (~18 WR pts, ≈ 37R) — uninformative below that.
- **T46.B2 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 109t (57 / 52) −8.7R, WR 46.7;
  G +4.5 IS / +4.2 HO (ICT sign, small); ON −20.1 / −9.6 (NY rule fails: not net-positive), kept gross R/t −.004;
  p .27 / .35 / .31; cousin G −9.3 IS / +6.7 HO (disagrees). MDE: full rule never reaches 80 % on NY (its ON > 0
  clause) — uninformative. NY no-c2 (report): flagged 419t −13.2R, G +16.8 IS / −3.6 HO, p .57.
- Descriptive: exact-depth buckets (1..7, 8+ ticks) show no monotone pattern in any market (Asia R/t +.03 /
  +.05 / +.08 / −.07 / +.17 / −.05 / +.01 / +.12; London +.13 / −.03 / +.07 / +.05 / +.15 / +.20 / +.01 / +.01).
- Engine confirmation (Asia, pre-named): booked 920t +68.73 = ON; phantoms 124t +3.52 = the flagged set; booked =
  base minus flagged trade by trade. Stamp `v0.47.0+7845e55-dirty` — the dirt is a doc (`research/BACKLOG_RESEARCH.md`)
  edited by a concurrent session; `git diff dbf0872 HEAD -- src scripts config` empty. Accepted as a confirmation of
  an identity (no number depends on it); not re-run because B2 is not a candidate.
- **Not tried:** depth relative to vol24 or to the setup candle's range; depth against a swing / session / PD
  pool instead of the previous candle (lane A's object); a close-beyond-the-level reading of "raid"; tick-level
  verification that one-tick excesses are real prints (bars only). **Next:** C3 (WO#3). B2's ≥ 2-tick rule stays
  as B5's raid definition if B5 is ever built (PLAYBOOK Wave 3), unchanged by this result.

Plain language: on S6, sweeps that beat the previous candle's high by just one tick trade exactly like the others
(≈ 53 % win rate everywhere); vetoing them does not help in any market, and the test could only have seen a very
large effect.

### T46.C3 — the gating gap was already CE-invalidated by an earlier candle (phantom) — scored 2026-10-26 (WO#3)

Definition D: gating gap = the engine's own gap at S (bars-only replica, identity 3,869/3,869 vs engine events);
flag when ≥ 1 bar strictly between candle 3 and S closed beyond the gap's CE in the gap's kind (n_ce ≥ 1), both
sides; cousin n_ce ≥ 2; report row n_in ≥ 1. Role tested: entry filter (veto), phantom — the video's role.
Definition status: the video's invalidation rule (not the trader's; the trader's FVG rule is "pending" in memory);
sample 20/20 confirmed by the main session on the user's behalf, 2026-10-26. Null side-stratified, 2,000 draws,
seed 1, `phantom-null` cross-check agrees.

- **T46.C3 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged 261t (88 IS /
  173 HO) +21.5R, WR 55.3 vs kept 54.3; **G −6.6 IS / −14.9 HO**; years ok 1/7; p .59 / .39 / .68; cousin n_ce ≥ 2
  (50t) G −5.0 / −2.1. Flagged R/t +.083 vs kept +.065: CE-invalidated gaps gate slightly BETTER trades (reverse p
  .41 — nothing). MDE: a gap of ≥ .26 R/t (~13 WR pts, ≈ 51R) would have been found 80 % of the time —
  **uninformative below that**.
- **T46.C3 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 274t (117 / 157) +7.2R, WR 52.9 vs
  kept 53.8; **G −7.7 IS / +0.5 HO** (stage 1 fails, G_IS < −3); years ok 3/7; p .34 / .56 / .25; cousin (49t)
  G −8.8 / −1.1 (cousin IS 22t WR 77.8 %, reverse p IS .051 — a 22-trade cell; a London reverse sign → **charged to
  the P29 family (PREREG §3), no lead booked**). n_in ≥ 1 report row (578t): G −12.8 / −5.2. MDE: ≥ .26 R/t
  (~13 WR pts, ≈ 52R) — uninformative below that.
- **New York (report rows, not verdict cells):** NY-c2 flagged 482t −10.8R, G +19.9 IS / −9.1 HO, ON −4.7 / −22.9
  (negative both halves), p .48 / .15 / .84; cousin n_ce ≥ 2 (101t) G +11.6 / +1.8 (p_IS .039, ALL .12) — the one
  ICT-signed cell of the entry, on a market that stays net-negative; recorded, not a cell. NY no-c2: G +36.4 IS /
  −17.0 HO, p .93.
- Descriptive: n_ce buckets are not monotone anywhere (Asia 0 / 1 / 2 / 3+ R/t +.065 / +.069 / +.268 / −.523 on
  783 / 211 / 42 / 8 trades; London +.057 / −.012 / +.200 / +.201 on 779 / 225 / 37 / 12). Gap-kind × side is a
  long/up-gap tilt in Asia and London (up-gap longs +.100 / +.133 R/t), the index-drift confound, not the rule.
- Engine confirmation (London, pre-named): booked 779t +44.23 = ON; phantoms 274t +7.19 = the flagged set;
  trade-by-trade identity TRUE. Stamp `v0.47.0+7845e55-dirty` (dirt = the other session's doc edit; engine diff
  empty) — accepted for an identity check.
- **Not tried:** the strict CE rule applied IN THE ENGINE as the gap's death (the next-older or next-formed gap
  would then gate — a different setup population a phantom cannot emulate; engine option, Wave 2+ if wanted);
  invalidation counted only within the last N bars or weighted by age; the directional gap instead of `any`;
  a "re-presentation after invalidation" wording; the inverted-gap reading (C2, Wave 2) — the flip side of the
  same rule. **Next:** A3 (WO#4).

Plain language: on S6 a gap that an earlier candle had already closed past its midpoint still gates perfectly
ordinary trades (Asia slightly better, London the same); deleting those setups does not help in either traded
market, and only a very large effect could have been seen.

### T46.A3 — Power of 3 / AMD session state (package: phantom inside accumulation + against the distribution) — scored 2026-10-27 (WO#4)

Definition D: accumulation range R = the clock window before the market (Asia 16:00-19:59, London 20:00-23:59,
NY 02:00-09:29); state from the latest bar outside R up to the setup (none → ACC, flag both sides; excursion then
close back inside → distribute the other way, flag the side against it; close still outside → continuation).
Judged cells per PREREG §7: Asia and NY = the package; **London = the directional piece (C2)** (fallback: the
package flags 64 % of London). Cousins: C1 = the package on the alternative range; C2 / package. Role tested:
selection (side/context veto), phantom — the source's role. Definition status: guessed from video 08's daily
example (BACKLOG Q10/Q16 on the trader's own ranges unanswered); sample 20/20 confirmed by the main session on
the user's behalf, 2026-10-26. Null side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T46.A3 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: package flags 687t
  (248 IS / 439 HO) +26.8R, WR 52.9 vs kept 57.8; **G −20.2 IS / −6.6 HO**; years ok 2/7; p .07 / .35 / .07 (a random
  687-trade set costs −48.8 ± 14.9 — the flagged trades are worse than average, +.039 vs +.128 R/t, but still
  profitable, so vetoing them loses); C1 (prev-RTH range) G −11.4 / −40.4; C2 (directional only) G +6.6 / −21.6.
  State × side: Asia's weak trades are shorts in every state (ACC short −.014, +1 short −.030 R/t); the longs are
  good in every state (+1 long +.167). ACC-only report row: IS +.372 R/t longs (WR 69.6 %), HO negative — a sign
  flip, noise-shaped. MDE: a gap of ≥ .27 R/t (~13 WR pts, ≈ 62R) would have been found 80 % of the time —
  **uninformative below that**.
- **T46.A3 / LONDON (judged cell = directional piece C2): DID NOT PASS** — base S6 London (1053t +51.4): flags
  572t (251 / 321) +36.7R, WR 54.3 vs kept 52.8; **G −15.2 IS / −21.5 HO**; years ok 1/7; p .73 / .54 / .75. The
  trades taken AGAINST the "distribution" are London's slightly better ones (+.064 vs +.031 R/t; reverse p .28 —
  not significant). Package G −9.6 / −25.0 (p .55); C1 (full overnight range) G −3.9 / −45.1, HO reverse p .011 —
  a London reverse sign, **charged to the P29 family**. **ACC-only row = the P29 family's one pre-registered test on
  this base (PREREG §3): DID NOT PASS** — 103t −2.1R, G +5.7 IS / −3.5 HO, p .22 / .08 / .55: the no-move London
  setups are not bad trades (ACC shorts −.116 R/t on 59t, ACC longs +.107 on 44t — tiny cells). The T44/T45
  "London likes a big move" lead therefore stays post-hoc; its complement does not confirm it. MDE: ≥ .22 R/t
  (~11 WR pts, ≈ 58R) — uninformative below that.
- **T46.A3 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): package flags 1128t (555 / 573) −23.4R;
  **G +16.5 IS / +6.9 HO (ICT sign in both halves)** but ON −8.1 / −6.9 (NY rule fails), kept gross R/t −.010,
  p .53 / .50 / .56; C1 G +29.8 / −2.5; C2 G +12.9 / +15.3 (ON −11.6 / +1.5, p .33). NY no-c2 (report): package
  G +69.1 / +84.6, p .39; C1 G +210 (p .07). The ICT direction holds consistently in New York without beating any
  null and without making NY positive — a sign to keep for any future NY rule set, not a cell. MDE: NY's full rule
  never reaches 80 % — uninformative.
- Engine confirmation (London C2, pre-named): booked 481t +14.74 = ON; phantoms 572t +36.68 = the flagged set;
  trade-by-trade identity TRUE. Stamp `v0.47.0+7845e55-dirty` (the other session's doc edit; engine diff empty) —
  accepted for an identity check.
- **Not tried:** a detected consolidation instead of clock ranges; a re-entry-within-N-bars ("aggressive")
  condition; the state restricted to the London 02:00-05:00 killzone (lane C's cousin); the package as a sizing
  tilt; a short-only Asia veto by state (post-hoc — would be a new numbered test); the package × A1 agreement row
  (deferred to WO#5 so A1 stays unseen); SD-projection targets (blocked, PLAYBOOK §5). **Next:** A1 + A2 (WO#5).

Plain language: splitting each session into "range / fake-out / expansion" from the previous session's range and
refusing to trade inside the range or against the expansion does not improve S6 — in Asia it throws away good
longs, in London the "against" trades are slightly better, and in New York it points the right way but the
market still loses. The London "no-move setups are the bad ones" reading (the flip side of T44/T45) did not pass.

### T46.A1 — daily bias from the previous day's closure (phantom counter-bias trades) — scored 2026-10-27 (WO#5)

Definition D: at the previous trading day's close, bias +1 if it closed above the day-before's high, −1 if below its
low, else the sweep-and-close-back-inside reading (−1 after a failed high, +1 after a failed low), 0 otherwise;
the whole next trading day is flagged on the counter-bias side. Cousin = failure-to-displace states only; report
row = closure-only states. Role tested: selection (side), phantom — the source's role. Definition status: guessed
from video 01 (the trader's own daily-bias rule was never asked); sample 20/20 confirmed by the main session on the
user's behalf, 2026-10-26. Null side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T46.A1 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3), window 2020-01 → 2026-10: flagged 426t (150 IS /
  276 HO) +46.7R, WR 56.4 vs kept 53.3; **G −25.2 IS / −21.4 HO**; years ok 1/7; p .80 / .83 / .64; cousin G −11.5 /
  −9.9. The counter-bias trades are Asia's BETTER trades (+.110 vs +.041 R/t; reverse p .20 — not significant);
  bias × side: bearish-bias longs +.131 R/t, no-bias longs +.241 — the T38 pattern (Asia's best longs are the
  "wrong-looking" ones) again. MDE: ≥ .23 R/t (~12 WR pts, ≈ 58R) — **uninformative below that**.
- **T46.A1 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 470t (197 / 273) +6.3R, WR 51.8 vs
  kept 55.0; **G −7.7 IS / +1.4 HO** (stage 1 fails, G_IS < −3); years ok 4/7; p .15 / .37 / .14. Cousin
  (failure-to-displace only, 169t): G +0.2 / +5.9, p .11 / .28 / .14 — meets stage 1 as a row (gains ≈ 0, no null
  beaten); closure-only G −7.9 / −4.6. Side pattern (post-hoc, not a cell): bullish-bias SHORTS lose (226t −15.3R,
  WR 47.4 %) while counter-bias longs win (244t +21.7R) — the bias separates London shorts only; a short-only
  wording would be a new numbered test. MDE: ≥ .22 R/t (~11 WR pts, ≈ 56R) — uninformative below that.
- **T46.A1 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 715t −17.9R, G +23.5 IS / −5.7 HO,
  ON −1.1 / −19.5 (NY rule fails), p .46; cousin G −5.6 / −5.2; closure-only G +29.1 IS / −0.5 HO (p_IS .04).
  NY no-c2 report: G +65.5 / +44.1, p .45. Uninformative (NY full rule never reaches 80 %).
- A3 × A1 agreement row (report, the "narrative" package): Asia G −19.2 / −3.2 (p .48); London G −0.2 / +0.7
  (p .15; flagged shorts 144t −15.8R WR 44.7 vs flagged longs +15.4); NY G −2.9; no-c2 G +70.5. Nothing.
- Engine confirmation (London, pre-named): booked 583t +45.12 = ON; phantoms 470t +6.31 = flagged set; identity
  TRUE. Stamp `v0.47.0+7845e55-dirty` (other session's doc; engine diff empty) — accepted.
- **Not tried:** the RTH-day (09:30-16:00) candle as the daily candle; body-based "take"; carrying the bias through
  inside days; a short-only London wording (post-hoc lead above); the sizing form (1.5× / 0.5×); A6 (bias-conditioned
  draw target) — its gate is "A1 or A2 stage-1 pass in that market": not met by A1 anywhere. **Next:** A2 below.

Plain language: the previous day's close-above / close-below / failed-sweep bias does not tell S6 which side to
avoid — in Asia the trades against the bias are the better ones, in London only the shorts care, and New York
stays negative either way.

### T46.A2 — intraday draw-on-liquidity state (which PD level was consumed today) — scored 2026-10-27 (WO#5)

Definition D: over the current trading day up to the setup, if exactly one of PDH / PDL has been taken: rejected
(close back inside) → the other level is the draw; accepted (close beyond) → continuation; trades against the draw
are flagged. Cousin = the same rule on the previous week's levels (also A5's cousin); report row = "both taken →
last side decides". Role: selection (side), phantom. Definition status: guessed from videos 01/03 (BACKLOG Q10/Q16
on the trader's levels unanswered); sample 20/20 confirmed by the main session on the user's behalf, 2026-10-26.

- **T46.A2 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3): flagged 230t (84 IS / 146 HO) +6.0R, WR 52.1 vs
  kept 55.3; **G −6.6 IS / +0.6 HO** (stage 1 fails); years ok 3/7; p .22 / .45 / .20; cousin (PW) G −6.3 / −18.0.
  Flagged shorts −11.7R (WR 45.9) vs flagged longs +17.7R: the Asia-short story once more. MDE: ≥ .27 R/t
  (~14 WR pts, ≈ 49R) — **uninformative below that**.
- **T46.A2 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 343t (151 / 192) +36.0R, WR 56.2 vs
  kept 52.4; **G −17.9 IS / −18.1 HO**; years ok 1/7; p .90 / .84 / .81; cousin G −17.4 / −19.0. Reverse: the
  trades AGAINST the PD draw are London's better trades (+.105 vs +.022 R/t; reverse p .096 ALL) — a London reverse
  sign → **charged to the P29 family**; by branch, the PDL-rejected shorts (85t, +.209 R/t, WR 62 %) and the
  PDL-/PDH-accepted longs (+.174 / +.183) carry it — i.e. fading a fresh PD-level sweep and buying a PD-level
  break both work in London (post-hoc, not cells). MDE: ≥ .22 R/t (~11 WR pts, ≈ 51R) — uninformative below that.
- **T46.A2 / NEW YORK (c2): DID NOT PASS (stage 2)** — base NY-c2 (1772t −38.4): flagged 770t (376 / 394) −54.7R,
  WR 47.1 vs kept 51.7; **G +40.1 IS / +14.6 HO; ON +15.5 IS / +0.7 HO; stage 1 TRUE** (years ok 6/7, kept gross
  R/t +.030, NY net-positive in both halves — the first NY phantom cell to do so). Stage 2: p .030 ALL / .023 IS /
  **.28 HO → fails the per-half rule** (HO ON +0.7 is a coin). Cousin (PW) G +5.8 / +8.9 (cousin_ok TRUE, but its ON
  is −18.8 / −4.9); "last side decides" G +38.8 / +9.2, p .09 / .03 / .45; NY no-c2 G +42.0 / +78.0, p .27, ON still
  −91 / −50. Flagged shorts carry it (387t −44.1R, WR 45.0 %); flagged longs −10.6R. Engine-backed (confirmation
  below). **This is a stage-1 pass — one of the ~1.2-1.6 expected by chance in 24 cells; HO adds nothing above
  the null.** Recorded as a NY lead (POSITIVES-grade), not a candidate. The A6 gate ("A1 or A2 stage-1 pass in that
  market") is technically met for NY only; recommendation: do not build A6-NY (exit change, lowest prior, NY has no
  accepted rule) unless the user asks after Wave 2.
- Engine confirmations: London (pre-named) booked 710t +15.44 = ON, phantoms 343t +35.99, identity TRUE; NY-c2
  (stage-1 pass, run unasked — accepted) booked 1002t +16.26 (IS +15.5 / HO +0.7) = ON, phantoms 770t −54.67,
  identity TRUE. Stamps `v0.47.0+7845e55-dirty` (other session's doc; engine diff empty).
- **Not tried:** the pre-registered PASS wording on a fresh sample for NY (reserve, or a pre-registered re-test as
  a short-only NY veto — anti-churn: one re-test); the state at the BAR BEFORE THE FILL instead of the setup;
  session levels (Asia/London H-L) as the consumed pool; a "both taken → last side" primary; the acceptance and
  rejection branches as separate cells (post-hoc leads above). **Next:** C1 stage 0 + B4 (WO#6).

Plain language: knowing which previous-day level today has already taken does not help Asia, and in London the
trades it would veto are the better ones. In New York it points the right way and is the first filter to leave
New York slightly positive in both halves — but the second half is a coin flip against random vetoes, so it is a
lead to watch, not a rule.

### T46.C1 stage 0 — Silver Bullet 10:00-11:00 slice of the NY-C2 list — scored 2026-10-27 (WO#6)

Definition D: NY-c2 base trades with setup 10:00-10:59 and fill before 11:00 (S6's rule set, 1R, inside the
Silver Bullet hour); a slice, not a phantom. Role tested: time filter (entry window) — the source's role, minus
the source's exit (declared deviation, lane C). Definition status: the video's exact hour; no sample needed.

- **T46.C1 / NEW YORK: DID NOT PASS (stage 0)** — base NY-c2 (1772t −38.4), window 2020-01 → 2026-10: slice
  249t (121 IS / 128 HO), WR 47.0, gross −15.0, **net −0.72 IS / −17.71 HO** (−.074 R/t; the rest of NY-c2 −.013);
  4 of 7 years negative, 2024-25 −17R; random same-count NY subsets beat it (p .81 / .38 / .93). Pre-registered
  decision rule: net < 0 in both halves → **the engine cell (C1 stage 1), C1-PM and C1w are not built**. Gross
  R/t is positive in IS (+1.0R on 121t) only, so the C1w condition is not met either.
- Report rows: neighbour 10:30-11:30 233t +1.9R (IS +2.5 / HO −0.6, p .30) — no point peak at 10:00, just a
  flat NY. The presenter's own window (2023-07-03 → 08-18): 7 slice trades, 3W / 4L, −1.1R against his 10W / 5L
  (≈ +44R at 1 %) — his result rests on ~5R targets, discretionary entries at the displacement FVG / breaker and a
  45-day sample, none of which S6's 1R retest reproduces. London 03:00-04:00 slice 109t −4.9R (vs the rest of
  London +56.3R, +.060/t; p .85). NY no-c2 10-11: 1116t −29.3R.
- MDE: the slice could only have seen a gross edge ≥ ~.17 R/t (~8 WR pts); it shows the opposite sign in HO.
- **Not tried:** the Silver Bullet model as taught (far-side-of-the-09:00-candle target, raid-extreme stop,
  BE at 3R = C1w; the presenter's entries at the displacement FVG CE / breaker — R < 12 pt, blocked on bars);
  the engine cell with `flatten: day` (not built per the rule above); PM 14:00-15:00; the 10-11 hour with lane B's
  entry leg if one ever passes. **Next:** B4 below.

Plain language: S6's rules inside ICT's 10-11 am "Silver Bullet" hour lose money in both halves (−18R on 249
trades, worse than the rest of the New York day); on the presenter's own 45 days our version went 3-4. The video's
+44 % needs its 3-7R targets and discretionary entries, which we cannot test on 1-minute bars.

### T46.B4 — OB quality: the up-close run must contain a full-bodied candle (phantom) — scored 2026-10-27 (WO#6)

Definition D: the up-close run before the sweep per the engine's `_protected_swing`; phantom when there is no run
or no candle in it has body ≥ 50 % of its range; cousin 60 %; report rows: no-run alone, first candle's body.
Role: entry filter (veto), phantom. Definition status: guessed from videos 05/10 (BACKLOG Q21 doji, Q23 which
candle — unanswered); sample 20/20 confirmed by the main session on the user's behalf, 2026-10-26. Null
side-stratified, 2,000 draws, seed 1; cross-check agrees.

- **T46.B4 / ASIA: DID NOT PASS** — base S6 Asia (1044t +72.3): flagged 436t (147 IS / 289 HO) +14.2R, WR 52.8 vs
  kept 55.9; **G −13.3 IS / −0.9 HO** (stage 1 fails); years ok 4/7; p .13 / .44 / .11; cousin 0.6 G −15.2 / −20.3.
  No-run alone G −6.5 / +2.6 (p .25). Body buckets: < .3 −.039 R/t, .3-.5 +.107, ≥ .7 +.101 — not monotone. MDE:
  ≥ .22 R/t (~11 WR pts, ≈ 56R) — **uninformative below that**.
- **T46.B4 / LONDON: DID NOT PASS** — base S6 London (1053t +51.4): flagged 417t (165 / 252) +37.5R, WR 55.6 vs
  kept 52.2; **G −19.6 IS / −17.9 HO**; years ok 2/7; p .88 / .86 / .74; cousin G −26.0 / −23.1 (reverse p .065).
  Reverse: the wicky-run / no-run setups are London's better trades (+.090 vs +.022 R/t; reverse p .12), and the
  "full-bodied OB" bucket (body ≥ .7, 366t) is London's WORST bucket in both halves (−.040 IS / −.033 HO R/t,
  WR 48.9) — the opposite of the video's claim. A London reverse sign → **charged to the P29 family**. MDE:
  ≥ .23 R/t (~11 WR pts, ≈ 56R) — uninformative below that.
- **T46.B4 / NEW YORK (c2): DID NOT PASS** — base NY-c2 (1772t −38.4): flagged 817t −24.3R, G −0.4 IS / +24.8 HO,
  ON −25.0 / +10.9 (NY rule fails in IS), p .37 / .79 / .10; cousin G +18.3 / +27.2 (cousin_ok, ON −6.3 / +13.3);
  no-c2 G +61.7 / +58.7 (p .48, ON −72 / −69). HO-only ICT sign in NY, nothing in IS. Uninformative (NY power).
- Engine confirmation (London, pre-named): booked 636t +13.98 = ON; phantoms 417t +37.45 = flagged set; identity
  TRUE. Stamp `v0.47.0+7845e55-dirty` (other session's doc; engine diff empty) — accepted.
- **Not tried:** body in points or vs vol24; the run allowed to end at S−2 / doji continuing (Q21); a 2m/5m OB;
  the OB-open line (B1, Wave 2) — the OB's PRICE, not its shape, is the lane's main idea and is untouched by this
  result; a London "wicky run" keep-only reading (post-hoc; P29 family). **Next:** A5 + A4 sign rows (WO#7).

Plain language: whether the candles that ran into the sweep were "full-bodied" or wicky makes no difference in
Asia, and in London the full-bodied ones are actually the worst trades; removing the wicky ones costs money in
both traded markets.

### T46.A5 — weekly bias (previous week's H/L, daily-close confirmation) — SIGN ROW, scored 2026-10-27 (WO#7)

Definition D: after a completed trading day of the current week, if exactly one of PWH / PWL has been taken:
rejected → the other is the draw, accepted → continuation; the whole next day is flagged on the side against the
draw; Monday never flags (sanity check passed: no Monday flags). Cousin = A2's PW bar-level cell (WO#5). Role:
selection (side), phantom. Definition status: guessed from video 01 D7; sample 20/20 confirmed by the main session
on the user's behalf, 2026-10-26. Pre-registered as a sign row: UNJUDGEABLE (underpowered) unless powered.

- **T46.A5 / ASIA: UNJUDGEABLE (underpowered) — sign: against.** flagged 294t +17.1R (WR 53.5 vs kept 55.0);
  G −4.3 IS / −12.8 HO; 2/7 years; p .42; cousin G −6.3 / −18.0. The with-bias long branch is good again
  (PWL-rejected longs 74t +.376 R/t, WR 70.4 — T37.C3W's report row, still a report row). MDE ≥ .26 R/t (≈ 54R).
- **T46.A5 / LONDON: UNJUDGEABLE (underpowered) — sign: against (reverse).** flagged 300t +34.3R (WR 57.1 vs
  52.2); G −12.2 / −22.2; p .93, reverse p .075 ALL / .07 HO — another London reverse sign, **charged to the P29
  family**. MDE ≥ .23 R/t (≈ 50R).
- **T46.A5 / NEW YORK (c2): UNJUDGEABLE — sign: flat.** G +1.5 / −4.2, ON −41.1; cousin G +5.8 / +8.9; no-c2
  G +26.8 / +76.3 (p .22, ON still −107 / −51).
- Not tried: the bar-level PW rule as primary (it is the cousin); PW levels as the consumed pool inside the week
  with session confirmation; the long branch as a size tilt (T37.C3W's form).

### T46.A4 — the day's open as the premium/discount line (sell above / buy below) — SIGN ROW, scored 2026-10-27 (WO#7)

Definition D: anchor open O = Asia 18:00 bar open, London 00:00 bar open, NY 09:30 open; phantom shorts below O and
longs above O (they chase the body instead of selling the wick); cousin = the session open (20:00 / 02:00 / 08:30).
Role: selection (side), phantom; re-open of T27.D3 on S6 (London), new Asia anchor. Definition status: the video's
reading; sample 20/20 confirmed by the main session on the user's behalf, 2026-10-26. Sign row.

- **T46.A4 / ASIA: UNJUDGEABLE (underpowered) — sign: strongly REVERSED.** flagged 542t +63.0R (WR 57.1 vs kept
  51.8); G −27.2 IS / −35.8 HO; p .95, reverse p .046 ALL / .10 IS / .12 HO; cousin (20:00 open) G −21.7 / −35.4,
  reverse p .09. Longs ABOVE the 18:00 open and shorts BELOW it are Asia's best trades (+.116 vs +.018 R/t); the
  video's "sell the premium" shorts far above the open are the worst Asia bucket (Q5 shorts 103t −.191 R/t, WR
  40.4). In S6's Asia window the open is a momentum line, not a premium/discount line. Post-hoc; the flagged-vs-kept
  gap (−.10 R/t) has the wrong sign for the rule. A keep-only / reverse wording would be a NEW numbered test
  (anti-churn: one), on the reserve or pre-registered first. MDE ≥ .23 R/t (≈ 61R).
- **T46.A4 / LONDON: UNJUDGEABLE (underpowered) — sign: flat.** flagged 410t +18.3R (53.8 vs 53.4); G −9.9 / −8.4;
  p .47; gap +.007 R/t vs the MDE gap .225 — nothing. Cousin (02:00 open) G −0.9 / +6.6 (p .037 ALL, years 3/7,
  cousin IS negative). T27.D3's half-flip is now a flat line on S6. MDE ≥ .23 R/t (≈ 56R).
- **T46.A4 / NEW YORK (c2): UNJUDGEABLE — sign: flat.** G −12.0 / +7.6, ON −42.8; cousin G −20.2 / −5.5; no-c2
  G +53.5 / +14.5 (p .94).
- Not tried: the open as a premium/discount line with a DISTANCE threshold (Q5-only; post-hoc); the reverse
  (with-the-open momentum) reading in Asia as a pre-registered test; the weekly open.

Plain language (A5/A4): the previous week's levels add nothing (Asia: the one good branch is the long side that
T37 already noted); and "sell above the open, buy below it" is flatly wrong for S6's Asia window — the trades it
would veto (longs above the open, shorts below) are the best ones there, and in London it makes no difference.

---

## Wave 1 — closing summary (2026-10-27)

**Tally: 24 of 24 primary cells scored — 0 PASS. 1 stage-1 pass (T46.A2 / NY-c2: G +40.1 IS / +14.6 HO, ON +15.5 /
+0.7, p .030 ALL / .023 IS / .28 HO → failed stage 2 in the holdout), within the ~1.2-1.6 false stage-1 passes the
family expects. Every cell was underpowered by the pre-registered 27R yardstick (full-rule MDE 35-62R); every
non-pass is "uninformative below ≈ .22-.36 R/t (11-18 WR pts)". No cell was adopted, no config changed, no engine
code written; 7 engine confirmations (B2 Asia, C3 / A3-C2 / A1 / A2 / B4 London, A2 NY) all exact identities.**

What the screen did show (post-hoc signs, not rules):
1. **London — the same reverse sign in six wordings.** B2 (HO), C3 cousin (IS), A3-C1 (HO), A2, B4 (full-bodied
   OB bucket is London's worst), A5: the trades these ICT filters would veto are London's BETTER trades. The P29
   family's one pre-registered test on this base (A3 ACC piece, "the no-move setups are the bad ones") **did not
   pass** (G +5.7 / −3.5, p .22): London's edge is not "big move vs no move" in the AMD sense either. The lead
   "London likes stretched / against-the-narrative setups" remains post-hoc on the same ~1,050 trades it was found
   on; the only honest next step is a single pre-registered keep-only wording judged on the reserve (≥ 2026-10-02),
   not another screen on this base.
2. **Asia — shorts are weak in every state, longs are good in every state** (A3, A1, A2, A5 tables; T37.B's VIX
   short veto is the one lead that targets exactly this). "Sell above the open" is reversed (A4: longs above the
   18:00 open / shorts below are Asia's best, reverse p .046). Any Asia rule from this program would be a
   short-side veto, and T37.B already holds that slot for the reserve.
3. **New York — the ICT direction holds without paying.** A3 (both halves), A2 (stage 1), A1 closure-only (IS),
   B4 (HO), C3 cousin (IS) all point the ICT way in NY; only A2 makes NY net-positive in both halves (+0.7R in HO).
   A NY rule set remains unaccepted; A2-NY is logged as the best NY phantom lead (`research/POSITIVES.md` entry
   recommended, main session), eligible for one pre-registered re-test on fresh data.
4. **Silver Bullet** 10-11: S6 loses there in both halves and went 3-4 on the presenter's own 45 days; the engine
   cell, PM cell and C1w are not built (pre-registered rule).

**What Wave 2 inherits (PLAYBOOK §2):** B1 `line_mode: ob_open | cisd_low` (the lane-B main idea; untouched by
B2/B4 — the OB's PRICE was not tested), C2 inverted-FVG zone (adds trades; the flip side of C3), C4 (screen; its
reverse is pre-charged to P29). Each needs its own PREREG section (definition sample, power, mechanism split /
added-trade bootstrap per the lane-B §3 / lane-C C2 rules) and a MINOR version with RULE 2 wiring. **Wave 3
gates after Wave 1:** B5 needs a B1 stage-1 pass (B2 failed); B3 needs B1; C1 engine / C1-PM / C1w not built;
A6's gate is met for NY only (A2 stage 1) — recommendation: do not build A6-NY unless the user asks after Wave 2.

**Trader questions raised by Wave 1** (BACKLOG): Q20 (sweep candle as the CISD), Q21 (doji in the run), Q22 (what
excess counts as a raid), Q23 (OB series: first open vs lowest body / mean threshold), Q10/Q16 (which session ranges
and levels the trader marks — A3/A2/A5 definitions are guesses until answered). None of the Wave-1 definitions is
the trader's; a trader answer that changes one re-opens that entry as a new numbered test on this base.

Wording reminder (skill): every entry above "did not pass under THIS definition, on THIS base, over THIS window";
none is closed.
