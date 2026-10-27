"""T47.VP11 (v0.52.0): vp_stop_mode off | record | node — the stop behind a volume node (PREREG_E §E.3).

(i) OFF default / guards; (ii) record keeps the swing stop and records the fields (real-bar identity);
(iii) node: the nearest OUTER edge on the stop side only, the cap, the R floor at the fill, "tighter" mode,
cap 0 -> identity, a node straddling the line uses its outer edge; target = 1R of the new R.
"""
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
from src.state_machine import SweepStateMachine, VPS_COLS   # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"
S6 = dict(tick=0.25, sweep_mode="reject_high", entry_mode="break_retest", fvg_filter=True,
          fvg_side_mode="any", fvg_mode="close_in", stop_mode="swing_entry", swing_stop_ticks=12,
          min_r_pts=12.0, same_bar_tp="defer")
T_DAY = datetime(2026, 3, 3, 18, 0)


@dataclass
class B:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0


def spikes(spec, start=T_DAY):
    """single-tick bars per (price, volume), bracketed by two 1-lot bars at 60 and 140 so every node is interior
    (scipy.find_peaks never reports a peak on the edge row)."""
    out = [B(start, 60.0, 60.0, 60.0, 60.0, 1.0), B(start + timedelta(minutes=1), 140.0, 140.0, 140.0, 140.0, 1.0)]
    for i, (px, vol) in enumerate(spec, 2):
        out.append(B(start + timedelta(minutes=i), px, px, px, px, vol))
    return out


def _sm(**kw):
    return SweepStateMachine(stop_mode="swing_entry", min_r_pts=12.0, vp_stop_mode=kw.pop("mode", "node"), **kw)


def overnight(dt):
    return not (time(9, 30) <= dt.time() < time(16, 0))


def _run(bars, **kw):
    eng = PaperSimEngine(in_session=overnight, **{**S6, **kw})
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng


KEYS = ("fill_dt", "side", "entry", "stop", "tp", "r", "exit_px", "outcome", "exit_kind", "rr", "exit_dt",
        "setup_dt", "stop_dt")


@pytest.fixture(scope="module")
def bars():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))[:30000]


@pytest.fixture(scope="module")
def off_run(bars):
    return _run(bars)


def test_defaults_and_guards():
    sm = SweepStateMachine()
    assert (sm.vp_stop_mode, sm.vp_stop_cap_r, sm.vp_stop_pts, sm.vp_stop_only) == ("off", 2.0, 3.0, "any")
    with pytest.raises(AssertionError):
        SweepStateMachine(stop_mode="swing_entry", vp_stop_mode="node", vp_tp_mode="node")
    with pytest.raises(AssertionError):
        SweepStateMachine(stop_mode="extreme", entry_mode="break_retest", vp_stop_mode="record")
    HybridTickEngine(in_session=overnight, stop_mode="swing_entry", vp_stop_mode="record")   # forwarded


def test_record_identity_and_fields(bars, off_run):
    rec = _run(bars, vp_stop_mode="record")
    assert len(off_run.trades) > 50
    assert [tuple(t[k] for k in KEYS) for t in rec.trades] == [tuple(t[k] for k in KEYS) for t in off_run.trades]
    srcs = {t["vp_stop_src"] for t in rec.trades}
    assert srcs <= {"node", "swing", "none"} and "node" in srcs
    for t in rec.trades:
        assert t["vp_r_swing"] == t["r"]
        if t["vp_stop_src"] != "none":
            assert t["vp_r_ratio"] == pytest.approx(t["vp_r_node"] / t["r"])
            assert (t["vp_stop_px"] > t["entry"]) if t["side"] == "short" else (t["vp_stop_px"] < t["entry"])
        if t["vp_stop_src"] == "node":
            assert t["vp_r_node"] <= 2.0 * t["r"] + 1e-9
    assert all(t.get(k) is None for t in off_run.trades for k in VPS_COLS)


def test_cap_zero_is_identity(bars, off_run):
    e = _run(bars, vp_stop_mode="node", vp_stop_cap_r=0.0)
    assert [tuple(t[k] for k in KEYS) for t in e.trades] == [tuple(t[k] for k in KEYS) for t in off_run.trades]


def test_node_run_uses_node_stops_and_1r_of_the_new_r(bars):
    e = _run(bars, vp_stop_mode="node")
    nodes = [t for t in e.trades if t["vp_stop_src"] == "node"]
    assert nodes
    for t in nodes:
        assert t["stop"] == t["vp_stop_px"] and t["r"] == pytest.approx(t["vp_r_node"]) and t["r"] >= 12.0
        assert t["tp"] == (t["entry"] - t["r"] if t["side"] == "short" else t["entry"] + t["r"])


def test_nearest_outer_edge_on_the_stop_side_only():
    sm = _sm()
    bars = spikes([(110.0, 1000.0), (125.0, 800.0), (90.0, 1000.0)])    # nodes above (stop side) and below
    prof, node = sm.vp_stop_node(100.0, "short", bars)
    ups = [n for n in prof.hvns() if n.upper_edge > 100.0]
    assert node == min(ups, key=lambda n: n.upper_edge - 100.0) and node.price < 120
    f = sm._vp_stop(100.0, "short", 20.0, bars)
    assert f["vp_stop_px"] == node.upper_edge + 3.0 and f["vp_r_node"] == node.upper_edge + 3.0 - 100.0
    # a long uses the LOWER edges below the line
    prof, nl = sm.vp_stop_node(100.0, "long", bars)
    assert nl.lower_edge < 100.0 and nl.price < 100.0


