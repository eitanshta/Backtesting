# Backlog

Deferred ideas and decisions. Newest first.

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
