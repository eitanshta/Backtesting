"""Completed-bar strategy decisions with tick-ordered execution.

Ported to main from the execution-audit worktree (2026-08-30). The shared
SweepStateMachine still owns setup, breakout, replacement and stop construction;
this engine replaces ONLY the 1-minute OHLC touch/bracket walk. Fills and bracket
exits follow the observed trade-event order inside each minute, so a fill-bar TP
is credited if and only if it actually printed AFTER the fill.

WHY THIS EXISTS. `PaperSimEngine` resolves the fill bar from OHLC alone, which
cannot say whether the target extreme preceded or followed the resting-limit fill.
`same_bar_tp="allow"` credits it (optimistic), `"guard"`/`"defer"` withhold it
(pessimistic). Databento event data settles it directly. Measured on three months
(Sept 2022, Mar 2026, Jun 2026), tick truth lands ON or just above the `guard`
bound and far below `allow` — see research/IDEAS.md.

DIFFERENCES FROM PaperSimEngine THAT ARE DELIBERATE, NOT BUGS:
  - A touch arriving on the same minute a position closed is skipped, exactly as
    the bar engine skips a fill on the exit bar. Tick order could now resolve it,
    but keeping the rule makes hybrid-vs-bar an execution-only comparison.
  - The entry is credited when a trade prints AT or through the limit. A resting
    limit really needs someone to trade THROUGH it (queue position), so this is
    the optimistic side of the entry question — real execution is no better.
  - Bracket exits fill at the exact stop/target price. Slippage is applied later,
    in src.perf, on the same convention the bar engine uses.
"""
from __future__ import annotations

from collections import deque
from datetime import timedelta
from typing import Callable, Sequence

from src.liquidity import LiquidityLevels
from src.sim_engine import MAX_HOLD_BARS, SESSION_GAP_MIN, VOL_MIN_SAMPLES, VOL_WIN
from src.state_machine import SweepStateMachine


