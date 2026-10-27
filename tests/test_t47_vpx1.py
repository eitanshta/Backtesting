"""T47.VP-X1 (v0.54.0): vp_exit_mode off | record | reclaim — the "reason dies" POC-reclaim early exit
(PREREG_F §F.1). Unit tests drive PaperSimEngine._walk_one with a scripted developing POC; real-bar tests check the
OFF / record / huge-confirm identities."""
import sys
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.signal_scanner import load_bars          # noqa: E402
from src.hybrid_engine import HybridTickEngine         # noqa: E402
from src.sim_engine import PaperSimEngine               # noqa: E402
from src.state_machine import VPX_COLS                 # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"
S6 = dict(tick=0.25, sweep_mode="reject_high", entry_mode="break_retest", fvg_filter=True,
          fvg_side_mode="any", fvg_mode="close_in", stop_mode="swing_entry", swing_stop_ticks=12,
          min_r_pts=12.0, same_bar_tp="defer")
T0 = datetime(2026, 3, 3, 21, 0)


@dataclass
class B:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 100.0


def always(dt):
    return True


def overnight(dt):
    return not (time(9, 30) <= dt.time() < time(16, 0))


def eng_with(pocs, **kw):
    """An engine with one open SHORT at 100 (stop 110, tp 90) whose poc_b is scripted per bar dt."""
    e = PaperSimEngine(in_session=always, **{"vp_exit_mode": "reclaim", **kw})
    p = {"side": "short", "entry": 100.0, "stop": 110.0, "tp": 90.0, "r": 10.0, "setup_dt": T0, "breakout_dt": T0,
         "stop_dt": None, "fill_dt": T0, "vol24": 0.0, "be_armed": False, "trail_armed": False, "hwm": 100.0,
         "tp_done": False, "phantom": None, "span": 1, "vpx_poc_fill": None}
    p.update(vpx_poc_side=None, vpx_reclaim_dt=None, vpx_reclaim_px=None, vpx_bars_to_reclaim=None,
             vpx_fired=0, _vpx_run=0, _vpx_ext=None)
    e.positions.append(p)
    e.last_bar = B(T0, 100, 100, 100, 100)
    e._vpx_poc_at = lambda bar: pocs[bar.dt]
    return e, p


def walk(e, p, bars):
    for b in bars:
        if e._walk_one(p, b):
            return b
        e.last_bar = b
    return None


def bar(i, o, h, l, c):
    return B(T0 + timedelta(minutes=i), o, h, l, c)


def test_defaults_guards_hybrid():
    e = PaperSimEngine(in_session=always)
    assert (e.vp_exit_mode, e.vp_exit_confirm, e.vp_exit_wording, e.vp_exit_poc) == ("off", 1, "accept", "developing")
    with pytest.raises(AssertionError):
        PaperSimEngine(in_session=always, vp_exit_mode="record", vp_tp_mode="record", stop_mode="swing_entry")
    with pytest.raises(AssertionError):
        PaperSimEngine(in_session=always, vp_exit_mode="record", vp_stop_mode="record", stop_mode="swing_entry")
    with pytest.raises(NotImplementedError):
        HybridTickEngine(in_session=always, stop_mode="swing_entry", vp_exit_mode="reclaim")
    HybridTickEngine(in_session=always, stop_mode="swing_entry", vp_exit_mode="off")     # keys forwarded / popped


def test_accept_fires_on_first_qualifying_close():
    bars = [bar(1, 100, 102, 99, 101), bar(2, 101, 104, 100, 103), bar(3, 103, 107, 102, 106)]
    pocs = {bars[0].dt: 99.0, bars[1].dt: 104.0, bars[2].dt: 105.0}        # stop side only from bar 2
    e, p = eng_with(pocs)
    out = walk(e, p, bars)
    assert out == bars[2] and e.trades[-1]["exit_kind"] == "vp_reclaim" and e.trades[-1]["exit_px"] == 106
    t = e.trades[-1]
    assert t["vpx_fired"] == 1 and t["vpx_bars_to_reclaim"] == 3 and t["vpx_reclaim_px"] == 106


