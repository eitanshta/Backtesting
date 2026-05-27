"""Unit tests for MTLS strategy decision logic (spec §3, §4).

These exercise pure functions from src/logic.py with synthetic OHLCV fixtures.
The cerebro integration loop is exercised separately in /verify.
"""
from __future__ import annotations

import pytest

from src.logic import (
    Candle,
    compute_order_plan,
    detect_setup,
    is_breakout,
    is_invalidated_by_age,
    is_invalidated_by_close_penetration,
    is_resweep,
)


# ---------------------------------------------------------------------------
# §3.1 Setup detection — varied N
# ---------------------------------------------------------------------------


def test_long_setup_detected_at_n1():
    """N=1: close below the single prior bar's low → long sweep."""
    prior = [Candle(open=100, high=101, low=99, close=100.5)]
    sweep = Candle(open=100, high=100.5, low=98, close=98.5)
    side, trigger = detect_setup(sweep, prior)
    assert side == "long"
    assert trigger == 100.5  # high of the sweep candle


def test_short_setup_detected_at_n1():
    """N=1: close above the single prior bar's high → short sweep."""
    prior = [Candle(open=100, high=101, low=99, close=100.5)]
    sweep = Candle(open=101, high=103, low=101, close=102.5)
    side, trigger = detect_setup(sweep, prior)
    assert side == "short"
    assert trigger == 101.0  # low of the sweep candle


def test_setup_uses_min_low_across_n_bars():
    """N=3: sweep low must clear the *minimum* low across all 3 lookback bars."""
    prior = [
        Candle(open=100, high=101, low=99.5, close=100),
        Candle(open=100, high=101, low=99.0, close=100),  # min low here
        Candle(open=100, high=101, low=99.7, close=100),
    ]
    # Close at 98.99 — below min(99.5, 99.0, 99.7) = 99.0
    sweep = Candle(open=99.5, high=99.5, low=98.5, close=98.99)
    side, trigger = detect_setup(sweep, prior)
    assert side == "long"
    assert trigger == 99.5


def test_no_setup_when_close_inside_lookback_range():
    prior = [Candle(open=100, high=101, low=99, close=100.5)]
    inside = Candle(open=100, high=100.5, low=99.5, close=100)
    assert detect_setup(inside, prior) == (None, None)


def test_setup_requires_strict_inequality_long():
    """Spec: Close(C0) < min(Low). Equal close is NOT a sweep."""
    prior = [Candle(open=100, high=101, low=99, close=100.5)]
    equal = Candle(open=100, high=100, low=98, close=99)  # close == 99 == min low
    assert detect_setup(equal, prior) == (None, None)


def test_setup_no_lookback_returns_none():
    """Cold-start protection: empty lookback means no setup possible."""
    sweep = Candle(open=100, high=101, low=98, close=98.5)
    assert detect_setup(sweep, []) == (None, None)


# ---------------------------------------------------------------------------
# §3.2 Trailing — strict re-sweep
# ---------------------------------------------------------------------------


def test_resweep_replaces_when_new_candle_satisfies_sweep():
    """A new candle that itself sweeps the prior N → replace setup."""
    new_lookback = [Candle(open=100, high=101, low=99.5, close=100)]
    new = Candle(open=100, high=99.8, low=98, close=99.0)  # close 99 < 99.5
    assert is_resweep("long", new, new_lookback) is True


def test_resweep_rejects_drift_candle():
    """A new candle that drifts but doesn't sweep → no replacement."""
    new_lookback = [Candle(open=100, high=101, low=99, close=100)]
    drift = Candle(open=100, high=100.5, low=99.5, close=99.8)  # close 99.8 > 99
    assert is_resweep("long", drift, new_lookback) is False


def test_resweep_short_mirror():
    new_lookback = [Candle(open=100, high=101, low=99, close=100)]
    new = Candle(open=100, high=102, low=101, close=101.5)  # close 101.5 > 101
    assert is_resweep("short", new, new_lookback) is True


def test_resweep_empty_lookback_false():
    """Cold start: no preceding bars → cannot re-sweep."""
    new = Candle(open=100, high=99.8, low=98, close=99.0)
    assert is_resweep("long", new, []) is False


# ---------------------------------------------------------------------------
# §3.4 Invalidation
# ---------------------------------------------------------------------------


def test_age_cap_invalidates_after_threshold():
    assert is_invalidated_by_age(bars_since_setup=11, max_age_bars=10) is True
    assert is_invalidated_by_age(bars_since_setup=10, max_age_bars=10) is False
    assert is_invalidated_by_age(bars_since_setup=0, max_age_bars=10) is False


def test_age_cap_zero_disables():
    """Spec: max_age_bars=0 disables time-based invalidation."""
    assert is_invalidated_by_age(bars_since_setup=999, max_age_bars=0) is False


