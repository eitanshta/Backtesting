"""stop_mode="swing_entry" — the trader's stop as re-confirmed in person 2026-09-02.

Rules under test:
  * the stop is decided at the ENTRY (touch), not at the break: `armed` carries a
    provisional stop, the `touch` event carries the final one;
  * anchor = the FIRST (most recent) swing high/low to the LEFT of the entry
    candle that lies beyond the entry price; swing = strictly beyond its single
    neighbour on each side; the entry candle (still forming at fill) never takes
    part in a pivot;
  * buffer = swing_stop_ticks (12 ticks = 3 NQ points);
  * NO lookback limit (a pivot older than the setup candle is used);
  * no qualifying swing -> the entry is declined (rejected/no_swing), no fallback;
  * PaperSimEngine, HybridTickEngine and the machine agree (RULE 2).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.hybrid_engine import HybridTickEngine   # noqa: E402
from src.sim_engine import PaperSimEngine         # noqa: E402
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
    """rows = [(h, l, c), ...]; open = previous close (irrelevant to the rules)."""
    out, prev_c = [], rows[0][2]
    for i, (h, l, c) in enumerate(rows):
        out.append(Bar(T0 + timedelta(minutes=i), o=prev_c, h=h, l=l, c=c))
        prev_c = c
    return out


def machine(**kw):
    return SweepStateMachine(tick=0.25, stop_mode="swing_entry", swing_stop_ticks=12, **kw)


def drive(sm, bars):
    evs = []
    for b in bars:
        for e in sm.on_bar(b, in_session=True):
            evs.append((b.dt, e))
    return evs


# Short: setup b2 (close 102.5 > prev high 101) -> line 100; break b3 (close 99);
# b3.h=104 becomes a swing high once b4 confirms it; touch on b5.
SHORT_ROWS = [
    (100.0, 98.0, 99.0),      # b0
    (101.0, 99.0, 100.0),     # b1
    (103.0, 100.0, 102.5),    # b2 setup (short), target = 100
    (104.0, 99.5, 99.0),      # b3 break (close < 100); high 104 = the pivot
    (99.9, 99.5, 99.7),       # b4 confirms b3 as a swing high; no touch, no new sweep
    (100.5, 99.3, 99.6),      # b5 touch -> entry
]


def test_short_stop_is_first_swing_left_of_entry_plus_3pts():
    sm = machine()
    evs = drive(sm, bars_from(SHORT_ROWS))
    armed = [e for _, e in evs if e["type"] == "armed"]
    touch = [e for _, e in evs if e["type"] == "touch"]
    assert len(armed) == 1 and len(touch) == 1
    # at the break no pivot is confirmed yet -> provisional falls back to extreme+1t
    assert armed[0]["stop"] == 104.25
    # final: b3 (104) is the first swing high left of the entry candle, +12 ticks
    assert touch[0]["stop"] == 107.0
    assert touch[0]["r"] == 7.0
    assert touch[0]["tp"] == 93.0
    assert touch[0]["stop_dt"] == T0 + timedelta(minutes=3)
    assert sm.state is None


def test_long_mirror():
    rows = [(102.0, 100.0, 101.0),   # b0
            (101.0, 99.0, 100.0),    # b1
            (100.0, 97.0, 97.5),     # b2 setup (long: close 97.5 < prev low 99), target = 100
            (100.5, 96.0, 101.0),    # b3 break (close > 100); low 96 = the pivot
            (100.4, 100.2, 100.3),   # b4 confirms b3 as a swing low; no touch, no new sweep
            (100.6, 99.5, 100.3)]    # b5 touch
    evs = drive(machine(), bars_from(rows))
    touch = [e for _, e in evs if e["type"] == "touch"]
    assert len(touch) == 1
    assert touch[0]["stop"] == 93.0        # 96 - 3
    assert touch[0]["r"] == 7.0 and touch[0]["tp"] == 107.0


def test_lookback_is_unlimited_pivot_before_setup_is_used():
    rows = [(105.0, 103.0, 104.0),   # b0
            (110.0, 104.0, 106.0),   # b1 swing high (110 > 105, > 100) — older than the setup
            (100.0, 98.0, 99.0),     # b2
            (101.0, 99.0, 100.0),    # b3
            (103.0, 100.0, 102.5),   # b4 setup short, target 100
            (103.0, 99.5, 99.0),     # b5 break; equal highs -> neither b4 nor b5 is a strict pivot
            (99.9, 99.5, 99.7),      # b6 no touch, no new sweep
            (100.25, 99.4, 99.6)]    # b7 touch
    evs = drive(machine(), bars_from(rows))
    touch = [e for _, e in evs if e["type"] == "touch"]
    assert len(touch) == 1
    assert touch[0]["stop"] == 113.0 and touch[0]["stop_dt"] == T0 + timedelta(minutes=1)
    assert touch[0]["r"] == 13.0 and touch[0]["tp"] == 87.0


def test_no_swing_declines_the_entry():
    rows = [(103.0, 101.0, 102.0),   # b0
            (103.0, 101.0, 102.0),   # b1
            (104.0, 100.0, 103.5),   # b2 setup short (close 103.5 > 103), target 100
            (104.0, 99.5, 99.0),     # b3 break; equal high -> b2/b3 not strict pivots
            (99.9, 99.5, 99.7),      # b4 no touch, no new sweep
            (100.5, 99.3, 99.6)]     # b5 touch
    sm = machine()
    evs = drive(sm, bars_from(rows))
    kinds = [e["type"] for _, e in evs]
    assert "touch" not in kinds
    rej = [e for _, e in evs if e["type"] == "rejected"]
    assert rej and rej[-1]["reason"] == "no_swing"
    assert sm.state is None


def test_entry_candle_never_confirms_a_pivot():
    """A high on the bar just before the entry, confirmed only by the entry bar
    itself, must NOT be the anchor (at fill time the entry candle is unfinished)."""
    rows = [(100.0, 98.0, 99.0),     # b0
            (101.0, 99.0, 100.0),    # b1
            (103.0, 100.0, 102.5),   # b2 setup short, target 100
            (104.0, 99.5, 99.0),     # b3 break, pivot 104 (confirmed by b4)
            (99.9, 99.5, 99.7),      # b4
            (99.95, 99.4, 99.6),     # b5 — a local high but BELOW the line; only b6 could confirm it
            (100.5, 99.3, 99.6)]     # b6 touch
    evs = drive(machine(), bars_from(rows))
    touch = [e for _, e in evs if e["type"] == "touch"]
    assert touch[0]["stop"] == 107.0 and touch[0]["stop_dt"] == T0 + timedelta(minutes=3)


def test_swing_stop_ticks_default_keeps_old_swing_mode_at_one_tick():
    sm = SweepStateMachine(tick=0.25, stop_mode="swing")
    assert sm.swing_stop_ticks == 1


def test_paper_sim_engine_opens_with_the_entry_stop():
    eng = PaperSimEngine(in_session=lambda dt: True, tick=0.25,
                         stop_mode="swing_entry", swing_stop_ticks=12)
    for b in bars_from(SHORT_ROWS):
        eng.on_bar(b)
    assert len(eng.positions) == 1
    p = eng.positions[0]
    assert (p["entry"], p["stop"], p["tp"], p["r"]) == (100.0, 107.0, 93.0, 7.0)


def test_hybrid_tick_engine_matches_bar_engine():
    eng = HybridTickEngine(in_session=lambda dt: True, tick=0.25,
                           stop_mode="swing_entry", swing_stop_ticks=12)
    for b in bars_from(SHORT_ROWS):
        # ticks inside the minute: open, low, high, close (any order works here)
        prices = np.array([b.o, b.l, b.h, b.c], dtype="float64")
        offsets = np.array([0, 10, 20, 30], dtype="int64") * 1_000_000_000
        eng.on_bar(b, offsets, prices)
    assert eng.position is not None
    p = eng.position
    assert (p["entry"], p["stop"], p["tp"], p["r"]) == (100.0, 107.0, 93.0, 7.0)
    assert p["stop_dt"] == T0 + timedelta(minutes=3)
