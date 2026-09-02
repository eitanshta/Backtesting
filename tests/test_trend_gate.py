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
    assert f and f[-1]["why"] == "trend_up" and f[-1]["ema_dist"] > 0
    assert sm.state is None
    down = [(100 - i, 100.4 - i, 99.4 - i, 99.5 - i) for i in range(12)] + [(87.5, 87.7, 86.0, 86.2)]
    sm2 = SweepStateMachine(tick=0.25, trend_ema_len=5)
    evs2 = run(sm2, bars_from(down))
    assert [e for e in evs2 if e["type"] == "setup_filtered"][-1]["why"] == "trend_down"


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
