"""MTLS v1.0 strategy — bt.Strategy subclass implementing the §2 state machine.

State machine:
    S0 SCANNING               — no active setup, no position
    S1 SETUP_ACTIVE           — sweep detected, waiting for breakout
    S2 BREAKOUT_PENDING_FILL  — bracket submitted, limit waiting
    S3 POSITION_OPEN          — limit filled, SL/TP active via OCO

Bar-close evaluation order (§2):
    1. If S3: check SL/TP fills (handled by broker / notify_trade)
    2. If S2: cancel_after_bars expiry
    3. If S1: breakout check; invalidation
    4. If S0 or S1: new setup detection (trailing re-sweep if S1)
    5. State transitions
    6. Flatten-window rules

Funnel counters (consumed by reporting) are instance attributes prefixed
`fc_`. They're plain ints so analyzers can read them at run-end.
"""
from __future__ import annotations

import datetime as dt
from collections import deque
from typing import Optional

import backtrader as bt

from .logic import (
    Candle,
    compute_order_plan,
    detect_setup,
    is_breakout,
    is_invalidated_by_age,
    is_invalidated_by_close_penetration,
    is_resweep,
)


def _candle_from_data(data, idx: int = 0) -> Candle:
    """Snapshot the current/-offset bar as a plain Candle."""
    return Candle(
        open=float(data.open[idx]),
        high=float(data.high[idx]),
        low=float(data.low[idx]),
        close=float(data.close[idx]),
    )


