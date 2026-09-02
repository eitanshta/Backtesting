"""Swing-count setup gate (trader's indicator, 2026-09-02): a short setup candle
must CLOSE above >= swing_count_min swing-high candles inside the last
swing_count_window_min minutes; a failing sweep is not a setup at all."""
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


def bars_from(rows, start=T0):
    out, prev_c = [], rows[0][2]
    for i, (h, l, c) in enumerate(rows):
        out.append(Bar(start + timedelta(minutes=i), o=prev_c, h=h, l=l, c=c))
        prev_c = c
    return out


# Flat tape with three confirmed swing highs (102 at b1, 104 at b4, 101 at b7), then a
# sweep candle b9 closing at 103: above two of them (102, 101), below the 104.
ROWS = [
    (100.0, 99.0, 99.5),    # b0
    (102.0, 99.0, 100.0),   # b1 swing high 102
    (100.0, 99.0, 99.5),    # b2
    (100.5, 99.0, 99.8),    # b3
    (104.0, 99.0, 100.0),   # b4 swing high 104 (ABOVE the setup close -> not counted)
    (100.0, 99.0, 99.5),    # b5
    (100.2, 99.0, 99.6),    # b6
    (101.0, 99.0, 99.8),    # b7 swing high 101
    (100.0, 99.0, 99.5),    # b8
    (103.5, 99.2, 103.0),   # b9 SHORT sweep: close 103 > prev high 100
]


def run(sm, bars):
    evs = []
    for b in bars:
        evs += sm.on_bar(b, in_session=True)
    return evs


def test_count_is_swings_below_the_close_inside_the_window():
    sm = SweepStateMachine(tick=0.25, swing_count_window_min=30, swing_count_min=0)
    evs = run(sm, bars_from(ROWS))
    setups = [e for e in evs if e["type"] == "setup"]
    assert setups and setups[-1]["side"] == "short"
    assert sm.state[1]["swing_count"] == 2


def test_gate_blocks_and_does_not_install():
    sm = SweepStateMachine(tick=0.25, swing_count_window_min=30, swing_count_min=3)
    evs = run(sm, bars_from(ROWS))
    filt = [e for e in evs if e["type"] == "setup_filtered"]
    assert filt and filt[-1]["swing_count"] == 2 and filt[-1]["need"] == 3
    assert sm.state is None
    sm2 = SweepStateMachine(tick=0.25, swing_count_window_min=30, swing_count_min=2)
    run(sm2, bars_from(ROWS))
    assert sm2.state is not None and sm2.state[0] == "SETUP"


def test_window_excludes_older_swings():
    # b1 (102) is 8 minutes before the sweep -> a 5-minute window sees only b7 (101).
    sm = SweepStateMachine(tick=0.25, swing_count_window_min=5, swing_count_min=0)
    run(sm, bars_from(ROWS))
    assert sm.state[1]["swing_count"] == 1


def test_failed_sweep_does_not_replace_a_live_setup():
    # A qualifying short first, then a non-qualifying opposite sweep must NOT replace it.
    sm = SweepStateMachine(tick=0.25, swing_count_window_min=30, swing_count_min=2)
    bars = bars_from(ROWS)
    run(sm, bars)
    assert sm.state[0] == "SETUP" and sm.state[1]["side"] == "short"
    mid = Bar(bars[-1].dt + timedelta(minutes=1), o=103.0, h=103.2, l=100.0, c=102.0)  # inside bar
    assert sm.on_bar(mid, in_session=True) == []
    # long sweep (close 99.5 < prev low 100) that stays ABOVE the short's line (99.2)
    nxt = Bar(mid.dt + timedelta(minutes=1), o=102.0, h=102.2, l=99.3, c=99.5)
    evs = sm.on_bar(nxt, in_session=True)
    assert [e["type"] for e in evs] == ["setup_filtered"]
    assert sm.state[1]["side"] == "short"


def test_off_by_default_records_nothing():
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(ROWS))
    assert sm.state[1]["swing_count"] is None
