"""The trader-confirmed sweep state machine — SHARED by backtest and live bot.

Single-track: state is None | ("SETUP", st) | ("PENDING", st).

Rules (trader-confirmed 2026-06-03):
  1. Sweep: candle CLOSES below previous candle's low -> LONG setup;
     closes above previous high -> SHORT setup (reversion, never the opposite).
  2. Setup line = sweep candle's HIGH (long) / LOW (short).
  3. Breakout: only a candle CLOSE through the line.
  4. Entry: limit at the line, filled on a TOUCH (live: resting limit order).
  5. A newer sweep before entry REPLACES the setup / pending entry.

Assumptions (validated in backtest): stop = structural extreme over
[setup..breakout] -/+ 1 tick; TP at 1R; optional min-R floor and
min-successive-sweeps requirements.

Per-bar evaluation order (matches engine spec §2): touch-fill -> breakout ->
new-sweep install/replace. The breakout bar is consumed (no same-bar re-setup).

`on_bar` returns a list of event dicts; the caller decides what to DO with
them (backtest: simulate fills; live: place/cancel real orders).
Event types:
  reset             - session gap / out-of-session; all state cleared
  touch             - PENDING line touched (backtest fill; live = broker fills)
  armed             - breakout confirmed -> PENDING created (line/stop/tp/r)
  rejected          - breakout happened but min-R floor rejected the trade
  setup             - new setup installed (replaces SETUP or PENDING alike)
  pending_replaced  - a pending entry was cancelled by a newer sweep
"""
from __future__ import annotations

from datetime import timedelta

SESSION_GAP_MIN = 90


def sweep_of(prev, cur):
    """close below prev low -> LONG; close above prev high -> SHORT."""
    if cur.c < prev.l:
        return "long"
    if cur.c > prev.h:
        return "short"
    return None


class SweepStateMachine:
    def __init__(self, *, tick: float = 0.25, min_successive: int = 1,
                 min_r_pts: float = 0.0, max_r_pts: float = 0.0,
                 extra_arm_filter=None):
        self.tick = tick
        self.min_successive = min_successive
        self.min_r_pts = min_r_pts
        self.max_r_pts = max_r_pts        # 0 disables; rejects arms with R ABOVE this
        # optional callable(st, bar) -> bool; False rejects the arm (e.g. ATR floors)
        self.extra_arm_filter = extra_arm_filter
        self.state = None            # None | ("SETUP", st) | ("PENDING", st)
        self.prev = None
        self.run_side = None
        self.run_len = 0

    # ------------------------------------------------------------------
    def _clear(self):
        self.state = None
        self.run_side, self.run_len = None, 0

    def on_bar(self, bar, in_session: bool) -> list[dict]:
        """Advance one COMPLETED bar. `bar` needs .dt .o .h .l .c attributes."""
        events: list[dict] = []
        prev, self.prev = self.prev, bar
        if prev is None:
            return events

        gap = (bar.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN)
        if gap or not in_session:
            if self.state is not None:
                events.append({"type": "reset", "dt": bar.dt,
                               "was": self.state[0]})
            self._clear()
            return events

        consumed = False

        # 1) PENDING: touch?
        if self.state and self.state[0] == "PENDING":
            st = self.state[1]
            touched = (bar.l <= st["line"]) if st["side"] == "long" \
                else (bar.h >= st["line"])
            if touched:
                events.append({"type": "touch", "dt": bar.dt, "bar": bar, **st})
                self.state = None

        # 2) SETUP: breakout on CLOSE?
        if self.state and self.state[0] == "SETUP":
            st = self.state[1]
            if st["side"] == "long":
                st["ext"] = min(st["ext"], bar.l)
            else:
                st["ext"] = max(st["ext"], bar.h)
            broke = (bar.c > st["line"]) if st["side"] == "long" \
                else (bar.c < st["line"])
            if broke:
                if st["side"] == "long":
                    stop = st["ext"] - self.tick
                    r = st["line"] - stop
                    tp = st["line"] + r
                else:
                    stop = st["ext"] + self.tick
                    r = stop - st["line"]
                    tp = st["line"] - r
                ok = r > 0 and r >= self.min_r_pts
                reason = None if ok else "below_floor"
                if ok and self.max_r_pts > 0 and r > self.max_r_pts:
                    ok, reason = False, "above_cap"
                if ok and self.extra_arm_filter is not None:
                    st_probe = dict(st, stop=stop, r=r, tp=tp)
                    if not self.extra_arm_filter(st_probe, bar):
                        ok, reason = False, "filter"
                if ok:
                    st.update(stop=stop, r=r, tp=tp, breakout_dt=bar.dt)
                    self.state = ("PENDING", st)
                    events.append({"type": "armed", "dt": bar.dt, **st})
                else:
                    events.append({"type": "rejected", "dt": bar.dt, "reason": reason,
                                   "r": r, **{k: st[k] for k in ("side", "line")}})
                    self.state = None
                consumed = True

        # 3) sweep-run tracking + install/replace
        side = sweep_of(prev, bar)
        if side is not None:
            self.run_len = self.run_len + 1 if side == self.run_side else 1
            self.run_side = side
        else:
            self.run_side, self.run_len = None, 0
        if not consumed and side is not None and self.run_len >= self.min_successive:
            if self.state and self.state[0] == "PENDING":
                events.append({"type": "pending_replaced", "dt": bar.dt,
                               "old_side": self.state[1]["side"]})
            st = {"side": side,
                  "line": bar.h if side == "long" else bar.l,
                  "ext": bar.l if side == "long" else bar.h,
                  "setup_dt": bar.dt, "breakout_dt": None}
            self.state = ("SETUP", st)
            events.append({"type": "setup", "dt": bar.dt, "side": side,
                           "line": st["line"]})

        return events
