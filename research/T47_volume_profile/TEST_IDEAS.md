# T47 — Volume-profile test ideas for S6

Ideas from the volume-profile playlist (`KNOWLEDGE_BASE.md`), mapped onto **S6**
(`config/current.yaml`): a 1-minute sweep candle closing inside an FVG, a trigger close through its line,
a limit retest at the line, a swing stop ≥ 12 pt, a 1R target. It trades Asia 20:00-00:00 and London
02:00-09:30 (with the hourly-C2 filter). These are **candidates, not pre-registrations**. Each still
needs the `optimize-research` prereg (definition check, one fixed parameter + a named cousin, power
check, per-market pass rule) before any outcome is computed. Nothing here has been scored.

## How VP plugs into S6

The source uses VP as **the entry itself** (a limit order at a level). S6 already has an entry, so
for us VP is **context at the S6 line price**, known at the setup-candle close:

- **Location.** Where is the line relative to the levels (POC, VA, nodes, VWAP)?
- **Path.** What volume structure lies between the entry and the 1R target, and between the entry
  and the stop?
- **Regime.** Is the developing profile balanced (D) or one-sided (P/b)? Has price been accepted
  outside prior value?

The levels come from `vp.Levels(bars).at(setup_ts)`, which is causal and roll-adjusted. Filters are
screened exactly and cheaply as **phantom** flags on the S6 base trade list: gain = −(net R of the
flagged trades), the T38/T39 method. Only exits and stops need the engine.

## Things to know before testing (from earlier work + the T47 measurements)

1. **POC is fragile on 1m bars.** Prior-RTH POC moves 13 pt median / ~120 pt 90th pct between volume
   allocations (`sample_levels.txt`). Every POC-keyed rule runs a cousin on `alloc="hlc3"`. If the
   verdict flips, the rule is "approximation-dependent", not a pass. VAH/VAL are steadier.
2. **T26 found range-based premium/discount dead** on three range definitions (IDEAS.md T26). The
   source's whole argument is that the *volume* definition is different. VP4 tests exactly that
   difference, so judge it against T26, not in a vacuum.
3. **London likes big moves.** T44 (large opposing run) and T45 (much of the ADR used) were both
   *reversed* in London: the flagged trades were London's best. Any VP "trend / imbalance → don't
   fade" veto (VP7, VP8) has a **reversed prior in London**. Pre-register the direction per market
   or report both, as T44/T45 did.
4. **T38: Asia longs below the 20-day SMA are S6's best trades.** Buying discount in Asia already
   works in S6's stream. VP4/VP5 in Asia are plausible.
5. **Runners failed in T37.F** (the open runner blocks later setups). VP10 only re-opens that with a
   *volume-defined* runner target, and it has to beat the same blocking cost.
6. **Small-R law.** The source's own 5-12 pt scalps can't be judged on 1m bars (same-bar credit).
   S6's floor of 12 pt keeps us in the safe zone; a standalone VP system (VP12) must keep that floor.

## Candidates

Role = what the source uses it for (prereg field). Stage: **L** = label/phantom screen on the base
trade list, **E** = engine change (new option, default OFF, wired in both drivers, version bump).

