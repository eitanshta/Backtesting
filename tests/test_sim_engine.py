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


def _trail_run(mode):
    """Drive a fixed sequence where one bar BOTH arms the trail (its high) and has
    a low under the freshly-ratcheted stop. Returns the single closed trade."""
    from datetime import datetime, timedelta

    class B:
        __slots__ = ("dt", "o", "h", "l", "c")

        def __init__(self, dt, o, h, l, c):
            self.dt, self.o, self.h, self.l, self.c = dt, o, h, l, c

    closed = []
    eng = PaperSimEngine(in_session=lambda dt: True,
                         trail_after_r=0.5, trail_buffer_r=0.5, trail_mode=mode,
                         on_trade=lambda t: closed.append(t))
    t0 = datetime(2026, 1, 1, 18, 0)
    m = lambda i: t0 + timedelta(minutes=i)
    seq = [
        B(m(0), 100, 101, 99, 100),        # seed
        B(m(1), 100, 101, 98, 98.5),       # LONG sweep -> setup, line=101
        B(m(2), 99, 102, 99, 101.5),       # breakout -> armed: entry 101, stop 97.75, r=3.25
        B(m(3), 101, 101.2, 100.8, 101),   # touch -> OPEN (not armed)
        B(m(4), 101, 103, 100.9, 102),     # high 103 ARMS trail (stop->101.375); low 100.9 < 101.375
        B(m(5), 102, 102.5, 101.0, 101.5), # low 101.0 < 101.375 (the lagged exit bar)
    ]
    for b in seq:
        eng.on_bar(b)
    assert len(closed) == 1, f"[{mode}] expected one closed trade, got {len(closed)}"
    return closed[0]


def test_trailing_adverse_is_the_pessimistic_default():
    """DEFAULT (adverse): the trail arms on bar m4's HIGH and is stopped by m4's
    OWN low on the SAME bar — runners are cut early. This is the honest lower
    bound; it must be the default so no idea is judged on the optimistic path."""
    t = _trail_run("adverse")
    assert t["exit_kind"] == "trail" and t["outcome"] == "flatten"
    assert t["exit_px"] == pytest.approx(101.375)
    assert t["bars_held"] == 2, "adverse must arm+exit on the SAME bar (m4)"


def test_trailing_lagged_rides_one_more_bar_than_adverse():
    """LAGGED (optimistic) ratchets only after the bar's checks, so the runner
    survives m4 and exits a bar later — proving the mode genuinely changes
    behavior (the source of the +180R/-59R C1 spread)."""
    adverse = _trail_run("adverse")
    lagged = _trail_run("lagged")
    assert lagged["bars_held"] > adverse["bars_held"], \
        "lagged must let the runner survive the arming bar that adverse exits on"


def test_trailing_off_by_default_keeps_baseline():
    """The trailing primitive is OFF unless configured — the anchor relies on it."""
    eng = PaperSimEngine(in_session=lambda dt: True)
    assert eng.trail_after_r == 0.0 and eng.trail_buffer_r == 0.0


def test_wick_stop_anchors_at_setup_candle_not_running_extreme():
    """stop_mode='wick' places the stop just beyond the SETUP candle's OWN far wick,
    NOT the running [setup..breakout] extreme. Build a setup whose post-sweep bar digs
    a LOWER low than the setup candle: 'extreme' stops at that lower low, 'wick' stops
    at the (higher) setup-candle low — the whole point of B2."""
    from datetime import datetime, timedelta

    class B:
        __slots__ = ("dt", "o", "h", "l", "c")

        def __init__(self, dt, o, h, l, c):
            self.dt, self.o, self.h, self.l, self.c = dt, o, h, l, c

    def armed_stop(stop_mode, **kw):
        ev = []
        eng = PaperSimEngine(in_session=lambda dt: True, stop_mode=stop_mode,
                             on_event=lambda k, d: ev.append(d) if k == "armed" else None, **kw)
        t0 = datetime(2026, 1, 1, 18, 0)
        m = lambda i: t0 + timedelta(minutes=i)
        seq = [
            B(m(0), 100, 101, 99, 100),     # seed
            B(m(1), 100, 101, 98, 98.5),    # LONG sweep -> setup: line=101, setup_wick=98, ext=98
            B(m(2), 99, 100, 96, 99),       # lower low -> running ext=96; setup_wick stays 98
            B(m(3), 99, 102, 99, 101.5),    # breakout -> armed
        ]
        for b in seq:
            eng.on_bar(b)
        return ev[-1]["stop"] if ev else None

    assert armed_stop("extreme") == pytest.approx(95.75)            # running ext 96 - 1 tick
    assert armed_stop("wick", wick_stop_ticks=1) == pytest.approx(97.75)   # setup wick 98 - 1 tick
    assert armed_stop("wick", wick_stop_ticks=4) == pytest.approx(97.00)   # 98 - 4 ticks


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
