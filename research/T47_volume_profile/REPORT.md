# T47 — Volume profile: morning report (2026-10-27)

**Bottom line.** The other session built the volume-profile knowledge base (30 transcripts), the measuring tool
(`src/volume_profile.py`) and 15 test ideas. Overnight I committed that work, then a Fable manager tested the
ideas: first as overlays on S6 (21 rows), then in the engine in the source's own roles: target, stop, stand-alone
strategy, level entry and exit (15 cells). **0 passed. S6 is unchanged.** The same three patterns as T46 showed up again;
four small leads are logged for a fresh-data check (see the end).

## What was tested (overlays on S6, 2020-01 → 2026-10, Asia / London / New York, both halves)

| Idea from the playlist | Rule tested on S6 | Result |
|---|---|---|
| VP2 "Don't trade into a node" | cancel when a volume node sits between entry and the 1R target | No effect: those trades are coin flips (Asia break-even; London's slightly *better*). |
| VP7 "Fade only a balanced profile" | cancel when the night's profile is one-sided | London: the one-sided-profile trades are its *best* (reverse p .026); the balanced ones it keeps are its worst. |
| VP8 "Don't fade accepted moves" | cancel after 60 of the last 120 closes held beyond yesterday's value | No effect in Asia/London; NY points the right way but still loses. |
| VP9 POC "compass" | only trade toward yesterday's and tonight's POC | Asia looked good in the first half and reversed in the second. |
| VP4 "Premium / discount by POC" | short above tonight's POC, long below | Asia: flatly *reversed* — those trades are ~90 % of Asia's profit. Same finding as T46's "sell above the open". |
| VP6 "Fade only beyond the VWAP band" | trade only beyond ±1 sd of tonight's VWAP | Same Asia momentum trades; costs in London. |
| VP1 "Size by confluence" | ½ size with no level at the entry, 1½× at two levels | Asia +10R in the first half, not the second; London *reversed* (the "A-grade" at-level trades are its worst). |
| VP12/14 "First tap of a value level" | — | Can't be defined on S6's line (the level is always touched a minute earlier). |

Every test could only detect a large effect (≈ 11-13 win-rate points), so "did not pass" means "no large effect".

## The patterns (post-hoc, already on file as leads)

- **London** prefers the stretched / one-sided setups the volume rules would avoid (8th and 9th wording of the
  T44/T45/T46 signal).
- **Asia** "sell premium, buy discount" is reversed on every anchor — open, POC, VWAP, range midpoint. The
  volume anchors add nothing beyond T46's 18:00-open finding.
- **New York**: "keep only setups at the extremes of the night's value area" makes NY positive in both halves
  (+0.8 / +12.1R) — but a random veto of that size does as well one time in eight. Logged as a lead.

## Checks and housekeeping

- Every definition was checked by code against an independent exact recomputation (20/20 per rule), with
  0 leaks and 0 flag mismatches over 326,014 checks; 6 engine re-runs matched exactly.
- **Not done:** the visual TradingView check of the levels that TEST_IDEAS suggested — that one needs your eyes.
- A small float bug in the tool's value-area tie rule was found and fixed (commit e6f724e, with a test). It
  changed no test result.

## Still open

- The ideas in the source's own roles: VP10 (target = the POC / next node), VP11 (stop behind a node), VP13
  (stand-alone Asia balance fade), first-tap entries AT the level. These need engine work.
  **Status overnight:** see "Wave E" below.
- VP15 (absorption / delta) needs tick data — blocked.

Files: `KNOWLEDGE_BASE.md`, `TEST_IDEAS.md`, `battery/PREREG.md` + `battery/VERDICTS.md` (full verdicts), commits
a6eb598 (the other session's work), fb9e49c, e6f724e, 8f230a3.

## Wave E — the ideas in their own roles (engine work, overnight)

**VP10 — take profit at the night's volume shelf instead of 1R** (engine option `vp_tp_mode`, v0.50.0, default OFF;
works live too — paper_sim computes the same profile from its own bars). These were the first properly powered tests
of the night (they change every trade's exit, so even a ~20R effect was detectable).
- **Asia: did not pass**, but the closest call of the whole night: **+10.8R over six years, positive in both halves**,
  drawdown no worse. It fails two guards: the gain comes from a handful of big winners (the 1-2R targets), and a
  *random* target at the same distances does nearly as well (p .06). The cousins show why — the gain grows with the
  target *distance*, not with the volume level itself. Next step if you want it: a plain "1.25R / 1.5R target in
  Asia" control test with the same null.
- **London: did not pass** — loses with any target farther than 1R (−21R), as earlier tests found.
- **New York: did not pass** — still negative.
- One new London sign in the source's direction: setups with a volume shelf less than half an R ahead are weak
  (+18R if skipped, mostly in the holdout) — a lead to re-test on fresh data, not a rule.

**VP13 — the source's own Asia setup, as a stand-alone strategy** (when tonight's profile is balanced: sell the top
of value, buy the bottom, stop outside the range, target the other side; engine family `vp_balance`, v0.51.x):
- **Did not pass — clearly negative:** 1,692 trades, 40 % win rate, **−39R** (−7 / −32 by half); every variant
  (frozen orders, 1R target, wider balance band) also negative; London version −69R. The value-area edge itself
  carries no edge — moving the entry inward or outward only trades win rate for distance.
- A mechanics check caught that the first version booked impossible fills (84 % of the "limit" fills were at prices
  already traded through). It was corrected before any result was looked at; the numbers above are the corrected ones.

**VP11 — stop just beyond the nearest volume shelf instead of the swing stop** (`vp_stop_mode`, v0.52.x, default
OFF):
- **Did not pass anywhere.**
  - Asia: about +6R over six years, all in the second half, and gone without 2026.
  - London: −40R.
  - New York: −36R.
- **Wider shelf stops lose everywhere.** London's loss is almost all from them.
- Splitting the Asia result shows nothing real:
  - Refusing trades whose shelf stop would be under 12 pt adds +3R.
  - The stop change itself adds +1R.
  - A random stop at the same distances does about as well (p .08).
- **One post-hoc lead:** "use the shelf stop only when it is *tighter* than the swing stop" puts Asia above S6
  in both halves (+15R, mostly the second half). This is a candidate for fresh data, not a rule.
- The test could only detect a gain of about 40R per market, so a smaller effect would not show up.

**First-tap entry AT a prior value level** (VP12/14 in its own role, `strategy_mode: vp_level`, v0.53.0): short at
the first touch of yesterday's value-area high, long at the first touch of its low, 12-pt stop, 1R target.
- **Did not pass in any market.** Every market lost in both halves.

  | Market | Trades | Net R | First half | Second half |
  |---|---|---|---|---|
  | Asia | 359 | −19 | −8.7 | −10.5 |
  | London | 674 | −75 | −25.9 | −48.8 |
  | New York | 1,152 | −94 | −52.8 | −40.8 |

- **The level is not where price turns.** Moving the order a quarter of the value-area width inward or outward does
  as well as or better than the level itself. In Asia, entering a quarter *inside* the edge is the only version
  positive in both halves (+24R). That's a curiosity, not a rule.
- Wider stops, a target at the volume peak and adding the volume peak as an entry level all lose too.

## Wave E in one paragraph

Four new engine options were built so each idea could be tested in its source's own role: node target, balance
fade, node stop, and level entry. All four are OFF by default, and S6 reproduces exactly with them in place.
- **11 verdict cells, 0 passes.**
- The node target and the node stop turned out to be *distance* effects: a random target or stop at the same
  distances does about as well.
- Both stand-alone strategies lose in every market.
- One modelling bug (impossible fills in the balance fade) was caught by the checks before any result was read.

## Wave F — the leftovers (after Wave E, same night)

- **"Exit when the reason dies":** close the trade when price closes back across the night's point of control against
  you. **Did not pass anywhere** (Asia −10R, London −18R, New York −3R overall and −18R in the second half). This was
  the best-powered test of the whole program (it could see a ~20R effect), so this "no" is a real no. It fires within a
  few minutes on a one-point adverse close, cuts trades that would have reached the target, and saves almost nothing
  on the losers. It does worse than exiting at random at the same moments, and worse again if filled at the next open
  as live would be.
- **Value-migration retest / broken-level retest:** these setups practically never line up with an S6 setup (0-9 trades
  per market in six years), so they **can't be judged** on S6.
- **Balance fade with "stop for the night after the first loss":** worse (−61R vs −39R). The fills after a loss were
  the better ones.

**Wave G (last two cheap checks):** moving the stop closer, instead of exiting, when price closes back across the
point of control: still negative in Asia (−6R) and London (−19R), and New York flips between halves. One variant
(stop at the POC itself) was struck because those stops could never have been filled. Entries where two value levels
stack are a less-bad corner (+3R on 53 trades) of a family that loses everywhere, not a strategy. The other four
leftovers were skipped with written reasons; every volume-profile idea that can be tested on the data we have is now done.

**T47 overall (Waves L + E + F + G): 0 passed, S6 unchanged.** Six engine options were added
(v0.50-v0.55), all OFF by default.

**Four leads**, each worth one look on fresh data (after 2026-10-02) if you want it. All of them were found after the
fact and are mostly carried by the second half:
1. Asia: a 1-2R target. Test it against a plain 1.25R / 1.5R target first.
2. London: skip setups with a volume shelf less than half an R ahead.
3. Asia: use the shelf stop only when it is tighter than the swing stop.
4. Asia: fade a quarter of the value-area width *inside* yesterday's value edge (lowest odds).

**Not tested (still open):** the broken-level retest, stacked-level fade, value-migration retest, POC range fade,
runner-to-node, moving POC target, prior-week levels and a 16:00 anchor. Absorption/delta needs tick data. The
TradingView visual check of the levels still needs your eyes.

**Before any of this could go live:** the live bot would need to load bars back to 18:00 and handle reconnect gaps.
That is logged in the backlog.

Files: `battery/PREREG_E.md`, `battery/VERDICTS.md`, `battery/WO9-WO17.md`, `battery/results/E1-E4/`.