| id | idea (source) | role | causal definition at the setup close (one parameter, value fixed → cousin) | stage | prior / note |
|---|---|---|---|---|---|
| **VP1** | **Grade by confluence** (A/B/C → 100/50/25 % size) [V14 05:08, V13 07:07] | sizing | n = number of prior-week / prior-RTH / prior-overnight / dev VAH-POC-VAL within **2 pt** of the line (cousin 4 pt). Tilt: size 0.5 at n = 0, 1.0 at n = 1, 1.5 at n ≥ 2 (a fixed map, not fitted) | L (size tilt) | Most S6 lines will have n = 0 → check the n distribution in the definition sample first; if n ≥ 2 is < 5 % of trades it is underpowered by construction |
| **VP2** | **Don't trade into a node** [V10 06:38, V17 04:33] | entry filter | Phantom when a dev-profile HVN peak, or a prior-RTH/overnight POC, lies strictly between entry + 0.25R and the 1R target (cousin: count VAH/VAL too) | L | Clean S6 fit: a 1R target that must cross a shelf. Highest priority |
| **VP3** | **Support under the short** (fade fails when a node builds beneath the level) [V17 04:33-07:07] | entry filter | Phantom shorts when a dev HVN's upper edge is within 0.5R **below** the entry (mirror for longs) (cousin 0.25R) | L | Overlaps VP2; run as its cousin family, not a separate primary, unless VP2 is null |
| **VP4** | **Premium/discount by POC** [V21 04:05-07:09] | entry filter | Phantom shorts whose line is **below** the dev (18:00) POC, and longs whose line is **above** it (cousin: prior-RTH POC; approximation cousin: hlc3) | L | The volume answer to T26. Asia prior is positive (T38) |
| **VP5** | **Fade only the extremes** (VAH/VAL > POC) [V6 07:05, V4 03:35] | entry filter | Phantom unless a short's line is ≥ dev VAH − 0.1R (a long's ≤ dev VAL + 0.1R) (cousin: the prior-RTH VA) | L | A stronger version of VP4; expect few kept trades → power check |
| **VP6** | **VWAP-band location** [V1 05:34-08:39] | entry filter | Phantom shorts whose line is below the 18:00 VWAP + 1 sd (longs above VWAP − 1 sd) (cousin 0.5 sd) | L | The one level that needs no allocation assumption (no POC fragility) |
| **VP7** | **Balance regime**: fade in balance, not in a one-sided profile [V29 01:01-02:32, V6 01:31] | entry filter | Phantom when the dev profile shape is not D (POC outside the middle 30 % of the range) (cousin 40 %) | L | Asia +, **London reversed prior** (T44/T45) → direction per market in the prereg |
| **VP8** | **Acceptance outside prior value** → don't fade [V19 02:32, V26 07:44] | selection | Phantom fades *against* acceptance: shorts when ≥ 60 of the last 120 one-minute closes are above the prior-RTH VAH (mirror for longs) (cousin 30/120) | L | Like VP7, London reversed prior |
| **VP9** | **Compass**: side agrees with the price vs prior POC reaction [V13 01:31, V25 02:03, V26 03:38] | selection | Phantom longs when price is below **both** the prior-RTH POC and the dev POC at setup (shorts when above both) (cousin: weekly POC instead of prior-RTH) | L | S6 is a reversion against a 1m sweep. This asks whether the higher-timeframe value side matters. T41 found side not predictable from flow/daily features → modest prior |
| **VP10** | **Target at fair value / opposing level** [V12 05:07, V3 04:08, V11 11:09] | exit | TP = the dev POC (or the nearest opposing dev HVN edge) when it lies 0.7R-2R away in the trade's direction, else 1R (cousin: nearest opposing prior value level) | E | Exit idea → P2-X rules. Also the source's "skip if the target is too close" as a separate L flag: phantom when the dev POC is < 0.5R away in the trade direction |
| **VP11** | **Sandbag stop** behind a node [V5 05:07, V13 04:03, V20 04:06] | exit (stop) | stop = 3 pt beyond the outer edge of the dev HVN that contains or neighbours the entry, if within 2 × the swing stop; else the swing stop (cousin: no 2× cap) | E | Changes R, the floor and the count. Compare per-trade R distribution, not just net |
| **VP12** | **First tap of a prior value level** [V4 03:35-04:06, V5 07:08] | entry filter | Keep only lines within 2 pt of a prior-RTH / overnight / week VAH or VAL **not touched earlier in this Globex day** (cousin: any touch) | L | Few trades expected; may be a selector for a size tilt instead (decide before running) |
| **VP13** | **Standalone Asia balance fade** (setup E) [V19 02:02-05:40] | new strategy family | After 20:00 with a D-shaped dev profile: limit at dev VAH (short) / VAL (long), stop beyond the range edge, **floor 12 pt**, TP at the opposite edge; one at a time; flatten at 00:00 | E (new family) | Big build; a discretionary source; small Asian ranges vs the 12 pt floor may leave few trades. Only after the overlays |
| **VP14** | **NY: overnight-profile first tap after 10:00** [V4, V20] | NY cell | The NY row of RULE 3: S6 NY cell + phantom unless the line is within 2 pt of an overnight VAH/VAL/POC | L | S6 does not trade NY (it loses with every rule). Lower priority; reported as the NY row anyway |
| VP15 | Absorption / cumulative delta at the level [V12 03:04-04:36] | entry filter | — | **BLOCKED** | Tick / order-book data (no purchases for now, 2026-10-05; BACKLOG X02) |

## Suggested order

1. **Definition sample (no outcomes).** For ~20 S6 trades across both halves and both markets,
   print the line, the levels, the HVNs on the path, and each flag. Check them by eye against
   TradingView's FRVP on the same dates. The user can do the visual check, since they have the
   charts. Also print the flag *rates* per market × half (needed for the power check).
2. **One L-stage battery** over the base trade list: VP2, VP4, VP6, VP7, VP8, VP9, plus VP1 as a
   size tilt. That is 7 primaries × 3 markets, cousins pre-named, with Romano-Wolf over the family as
   in T37. Expect about one false stage-1 pass by chance.
3. Only what passes stage 1 goes to an in-engine stage 2 (phantom arm), with the hlc3 cousin for
   POC-keyed rules.
4. E-stage ideas (VP10, VP11) only after the L battery, one at a time, each a MINOR version.
5. VP13 only if the overlays show the levels carry information on S6's stream at all.

## What a pass would look like

The pre-registered per-market rule from `optimize-research`: helps (or is neutral) in **both** halves,
beats the in-engine `skip_prob` null and its cousin, and survives the family correction. Then a
one-shot sign check on the fresh reserve (2026-10-02 →). A non-pass is reported as "did not pass on
this base". The definition and the tool stay usable for the next base.