class HybridTickEngine:
    """Single-position hybrid replay driven by completed bars and trade ticks.

    ``on_bar`` receives the bar labelled by its interval start plus parallel
    arrays of nanosecond offsets and trade prices inside that minute. Offsets
    must be chronological and in ``[0, 60 seconds)``.
    """

    def __init__(
        self,
        *,
        in_session: Callable,
        in_day: Callable | None = None,
        tick: float = 0.25,
        min_successive: int = 1,
        min_r_pts: float = 0.0,
        max_r_pts: float = 0.0,
        max_r_vol_mult: float = 0.0,
        vol_gate_pts: float = 0.0,
        max_hold_bars: int = MAX_HOLD_BARS,
        stop_mode: str = "extreme",
        wick_stop_ticks: int = 1,
        swing_stop_ticks: int = 1,
        swing_count_window_min: int = 0,
        swing_count_min: int = 0,
        fvg_filter: bool = False,
        fvg_max_eaten: float = 0.0,
        fvg_min_size_pts: float = 0.0,
        fvg_reject_wick_break: bool = False,
        fvg_mode: str = "close_in",
        fvg_side_mode: str = "any",
        fvg_min_attempts: int = 0,
        fvg_max_attempts: int = 0,
        trend_ema_len: int = 0,
        setup_gate_mode: str = "and",
        trend_short_rule: str = "with",
        trend_long_rule: str = "with",
        trend_ma_type: str = "ema",
        trend_ma_tf_min: int = 1,
        trend2_len: int = 0,
        trend2_ma_type: str = "sma",
        trend2_tf_min: int = 1,
        trend2_short_rule: str = "any",
        trend2_long_rule: str = "any",
        liq_sweep_tf_min: int = 0,
        liq_sweep_filter: bool = False,
        liq_sweep_lookback: int = 0,
        same_side_replace: bool = False,
        overext_filter: bool = False,
        liq_filter: bool = False,
        liq_tf_min: int = 5,
        liq_pivot_k: int = 2,
        extra_arm_filter: Callable | None = None,
        extra_touch_filter: Callable | None = None,
        entry_embargo_bars: int = 0,
        embargo_mode: str = "wait",
        sweep_mode: str = "close",
        entry_mode: str = "break_retest",
        setup_wick_rule: str = "off",
        tp_fraction: float = 1.0,
        on_trade: Callable | None = None,
        on_event: Callable | None = None,
        **sm_opts,
    ):
        # v0.43.0: every other SweepStateMachine option (htf_c2_*, trig_*, setup_wick_*,
        # strategy_mode, tp_r_mult, the T32 options, skip_*, ...) is forwarded verbatim.
        # backtest_hybrid has passed them since v0.35 but this constructor never accepted
        # them (build_engine raised TypeError); an unknown key still raises in the machine.
        vpx = {k: sm_opts.pop(k) for k in ("vp_exit_mode", "vp_exit_confirm", "vp_exit_wording", "vp_exit_poc")
               if k in sm_opts}
        if vpx.get("vp_exit_mode", "off") != "off":
            # T47.VP-X1 (v0.54.0): the close-based early exit lives in PaperSimEngine's bar walk; this engine's
            # tick walk has no per-bar close hook for it -> refuse rather than ignore it.
            raise NotImplementedError("vp_exit_mode (T47.VP-X1) is implemented in PaperSimEngine only; "
                                      "HybridTickEngine has no close-based early-exit path")
        if sm_opts.get("strategy_mode") == "vp_level":
            # T47.VP12-E (v0.53.0): same two-sided resting-order path as vp_balance -> not built here.
            raise NotImplementedError("strategy_mode vp_level (T47.VP12-E) is implemented in PaperSimEngine "
                                      "only; HybridTickEngine has no two-sided resting-order touch path")
        if sm_opts.get("strategy_mode") == "vp_balance":
            # T47.VP13 (v0.51.0): the two-sided resting pair (and its "no fill when both levels trade in
            # one minute" rule) has no tick-level touch logic here; refuse rather than trade it wrongly.
            raise NotImplementedError("strategy_mode vp_balance (T47.VP13) is implemented in PaperSimEngine "
                                      "only; HybridTickEngine has no two-sided resting-order touch path")
        if tp_fraction != 1.0:
            # T37: the tick replay has no runner leg; refuse rather than silently book 1R exits.
            raise NotImplementedError("tp_fraction < 1 (T37) is implemented in PaperSimEngine only; "
                                      "HybridTickEngine has no partial-exit runner")
        # T37 filter_action / ext_flags_file / ext_flags_labels reach the state machine via
        # sm_opts; phantom positions are honoured below (self.phantoms, event "PHANTOM").
        self.phantoms: list[dict] = []
        self.in_session = in_session          # when a trade may be OPENED
        self.in_day = in_day if in_day is not None else in_session   # when it is force-flattened
        self.tick = tick
        self.vol_gate_pts = vol_gate_pts
        self.max_hold_bars = max_hold_bars
        self.extra_touch_filter = extra_touch_filter
        self.on_trade = on_trade
        self.on_event = on_event
        # L1 liquidity filter — same tracker and same call sites as PaperSimEngine
        # (src/sim_engine.py), so a hybrid run gates identically to the bar run.
        self._liq_on = bool(liq_filter) and liq_tf_min > 0 and liq_pivot_k > 0
        self._liq = LiquidityLevels(liq_tf_min, liq_pivot_k) if self._liq_on else None
        self.n_liq_gated = 0
        self.sm = SweepStateMachine(
            tick=tick,
            min_successive=min_successive,
            min_r_pts=min_r_pts,
            max_r_pts=max_r_pts,
            max_r_vol_mult=max_r_vol_mult,
            vol_fn=self.vol24,
            extra_arm_filter=extra_arm_filter,
            stop_mode=stop_mode,
            wick_stop_ticks=wick_stop_ticks,
            swing_stop_ticks=swing_stop_ticks,
            swing_count_window_min=swing_count_window_min,
            swing_count_min=swing_count_min,
            fvg_filter=fvg_filter,
            fvg_max_eaten=fvg_max_eaten,
            fvg_min_size_pts=fvg_min_size_pts,
            fvg_reject_wick_break=fvg_reject_wick_break,
            fvg_mode=fvg_mode,
            fvg_side_mode=fvg_side_mode,
            fvg_min_attempts=fvg_min_attempts,
            fvg_max_attempts=fvg_max_attempts,
            trend_ema_len=trend_ema_len,
            setup_gate_mode=setup_gate_mode,
            trend_short_rule=trend_short_rule,
            trend_long_rule=trend_long_rule,
            trend_ma_type=trend_ma_type,
            trend_ma_tf_min=trend_ma_tf_min,
            trend2_len=trend2_len,
            trend2_ma_type=trend2_ma_type,
            trend2_tf_min=trend2_tf_min,
            trend2_short_rule=trend2_short_rule,
            trend2_long_rule=trend2_long_rule,
            liq_sweep_tf_min=liq_sweep_tf_min,
            liq_sweep_filter=liq_sweep_filter,
            liq_sweep_lookback=liq_sweep_lookback,
            same_side_replace=same_side_replace,
            overext_filter=overext_filter,
            entry_embargo_bars=entry_embargo_bars,
            embargo_mode=embargo_mode,
            sweep_mode=sweep_mode,
            entry_mode=entry_mode,
            setup_wick_rule=setup_wick_rule,
            max_hold_bars=max_hold_bars,      # T36: the shadow ledger resolves with the same hold cap
            **sm_opts,
        )
        self.tr_window: deque[float] = deque(maxlen=VOL_WIN)
        self.prev_close: float | None = None
        self.position: dict | None = None
        self.last_bar = None
        self.trades: list[dict] = []
        self.realized_r = 0.0
        self.n_win = self.n_loss = self.n_flat = 0
        self.unmatched_bar_touches = 0

    @property
    def pos(self):
        return self.position

    def vol24(self) -> float:
        if len(self.tr_window) < VOL_MIN_SAMPLES:
            return 0.0
        return sum(self.tr_window) / len(self.tr_window)

    def _update_vol(self, bar) -> None:
        if self.prev_close is not None:
            tr = max(
                bar.h - bar.l,
                abs(bar.h - self.prev_close),
                abs(bar.l - self.prev_close),
            )
            self.tr_window.append(tr)
        self.prev_close = bar.c

    def _emit(self, kind: str, **data) -> None:
        if self.on_event:
            self.on_event(kind, data)

    @staticmethod
    def _event_dt(bar_dt, offset_ns: int):
        return bar_dt + timedelta(microseconds=int(offset_ns) / 1_000)

    @staticmethod
    def _first_true(values: Sequence[bool]) -> int | None:
        for index, value in enumerate(values):
            if value:
                return index
        return None

    def warmup_bar(self, bar) -> None:
        """Seed volatility, liquidity levels and setup state without trading."""
        self._update_vol(bar)
        if self._liq_on:
            self._liq.note(bar)
        self.sm.on_bar(bar, in_session=self.in_session(bar.dt))
        self.last_bar = bar

    def on_bar(self, bar, offsets_ns, prices) -> None:
        """Process one interval's ticks, then close its completed strategy bar."""
        if len(offsets_ns) != len(prices):
            raise ValueError("offset and price arrays must have equal length")
        if any(offset < 0 or offset >= 60_000_000_000 for offset in offsets_ns):
            raise ValueError("tick offsets must fall inside the bar minute")

        # Record this bar against the levels that PREDATE it, exactly as
        # PaperSimEngine.on_bar does, so `blocks()` stays causal.
        if self._liq_on:
            self._liq.note(bar)

        gap = self.last_bar is not None and (
            bar.dt - self.last_bar.dt
        ) > timedelta(minutes=SESSION_GAP_MIN)
        active = self.in_session(bar.dt)      # may a NEW trade be opened this minute?
        live = self.in_day(bar.dt)            # is an OPEN position still allowed to run?

        # Boundary actions happen before this minute's first trade.
        if gap:
            if self.position is not None:
                self._close(
                    self.last_bar.c, "flatten", "session_gap",
                    self.last_bar.dt, self.position["span"],
                )
            self.sm._clear()
        if not live and self.position is not None:
            self._close(bar.o, "flatten", "session_end", bar.dt, self.position["span"])
        if not active:
            self.sm._clear()          # no setups outside a trading window...

        carried_position = self.position is not None
        if carried_position:
            self.position["span"] += 1

        pending = None
        if active and self.sm.state and self.sm.state[0] == "PENDING":
            pending = dict(self.sm.state[1])

        closed_this_bar = False
        # ...but a carried position is still walked tick-by-tick while it is live, so its
        # stop and target fire during the dead hours between markets.
        if live and self.position is not None and len(prices):
            exit_index, outcome, kind = self._first_exit(self.position, prices, 0)
            if exit_index is not None:
                exit_dt = self._event_dt(bar.dt, int(offsets_ns[exit_index]))
                exit_px = self.position["stop"] if outcome == "loss" else self.position["tp"]
                self._close(exit_px, outcome, kind, exit_dt, self.position["span"])
                closed_this_bar = True

        touch_index = None
        market_entry = False
        if pending is not None and len(prices):
            if pending.get("fill_at_open"):
                # entry_mode sweep_close (and a marketable sweep_mid limit): a market
                # order resting from the previous close fills on this minute's FIRST
                # print — the tick-exact analogue of PaperSimEngine's bar.o entry.
                touch_index, market_entry = 0, True
                pending["line"] = float(prices[0])
                plan = self.sm._entry_plan(pending, pending["line"], list(self.sm.recent))
                ok, why = (False, "no_swing") if plan is None else self.sm._r_gates(plan["r"])
                if not ok:
                    self._emit("rejected", side=pending["side"], line=pending["line"],
                               reason=why, r=0.0 if plan is None else plan["r"], dt=bar.dt)
                    self.sm.state = None
                    touch_index = None
                else:
                    pending.update(plan)
                    self.sm.mark_r_phantom(pending, why)
            elif pending["side"] == "long":
                touch_index = self._first_true(prices <= pending["line"])
            else:
                touch_index = self._first_true(prices >= pending["line"])

        if touch_index is not None:
            # The pending lifecycle is complete whether it fills or is skipped.
            self.sm.state = None
            touch_dt = self._event_dt(bar.dt, int(offsets_ns[touch_index]))
            candidate = {
                **pending,
                "entry": pending["line"],
                "fill_dt": touch_dt,
                "touch_offset_ns": int(offsets_ns[touch_index]),
            }
            liq_level = None
            if self._liq_on:
                liq_level = self._liq.blocks(pending["side"], pending["setup_dt"])
            # swing_entry: the stop is decided at the ENTRY. self.sm.recent holds
            # the completed bars BEFORE this (still-forming) entry minute — the same
            # window PaperSimEngine hands in via list(recent)[:-1] (RULE 2).
            no_swing = False
            if self.sm.stop_mode == "swing_entry" and not market_entry:
                res = self.sm.entry_stop(pending, list(self.sm.recent))
                if res is None:
                    no_swing = True
                else:
                    candidate.update(res)
            if carried_position:
                reason = "just_exited" if closed_this_bar else "at_capacity"
                self._emit("skipped", side=pending["side"], line=pending["line"], reason=reason)
            elif no_swing:
                self._emit(
                    "rejected", side=pending["side"], line=pending["line"],
                    reason=self.sm.last_stop_reject, r=0.0, dt=touch_dt,   # no_swing | below_floor_node (v0.52.0)
                )
            elif self.vol_gate_pts > 0 and self.vol24() < self.vol_gate_pts:
                self._emit(
                    "gated", side=pending["side"], line=pending["line"],
                    vol24=round(self.vol24(), 2), gate=self.vol_gate_pts,
                )
            elif liq_level is not None:
                self.n_liq_gated += 1
                self._emit(
                    "liq_gated", side=pending["side"], line=pending["line"],
                    level=liq_level, setup_dt=pending["setup_dt"],
                )
            elif self.extra_touch_filter is not None and not self.extra_touch_filter(candidate):
                self._emit("touch_filtered", side=pending["side"], line=pending["line"], fill_dt=touch_dt)
            else:
                self._open(candidate)
                exit_index, outcome, kind = self._first_exit(self.position, prices, touch_index)
                if exit_index is not None:
                    exit_dt = self._event_dt(bar.dt, int(offsets_ns[exit_index]))
                    exit_px = self.position["stop"] if outcome == "loss" else self.position["tp"]
                    self._close(exit_px, outcome, kind, exit_dt, self.position["span"])

        # Brackets take priority over the bar-count cap, matching PaperSimEngine.
        if live and self.position is not None and self.position["span"] >= self.max_hold_bars:
            self._close(bar.c, "flatten", "max_hold", bar.dt, self.position["span"])

        # Only now is this bar complete and eligible for volatility/setup logic.
        self._update_vol(bar)
        events = self.sm.on_bar(bar, in_session=active)
        for event in events:
            if event["type"] == "touch":
                # OHLC says the line traded but the tick stream did not. Never
                # invent a fill — count it so the diagnostic is visible.
                self.unmatched_bar_touches += 1
                self._emit(
                    "unmatched_touch", side=event["side"], line=event["line"], dt=bar.dt,
                )
            else:
                self._emit(event["type"], **{k: v for k, v in event.items() if k != "type"})
        self.last_bar = bar

    def _first_exit(self, position: dict, prices, start: int):
        sample = prices[start:]
        if position["side"] == "long":
            stop_index = self._first_true(sample <= position["stop"])
            tp_index = self._first_true(sample >= position["tp"])
        else:
            stop_index = self._first_true(sample >= position["stop"])
            tp_index = self._first_true(sample <= position["tp"])
        if stop_index is None and tp_index is None:
            return None, None, None
        if tp_index is not None and (stop_index is None or tp_index < stop_index):
            return start + tp_index, "win", "TP"
        return start + stop_index, "loss", "SL"

    def _open(self, candidate: dict) -> None:
        self.position = {
            "side": candidate["side"],
            "entry": candidate["line"],
            "stop": candidate["stop"],
            "tp": candidate["tp"],
            "r": candidate["r"],
            "setup_dt": candidate["setup_dt"],
            "breakout_dt": candidate["breakout_dt"],
            "stop_dt": candidate.get("stop_dt"),
            "swing_count": candidate.get("swing_count"),
            "ema_dist": candidate.get("ema_dist"),
            "ema2_dist": candidate.get("ema2_dist"),
            **{k: candidate.get(k) for k in ("fvg_in", "fvg_tested", "fvg_kind", "fvg_lo", "fvg_hi", "fvg_size", "fvg_eaten", "fvg_wick_broke", "fvg_age_min", "fvg_attempts", "liq_swept", "liq_level", "liq_sweep_age",
                                             "vp_tp_src", "vp_tp_px", "vp_tp_r", "vp_cand_r", "vp_n_cand",
                                             "vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio")},
            "fill_dt": candidate["fill_dt"],
            "touch_offset_ns": candidate["touch_offset_ns"],
            "vol24": round(self.vol24(), 2),
            "phantom": candidate.get("phantom"),
            "span": 1,
        }
        self._emit(
            "phantom_open" if self.position["phantom"] else "open", side=self.position["side"], entry=self.position["entry"],
            stop=self.position["stop"], tp=self.position["tp"], r=self.position["r"],
            setup_dt=self.position["setup_dt"], breakout_dt=self.position["breakout_dt"],
            stop_dt=self.position["stop_dt"], fill_dt=self.position["fill_dt"],
        )

    def _close(self, px, outcome: str, kind: str, exit_dt, bars_held: int) -> None:
        position = self.position
        if position is None:
            return
        if outcome == "loss":
            rr = -1.0
        elif outcome == "win":
            # TP at tp_r_mult * R (v0.42.0); exactly 1.0 for the default 1R target
            rr = abs(position["tp"] - position["entry"]) / position["r"]
            if abs(rr - 1.0) < 1e-9:
                rr = 1.0
        else:
            rr = (
                (px - position["entry"])
                if position["side"] == "long"
                else (position["entry"] - px)
            ) / position["r"]
        trade = {
            **position,
            "exit_px": px,
            "exit_kind": kind,
            "outcome": outcome,
            "rr": rr,
            "exit_dt": exit_dt,
            "bars_held": bars_held,
        }
        self.position = None
        if position.get("phantom"):
            # T37: same lifecycle, slot released, no P&L booked
            self.phantoms.append(trade)
            self._emit("PHANTOM", **trade)
            return
        self.trades.append(trade)
        self.realized_r += rr
        if outcome == "win":
            self.n_win += 1
        elif outcome == "loss":
            self.n_loss += 1
        else:
            self.n_flat += 1
        if self.on_trade:
            self.on_trade(trade)

    def finalize(self, final_price=None, final_dt=None) -> None:
        if self.position is None:
            return
        if final_price is None:
            final_price = self.last_bar.c
        if final_dt is None:
            final_dt = self.last_bar.dt
        self._close(final_price, "flatten", "data_end", final_dt, self.position["span"])
