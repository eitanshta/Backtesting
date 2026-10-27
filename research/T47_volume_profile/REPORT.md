# T47 — Volume profile: morning report (2026-10-27)

**Bottom line.** The other session built the volume-profile knowledge base (30 transcripts), the measuring tool
(`src/volume_profile.py`) and 15 test ideas. Overnight I committed that work, then a Fable manager tested the
ideas that work as overlays on S6. **21 rows tested, 0 passed.** Same three patterns as T46 showed up again.
The "in its own role" ideas (a volume level as the target, as the stop, or a standalone strategy) are the part
still open — see the end.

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

**First-tap entry AT a prior value level** (VP12/14 in its own role, `strategy_mode: vp_level`, v0.53.0): the level
itself is the entry. Short at the first touch of yesterday's value-area high, long at its low, 12-pt stop, 1R target.
Pre-registered; being built now.
