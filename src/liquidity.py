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


class LiquiditySweeps:
    """Trader's liquidity-sweep indicator (2026-09-02) — streaming and causal.

    On `tf_min`-minute candles, a swing high (high above its single neighbour on
    each side, `pivot_k`=1) sets the LIQUIDITY PRICE above the market; a swing low
    sets the one below. Rules, evaluated on every completed 1m bar against the
    levels standing BEFORE it:
      * SWEEP: the bar's high reaches or breaks the liquidity price but the bar
        CLOSES below it  -> `sweep_hi` on this bar (a reversal hint for SHORTS).
        Mirror: low reaches the level below, close above it -> `sweep_lo` (LONGS).
      * BREAK: the bar CLOSES above the liquidity price -> the level is replaced
        at once by the closest confirmed swing high ABOVE the bar's close (or None
        if there is none). Mirror for the level below.
      * A newly confirmed swing high becomes the liquidity price if it lies above
        the current close; one already below price is not liquidity and is only
        kept as a candidate for later replacement.
    Per-bar facts are kept in `hist[dt]` = (liq_hi, liq_lo, sweep_hi, sweep_lo)
    for the state machine's gate and the candle-flag export.
    """

    __slots__ = ("tf_min", "pivot_k", "_tf_bars", "_cur", "liq_hi", "liq_lo",
                 "_highs", "_lows", "hist", "_seen", "_keep", "last_sweep_hi", "last_sweep_lo",
                 "_last_close")

    def __init__(self, tf_min: int = 15, pivot_k: int = 1, history: int = 4096):
        self.tf_min, self.pivot_k = int(tf_min), int(pivot_k)
        self._tf_bars: list = []
        self._cur = None
        self.liq_hi = None
        self.liq_lo = None
        self._highs: deque = deque(maxlen=400)   # confirmed swing highs (dt, price)
        self._lows: deque = deque(maxlen=400)
        self.hist: dict = {}
        self._seen: deque = deque()
        self._keep = int(history)
        self.last_sweep_hi = None                 # dt of the latest sweep of the level above
        self.last_sweep_lo = None
        self._last_close = None

    def note(self, bar) -> None:
        """Feed every COMPLETED 1m bar, in order."""
        hi, lo = self.liq_hi, self.liq_lo
        sweep_hi = hi is not None and bar.h >= hi and bar.c < hi
        sweep_lo = lo is not None and bar.l <= lo and bar.c > lo
        if sweep_hi:
            self.last_sweep_hi = bar.dt
        if sweep_lo:
            self.last_sweep_lo = bar.dt
        self.hist[bar.dt] = (hi, lo, sweep_hi, sweep_lo)
        self._seen.append(bar.dt)
        while len(self._seen) > self._keep:
            self.hist.pop(self._seen.popleft(), None)
        # BREAK -> replace with the closest confirmed swing beyond the close
        if hi is not None and bar.c > hi:
            self.liq_hi = self._closest_above(bar.c)
        if lo is not None and bar.c < lo:
            self.liq_lo = self._closest_below(bar.c)
        self._last_close = bar.c
        # fold into the timeframe; a completed tf bar may confirm a new pivot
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

    def _closest_above(self, px):
        c = [p for _, p in self._highs if p > px]
        return min(c) if c else None

    def _closest_below(self, px):
        c = [p for _, p in self._lows if p < px]
        return max(c) if c else None

    def _confirm(self) -> None:
        tf, k = self._tf_bars, self.pivot_k
        i = len(tf) - 1 - k
        if i >= k:
            nb = [tf[j] for j in range(i - k, i + k + 1) if j != i]
            if all(tf[i][1] > x[1] for x in nb):
                self._highs.append((tf[i][0], tf[i][1]))
                if self._last_close is None or tf[i][1] > self._last_close:
                    self.liq_hi = tf[i][1]
            if all(tf[i][2] < x[2] for x in nb):
                self._lows.append((tf[i][0], tf[i][2]))
                if self._last_close is None or tf[i][2] < self._last_close:
                    self.liq_lo = tf[i][2]
        keep = 2 * k + 2
        if len(tf) > keep:
            del tf[:-keep]

    def swept(self, side: str, dt, lookback_bars: int, bars_before) -> tuple:
        """Did a sweep in `side`'s direction happen on the candle at `dt` or within
        the previous `lookback_bars` completed candles (`bars_before` = those
        candles, oldest..newest)? Returns (swept, level, age_bars)."""
        rec = self.hist.get(dt)
        if rec is None:
            return False, None, None
        hi, lo, s_hi, s_lo = rec
        level = hi if side == "short" else lo
        if (s_hi if side == "short" else s_lo):
            return True, level, 0
        for age, b in enumerate(reversed(bars_before[-lookback_bars:] if lookback_bars > 0 else []), 1):
            r = self.hist.get(b.dt)
            if r is not None and (r[2] if side == "short" else r[3]):
                return True, r[0] if side == "short" else r[1], age
        return False, level, None