def test_close_penetration_long():
    """Long setup: any candle closing below setup candle's low kills it."""
    setup = Candle(open=100, high=100.5, low=98, close=98.5)
    penetrator = Candle(open=99, high=99.5, low=97, close=97.9)  # close 97.9 < 98
    assert is_invalidated_by_close_penetration("long", setup, penetrator) is True


def test_close_penetration_long_strict():
    """Equal close is NOT penetration (strict <)."""
    setup = Candle(open=100, high=100.5, low=98, close=98.5)
    equal = Candle(open=99, high=99.5, low=97, close=98)  # close == low
    assert is_invalidated_by_close_penetration("long", setup, equal) is False


def test_close_penetration_short():
    setup = Candle(open=100, high=103, low=100, close=102.5)
    penetrator = Candle(open=102, high=104, low=102, close=103.5)  # close 103.5 > 103
    assert is_invalidated_by_close_penetration("short", setup, penetrator) is True


# ---------------------------------------------------------------------------
# §3.5 Breakout detection
# ---------------------------------------------------------------------------


def test_breakout_close_only_long():
    trigger = 100.5
    by_close = Candle(open=100, high=101, low=100, close=100.6)
    by_open_not_close = Candle(open=100.6, high=101, low=100, close=100.4)
    assert is_breakout("long", by_close, trigger, "CLOSE") is True
    assert is_breakout("long", by_open_not_close, trigger, "CLOSE") is False


def test_breakout_open_only_long():
    trigger = 100.5
    by_open = Candle(open=100.6, high=101, low=100, close=100.4)
    by_close_only = Candle(open=100.4, high=101, low=100, close=100.6)
    assert is_breakout("long", by_open, trigger, "OPEN") is True
    assert is_breakout("long", by_close_only, trigger, "OPEN") is False


def test_breakout_both_long():
    trigger = 100.5
    by_open = Candle(open=100.6, high=101, low=100, close=100.4)
    by_close = Candle(open=100.4, high=101, low=100, close=100.6)
    neither = Candle(open=100.2, high=100.5, low=100, close=100.3)
    assert is_breakout("long", by_open, trigger, "BOTH") is True
    assert is_breakout("long", by_close, trigger, "BOTH") is True
    assert is_breakout("long", neither, trigger, "BOTH") is False


def test_breakout_short_mirror():
    trigger = 100
    by_close = Candle(open=100.5, high=101, low=99.5, close=99.9)
    assert is_breakout("short", by_close, trigger, "CLOSE") is True


# ---------------------------------------------------------------------------
# §4 Order math — accept path
# ---------------------------------------------------------------------------


def _ok_plan_kwargs(**overrides):
    base = dict(
        tick_size=0.01,
        stop_loss_buffer_ticks=1,
        risk_reward_ratio=1.0,
        max_stoploss_pct=0.3,
        trade_size_dollars=10000,
        available_cash=100000,
    )
    base.update(overrides)
    return base


def test_order_plan_long_accepted():
    # QQQ-scale: ~400. SL anchor 400.35 → sl 400.34, entry 400.45 → risk 0.11 (0.027%)
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),  # setup
        Candle(open=400.45, high=400.60, low=400.42, close=400.55),  # breakout
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(),
    )
    assert plan.rejected_reason is None
    assert plan.sl_price == pytest.approx(400.35 - 0.01)
    assert plan.risk_distance == pytest.approx(0.11)
    assert plan.tp_price == pytest.approx(400.45 + 0.11)
    assert plan.shares == 24  # floor(10000 / 400.45) = 24


def test_order_plan_short_accepted():
    # short: SL anchor = max high across setup→breakout
    setup_to_breakout = [
        Candle(open=400.50, high=400.55, low=400.45, close=400.50),   # setup high 400.55
        Candle(open=400.50, high=400.52, low=400.30, close=400.35),   # breakout
    ]
    plan = compute_order_plan(
        "short",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(),
    )
    assert plan.rejected_reason is None
    assert plan.sl_price == pytest.approx(400.55 + 0.01)
    assert plan.risk_distance == pytest.approx(400.56 - 400.45)
    assert plan.tp_price == pytest.approx(400.45 - (400.56 - 400.45))


# ---------------------------------------------------------------------------
# §4 max_stoploss_pct rejection
# ---------------------------------------------------------------------------


def test_order_plan_rejects_when_sl_distance_exceeds_cap():
    """SL too far from entry → reject, don't truncate."""
    # entry = 100, sl_anchor = 99 → risk = 1.01 (with buffer), 1.01% > 0.3%
    setup_to_breakout = [
        Candle(open=100, high=100, low=99, close=99.5),
        Candle(open=99.5, high=100.5, low=99.5, close=100.5),
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=100,
        **_ok_plan_kwargs(max_stoploss_pct=0.3),
    )
    assert plan.rejected_reason == "max_sl_cap"
    assert plan.shares == 0