class MTLSStrategy(bt.Strategy):
    """Micro-Timeframe Liquidity Sweep — see spec §2–§5."""

    params: tuple = (
        # market_data
        ("tick_size", 0.01),
        # setup_parameters
        ("min_consecutive_candles", 1),     # N
        ("breakout_source", "BOTH"),        # CLOSE | OPEN | BOTH
        # setup_invalidation
        ("max_age_bars", 10),
        ("close_penetration_enabled", True),
        # concurrency
        ("on_new_setup_with_pending_limit", "cancel_and_replace"),
        ("on_opposite_direction_setup", "replace_active"),
        # risk_management
        ("trade_size_dollars", 10000.0),
        ("risk_reward_ratio", 1.0),
        ("stop_loss_buffer_ticks", 1),
        ("max_stoploss_pct", 0.3),
        # Sizing mode (v2): fixed_dollars (default, v1 behavior) | risk_dollars | risk_pct
        ("sizing_mode", "fixed_dollars"),
        ("risk_per_trade_dollars", 100.0),
        ("risk_per_trade_pct", 0.2),
        # order_management
        ("cancel_after_bars", 5),
        # costs
        ("limit_fill_haircut_ticks", 1),
        ("stop_loss_slippage_ticks", 2),
        # session
        ("flatten_before_close_minutes", 5),
        ("session_end", dt.time(16, 0)),
        ("cold_start_each_session", True),
        # logging
        ("log_level", "normal"),            # quiet | normal | verbose
        # callback: invoked once per closed trade with a dict (see _close_trade_record)
        ("trade_recorder", None),
        # Experimental: send the SL bracket child to an unreachable price so it never
        # fires. TP placement is unchanged. Trades exit via TP or session flatten only.
        ("disable_sl", False),
        # Volume confirmation filter (indicator layer): only install a setup if the
        # sweep candle's volume exceeds `multiplier × avg(last N bars volume)`.
        # Rolling volume is tracked across session boundaries (volume regime is
        # a market-wide signal, not session-local).
        ("volume_filter_enabled", False),
        ("volume_lookback_bars", 20),
        ("volume_multiplier", 1.5),
        # Trend filter (indicator layer): only install setups aligned with the
        # EMA-defined trend. Mode "with_trend": LONG when close>EMA, SHORT when
        # close<EMA. Mode "against_trend": opposite. EMA is cross-session.
        ("trend_filter_enabled", False),
        ("trend_ema_period", 50),
        ("trend_filter_mode", "with_trend"),  # with_trend | against_trend
        # ATR volatility regime filter: only install setups when ATR sits in a
        # specified range. Useful to filter for low-vol (mean-reversion friendly)
        # or high-vol (trend-friendly) conditions.
        ("atr_filter_enabled", False),
        ("atr_period", 14),
        # Setup fires only if current ATR is between [atr_min_pct, atr_max_pct]
        # expressed as percent of current close. None disables that side.
        ("atr_min_pct", 0.0),    # 0 = no lower bound
        ("atr_max_pct", 100.0),  # 100 = no upper bound (effectively disabled)
        # RSI mean-reversion confluence: LONG only when RSI < long_threshold (oversold),
        # SHORT only when RSI > short_threshold (overbought). Naturally aligns with
        # the strategy's "fade the sweep" thesis. Use thresholds like 30/70 classic.
        ("rsi_filter_enabled", False),
        ("rsi_period", 14),
        ("rsi_long_max", 30.0),     # long setup rejected if RSI > this
        ("rsi_short_min", 70.0),    # short setup rejected if RSI < this
        # Rolling-return trend filter (cleaner than EMA-distance for short windows).
        # Long setup only if prior_trend > +trend_min_pct (prior bars trended up);
        # Short setup only if prior_trend < -trend_min_pct (prior bars trended down).
        # Found via statistical feature analysis: prior_trend had AUC 0.59 separating
        # wins from losses, the strongest signal in the data.
        ("prior_trend_filter_enabled", False),
        ("prior_trend_lookback", 20),
        ("prior_trend_min_pct", 0.0),   # cumulative return threshold (0 = sign only)
        # Experimental: flip the trade direction. The strategy's spec says
        # close<min_low → LONG (mean-reversion). Setting reverse_signals=true
        # makes it close<min_low → SHORT (momentum continuation). Trigger price
        # changes to the opposite extreme of the setup candle.
        ("reverse_signals", False),
    )

    # -------------------------------------------------------------------- init
    def __init__(self) -> None:
        # State
        self.state: str = "S0"
        # Per-session lookback (cold start each day per §3.6)
        self.session_date: Optional[dt.date] = None
        self.lookback: deque[Candle] = deque()
        # Active setup
        self.setup_side: Optional[str] = None  # "long" | "short"
        self.setup_candle: Optional[Candle] = None
        self.setup_dt: Optional[dt.datetime] = None
        self.trigger_line: Optional[float] = None
        self.setup_bar_index: int = -1          # session-relative
        self.bars_since_setup: int = 0
        # SL anchor running min/max across setup→breakout window
        self.setup_to_breakout: list[Candle] = []
        # Pending bracket (S2). Note: backtrader creates internal order copies
        # through the broker pipeline, so identity-by-object (`order is x`) fails
        # in notify_order. We compare `.ref` (stable integer) instead.
        self.entry_order: Optional[bt.Order] = None
        self.sl_order: Optional[bt.Order] = None
        self.tp_order: Optional[bt.Order] = None
        self.entry_ref: Optional[int] = None
        self.sl_ref: Optional[int] = None
        self.tp_ref: Optional[int] = None
        self.breakout_bar_index: int = -1
        # Pre-fill trade record being built (mutated through breakout → fill → close)
        self.pending_trade: dict | None = None
        # Same-bar entry+SL/TP resolution flag (spec §5.4 pessimistic):
        # set when entry fills, checked at end of next() to manually close
        # at SL/TP if the bar's range crosses either level.
        self._entry_just_filled_this_bar: bool = False
        # Guard: once a manual close is queued during same-bar resolution, ignore
        # any subsequent bracket-child completions to avoid double-closing.
        self._manual_close_pending: bool = False
        # Rolling volume buffer for volume_filter (cross-session, doesn't reset).
        self.volume_history: deque[float] = deque(maxlen=int(self.p.volume_lookback_bars))
        # Funnel counter for volume-rejected setups (separate from invalidation bucket)
        self.fc_setups_rejected_volume: int = 0
        # Trend filter EMA: computed by backtrader on the data feed's close line.
        # Cross-session: backtrader doesn't reset indicators at our cold-start boundary.
        if self.p.trend_filter_enabled:
            self.trend_ema = bt.indicators.EMA(
                self.data.close, period=int(self.p.trend_ema_period)
            )
        else:
            self.trend_ema = None
        self.fc_setups_rejected_trend: int = 0
        # ATR volatility regime filter
        if self.p.atr_filter_enabled:
            self.atr = bt.indicators.ATR(self.data, period=int(self.p.atr_period))
        else:
            self.atr = None
        self.fc_setups_rejected_atr: int = 0
        # RSI mean-reversion filter
        if self.p.rsi_filter_enabled:
            self.rsi = bt.indicators.RSI(self.data.close, period=int(self.p.rsi_period))
        else:
            self.rsi = None
        self.fc_setups_rejected_rsi: int = 0
        # Prior-trend filter — cumulative return over N bars before setup
        if self.p.prior_trend_filter_enabled:
            n = int(self.p.prior_trend_lookback)
            self.prior_trend_close_ago = self.data.close(-n)  # close n bars ago
        else:
            self.prior_trend_close_ago = None
        self.fc_setups_rejected_prior_trend: int = 0
        # Funnel counters (spec §8.3)
        self.fc_setups_formed = 0
        self.fc_setups_invalidated_pre_breakout = 0
        self.fc_breakouts = 0
        self.fc_brackets_submitted = 0
        self.fc_brackets_rejected_max_sl_cap = 0
        self.fc_brackets_rejected_insufficient_cash = 0
        self.fc_limits_filled = 0
        self.fc_limits_cancelled_timeout = 0
        self.fc_trades_closed = 0
        self._trade_id_counter = 0
        # MFE/MAE running (set on fill, updated on next, finalized on exit)
        self._mfe = 0.0
        self._mae = 0.0
        # Bar counter (session-relative)
        self._session_bar_index = 0

    # ------------------------------------------------------------------- utils
    def _log(self, level: str, msg: str) -> None:
        levels = {"quiet": 0, "normal": 1, "verbose": 2}
        if levels.get(level, 0) <= levels.get(self.p.log_level, 1):
            ts = self.data.datetime.datetime(0)
            print(f"[{ts}] {msg}")

    def _next_trade_id(self) -> int:
        self._trade_id_counter += 1
        return self._trade_id_counter

    def _current_dt(self) -> dt.datetime:
        return self.data.datetime.datetime(0)

    def _session_close_today(self) -> dt.datetime:
        d = self._current_dt().date()
        return dt.datetime.combine(d, self.p.session_end)

    def _in_flatten_window(self) -> bool:
        now = self._current_dt()
        flat_start = self._session_close_today() - dt.timedelta(
            minutes=self.p.flatten_before_close_minutes
        )
        return now >= flat_start

    def _is_last_bar_of_session(self) -> bool:
        # Last RTH 1m bar starts at 15:59:00; nothing else after on this date.
        # Use len(self.data) to peek ahead via the next bar's date.
        if len(self.data) >= len(self.data.datetime.array):
            return True
        try:
            next_dt = bt.num2date(self.data.datetime.array[len(self.data)])
            return next_dt.date() != self._current_dt().date()
        except (IndexError, ValueError):
            return True

    # --------------------------------------------------------------- session
    def _reset_session_state(self) -> None:
        """Cold start: dump lookback and any active setup state."""
        self.lookback.clear()
        self.setup_side = None
        self.setup_candle = None
        self.trigger_line = None
        self.setup_bar_index = -1
        self.bars_since_setup = 0
        self.setup_to_breakout = []
        self._session_bar_index = 0
        # If we somehow carried S1 state into a new session, reset to S0
        if self.state == "S1":
            self.state = "S0"

    def _maybe_handle_session_change(self) -> None:
        today = self._current_dt().date()
        if self.session_date is None:
            self.session_date = today
            return
        if today != self.session_date:
            if self.p.cold_start_each_session:
                self._log("verbose", f"session change → {today}, resetting lookback")
                self._reset_session_state()
            self.session_date = today

    # ----------------------------------------------------- order construction
    def _submit_bracket(
        self,
        side: str,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        shares: int,
    ) -> None:
        """Submit limit-entry bracket with haircut applied at submission time."""
        haircut = self.p.limit_fill_haircut_ticks * self.p.tick_size
        if side == "long":
            limit_submit = entry_price - haircut
            orders = self.buy_bracket(
                size=shares,
                exectype=bt.Order.Limit,
                price=limit_submit,
                stopexec=bt.Order.Stop,
                stopprice=sl_price,
                limitexec=bt.Order.Limit,
                limitprice=tp_price,
            )
        else:
            limit_submit = entry_price + haircut
            orders = self.sell_bracket(
                size=shares,
                exectype=bt.Order.Limit,
                price=limit_submit,
                stopexec=bt.Order.Stop,
                stopprice=sl_price,
                limitexec=bt.Order.Limit,
                limitprice=tp_price,
            )
        # bt.buy_bracket returns [main, stop, limit]
        self.entry_order, self.sl_order, self.tp_order = orders[0], orders[1], orders[2]
        self.entry_ref = self.entry_order.ref
        self.sl_ref = self.sl_order.ref
        self.tp_ref = self.tp_order.ref

    def _cancel_bracket(self) -> None:
        """Cancel pending bracket; OCO cascades automatically but be explicit.

        Also clears the .ref handles — once we've cancelled, we don't want stale
        `order.ref == self.entry_ref` matches in notify_order to mistakenly
        transition state if a delayed completion notification arrives.
        """
        for o in (self.entry_order, self.sl_order, self.tp_order):
            if o is not None and o.status not in (
                bt.Order.Completed,
                bt.Order.Cancelled,
                bt.Order.Rejected,
                bt.Order.Expired,
            ):
                self.cancel(o)
        self.entry_order = None
        self.sl_order = None
        self.tp_order = None
        self.entry_ref = None
        self.sl_ref = None
        self.tp_ref = None

    # ----------------------------------------------------- setup management
    def _install_setup(
        self, side: str, current: Candle, trigger: float, *, count_as_new: bool = True
    ) -> None:
        """Install (or replace) the active setup.

        `count_as_new=False` is used for §3.2 trailing re-sweeps — the funnel
        `setups_formed` counts distinct S0→S1 transitions, not in-S1 updates.
        """
        self.setup_side = side
        self.setup_candle = current
        self.setup_dt = self._current_dt()
        self.trigger_line = trigger
        self.setup_bar_index = self._session_bar_index
        self.bars_since_setup = 0
        self.setup_to_breakout = [current]
        self.state = "S1"
        if count_as_new:
            self.fc_setups_formed += 1
        self._log("normal", f"S0→S1 {side.upper()} sweep trigger={trigger:.2f}")

    def _clear_setup(self, reason: str) -> None:
        if self.setup_side is not None:
            self.fc_setups_invalidated_pre_breakout += 1
            self._log("verbose", f"S1→S0 invalidated ({reason})")
        self.setup_side = None
        self.setup_candle = None
        self.setup_dt = None
        self.trigger_line = None
        self.setup_bar_index = -1
        self.bars_since_setup = 0
        self.setup_to_breakout = []
        self.state = "S0"

    # ------------------------------------------------------------------ next
    def next(self) -> None:
        self._maybe_handle_session_change()
        current = _candle_from_data(self.data)
        in_flatten = self._in_flatten_window()

        # Step 1 — S3 fills handled by broker callbacks; MFE/MAE updated here.
        # Spec §3.7 keeps S3 alive during flatten window, so this runs either way.
        if self.state == "S3":
            self._update_mfe_mae(current)
            # Spec §5.4 pessimistic: if entry just filled this bar AND the bar's range
            # also crosses SL/TP, resolve manually — backtrader's bracket OCO doesn't
            # evaluate children on the same bar as the parent's fill.
            if self._entry_just_filled_this_bar:
                self._resolve_same_bar_after_fill(current)
        self._entry_just_filled_this_bar = False

        # Step 6 (hoisted before S2/S1 evaluation per §3.7): flatten window cancels
        # pending setups and brackets, then force-flattens any remaining S3 at EOD.
        # Crucially this runs AFTER step 1 so S3 still gets its MFE/MAE update.
        if in_flatten:
            self._handle_flatten_window()
            self._maybe_force_flatten_at_eod()
            self._advance_lookback(current)
            self._session_bar_index += 1
            return

        # ALWAYS clean up open state at end-of-session, regardless of the configured
        # flatten window. For larger timeframes (e.g. 15m), the last bar of the
        # session (15:45) may not fall inside the configured flatten window
        # (15:55-16:00), which would otherwise let positions/brackets carry across
        # session boundaries indefinitely. Handles S2 (cancel pending bracket) and
        # S3 (force-flatten open position).
        if self._is_last_bar_of_session():
            if self.state == "S2":
                self._handle_flatten_window()  # cancels S2 bracket + records as cancelled
            elif self.state == "S3":
                self._maybe_force_flatten_at_eod()

        # Step 2 — S2 cancel_after_bars expiry
        if self.state == "S2":
            self._check_cancel_after_bars()

        # Step 3 — S1: breakout check, then invalidation
        if self.state == "S1":
            assert self.setup_side is not None
            self.bars_since_setup += 1
            # Track SL anchor running window
            self.setup_to_breakout.append(current)

            # Setup candle itself cannot break out — `_session_bar_index > setup_bar_index`
            # is implicit since we only reach this on a later bar.
            broke_out = is_breakout(
                self.setup_side, current, self.trigger_line, self.p.breakout_source
            )
            if broke_out:
                self._handle_breakout(current)
                # After breakout, fall through to bar-end housekeeping
                self._advance_lookback(current)
                self._session_bar_index += 1
                return
            # Invalidation checks
            invalidated = False
            if is_invalidated_by_age(self.bars_since_setup, self.p.max_age_bars):
                self._clear_setup("age_cap")
                invalidated = True
            elif (
                self.p.close_penetration_enabled
                and is_invalidated_by_close_penetration(
                    self.setup_side, self.setup_candle, current
                )
            ):
                self._clear_setup("close_penetration")
                invalidated = True
            # Even on invalidation, fall through to evaluate new setup on this bar
            if invalidated:
                pass

        # Step 4 — new setup detection. S0 (fresh), S1 (trailing re-sweep / opposite
        # replacement), and S2 (pending limit): trader-confirmed rule 6 — a newer
        # sweep occurring before entry REPLACES the setup, including cancelling a
        # pending unfilled limit (policy on_new_setup_with_pending_limit).
        if self.state in ("S0", "S1", "S2") and len(self.lookback) >= self.p.min_consecutive_candles:
            lookback_window = list(self.lookback)[-self.p.min_consecutive_candles:]
            new_side, new_trigger = detect_setup(current, lookback_window)
            if new_side is not None:
                self._handle_new_signal(new_side, new_trigger, current)

        # Step 5 — already handled inline via state mutations

        # End-of-bar housekeeping
        self._advance_lookback(current)
        self._session_bar_index += 1

    # ----------------------------------------------- new-signal dispatch
    def _handle_new_signal(self, new_side: str, new_trigger: float, current: Candle) -> None:
        """Apply §3.2 trailing, §3.3 opposite-direction + pending-limit policy.

        Volume filter (indicator layer) gates *new* setup installations. It does
        NOT gate trailing re-sweeps within S1 — those just update the trigger of
        an already-validated setup. If the volume filter rejects, the signal is
        silently dropped (no state change).

        If `reverse_signals=true`, flip the trade direction at signal time.
        Long-detected sweep (close<min_low) becomes a SHORT trade and vice versa.
        Trigger price uses the opposite extreme of the setup candle.
        """
        if self.p.reverse_signals:
            if new_side == "long":
                new_side = "short"
                new_trigger = current.low
            else:
                new_side = "long"
                new_trigger = current.high

        if not self._volume_filter_passes():
            self.fc_setups_rejected_volume += 1
            self._log("verbose", f"setup rejected by volume filter ({new_side})")
            return

        if not self._trend_filter_passes(new_side):
            self.fc_setups_rejected_trend += 1
            self._log("verbose", f"setup rejected by trend filter ({new_side})")
            return

        if not self._atr_filter_passes():
            self.fc_setups_rejected_atr += 1
            self._log("verbose", f"setup rejected by ATR filter ({new_side})")
            return

        if not self._rsi_filter_passes(new_side):
            self.fc_setups_rejected_rsi += 1
            self._log("verbose", f"setup rejected by RSI filter ({new_side})")
            return

        if not self._prior_trend_filter_passes(new_side):
            self.fc_setups_rejected_prior_trend += 1
            self._log("verbose", f"setup rejected by prior-trend filter ({new_side})")
            return

        if self.state == "S0":
            self._install_setup(new_side, current, new_trigger)
            return

        if self.state == "S2":
            # Trader-confirmed rule 6: a newer sweep before entry replaces the setup.
            if self.p.on_new_setup_with_pending_limit == "keep_pending":
                self._log("verbose", "S2 new-signal: keep_pending → ignored")
                return
            # cancel_and_replace (default)
            self._log("verbose", "S2 new-signal: cancel_and_replace")
            self.fc_limits_cancelled_timeout += 1
            self._cancel_bracket()
            self._record_cancelled_trade()
            self._install_setup(new_side, current, new_trigger)
            return

        # S1: there is already a setup
        if new_side == self.setup_side:
            # Same-direction: §3.2 strict re-sweep — `new_side` came from detect_setup
            # which by definition satisfies the sweep condition on the current bar's
            # lookback window. So replace (but don't count as a new distinct setup).
            self._log("verbose", f"S1 trailing re-sweep {new_side}")
            self._install_setup(new_side, current, new_trigger, count_as_new=False)
            return

        # Opposite direction (§3.3)
        if self.p.on_opposite_direction_setup == "ignore":
            self._log("verbose", "opposite-direction signal ignored")
            return
        # replace_active (default) — counts as new distinct setup
        self._log("verbose", f"opposite-direction replace → {new_side}")
        self._install_setup(new_side, current, new_trigger)

    # --------------------------------------------------------------- breakout
    def _handle_breakout(self, breakout_candle: Candle) -> None:
        """S1 → S2: compute order plan, submit bracket OCO if accepted."""
        self.fc_breakouts += 1
        assert self.setup_side is not None and self.trigger_line is not None

        plan = compute_order_plan(
            self.setup_side,
            self.setup_to_breakout,
            self.trigger_line,
            tick_size=self.p.tick_size,
            stop_loss_buffer_ticks=self.p.stop_loss_buffer_ticks,
            risk_reward_ratio=self.p.risk_reward_ratio,
            max_stoploss_pct=self.p.max_stoploss_pct,
            available_cash=self.broker.get_cash(),
            sizing_mode=self.p.sizing_mode,
            trade_size_dollars=self.p.trade_size_dollars,
            risk_per_trade_dollars=self.p.risk_per_trade_dollars,
            risk_per_trade_pct=self.p.risk_per_trade_pct,
            current_equity=self.broker.getvalue(),
        )

        if plan.rejected_reason == "max_sl_cap":
            self.fc_brackets_rejected_max_sl_cap += 1
            self._log("verbose", "S1→S0 bracket rejected: max_sl_cap")
            self._clear_setup("max_sl_cap_reject")
            return
        if plan.rejected_reason == "insufficient_cash":
            self.fc_brackets_rejected_insufficient_cash += 1
            self._log("verbose", "S1→S0 bracket rejected: insufficient_cash")
            self._clear_setup("insufficient_cash_reject")
            return

        # Accepted — submit bracket
        side = self.setup_side
        # Round to tick precision before submission/recording (avoids ugly float noise)
        sl_rounded = round(plan.sl_price, 2)
        tp_rounded = round(plan.tp_price, 2)
        risk_rounded = round(plan.risk_distance, 2)
        # Optionally override SL to unreachable price so it never fires.
        # Note: cap and cash checks already used the real SL; only the bracket
        # submission and the same-bar SL detection are affected.
        if self.p.disable_sl:
            sl_submit = 0.01 if side == "long" else 99999.0
        else:
            sl_submit = sl_rounded
        self._submit_bracket(
            side=side,
            entry_price=plan.entry_price,
            sl_price=sl_submit,
            tp_price=tp_rounded,
            shares=plan.shares,
        )
        self.fc_brackets_submitted += 1
        self.breakout_bar_index = self._session_bar_index
        # Stash pending trade record (filled in on entry/exit)
        self.pending_trade = {
            "trade_id": self._next_trade_id(),
            "side": side,
            "setup_time": self.setup_dt,
            "setup_price": self.setup_candle.close if self.setup_candle else None,
            "setup_candle_low": self.setup_candle.low if self.setup_candle else None,
            "setup_candle_high": self.setup_candle.high if self.setup_candle else None,
            "trigger_line": self.trigger_line,
            "breakout_time": self._current_dt(),
            "breakout_source": self.p.breakout_source,
            "sl_price": sl_rounded,
            "tp_price": tp_rounded,
            "risk_distance": risk_rounded,
            "entry_time": None,
            "entry_price": None,
            "shares": plan.shares,
            "exit_time": None,
            "exit_price": None,
            "exit_reason": None,
            "pnl_dollars": None,
            "pnl_pct": None,
            "bars_setup_to_breakout": self.bars_since_setup,
            "bars_breakout_to_entry": None,
            "bars_held": None,
        }
        # State transition; clear setup container fields (we keep snapshot in pending_trade)
        self.state = "S2"
        self.setup_side = None
        self.setup_candle = None
        self.setup_dt = None
        self.trigger_line = None
        self.setup_bar_index = -1
        self.bars_since_setup = 0
        self.setup_to_breakout = []
        self._log(
            "normal",
            f"S1→S2 breakout {side.upper()} entry={plan.entry_price:.2f} "
            f"sl={plan.sl_price:.2f} tp={plan.tp_price:.2f} shares={plan.shares}",
        )

    # ----------------------------------------------------- S2 expiry handling
    def _check_cancel_after_bars(self) -> None:
        # 0 disables the timeout entirely — the pending limit waits until filled or
        # replaced by a newer sweep (trader-confirmed rule 5/6: no time expiry).
        if self.p.cancel_after_bars == 0:
            return
        bars_since_breakout = self._session_bar_index - self.breakout_bar_index
        # Spec §5.5: "Nth bar gets a chance to fill, cancellation happens after."
        # So the Nth post-breakout bar can still fill; cancel evaluated at close of bar N.
        # Still-pending = entry hasn't filled yet (state is still S2; if filled, state would be S3).
        if bars_since_breakout >= self.p.cancel_after_bars and self.state == "S2":
            self._log("normal", "S2→S0 limit cancelled (timeout)")
            self.fc_limits_cancelled_timeout += 1
            self._cancel_bracket()
            self._record_cancelled_trade()
            self.state = "S0"

    def _record_cancelled_trade(self) -> None:
        if not self.pending_trade:
            return
        rec = dict(self.pending_trade)
        rec["exit_reason"] = "CANCELLED_LIMIT"
        rec["exit_time"] = self._current_dt()
        rec["pnl_dollars"] = 0.0
        rec["pnl_pct"] = 0.0
        rec["bars_breakout_to_entry"] = self._session_bar_index - self.breakout_bar_index
        rec["bars_held"] = 0
        rec["mfe_dollars"] = 0.0
        rec["mae_dollars"] = 0.0
        self._emit_trade(rec)
        self.pending_trade = None

    # ----------------------------------------------------------- broker hooks
    def notify_order(self, order: bt.Order) -> None:
        if order.status != bt.Order.Completed:
            return
        if order.ref == self.entry_ref:
            # S2 → S3: limit filled
            self.fc_limits_filled += 1
            self.state = "S3"
            broker_fill_price = order.executed.price
            self._log(
                "normal",
                f"S2→S3 limit filled (broker @ {broker_fill_price:.2f}, "
                f"shares={order.executed.size})",
            )
            if self.pending_trade:
                self.pending_trade["entry_time"] = self._current_dt()
                # Spec §5.1 + handoff: record logical entry (trigger_line), NOT the
                # broker's haircut fill price. The haircut is a backtest probability
                # filter; the trade is logically priced at the trigger.
                self.pending_trade["entry_price"] = self.pending_trade["trigger_line"]
                self.pending_trade["bars_breakout_to_entry"] = (
                    self._session_bar_index - self.breakout_bar_index
                )
            # Reset MFE/MAE
            self._mfe = 0.0
            self._mae = 0.0
            # Mark for end-of-bar same-bar SL/TP check (pessimistic per §5.4)
            self._entry_just_filled_this_bar = True
        elif order.ref in (self.sl_ref, self.tp_ref):
            # S3 closure — see notify_trade for trade-level finalization.
            # Guard: if we already queued a manual close (same-bar pessimistic
            # resolution), the bracket-child fill is a duplicate exit — ignore.
            if self._manual_close_pending:
                return
            exit_reason = "SL" if order.ref == self.sl_ref else "TP"
            if self.pending_trade:
                self.pending_trade["exit_reason"] = exit_reason
                self.pending_trade["exit_time"] = self._current_dt()
                self.pending_trade["exit_price"] = round(float(order.executed.price), 2)
            self._log("normal", f"S3 exit via {exit_reason} @ {order.executed.price:.2f}")

    def notify_trade(self, trade: bt.Trade) -> None:
        if trade.isclosed:
            self.fc_trades_closed += 1
            self.state = "S0"
            if self.pending_trade:
                pt = self.pending_trade
                entry_p = pt.get("entry_price") or 0.0
                shares = pt.get("shares") or 0
                side_mult = 1 if pt["side"] == "long" else -1

                # If exit_price wasn't populated by notify_order / same-bar resolver /
                # force-flatten, derive it from backtrader's authoritative trade.pnl
                # (this handles edge cases where the position closed via a code path
                # we don't otherwise track — keeps the ledger consistent with equity).
                if pt.get("exit_price") is None and shares > 0 and entry_p > 0:
                    derived_exit = float(trade.pnl) / (shares * side_mult) + entry_p
                    pt["exit_price"] = round(derived_exit, 2)
                    pt["exit_time"] = pt.get("exit_time") or self._current_dt()
                    pt["exit_reason"] = pt.get("exit_reason") or "UNKNOWN_CLOSE"

                exit_p = pt.get("exit_price") or 0.0
                pnl = (exit_p - entry_p) * shares * side_mult
                pt["pnl_dollars"] = round(pnl, 2)
                pt["pnl_pct"] = (
                    round((exit_p / entry_p - 1) * 100 * side_mult, 4) if entry_p else 0.0
                )
                bars_breakout_to_entry = pt.get("bars_breakout_to_entry") or 0
                pt["bars_held"] = (
                    self._session_bar_index - self.breakout_bar_index - bars_breakout_to_entry
                )
                pt["mfe_dollars"] = round(self._mfe, 2)
                pt["mae_dollars"] = round(self._mae, 2)
                self._emit_trade(pt)
            self.pending_trade = None
            self.entry_order = None
            self.sl_order = None
            self.tp_order = None
            self.entry_ref = None
            self.sl_ref = None
            self.tp_ref = None
            self._manual_close_pending = False

    def _emit_trade(self, record: dict) -> None:
        if self.p.trade_recorder is not None:
            self.p.trade_recorder(record)

    # ------------------------------------------------------ flatten window
    def _handle_flatten_window(self) -> None:
        """§3.7: cancel S1 setups, S2 brackets; keep S3 alive but eligible for EOD flatten."""
        if self.state == "S1":
            self._clear_setup("flatten_window")
        elif self.state == "S2":
            self.fc_limits_cancelled_timeout += 1  # treated as cancelled for funnel
            self._cancel_bracket()
            self._record_cancelled_trade()
            self.state = "S0"

    def _maybe_force_flatten_at_eod(self) -> None:
        """If we're on the last bar of the session and still in S3, market-flatten."""
        if self.state != "S3":
            return
        if not self._is_last_bar_of_session():
            return
        if self.position.size == 0:
            return
        # Cancel SL/TP brackets first to avoid double-fire
        for o in (self.sl_order, self.tp_order):
            if o is not None and o.status not in (
                bt.Order.Completed,
                bt.Order.Cancelled,
                bt.Order.Rejected,
                bt.Order.Expired,
            ):
                self.cancel(o)
        flatten_order = self.close()
        if self.pending_trade:
            # Best estimate of exit price = current close; broker will record actual via notify_order
            self.pending_trade["exit_reason"] = "SESSION_FLATTEN"
            self.pending_trade["exit_time"] = self._current_dt()
            # exit_price will be overwritten in notify_order when flatten_order completes
            self.pending_trade["exit_price"] = float(self.data.close[0])
        self._log("normal", "S3 force-flatten at session close")

    # ------------------------------------------- pessimistic same-bar resolver
    def _resolve_same_bar_after_fill(self, current: Candle) -> None:
        """Spec §5.4: when entry fills and the same bar's range also covers SL or TP,
        the position must close on this bar. SL wins all ties (pessimistic).

        We manually close at SL/TP (with slippage) since backtrader's bracket OCO
        doesn't evaluate child orders on the parent's fill bar.
        """
        if not self.pending_trade:
            return
        side = self.pending_trade["side"]
        sl = self.pending_trade["sl_price"]
        tp = self.pending_trade["tp_price"]
        sl_slip = self.p.stop_loss_slippage_ticks * self.p.tick_size

        if side == "long":
            sl_hit = (not self.p.disable_sl) and (current.low <= sl)
            tp_hit = current.high >= tp
        else:
            sl_hit = (not self.p.disable_sl) and (current.high >= sl)
            tp_hit = current.low <= tp

        if not (sl_hit or tp_hit):
            return

        # Cancel pending bracket children before closing manually (avoids double-fire)
        for o in (self.sl_order, self.tp_order):
            if o is not None and o.status not in (
                bt.Order.Completed,
                bt.Order.Cancelled,
                bt.Order.Rejected,
                bt.Order.Expired,
            ):
                self.cancel(o)

        # Pessimistic: SL wins same-bar ties
        if sl_hit:
            exit_reason = "SL"
            # Worst-direction slippage
            exit_price = sl - sl_slip if side == "long" else sl + sl_slip
        else:
            exit_reason = "TP"
            exit_price = tp  # spec §5.3: TP no slippage

        self.pending_trade["exit_reason"] = exit_reason
        self.pending_trade["exit_time"] = self._current_dt()
        self.pending_trade["exit_price"] = round(float(exit_price), 2)
        self._log(
            "normal",
            f"S3 same-bar {exit_reason} resolution @ {exit_price:.2f}",
        )
        # Set guard BEFORE close() so any racing bracket-child notify_order
        # is ignored when it arrives.
        self._manual_close_pending = True
        self.close()  # market close; notify_trade fires next, finalizing the trade

    # -------------------------------------------------------------- MFE/MAE
    def _update_mfe_mae(self, current: Candle) -> None:
        if not self.pending_trade or self.pending_trade.get("entry_price") is None:
            return
        entry = self.pending_trade["entry_price"]
        shares = self.pending_trade.get("shares", 0)
        side = self.pending_trade["side"]
        if side == "long":
            mfe_excursion = (current.high - entry) * shares
            mae_excursion = (current.low - entry) * shares
        else:
            mfe_excursion = (entry - current.low) * shares
            mae_excursion = (entry - current.high) * shares
        if mfe_excursion > self._mfe:
            self._mfe = mfe_excursion
        if mae_excursion < self._mae:
            self._mae = mae_excursion

    # ------------------------------------------------------------- lookback
    def _advance_lookback(self, current: Candle) -> None:
        self.lookback.append(current)
        # Bound length so we don't grow unbounded — N+breathing room is enough
        max_keep = max(self.p.min_consecutive_candles * 4, 16)
        while len(self.lookback) > max_keep:
            self.lookback.popleft()
        # Rolling volume buffer is cross-session — push every bar regardless of cold start
        self.volume_history.append(float(self.data.volume[0]))

    def _volume_filter_passes(self) -> bool:
        """True if current bar's volume exceeds multiplier × rolling average.

        Returns True (passes through) when history is insufficient — we don't want
        to silently reject all early-session setups before the buffer fills.
        """
        if not self.p.volume_filter_enabled:
            return True
        n = int(self.p.volume_lookback_bars)
        if len(self.volume_history) < n:
            return True
        avg = sum(self.volume_history) / len(self.volume_history)
        if avg <= 0:
            return True
        current_vol = float(self.data.volume[0])
        return current_vol > avg * float(self.p.volume_multiplier)

    def _prior_trend_filter_passes(self, side: str) -> bool:
        """Long needs prior-N-bar return > +min; short needs return < -min."""
        if not self.p.prior_trend_filter_enabled:
            return True
        n = int(self.p.prior_trend_lookback)
        if len(self.data) < n + 1:
            return True
        close_now = float(self.data.close[0])
        close_then = float(self.data.close[-n])
        if close_then <= 0:
            return True
        prior_return_pct = (close_now - close_then) / close_then * 100
        threshold = float(self.p.prior_trend_min_pct)
        if side == "long":
            return prior_return_pct > threshold
        return prior_return_pct < -threshold

    def _rsi_filter_passes(self, side: str) -> bool:
        """LONG requires RSI < rsi_long_max (oversold). SHORT requires RSI > rsi_short_min (overbought)."""
        if not self.p.rsi_filter_enabled or self.rsi is None:
            return True
        if len(self.data) < int(self.p.rsi_period):
            return True
        rsi_val = float(self.rsi[0])
        if side == "long":
            return rsi_val < float(self.p.rsi_long_max)
        return rsi_val > float(self.p.rsi_short_min)

    def _atr_filter_passes(self) -> bool:
        """True if current ATR (as % of close) is within [min, max] range."""
        if not self.p.atr_filter_enabled or self.atr is None:
            return True
        if len(self.data) < int(self.p.atr_period):
            return True
        close = float(self.data.close[0])
        if close <= 0:
            return True
        atr_pct = float(self.atr[0]) / close * 100
        return float(self.p.atr_min_pct) <= atr_pct <= float(self.p.atr_max_pct)

    def _trend_filter_passes(self, side: str) -> bool:
        """True if the setup side is aligned with the EMA trend per configured mode.

        Returns True (passes through) before EMA has enough warm-up bars.
        """
        if not self.p.trend_filter_enabled or self.trend_ema is None:
            return True
        # Indicators return NaN until they have enough data; check len(data)
        if len(self.data) < int(self.p.trend_ema_period):
            return True
        ema_val = float(self.trend_ema[0])
        close = float(self.data.close[0])
        if self.p.trend_filter_mode == "with_trend":
            # LONG only above EMA, SHORT only below
            return (side == "long" and close > ema_val) or (
                side == "short" and close < ema_val
            )
        # against_trend
        return (side == "long" and close < ema_val) or (
            side == "short" and close > ema_val
        )

    # ------------------------------------------------------- run-end hook
    def get_funnel(self) -> dict:
        return {
            "setups_formed": self.fc_setups_formed,
            "setups_rejected_volume": self.fc_setups_rejected_volume,
            "setups_rejected_trend": self.fc_setups_rejected_trend,
            "setups_rejected_atr": self.fc_setups_rejected_atr,
            "setups_rejected_rsi": self.fc_setups_rejected_rsi,
            "setups_rejected_prior_trend": self.fc_setups_rejected_prior_trend,
            "setups_invalidated_pre_breakout": self.fc_setups_invalidated_pre_breakout,
            "breakouts": self.fc_breakouts,
            "brackets_submitted": self.fc_brackets_submitted,
            "brackets_rejected_max_sl_cap": self.fc_brackets_rejected_max_sl_cap,
            "brackets_rejected_insufficient_cash": self.fc_brackets_rejected_insufficient_cash,
            "limits_filled": self.fc_limits_filled,
            "limits_cancelled_timeout": self.fc_limits_cancelled_timeout,
            "trades_closed": self.fc_trades_closed,
        }
