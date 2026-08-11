"""L1 liquidity levels — shared by the backtest engine AND the live bot.

The trader's concept: a swing high on a higher timeframe holds resting buy-side
liquidity (take-profit orders), so price reaching it should reverse. Of ~90
screened variants (2026-08-11, research/IDEAS.md L1) exactly one held across 4
halves of 2 independent years under both fill-resolution bounds:

  level  = the latest CONFIRMED pivot on `tf_min`-minute bars — a high above its
           `pivot_k` neighbours each side (5m / k=2 strongest; the trader's 15m
           sits on the decaying edge, and by 60m the effect INVERTS)
  flag   = our SETUP candle CLOSED THROUGH the OPPOSING level: a long setup
           closing above the latest swing high, a short below the latest swing low
  action = skip the entry

This lives in ONE place on purpose. `src/sim_engine.py` (backtest / paper_sim) and
`scripts/paper_bot.py` (real orders) both drive it, so the level a live decision
uses is computed by the same code the backtest was validated with — CLAUDE.md
RULE 2. Two copies would drift, and a drifted filter means the backtest no longer
predicts live.

CAUSALITY is the whole game here. A pivot is not knowable when it forms: the k-th
right neighbour must CLOSE first. And the level compared against a setup candle
must PREDATE that candle, or the flag is reading the future. Both are enforced:
`note()` records the bar's close against the levels standing BEFORE it, then folds
the bar into the timeframe aggregation.
"""
from __future__ import annotations

from collections import deque
from datetime import timedelta


class LiquidityLevels:
    """Streaming, causal tracker. Feed every COMPLETED 1m bar to note()."""

    __slots__ = ("tf_min", "pivot_k", "_tf_bars", "_cur", "hi", "lo",
                 "_hist", "_seen", "_keep")

    def __init__(self, tf_min: int = 5, pivot_k: int = 2, history: int = 3000):
        self.tf_min = int(tf_min)
        self.pivot_k = int(pivot_k)
        self._tf_bars: list = []       # recent COMPLETED tf bars: (start, high, low)
        self._cur = None               # forming tf bar: [start, high, low]
        self.hi = None                 # latest confirmed pivot high (buy-side)
        self.lo = None                 # latest confirmed pivot low  (sell-side)
        self._hist: dict = {}          # bar dt -> (close, hi_before, lo_before)
        self._seen: deque = deque()
        self._keep = int(history)

    # ----------------------------------------------------------------- feeding
    def note(self, bar) -> None:
        """Record this completed 1m bar against the levels that PREDATE it, then
        fold it into the timeframe aggregation. Order matters — recording first is
        what keeps the level causal for a setup forming on this bar."""
        self._hist[bar.dt] = (bar.c, self.hi, self.lo)
        self._seen.append(bar.dt)
        while len(self._seen) > self._keep:
            self._hist.pop(self._seen.popleft(), None)

        start = bar.dt.replace(second=0, microsecond=0)
        start -= timedelta(minutes=start.minute % self.tf_min)
        if self._cur is None or self._cur[0] != start:
            if self._cur is not None:
                self._tf_bars.append(tuple(self._cur))
                self._confirm()
            self._cur = [start, bar.h, bar.l]
        else:
            self._cur[1] = max(self._cur[1], bar.h)
            self._cur[2] = min(self._cur[2], bar.l)

    def _confirm(self) -> None:
        """A pivot k bars back is now decidable — its k-th right neighbour closed."""
        tf, k = self._tf_bars, self.pivot_k
        i = len(tf) - 1 - k
        if i >= k:
            nb = [tf[j] for j in range(i - k, i + k + 1) if j != i]
            if all(tf[i][1] > x[1] for x in nb):
                self.hi = tf[i][1]
            if all(tf[i][2] < x[2] for x in nb):
                self.lo = tf[i][2]
        keep = 2 * k + 2
        if len(tf) > keep:
            del tf[:-keep]

    # ----------------------------------------------------------------- querying
    def blocks(self, side: str, setup_dt) -> float | None:
        """The opposing level, if that setup's candle CLOSED THROUGH it — else None.

        Returns None (never blocks) when the setup candle is unknown or no pivot has
        been confirmed yet: the filter stands down rather than guessing.
        """
        rec = self._hist.get(setup_dt)
        if rec is None:
            return None
        close, hi, lo = rec
        lvl = hi if side == "long" else lo
        if lvl is None:
            return None
        through = (close > lvl) if side == "long" else (close < lvl)
        return lvl if through else None
