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
  **Status overnight:** see the section below (updated as the work progresses).
- VP15 (absorption / delta) needs tick data — blocked.

Files: `KNOWLEDGE_BASE.md`, `TEST_IDEAS.md`, `battery/PREREG.md` + `battery/VERDICTS.md` (full verdicts), commits
a6eb598 (the other session's work), fb9e49c, e6f724e, 8f230a3.
