"""Trend gate (trader's request 2026-09-02): no shorts above the EMA, no longs below it."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.state_machine import SweepStateMachine   # noqa: E402


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float


T0 = datetime(2026, 9, 1, 20, 0)


def bars_from(rows):
    return [Bar(T0 + timedelta(minutes=i), *r) for i, r in enumerate(rows)]


def run(sm, bars):
    evs = []
    for b in bars:
        evs += sm.on_bar(b, in_session=True)
    return evs


# steady uptrend, then a short sweep that closes above the previous high (and above the EMA)
UP = [(100 + i, 100.6 + i, 99.6 + i, 100.5 + i) for i in range(12)] + [(112.5, 114.0, 112.3, 113.8)]


def test_short_in_uptrend_is_filtered_and_long_in_downtrend():
    sm = SweepStateMachine(tick=0.25, trend_ema_len=5)
    evs = run(sm, bars_from(UP))
    f = [e for e in evs if e["type"] == "setup_filtered"]
    assert f and f[-1]["why"] == "short_needs_close_below_trend" and f[-1]["ema_dist"] > 0
    assert sm.state is None
    down = [(100 - i, 100.4 - i, 99.4 - i, 99.5 - i) for i in range(12)] + [(87.5, 87.7, 86.0, 86.2)]
    sm2 = SweepStateMachine(tick=0.25, trend_ema_len=5)
    evs2 = run(sm2, bars_from(down))
    assert [e for e in evs2 if e["type"] == "setup_filtered"][-1]["why"] == "long_needs_close_above_trend"


def test_with_trend_setup_passes_and_records_distance():
    # downtrend, then a short sweep: close above prev high but still BELOW the EMA -> allowed
    rows = [(120 - 2 * i, 120.5 - 2 * i, 118.5 - 2 * i, 119 - 2 * i) for i in range(10)] + [(101.5, 103.0, 101.0, 102.8)]
    sm = SweepStateMachine(tick=0.25, trend_ema_len=20)
    run(sm, bars_from(rows))
    assert sm.state is not None and sm.state[1]["side"] == "short"
    assert sm.state[1]["ema_dist"] < 0


def test_off_by_default():
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(UP))
    assert sm.state is not None and sm.state[1]["ema_dist"] is None and sm.ema is None


def test_side_rules_cover_every_combination():
    # uptrend + short sweep above the EMA: blocked by "below"/"with", allowed by "above"/"against"/"any"
    for rule, allowed in (("below", False), ("with", False), ("above", True), ("against", True), ("any", True)):
        sm = SweepStateMachine(tick=0.25, trend_ema_len=5, trend_short_rule=rule, trend_long_rule="any")
        run(sm, bars_from(UP))
        assert (sm.state is not None) == allowed, rule
    # downtrend + long sweep below the EMA: blocked by "above"/"with", allowed by "below"/"against"/"any"
    down = [(100 - i, 100.4 - i, 99.4 - i, 99.5 - i) for i in range(12)] + [(87.5, 87.7, 86.0, 86.2)]
    for rule, allowed in (("above", False), ("with", False), ("below", True), ("against", True), ("any", True)):
        sm = SweepStateMachine(tick=0.25, trend_ema_len=5, trend_long_rule=rule, trend_short_rule="any")
        run(sm, bars_from(down))
        assert (sm.state is not None) == allowed, rule


def test_sma_is_the_plain_mean_and_needs_a_full_window():
    sm = SweepStateMachine(tick=0.25, trend_ema_len=3, trend_ma_type="sma")
    rows = [(10, 10.5, 9.5, 10), (10, 11, 9.9, 11), (11, 12.5, 10.9, 12)]
    bars = bars_from(rows)
    sm.on_bar(bars[0], in_session=True); assert sm.ema is None
    sm.on_bar(bars[1], in_session=True); assert sm.ema is None
    sm.on_bar(bars[2], in_session=True); assert sm.ema == (10 + 11 + 12) / 3


def test_daily_sma_uses_completed_trading_days_with_an_1800_et_boundary():
    # 3 trading days of 1m bars (18:00 -> 17:00 next day, sparse: 3 bars per day), daily SMA over 2 days
    sm = SweepStateMachine(tick=0.25, trend_ema_len=2, trend_ma_type="sma", trend_ma_tf_min=1440)
    day0 = datetime(2026, 9, 1, 18, 0)
    seq = []
    for d, closes in enumerate([(100, 101, 102), (110, 111, 112), (120, 121, 122)]):
        for j, c in enumerate(closes):
            t = day0 + timedelta(days=d, hours=[0, 6, 22][j])      # 18:00, 00:00, 16:00 next day
            seq.append(Bar(t, c, c + 0.5, c - 0.5, c))
    seen = []
    for b in seq:
        sm.on_bar(b, in_session=True); seen.append(sm.ema)
    # no value until two DAYS have completed (i.e. on the first bar of day 3)
    assert seen[:6] == [None] * 6
    assert seen[6] == (102 + 112) / 2                # days 1 and 2 closed at 102 and 112
    assert seen[8] == (102 + 112) / 2                # unchanged within day 3


def test_fifteen_minute_sma_feeds_only_completed_candles():
    sm = SweepStateMachine(tick=0.25, trend_ema_len=2, trend_ma_type="sma", trend_ma_tf_min=15)
    rows = [(100 + i, 100.5 + i, 99.5 + i, 100 + i) for i in range(31)]      # closes 100..130, one per minute
    vals = []
    for b in bars_from(rows):
        sm.on_bar(b, in_session=True); vals.append(sm.ema)
    # 15m candles: [20:00-20:14] closes 114, [20:15-20:29] closes 129; SMA(2) known at 20:30
    assert vals[29] is None and vals[30] == (114 + 129) / 2


def test_two_averages_stack_independently():
    # 1m SMA(3) as the second gate on top of a 1m EMA(5) first gate; uptrend + short sweep above both
    sm = SweepStateMachine(tick=0.25, trend_ema_len=5, trend_short_rule="any", trend_long_rule="any",
                           trend2_len=3, trend2_ma_type="sma", trend2_short_rule="below", trend2_long_rule="any")
    evs = run(sm, bars_from(UP))
    f = [e for e in evs if e["type"] == "setup_filtered"]
    # the very first sweep (bar 1) is installed before SMA(3) exists; every later one is filtered by trend2
    assert len(f) == 11 and all(e["gate"] == "trend2" and e["why"] == "short_needs_close_below_trend2" for e in f)
    assert sm.state[1]["setup_dt"] == T0 + timedelta(minutes=1)
    assert sm.ema is not None and sm.ema2 is not None
    # first gate blocks first when both would fail
    sm2 = SweepStateMachine(tick=0.25, trend_ema_len=5, trend_short_rule="below", trend_long_rule="any",
                            trend2_len=3, trend2_ma_type="sma", trend2_short_rule="below", trend2_long_rule="any")
    evs2 = run(sm2, bars_from(UP))
    assert [e for e in evs2 if e["type"] == "setup_filtered"][-1]["gate"] == "trend"
    # a passing setup records both distances
    sm3 = SweepStateMachine(tick=0.25, trend_ema_len=5, trend_short_rule="above", trend_long_rule="any",
                            trend2_len=3, trend2_ma_type="sma", trend2_short_rule="above", trend2_long_rule="any")
    run(sm3, bars_from(UP))
    assert sm3.state is not None and sm3.state[1]["ema_dist"] > 0 and sm3.state[1]["ema2_dist"] > 0


def test_four_hour_candles_align_to_the_1800_session_start():
    sm = SweepStateMachine(tick=0.25, trend_ema_len=1, trend_ma_type="sma", trend_ma_tf_min=240)
    t0 = datetime(2026, 9, 1, 18, 0)
    closes = {}
    for i in range(0, 8 * 60 + 1, 60):            # 18:00, 19:00, ... 02:00 next day
        c = 100 + i / 60
        sm.on_bar(Bar(t0 + timedelta(minutes=i), c, c, c, c), in_session=True)
        closes[i] = sm.ema
    # first 4h candle = 18:00-21:59 (closes 103 at 21:00 bar); SMA(1) = its close, known at 22:00
    assert closes[180] is None and closes[240] == 103.0
    assert closes[420] == 103.0 and closes[480] == 107.0           # next candle 22:00-01:59 closes 107 at 01:00
