"""Regression anchor: the streaming PaperSimEngine MUST reproduce the batch
backtest (scripts/backtest_overnight.py) bar-for-bar, so the live paper
simulator cannot drift from the validated backtest.

Anchor (raw config — no R-floor, no vol-gate, overnight session):
    NQ_1m_3mo.csv -> model B single-position = 3930 trades / +211.0R
If this number changes, either the shared state machine changed (re-derive) or
the engine drifted from backtest_overnight.walk() (a bug).
"""
import sys
from datetime import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.signal_scanner import load_bars
from src.sim_engine import PaperSimEngine

RTH_START, RTH_END = time(9, 30), time(16, 0)
NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"


def overnight(dt) -> bool:
    """Trade only OUTSIDE 09:30-16:00 ET — identical to backtest_overnight
    outside_rth() in 'overnight' mode."""
    return not (RTH_START <= dt.time() < RTH_END)


def _run(bars, **kw):
    eng = PaperSimEngine(in_session=overnight, **kw)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng


@pytest.mark.skipif(not NQ_3MO.exists(), reason="NQ_1m_3mo.csv not present")
def test_matches_backtest_model_b_single_position():
    eng = _run(load_bars(str(NQ_3MO)))   # raw: min_r_pts=0, vol_gate_pts=0
    n = len(eng.trades)
    assert n == 3930, f"trade count {n} != 3930 (drift from backtest model B)"
    assert round(eng.realized_r, 1) == 211.0, \
        f"net {eng.realized_r:+.1f}R != +211.0R (drift from backtest model B)"
    # win/loss split must match the backtest report too (2062W / 1853L / 15flat)
    assert (eng.n_win, eng.n_loss, eng.n_flat) == (2062, 1853, 15)


@pytest.mark.skipif(not NQ_3MO.exists(), reason="NQ_1m_3mo.csv not present")
def test_r_floor_reduces_trade_count():
    """An R-floor must thin trades (pass-through to the shared SM)."""
    raw = _run(load_bars(str(NQ_3MO)))
    floored = _run(load_bars(str(NQ_3MO)), min_r_pts=8.0)
    assert len(floored.trades) < len(raw.trades)


@pytest.mark.skipif(not NQ_3MO.exists(), reason="NQ_1m_3mo.csv not present")
def test_max_r_cap_rejects_wide_arms():
    """max_r_pts must prevent any taken trade from exceeding the cap, and must
    change the trade population vs uncapped."""
    uncapped = _run(load_bars(str(NQ_3MO)), min_r_pts=8.0)
    capped = _run(load_bars(str(NQ_3MO)), min_r_pts=8.0, max_r_pts=24.0)
    assert capped.trades, "cap should still allow trades"
    assert all(t["r"] <= 24.0 for t in capped.trades), "no taken trade may exceed the cap"
    assert any(t["r"] > 24.0 for t in uncapped.trades), "uncapped should have wide-R trades"
    assert len(capped.trades) != len(uncapped.trades)


def test_vol_relative_cap_is_regime_adaptive():
    """The SAME arm (R=3.25) is rejected when vol is low and allowed when vol is
    high — the whole point of a vol-relative cap. vol_fn()==0 (too few samples)
    must NOT reject (can't judge)."""
    from datetime import datetime, timedelta

    from src.state_machine import SweepStateMachine

    class B:
        __slots__ = ("dt", "o", "h", "l", "c")

        def __init__(self, dt, o, h, l, c):
            self.dt, self.o, self.h, self.l, self.c = dt, o, h, l, c

    t0 = datetime(2026, 1, 1, 18, 0)
    seq = [
        B(t0, 100, 101, 99, 100),                              # seed
        B(t0 + timedelta(minutes=1), 100, 101, 98, 98.5),      # LONG sweep, line=101
        B(t0 + timedelta(minutes=2), 99, 102, 99, 101.5),      # breakout -> arm, R=3.25
    ]

    def last_arm_event(mult, vol):
        sm = SweepStateMachine(min_successive=1, max_r_vol_mult=mult, vol_fn=lambda: vol)
        evs = []
        for b in seq:
            evs += sm.on_bar(b, in_session=True)
        arms = [e for e in evs if e["type"] in ("armed", "rejected")]
        return arms[-1]

    lo = last_arm_event(2.0, 1.0)     # cap = 2.0pt < R=3.25 -> reject
    assert lo["type"] == "rejected" and lo["reason"] == "above_vol_cap"
    hi = last_arm_event(2.0, 5.0)     # cap = 10pt >= R=3.25 -> arm
    assert hi["type"] == "armed"
    novol = last_arm_event(2.0, 0.0)  # vol unknown -> don't reject
    assert novol["type"] == "armed"


def test_single_position_blocks_overlap():
    """While a position is open, later touches are skipped, not opened."""
    from src.state_machine import SweepStateMachine

    skipped = []
    eng = PaperSimEngine(in_session=lambda dt: True,
                         on_event=lambda k, d: skipped.append(k) if k == "skipped" else None)

    class B:
        __slots__ = ("dt", "o", "h", "l", "c")

        def __init__(self, dt, o, h, l, c):
            self.dt, self.o, self.h, self.l, self.c = dt, o, h, l, c

    from datetime import datetime, timedelta
    t0 = datetime(2026, 1, 1, 18, 0)
    # craft: long sweep, breakout, touch -> open; then keep it open and force
    # another sweep+breakout+touch while in position -> must be skipped.
    seq = [
        B(t0 + timedelta(minutes=0), 100, 101, 99, 100),     # seed
        B(t0 + timedelta(minutes=1), 100, 101, 98, 98.5),    # close < prev low -> LONG setup, line=101
        B(t0 + timedelta(minutes=2), 99, 102, 99, 101.5),    # close > line -> armed (stop=98-tick)
        B(t0 + timedelta(minutes=3), 101, 101.2, 100.8, 101),  # touches line 101 -> OPEN (held, no SL/TP)
    ]
    for b in seq:
        eng.on_bar(b)
    assert eng.pos is not None, "expected an open position after the touch"
    # now while open, drive another full setup->breakout->touch
    more = [
        B(t0 + timedelta(minutes=4), 101, 101, 99, 99.0),    # LONG sweep again, line=101
        B(t0 + timedelta(minutes=5), 100, 102, 100, 101.5),  # breakout
        B(t0 + timedelta(minutes=6), 101, 101.1, 100.9, 101),  # touch while in position
    ]
    for b in more:
        eng.on_bar(b)
    assert skipped, "a touch while in position should have been skipped"
