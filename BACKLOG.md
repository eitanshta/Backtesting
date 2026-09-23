# Backlog

Deferred ideas and decisions. Newest first.

## Report every run split by TRADING SESSION (Asia / London / New York), never pooled
_Added 2026-09-23. **BUILT the same day** — `src/sessions.py` + `bar_window.py --by-session`
(v0.31.1), disjoint windows in v0.32.0. Findings in `research/IDEAS.md` T24._

**Ask.** Every run should break its results out by which market is actually trading —
Asia, London, and the US/NY hours — and report them as separate lines, not one
aggregate. The point is to see whether the markets behave differently and whether the
strategy works in one and not the others.

**Why it matters.** The deployed session is the overnight window 16:00 -> 09:30 ET,
which spans ALL THREE: Asia (roughly 18:00-03:00 ET), London (03:00-08:00 ET) and the
NY pre-open (08:00-09:30 ET). Every number in `research/IDEAS.md` pools them, so a
session that works could be hidden inside two that do not (or vice versa). The ICT
killzone lines in the trader's own chart use the same split.

**Scope when built.** A session label on every trade (from its fill time in ET),
per-session rows in `src/perf.py` / `scripts/analyze.py` output and in the grid-sweep
harnesses, and the split carried into the per-year and per-side views that already
exist. Same both-halves gate applies per session — a session that only works in one
window is the usual artifact, not a finding.

## Tiebreak long vs short when BOTH setups are executable (trend filter)
_Added 2026-06-24._

**Context.** A single candle can be *both* the breakout of a carried setup *and* a
fresh opposite-side sweep (a new setup). Example, MNQ 2026-06-24 02:52: the bar
closed above the carried **long** setup's line (→ long breakout) *and* above the
prior candle's high (→ fresh **short** setup). The trader took the short and won
(+1R); the bot armed the long and lost (−1R). Same collision recurred at 02:56.

**Current behaviour (accepted as correct for now).** The single-track state
machine resolves the tie deterministically by per-bar order **touch → breakout →
new-sweep**: the breakout fires and marks the candle "consumed," so the fresh
opposite sweep is discarded (`src/state_machine.py`, the `not consumed` gate in
the install/replace block). Breakout always wins.

**Future idea.** When both a long and a short setup are simultaneously
executable, decide the side by the **prevailing market trend** (trade in the
trend direction) rather than always letting the carried setup's breakout win.
Needs: a trend signal (e.g. higher-timeframe slope / moving-average regime),
and a rule for how it overrides the breakout-vs-new-sweep ordering. Validate on
the 9-month backtest before trusting it (like `stop_mode` / `same_side_replace`).
