"""Streaming single-position fill simulator — the backtest's gen_fills+walk,
driven ONE completed bar at a time so it can run on a LIVE candle feed without
ever touching a broker.

Why this exists: IBKR paper *fills* are simulated by IBKR against whatever
market-data feed the account has. On the delayed feed those fills are fiction
(instant through-fills at stale prices). During the data bridge we instead take
fill simulation into our own hands: feed live (even delayed) CLOSED candles
through the SAME SweepStateMachine the backtest/live bot use, and resolve the
bracket against the candle OHLC exactly as the backtester does. Delay can't
corrupt this — a candle arriving late just means we act late; the OHLC, and
therefore the P&L, are exact.

This is single-position (model B in scripts/backtest_overnight.py) — what a real
single-contract bot does. It is anchored to the backtest by a replay test:
    NQ_1m_3mo.csv, raw (no R-floor, no vol-gate, overnight session)
      -> 3930 trades / +211.0R   (== backtest_overnight model B)
See tests/test_sim_engine.py. Any change here that breaks that number means the
sim has drifted from the backtest and must be reconciled.

Fill/exit rules mirrored from backtest_overnight.walk():
  - entry: touch == fill at the line (the backtest assumption being validated).
  - same-bar on the fill bar: SL checked before TP (pessimistic), no gap/session
    check (the bar that produced the touch is by definition in-session).
  - subsequent bars: session gap (>90m) -> flat at PRIOR bar close;
    bar leaves session -> flat at THIS bar's open; else SL-before-TP; then a
    MAX_HOLD_BARS cap -> flat at this bar's close.
  - SL outcome books exactly -1R, TP exactly +1R (stop/tp are 1R by construction);
    flattens book the marked-to-market fraction.
"""
from __future__ import annotations

from collections import deque
from datetime import timedelta
from typing import Callable

from src.state_machine import SweepStateMachine

SESSION_GAP_MIN = 90
MAX_HOLD_BARS = 480
VOL_WIN = 1440          # ~24h of 1m bars
VOL_MIN_SAMPLES = 200   # below this, vol24 is not yet meaningful (matches paper_bot)