def test_confirm_two_needs_two_in_a_row():
    bars = [bar(1, 100, 106, 99, 106), bar(2, 106, 106, 103, 104), bar(3, 104, 107, 103, 106), bar(4, 106, 107, 105, 106)]
    pocs = {b.dt: 105.0 for b in bars}                                    # closes 106 / 104 / 106 / 106 vs 105
    e, p = eng_with(pocs, vp_exit_confirm=2)
    out = walk(e, p, bars)
    assert out == bars[3] and e.trades[-1]["vpx_bars_to_reclaim"] == 4


def test_recross_needs_a_trade_through_then_close_back():
    bars = [bar(1, 100, 100, 96, 97), bar(2, 97, 97, 94, 95.5), bar(3, 95.5, 97, 95, 96)]
    pocs = {b.dt: 95.0 for b in bars}                                     # target side of a short at 100
    e, p = eng_with(pocs, vp_exit_wording="recross")
    out = walk(e, p, bars)
    assert out == bars[1] and e.trades[-1]["exit_px"] == 95.5           # low 94 < 95, close 95.5 > 95
    # never traded through -> never fires
    bars2 = [bar(1, 100, 100, 96, 97), bar(2, 97, 98, 96, 97)]
    e2, p2 = eng_with({b.dt: 95.0 for b in bars2}, vp_exit_wording="recross")
    assert walk(e2, p2, bars2) is None


def test_stop_and_target_win_the_bar():
    b = bar(1, 100, 111, 99, 106)                                         # stop 110 touched, close 106 > poc 105
    e, p = eng_with({b.dt: 105.0})
    walk(e, p, [b])
    assert e.trades[-1]["exit_kind"] == "SL"
    b2 = bar(1, 100, 106, 89, 106)                                        # target 90 touched + reclaim close
    e2, p2 = eng_with({b2.dt: 105.0})
    walk(e2, p2, [b2])
    assert e2.trades[-1]["exit_kind"] == "TP"


def test_frozen_uses_the_fill_poc():
    b = bar(1, 100, 106, 99, 106)
    e, p = eng_with({b.dt: 99.0}, vp_exit_poc="frozen")                  # developing poc on the target side
    p["vpx_poc_fill"] = 105.0                                             # but the fill POC is on the stop side
    walk(e, p, [b])
    assert e.trades[-1]["exit_kind"] == "vp_reclaim"


def test_record_mode_records_but_does_not_exit():
    bars = [bar(1, 100, 106, 99, 106), bar(2, 106, 106, 89, 95)]
    e, p = eng_with({b.dt: 105.0 for b in bars}, vp_exit_mode="record")
    walk(e, p, bars)
    t = e.trades[-1]
    assert t["exit_kind"] == "TP" and t["vpx_fired"] == 1 and t["vpx_reclaim_dt"] == bars[0].dt


@pytest.fixture(scope="module")
def real():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))[:30000]


def _run(bars, **kw):
    e = PaperSimEngine(in_session=overnight, **{**S6, **kw})
    for b in bars:
        e.on_bar(b)
    e.finalize()
    return e


KEYS = ("fill_dt", "side", "entry", "stop", "tp", "r", "exit_px", "outcome", "exit_kind", "rr", "exit_dt", "setup_dt")


def test_record_and_huge_confirm_identity(real):
    off = _run(real)
    rec = _run(real, vp_exit_mode="record")
    big = _run(real, vp_exit_mode="reclaim", vp_exit_confirm=1_000_000)
    key = lambda E: [tuple(t[k] for k in KEYS) for t in E.trades]
    assert len(off.trades) > 50 and key(rec) == key(off) and key(big) == key(off)
    assert all(t.get(k) is None for t in off.trades for k in VPX_COLS)
    assert {t["vpx_poc_side"] for t in rec.trades} <= {"target", "stop", "at"}
    assert any(t["vpx_fired"] for t in rec.trades)
    rc = _run(real, vp_exit_mode="reclaim")
    assert any(t["exit_kind"] == "vp_reclaim" for t in rc.trades)