def test_order_plan_accepts_just_under_cap():
    """SL distance just under cap → accepted. Cap is strict-greater (>)."""
    # entry = 400, risk just under 0.3% of 400 = 1.20. Pick risk = 1.10 → 0.275%.
    # sl_price = 400 - 1.10 = 398.90; with 1-tick buffer, sl_anchor = 398.91
    setup_to_breakout = [
        Candle(open=399.50, high=399.95, low=398.91, close=399.20),
        Candle(open=399.20, high=400.10, low=398.95, close=400.05),
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.0,
        **_ok_plan_kwargs(max_stoploss_pct=0.3),
    )
    assert plan.rejected_reason is None
    assert plan.risk_distance == pytest.approx(1.10)


# ---------------------------------------------------------------------------
# §4 cash rejection
# ---------------------------------------------------------------------------


def test_order_plan_rejects_insufficient_cash():
    """Shares * entry_price > available_cash → reject (no leverage)."""
    # Use realistic-scale fixture that passes max-SL cap, but starve cash
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),
        Candle(open=400.45, high=400.60, low=400.42, close=400.55),
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(trade_size_dollars=10000, available_cash=500),
    )
    assert plan.rejected_reason == "insufficient_cash"


def test_order_plan_rejects_when_shares_zero():
    """trade_size_dollars < entry_price → shares = 0 → reject."""
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),
        Candle(open=400.45, high=400.60, low=400.42, close=400.55),
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(trade_size_dollars=50, available_cash=100000),
    )
    assert plan.rejected_reason == "insufficient_cash"
    assert plan.shares == 0


# ---------------------------------------------------------------------------
# §4 SL anchor uses min-low across setup→breakout (inclusive)
# ---------------------------------------------------------------------------


def test_risk_dollars_sizing_scales_with_sl_distance():
    """risk_dollars mode: tighter SL → bigger position; risk_per_trade stays constant."""
    # SL anchor 400.35, sl_price 400.34, entry 400.45, risk_distance = 0.11
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),
        Candle(open=400.45, high=400.60, low=400.42, close=400.55),
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(),
        sizing_mode="risk_dollars",
        risk_per_trade_dollars=100,
    )
    assert plan.rejected_reason is None
    # target = floor(100 / 0.11) = 909, capped by cash floor(100000/400.45)=249
    assert plan.shares == 249  # cash-capped here


def test_risk_dollars_sizing_uncapped_when_cash_allows():
    # Build a fixture with a smaller risk_distance and enough cash to hit target
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.39, close=400.40),  # tight setup low
        Candle(open=400.45, high=400.60, low=400.43, close=400.55),
    ]
    # risk_distance = 400.45 - (400.39 - 0.01) = 0.07
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(available_cash=1_000_000),  # plenty of cash
        sizing_mode="risk_dollars",
        risk_per_trade_dollars=100,
    )
    assert plan.rejected_reason is None
    # target = floor(100 / 0.07) = 1428
    assert plan.shares == 1428


def test_risk_pct_sizing_uses_equity():
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),
        Candle(open=400.45, high=400.60, low=400.42, close=400.55),
    ]
    # risk_distance = 0.11, equity=100k, risk_pct=0.2% → $200 risk, target = 1818, cash-capped 249
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(),
        sizing_mode="risk_pct",
        risk_per_trade_pct=0.2,
        current_equity=100000,
    )
    assert plan.rejected_reason is None
    assert plan.shares == 249  # cash-capped


def test_risk_pct_compounds_with_equity():
    """At higher equity, position size should be proportionally larger."""
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.39, close=400.40),
        Candle(open=400.45, high=400.60, low=400.43, close=400.55),
    ]
    # risk_distance = 0.07
    plan_low = compute_order_plan(
        "long", setup_to_breakout, trigger_line=400.45,
        **_ok_plan_kwargs(available_cash=10_000_000),
        sizing_mode="risk_pct", risk_per_trade_pct=0.2, current_equity=100000,
    )
    plan_high = compute_order_plan(
        "long", setup_to_breakout, trigger_line=400.45,
        **_ok_plan_kwargs(available_cash=10_000_000),
        sizing_mode="risk_pct", risk_per_trade_pct=0.2, current_equity=200000,
    )
    # 200k equity → 2x risk dollars → 2x target shares
    assert plan_high.shares == plan_low.shares * 2


def test_sl_anchor_uses_min_low_across_window():
    """A bar between setup and breakout that prints a new low should anchor the SL."""
    setup_to_breakout = [
        Candle(open=400.40, high=400.45, low=400.35, close=400.40),  # setup low 400.35
        Candle(open=400.40, high=400.42, low=400.20, close=400.30),  # mid bar: NEW LOW 400.20
        Candle(open=400.30, high=400.60, low=400.28, close=400.55),  # breakout
    ]
    plan = compute_order_plan(
        "long",
        setup_to_breakout,
        trigger_line=400.45,
        **_ok_plan_kwargs(max_stoploss_pct=2.0),  # loosen cap so we accept
    )
    assert plan.sl_price == pytest.approx(400.20 - 0.01)