class PaperSimEngine:
    """Drive completed bars through .on_bar(); read .trades / .realized_r.

    in_session: callable(dt_et_naive) -> bool. The live runner passes its
    config window predicate; the replay test passes the overnight predicate so
    it matches the backtest exactly.
    on_trade(trade_dict): called once per closed virtual trade (for logging).
    on_event(kind, data_dict): called for setup/armed/open/gated/skipped/reset.
    """

    def __init__(self, *, in_session: Callable, tick: float = 0.25,
                 min_successive: int = 1, min_r_pts: float = 0.0,
                 max_r_pts: float = 0.0, max_r_vol_mult: float = 0.0,
                 vol_gate_pts: float = 0.0,
                 max_hold_bars: int = MAX_HOLD_BARS,
                 stop_mode: str = "extreme",
                 wick_stop_ticks: int = 1,
                 same_side_replace: bool = False,
                 overext_filter: bool = False,
                 be_r: float = 0.0,
                 trail_after_r: float = 0.0,
                 trail_buffer_r: float = 0.0,
                 trail_mode: str = "adverse",
                 on_trade: Callable | None = None,
                 on_event: Callable | None = None):
        self.in_session = in_session
        self.vol_gate_pts = vol_gate_pts
        self.max_hold_bars = max_hold_bars
        # breakeven stop: once price runs +be_r*R in favour, move the stop to
        # entry (0 disables). A trade later stopped at entry books a ~0R scratch
        # (outcome "flatten") instead of -1R, removing it from the loss count.
        self.be_r = be_r
        # Trailing exit (0 disables). Once favourable excursion reaches
        # +trail_after_r*R the fixed 1R TP is dropped and the stop trails
        # trail_buffer_r*R behind the high-water mark, ratcheting only toward
        # profit. The intrabar path is UNOBSERVABLE on OHLC, so a trailing exit
        # has two defensible bounds, set by trail_mode:
        #   "adverse" (default, HONEST gate): assume high-then-low every bar — the
        #     trail arms/ratchets on THIS bar's high BEFORE the low is tested, so a
        #     runner can be stopped on the SAME bar it extends. Pessimistic; cuts
        #     runners early. Lower bound on the strategy's performance.
        #   "lagged" (optimistic): ratchet only AFTER the exit checks, so a runner
        #     rides each bar on the PRIOR stop and never exits at a level this bar
        #     just created. Upper bound. Use only to measure the spread.
        # If the two bounds diverge materially, the idea is NOT verifiable on 1m
        # data (it needs tick/second bars) and must NOT be promoted. See the skill
        # and tests/test_sim_engine.py::test_trailing_whipsaw_*.
        self.trail_after_r = trail_after_r
        self.trail_buffer_r = trail_buffer_r
        self.trail_mode = trail_mode
        self.on_trade = on_trade
        self.on_event = on_event
        self.sm = SweepStateMachine(tick=tick, min_successive=min_successive,
                                    min_r_pts=min_r_pts, max_r_pts=max_r_pts,
                                    max_r_vol_mult=max_r_vol_mult, vol_fn=self.vol24,
                                    stop_mode=stop_mode, wick_stop_ticks=wick_stop_ticks,
                                    same_side_replace=same_side_replace,
                                    overext_filter=overext_filter)
        self.tr_window: deque[float] = deque(maxlen=VOL_WIN)
        self.prev_close: float | None = None
        self.last_bar = None
        self.pos: dict | None = None     # open virtual position, or None
        self.span = 0                    # bars the open position has spanned (incl. fill bar)
        self.trades: list[dict] = []
        self.realized_r = 0.0
        self.n_win = self.n_loss = self.n_flat = 0

    # ----------------------------------------------------------------- vol
    def vol24(self) -> float:
        if len(self.tr_window) < VOL_MIN_SAMPLES:
            return 0.0
        return sum(self.tr_window) / len(self.tr_window)

    def _update_vol(self, bar) -> None:
        if self.prev_close is not None:
            tr = max(bar.h - bar.l, abs(bar.h - self.prev_close),
                     abs(bar.l - self.prev_close))
            self.tr_window.append(tr)
        self.prev_close = bar.c

    def _emit(self, kind: str, **data) -> None:
        if self.on_event:
            self.on_event(kind, data)

    # ----------------------------------------------------------------- bar
    def on_bar(self, bar, warmup: bool = False) -> None:
        """Advance one COMPLETED bar (needs .dt/.o/.h/.l/.c). warmup=True only
        seeds the machine + vol buffer (no trading, no logging) — used to rebuild
        context from history before going live."""
        self._update_vol(bar)
        if warmup:
            self.sm.on_bar(bar, in_session=self.in_session(bar.dt))
            self.last_bar = bar
            return

        # 1) walk an already-open position by one bar (walk's k > fill_idx path).
        closed_this_bar = False
        if self.pos is not None:
            closed_this_bar = self._walk_one(bar)

        # 2) advance the shared state machine and react to its events.
        events = self.sm.on_bar(bar, in_session=self.in_session(bar.dt))
        for ev in events:
            t = ev["type"]
            if t == "touch":
                self._on_touch(ev, bar, just_closed=closed_this_bar)
            else:
                self._emit(t, **{k: v for k, v in ev.items() if k != "bar"})

        self.last_bar = bar

    def _walk_one(self, bar) -> bool:
        """One k>fill_idx iteration of backtest walk(). Returns True if it closed
        the position on this bar."""
        p = self.pos
        self.span += 1   # this bar == k = fill_idx + (span-1)
        # session gap -> flatten at the PRIOR bar's close
        if (bar.dt - self.last_bar.dt) > timedelta(minutes=SESSION_GAP_MIN):
            self._close(self.last_bar.c, "flatten", "session_gap", self.last_bar.dt)
            return True
        # left the trading session -> flatten at THIS bar's open
        if not self.in_session(bar.dt):
            self._close(bar.o, "flatten", "session_end", bar.dt)
            return True
        # ADVERSE mode: arm/ratchet the trail on THIS bar's high BEFORE testing the
        # low against it (worst-case high-then-low path). LAGGED mode defers the
        # ratchet to after the checks (best-case low-then-high).
        if self.trail_mode == "adverse":
            self._update_trail(bar)
        if p["side"] == "long":
            sl_hit, tp_hit = bar.l <= p["stop"], bar.h >= p["tp"]
            be_trig = self.be_r > 0 and not p["be_armed"] and bar.h >= p["entry"] + self.be_r * p["r"]
        else:
            sl_hit, tp_hit = bar.h >= p["stop"], bar.l <= p["tp"]
            be_trig = self.be_r > 0 and not p["be_armed"] and bar.l <= p["entry"] - self.be_r * p["r"]
        # once the trail is armed the fixed 1R TP is gone — the runner exits only
        # via the trailing stop (booked as a marked-to-market "flatten"/"trail").
        if p["trail_armed"]:
            tp_hit = False
        if sl_hit:
            # which kind of exit depends on what moved the stop to this level:
            if p["trail_armed"]:
                self._close(p["stop"], "flatten", "trail", bar.dt)
            elif p["be_armed"]:        # stop already at breakeven -> ~0R scratch
                self._close(p["stop"], "flatten", "breakeven", bar.dt)
            else:
                self._close(p["stop"], "loss", "SL", bar.dt)
            return True
        if tp_hit:
            self._close(p["tp"], "win", "TP", bar.dt)
            return True
        if be_trig:                       # arm breakeven AFTER this bar's checks
            p["stop"], p["be_armed"] = p["entry"], True
        if self.trail_mode == "lagged":   # optimistic: ratchet only after checks
            self._update_trail(bar)
        if self.span >= self.max_hold_bars:
            self._close(bar.c, "flatten", "max_hold", bar.dt)
            return True
        return False

    def _update_trail(self, bar) -> None:
        """Ratchet the trailing stop using THIS bar's favourable extreme — called
        only AFTER the bar's exit checks, so the level it sets can affect future
        bars but never lets the position exit at this bar's high (the pessimistic
        intrabar convention). No-op unless trail_after_r is set. Arms once the
        high-water excursion reaches +trail_after_r*R, then moves the stop to
        hwm -/+ trail_buffer_r*R, never backwards."""
        if self.trail_after_r <= 0:
            return
        p = self.pos
        r = p["r"]
        if p["side"] == "long":
            p["hwm"] = max(p["hwm"], bar.h)
            if (p["hwm"] - p["entry"]) / r >= self.trail_after_r:
                p["trail_armed"] = True
                new_stop = p["hwm"] - self.trail_buffer_r * r
                if new_stop > p["stop"]:
                    p["stop"] = new_stop
        else:
            p["hwm"] = min(p["hwm"], bar.l)
            if (p["entry"] - p["hwm"]) / r >= self.trail_after_r:
                p["trail_armed"] = True
                new_stop = p["hwm"] + self.trail_buffer_r * r
                if new_stop < p["stop"]:
                    p["stop"] = new_stop

    def _on_touch(self, ev, bar, just_closed: bool) -> None:
        """A PENDING line was touched. Single-position: open only if flat and we
        did not just close a position on this same bar (mirrors model B's
        busy_until: a fill on the exit bar is skipped)."""
        if self.pos is not None or just_closed:
            self._emit("skipped", side=ev["side"], line=ev["line"],
                       reason="in_position" if self.pos is not None else "just_exited")
            return
        if self.vol_gate_pts > 0 and self.vol24() < self.vol_gate_pts:
            self._emit("gated", side=ev["side"], line=ev["line"],
                       vol24=round(self.vol24(), 2), gate=self.vol_gate_pts)
            return
        self._open(ev, bar)

    def _open(self, ev, bar) -> None:
        self.pos = {"side": ev["side"], "entry": ev["line"], "stop": ev["stop"],
                    "tp": ev["tp"], "r": ev["r"], "setup_dt": ev["setup_dt"],
                    "breakout_dt": ev["breakout_dt"], "stop_dt": ev.get("stop_dt"),
                    "fill_dt": bar.dt, "vol24": round(self.vol24(), 2),
                    "be_armed": False, "trail_armed": False, "hwm": ev["line"]}
        self.span = 1   # the fill bar is bar #1 (walk's k == fill_idx)
        self._emit("open", **{k: self.pos[k] for k in
                              ("side", "entry", "stop", "tp", "r",
                               "setup_dt", "breakout_dt", "stop_dt")}, fill_dt=bar.dt)
        # fill-bar check: SL before TP, NO gap/session check (walk's k==fill_idx).
        p = self.pos
        if self.trail_mode == "adverse":   # ratchet on this bar's high before testing low
            self._update_trail(bar)
        if p["side"] == "long":
            sl_hit, tp_hit = bar.l <= p["stop"], bar.h >= p["tp"]
        else:
            sl_hit, tp_hit = bar.h >= p["stop"], bar.l <= p["tp"]
        if p["trail_armed"]:
            tp_hit = False
        if sl_hit:
            self._close(p["stop"], "flatten" if p["trail_armed"] else "loss",
                        "trail" if p["trail_armed"] else "SL", bar.dt)
        elif tp_hit:
            self._close(p["tp"], "win", "TP", bar.dt)
        elif self.trail_mode == "lagged":
            self._update_trail(bar)   # optimistic: ratchet for FUTURE bars only

    def _close(self, px, outcome: str, kind: str, exit_dt) -> None:
        p = self.pos
        if outcome == "loss":
            rr = -1.0
        elif outcome == "win":
            rr = 1.0
        else:
            rr = ((px - p["entry"]) if p["side"] == "long"
                  else (p["entry"] - px)) / p["r"]
        trade = {**p, "exit_px": px, "exit_kind": kind, "outcome": outcome,
                 "rr": rr, "exit_dt": exit_dt, "bars_held": self.span}
        self.realized_r += rr
        if outcome == "win":
            self.n_win += 1
        elif outcome == "loss":
            self.n_loss += 1
        else:
            self.n_flat += 1
        self.trades.append(trade)
        self.pos = None
        self.span = 0
        if self.on_trade:
            self.on_trade(trade)

    # ------------------------------------------------------------- finalize
    def finalize(self) -> None:
        """Mark an open position to the last seen bar's close, mirroring walk's
        data-end flatten. The live runner does NOT call this (a position carries
        forward); the replay test does, to match the backtest's final trade."""
        if self.pos is not None and self.last_bar is not None:
            self._close(self.last_bar.c, "flatten", "data_end", self.last_bar.dt)