def test_cap_and_tighter_and_floor():
    bars = spikes([(110.0, 1000.0)])
    sm = _sm()
    _, node = sm.vp_stop_node(100.0, "short", bars)
    r_node = node.upper_edge + 3.0 - 100.0
    assert sm._vp_stop(100.0, "short", r_node / 1.9, bars)["vp_stop_src"] == "node"       # within 2x
    assert sm._vp_stop(100.0, "short", r_node / 2.1, bars)["vp_stop_src"] == "swing"      # beyond the cap
    t = _sm(vp_stop_only="tighter")
    assert t._vp_stop(100.0, "short", r_node / 1.5, bars)["vp_stop_src"] == "swing"       # wider: not taken
    assert t._vp_stop(100.0, "short", r_node * 1.5, bars)["vp_stop_src"] == "node"        # tighter: taken
    # floor at the fill: a node stop under 12 pt declines the entry
    small = spikes([(104.0, 1000.0)])
    sm2 = _sm(vp_stop_pts=0.0)
    _, n2 = sm2.vp_stop_node(100.0, "short", small)
    assert n2.upper_edge - 100.0 < 12.0
    res = sm2._vp_stop_apply({"stop": 120.0, "r": 20.0, "tp": 80.0, "stop_dt": None}, 100.0, "short", small)
    assert res is None and sm2.last_stop_reject == "below_floor_node"
    rec = _sm(mode="record", vp_stop_pts=0.0)
    res = rec._vp_stop_apply({"stop": 120.0, "r": 20.0, "tp": 80.0, "stop_dt": None}, 100.0, "short", small)
    assert res["stop"] == 120.0 and res["vp_stop_src"] == "node"                           # record keeps the swing


def test_node_taken_moves_stop_and_target():
    bars = spikes([(110.0, 1000.0)])
    sm = _sm()
    res = sm._vp_stop_apply({"stop": 120.0, "r": 20.0, "tp": 80.0, "stop_dt": None}, 100.0, "short", bars)
    assert res["vp_stop_src"] == "node" and res["stop"] == res["vp_stop_px"]
    assert res["tp"] == 100.0 - res["r"] and res["r"] == res["vp_r_node"]


def test_straddling_node_uses_its_outer_edge():
    sm = _sm()
    bars = spikes([(99.0, 600.0), (100.0, 1000.0), (101.0, 600.0)])        # one node around the line
    prof, node = sm.vp_stop_node(100.0, "short", bars)
    assert node.lower_edge < 100.0 < node.upper_edge
    f = sm._vp_stop(100.0, "short", 20.0, bars)
    assert f["vp_stop_px"] == node.upper_edge + 3.0


def test_no_node_is_none():
    sm = _sm()
    f = sm._vp_stop(100.0, "short", 20.0, spikes([(90.0, 1000.0)]))       # all volume below a short's line
    assert f["vp_stop_src"] == "none" and f["vp_stop_px"] is None and f["vp_r_swing"] == 20.0


# ----------------------------------------------------------------- v0.52.1 (ruling 3): floor fallback, target switch
def test_floor_branches_taken_fallback_reject():
    big, small = spikes([(110.0, 1000.0)]), spikes([(104.0, 1000.0)])
    plan = lambda: {"stop": 120.0, "r": 20.0, "tp": 80.0, "stop_dt": None}
    taken = _sm(vp_stop_floor="fallback")._vp_stop_apply(plan(), 100.0, "short", big)
    assert taken["vp_stop_src"] == "node" and taken["stop"] == taken["vp_stop_px"]
    fb = _sm(vp_stop_floor="fallback", vp_stop_pts=0.0)._vp_stop_apply(plan(), 100.0, "short", small)
    assert fb["vp_stop_src"] == "swing_floor" and fb["stop"] == 120.0 and fb["r"] == 20.0 and fb["tp"] == 80.0
    rj = _sm(vp_stop_pts=0.0)
    assert rj.vp_stop_floor == "reject" and rj._vp_stop_apply(plan(), 100.0, "short", small) is None


def test_stop_tp_swing_keeps_the_swing_target():
    bars = spikes([(110.0, 1000.0)])
    res = _sm(vp_stop_tp="swing")._vp_stop_apply({"stop": 120.0, "r": 20.0, "tp": 80.0, "stop_dt": None},
                                                  100.0, "short", bars)
    assert res["vp_stop_src"] == "node" and res["stop"] == res["vp_stop_px"] and res["tp"] == 80.0


def test_default_reject_equals_explicit_reject(bars):
    a = _run(bars, vp_stop_mode="node")
    b = _run(bars, vp_stop_mode="node", vp_stop_floor="reject", vp_stop_tp="node")
    assert [tuple(t[k] for k in KEYS) for t in a.trades] == [tuple(t[k] for k in KEYS) for t in b.trades]
    c = _run(bars, vp_stop_mode="node", vp_stop_floor="fallback")
    assert any(t["vp_stop_src"] == "swing_floor" for t in c.trades)
    for t in c.trades:
        if t["vp_stop_src"] == "swing_floor":
            assert t["r"] == t["vp_r_swing"] and t["vp_r_node"] < 12.0
