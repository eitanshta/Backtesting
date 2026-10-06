# T39 — win-rate trailing gate (phantom tracking + cooldown): **DID NOT PASS** (0 of 240 cells)

Pre-registration `prereg.md` (commit 43b32ce). Trades: S6 base runs on v0.47.0 (T38 `runs/`). Script `sweep.py`,
all cells `results.json`. Count: 240 cells, 18 stage-1 passes, 0 stage-2, 0 family passes (max-T, 181 shifts).

## Per stream (24 settings each: N 20/40 × d 5/10 × u 5/10 × cooldown 0/5/15)
| stream (judged in) | settings with gain > 0 in BOTH halves | mean gain | trades gated | contrarian 1.5× (report) |
|---|---|---|---|---|
| Asia longs | 0 / 24 | −30.4R | 49 % | +15.2R |
| Asia shorts | 7 / 24 | +0.7R | 44 % | −0.3R |
| London longs | 0 / 24 | −10.6R | 45 % | +5.3R |
| London shorts | 0 / 24 | −14.4R | 45 % | +7.2R |
| Pooled longs → Asia / London | 0 / 3 of 24 | −21.3 / −11.5R | 48-49 % | +10.7 / +5.7R |
| Pooled shorts → Asia / London | 7 / 0 of 24 | −2.2 / −15.4R | 43-50 % | +1.1 / +7.7R |
| NY longs / shorts (not traded) | 15 / 19 of 24 | +12.4 / +21.9R | 47-49 % | −6.2 / −10.9R |

Reading: in Asia and London the gate closes after losing stretches, and the trades it then phantoms are better
than average — the contrarian pattern seen before T39 (7 of 8 streams). Cooldown does not change that. Asia shorts
are the only S6 stream where some settings help (best: N 20, d 10, u 10, C 15: IS +2.8 / HO +12.4, shift-null
p .022 / .214 / .060), but the gain sits in the holdout, the in-sample half is not separable from a rotated gate,
and the 12 pre-named Asia-short N=20 settings flip sign across neighbours. New York (a losing stream) gains
from gating about half its trades — the rotated-gate null does as well, and NY stays negative in-sample.

## What it leaves
- The contrarian report row (size UP after a weak stretch) is positive on every S6 long/short stream except Asia
  shorts — consistent with the brainstorm's "holdout-only contrarian sizing" (idea 14). It was a report row here,
  not a test; it would need its own pre-registration, judged against the same rotated-gate null.
- Asia shorts remain the one stream where "stand aside when it is going badly" is not clearly wrong; the VIX
  phantom (T37.B) already targets that stream more cleanly.
