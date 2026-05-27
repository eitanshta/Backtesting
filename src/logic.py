"""Pure decision-logic helpers for the MTLS strategy.

These are extracted from the bt.Strategy subclass so they can be unit-tested
in isolation from the cerebro event loop. The strategy module imports and
calls them on each bar.

A "candle" here is a simple object with .open .high .low .close attributes —
backtrader's line objects expose those via indexing, so we use a tiny dataclass
adapter in tests, and the strategy reads them straight off `self.data` in prod.

Spec §3 (setup detection, trailing, invalidation), §4 (order math).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, Sequence


Side = Literal["long", "short"]


@dataclass(frozen=True)
class Candle:
    """Plain OHLCV bar used by the pure-logic helpers and unit tests."""

    open: float
    high: float
    low: float
    close: float


# ---------------------------------------------------------------------------
# §3.1 Setup detection
# ---------------------------------------------------------------------------


def detect_setup(
    current: Candle, lookback: Sequence[Candle]
) -> tuple[Side | None, float | None]:
    """Return (side, trigger_line) if `current` is a sweep candle, else (None, None).

    - Long: Close(C0) < min(Low(lookback))  → trigger_line = High(C0)
    - Short: Close(C0) > max(High(lookback)) → trigger_line = Low(C0)

    `lookback` is the N most recent prior bars (oldest-first or newest-first
    is irrelevant — we only use min/max). Caller must supply at least N bars.
    """
    if not lookback:
        return None, None
    min_low = min(c.low for c in lookback)
    max_high = max(c.high for c in lookback)
    if current.close < min_low:
        return "long", current.high
    if current.close > max_high:
        return "short", current.low
    return None, None


# ---------------------------------------------------------------------------
# §3.2 Trailing rule — strict re-sweep
# ---------------------------------------------------------------------------


def is_resweep(
    side: Side, new: Candle, new_lookback: Sequence[Candle]
) -> bool:
    """Does `new` itself satisfy the same-direction sweep condition?

    For an active long setup, `new` is a re-sweep iff
    Close(new) < min(Low(new_lookback)). Mirror for short.

    `new_lookback` is the N bars *preceding* `new` (cold-start aware — caller
    must not include cross-session bars).
    """
    if not new_lookback:
        return False
    if side == "long":
        return new.close < min(c.low for c in new_lookback)
    return new.close > max(c.high for c in new_lookback)


# ---------------------------------------------------------------------------
# §3.4 Invalidation
# ---------------------------------------------------------------------------


def is_invalidated_by_age(bars_since_setup: int, max_age_bars: int) -> bool:
    """Age cap: `bars_since_setup > max_age_bars`. `0` disables."""
    if max_age_bars == 0:
        return False
    return bars_since_setup > max_age_bars


def is_invalidated_by_close_penetration(
    side: Side, setup_candle: Candle, current: Candle
) -> bool:
    """Close-penetration: for long, current.close < setup_candle.low; mirror for short."""
    if side == "long":
        return current.close < setup_candle.low
    return current.close > setup_candle.high


# ---------------------------------------------------------------------------
# §3.5 Breakout detection
# ---------------------------------------------------------------------------


BreakoutSource = Literal["CLOSE", "OPEN", "BOTH"]


def is_breakout(side: Side, candle: Candle, trigger_line: float, source: BreakoutSource) -> bool:
    """Per `breakout_source`. Setup candle itself cannot break out — caller enforces."""
    if side == "long":
        by_close = candle.close > trigger_line
        by_open = candle.open > trigger_line
    else:
        by_close = candle.close < trigger_line
        by_open = candle.open < trigger_line
    if source == "CLOSE":
        return by_close
    if source == "OPEN":
        return by_open
    return by_close or by_open  # BOTH


# ---------------------------------------------------------------------------
# §4 Order math
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OrderPlan:
    """Result of order-math evaluation at breakout candle close."""

    side: Side
    entry_price: float
    sl_price: float
    tp_price: float
    risk_distance: float
    shares: int
    rejected_reason: str | None  # None if accepted


SizingMode = Literal["fixed_dollars", "risk_dollars", "risk_pct"]


def compute_order_plan(
    side: Side,
    setup_to_breakout: Sequence[Candle],
    trigger_line: float,
    *,
    tick_size: float,
    stop_loss_buffer_ticks: int,
    risk_reward_ratio: float,
    max_stoploss_pct: float,
    available_cash: float,
    # Sizing — mode controls which of the three parameters below is used.
    sizing_mode: SizingMode = "fixed_dollars",
    trade_size_dollars: float = 10000.0,        # used by fixed_dollars
    risk_per_trade_dollars: float = 100.0,      # used by risk_dollars
    risk_per_trade_pct: float = 0.2,            # used by risk_pct (% of equity)
    current_equity: float = 100000.0,           # required for risk_pct
) -> OrderPlan:
    """Compute SL/TP/sizing per spec §4. Returns a rejected plan if filters trip.

    Sizing modes:
        fixed_dollars  — `shares = floor(trade_size_dollars / entry_price)` (v1 default)
        risk_dollars   — risk a fixed $ amount per trade; size scales inversely with SL
                         distance: `shares = floor(risk_per_trade_dollars / risk_distance)`,
                         capped at available cash
        risk_pct       — risk a % of current equity per trade
    """
    if side == "long":
        sl_anchor = min(c.low for c in setup_to_breakout)
        sl_price = sl_anchor - stop_loss_buffer_ticks * tick_size
    else:
        sl_anchor = max(c.high for c in setup_to_breakout)
        sl_price = sl_anchor + stop_loss_buffer_ticks * tick_size

    entry_price = trigger_line
    risk_distance = abs(entry_price - sl_price)

    # Max SL cap
    if entry_price > 0 and (risk_distance / entry_price) * 100 > max_stoploss_pct:
        return OrderPlan(
            side=side,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=0.0,
            risk_distance=risk_distance,
            shares=0,
            rejected_reason="max_sl_cap",
        )

    if side == "long":
        tp_price = entry_price + risk_distance * risk_reward_ratio
    else:
        tp_price = entry_price - risk_distance * risk_reward_ratio

    # Sizing
    if entry_price <= 0:
        shares = 0
    elif sizing_mode == "fixed_dollars":
        shares = math.floor(trade_size_dollars / entry_price)
    elif sizing_mode == "risk_dollars":
        target = math.floor(risk_per_trade_dollars / risk_distance) if risk_distance > 0 else 0
        cash_cap = math.floor(available_cash / entry_price)
        shares = min(target, cash_cap)
    elif sizing_mode == "risk_pct":
        risk_amount = current_equity * risk_per_trade_pct / 100.0
        target = math.floor(risk_amount / risk_distance) if risk_distance > 0 else 0
        cash_cap = math.floor(available_cash / entry_price)
        shares = min(target, cash_cap)
    else:
        raise ValueError(f"Unknown sizing_mode: {sizing_mode!r}")

    if shares <= 0 or shares * entry_price > available_cash:
        return OrderPlan(
            side=side,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            risk_distance=risk_distance,
            shares=shares,
            rejected_reason="insufficient_cash",
        )

    return OrderPlan(
        side=side,
        entry_price=entry_price,
        sl_price=sl_price,
        tp_price=tp_price,
        risk_distance=risk_distance,
        shares=shares,
        rejected_reason=None,
    )
