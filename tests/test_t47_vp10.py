"""T47.VP10 (v0.50.0): vp_tp_mode off | record | node — the target at a volume-profile level,
decided at the fill (PREREG_E §E.1).

  (i)   OFF is the default and changes nothing (the anchor test pins the engine; here: the
        trade list of an S6-like run is the same with the option absent / off).
  (ii)  record reproduces that run's trades exactly and fills the five vp_* fields.
  (iii) node picks the NEAREST candidate inside [min_r, max_r] x R, falls back to the default
        target outside the band, never targets a level on the stop side, and min_r = max_r = 1
        with a candidate exactly at 1R reproduces the 1R target.
  (iv)  the poc / prior candidate sets; no bar of the Globex day yet -> "none".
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
from src.state_machine import SweepStateMachine, VP_COLS, vp_vals   # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"
S6 = dict(tick=0.25, sweep_mode="reject_high", entry_mode="break_retest", fvg_filter=True,
          fvg_side_mode="any", fvg_mode="close_in", stop_mode="swing_entry", swing_stop_ticks=12,
          min_r_pts=12.0, same_bar_tp="defer")


@dataclass
class B:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0


def overnight(dt) -> bool:
    return not (time(9, 30) <= dt.time() < time(16, 0))


def _run(bars, **kw):
    eng = PaperSimEngine(in_session=overnight, **{**S6, **kw})
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng


BASE_KEYS = ("fill_dt", "side", "entry", "stop", "tp", "r", "exit_px", "outcome", "exit_kind", "rr",
             "exit_dt", "bars_held", "setup_dt", "breakout_dt", "stop_dt")


@pytest.fixture(scope="module")
def bars():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))[:30000]


@pytest.fixture(scope="module")
def off_run(bars):
    return _run(bars)


# ----------------------------------------------------------------- (i) defaults
def test_defaults_off_and_guards():
    sm = SweepStateMachine()
    assert sm.vp_tp_mode == "off" and sm.vp_tp_cands == "all"
    assert (sm.vp_tp_min_r, sm.vp_tp_max_r) == (0.7, 2.0)
    for bad in (dict(vp_tp_mode="on"), dict(vp_tp_cands="vwap"), dict(vp_tp_min_r=2.0, vp_tp_max_r=1.0)):
        with pytest.raises(AssertionError):
            SweepStateMachine(stop_mode="swing_entry", **bad)
    # a stop fixed at the BREAK (break_retest + extreme) sets the target there, not at the fill
    with pytest.raises(AssertionError):
        SweepStateMachine(stop_mode="extreme", entry_mode="break_retest", vp_tp_mode="record")
    SweepStateMachine(stop_mode="wick", entry_mode="sweep_close", vp_tp_mode="node")   # fill-time path: ok
    # the tick engine forwards the keys to the machine (RULE 2) instead of raising
    HybridTickEngine(in_session=overnight, stop_mode="swing_entry", vp_tp_mode="record",
                     vp_tp_min_r=0.7, vp_tp_max_r=2.0, vp_tp_cands="all")


def test_off_explicit_equals_absent(bars, off_run):
    e = _run(bars, vp_tp_mode="off")
    assert [tuple(t[k] for k in BASE_KEYS) for t in e.trades] == \
           [tuple(t[k] for k in BASE_KEYS) for t in off_run.trades]
    assert all(t.get(k) is None for t in e.trades for k in VP_COLS)


# ----------------------------------------------------------------- (ii) record identity
def test_record_reproduces_trades_and_fills_columns(bars, off_run):
    rec = _run(bars, vp_tp_mode="record")
    assert len(off_run.trades) > 50
    assert [tuple(t[k] for k in BASE_KEYS) for t in rec.trades] == \
           [tuple(t[k] for k in BASE_KEYS) for t in off_run.trades]
    srcs = {t["vp_tp_src"] for t in rec.trades}
    assert srcs <= {"node", "1R", "none"} and "node" in srcs and "1R" in srcs
    for t in rec.trades:
        assert t["vp_n_cand"] is not None and t["vp_tp_px"] is not None
        line, r = t["entry"], t["r"]
        if t["vp_tp_src"] == "node":
            d = abs(t["vp_tp_px"] - line)
            assert 0.7 * r - 1e-9 <= d <= 2.0 * r + 1e-9
            assert (t["vp_tp_px"] < line) if t["side"] == "short" else (t["vp_tp_px"] > line)
            assert t["vp_tp_r"] == pytest.approx(d / r)
            assert t["vp_cand_r"] <= t["vp_tp_r"] + 1e-12
        else:
            assert t["vp_tp_px"] == t["tp"]
        if t["vp_tp_src"] == "none":
            assert t["vp_n_cand"] == 0 and t["vp_cand_r"] is None
        assert len(vp_vals(t, VP_COLS)) == len(VP_COLS)


def test_node_books_the_node_target(bars):
    e = _run(bars, vp_tp_mode="node")
    nodes = [t for t in e.trades if t["vp_tp_src"] == "node"]
    assert nodes
    for t in nodes:
        assert t["tp"] == t["vp_tp_px"]
        if t["outcome"] == "win":
            assert t["rr"] == pytest.approx(t["vp_tp_r"]) and t["exit_px"] == t["tp"]
    for t in e.trades:
        if t["vp_tp_src"] != "node":
            assert t["tp"] == (t["entry"] - t["r"] if t["side"] == "short" else t["entry"] + t["r"])


def test_node_band_1_1_is_the_1r_target(bars, off_run):
    e = _run(bars, vp_tp_mode="node", vp_tp_min_r=1.0, vp_tp_max_r=1.0)
    assert [tuple(t[k] for k in BASE_KEYS) for t in e.trades] == \
           [tuple(t[k] for k in BASE_KEYS) for t in off_run.trades]


# ----------------------------------------------------------------- (iii) selection on synthetic bars
T_DAY = datetime(2026, 3, 3, 18, 0)          # a Tuesday-evening Globex open


def _spikes(spec, start=T_DAY, filler=(100.0, 1.0)):
    """One single-tick bar per (price, volume); a low-volume filler bar first so the day is not empty."""
    out = [B(start, filler[0], filler[0], filler[0], filler[0], filler[1])]
    for i, (px, vol) in enumerate(spec, 1):
        out.append(B(start + timedelta(minutes=i), px, px, px, px, vol))
    return out


def _sm(**kw):
    return SweepStateMachine(stop_mode="swing_entry", vp_tp_mode=kw.pop("mode", "node"), **kw)


def test_node_takes_nearest_in_band_candidate():
    sm = _sm()
    bars = _spikes([(91.0, 1000.0), (80.0, 600.0)])     # POC 91 (0.9R), a second node near 80
    prof, cands = sm.vp_candidates(100.0, "short", bars)
    assert prof.poc == 91.0 and all(p < 100.0 for p in cands)
    out = sm._vp_target(100.0, 10.0, "short", bars)
    inband = [p for p in cands if 7.0 <= 100.0 - p <= 20.0]
    assert out["vp_tp_src"] == "node" and out["tp"] == inband[0] == min(inband, key=lambda p: 100.0 - p)
    assert out["vp_tp_r"] == pytest.approx((100.0 - out["tp"]) / 10.0)
    assert out["vp_cand_r"] == pytest.approx((100.0 - cands[0]) / 10.0)
    assert out["vp_n_cand"] == len(cands)


def test_outside_band_falls_back_to_1r():
    sm = _sm()
    bars = _spikes([(70.0, 1000.0)])                      # every candidate ~2.8-3R away
    out = sm._vp_target(100.0, 10.0, "short", bars)
    assert out["vp_tp_src"] == "1R" and out["tp"] == 90.0 and out["vp_tp_px"] == 90.0
    assert out["vp_cand_r"] > 2.0 and out["vp_tp_r"] == pytest.approx(1.0)
    close = sm._vp_target(100.0, 10.0, "short", _spikes([(97.0, 1000.0)]))   # 0.3R: too close
    assert close["vp_tp_src"] == "1R" and close["tp"] == 90.0 and close["vp_cand_r"] < 0.7


def test_stop_side_level_is_never_a_target():
    sm = _sm()
    bars = _spikes([(108.0, 1000.0)], filler=(108.0, 1.0))   # all volume ABOVE a short's line
    out = sm._vp_target(100.0, 10.0, "short", bars)
    assert out["vp_tp_src"] == "none" and out["vp_n_cand"] == 0 and out["tp"] == 90.0
    lng = sm._vp_target(100.0, 10.0, "long", _spikes([(92.0, 1000.0)], filler=(92.0, 1.0)))
    assert lng["vp_tp_src"] == "none" and lng["tp"] == 110.0     # below a long's line


def test_long_mirror_uses_lower_edges():
    sm = _sm()
    bars = _spikes([(109.0, 1000.0)], filler=(100.0, 1.0))
    prof, cands = sm.vp_candidates(100.0, "long", bars)
    assert set(cands) == {p for p in [prof.poc] + [n.lower_edge for n in prof.hvns()] if p > 100.0}
    out = sm._vp_target(100.0, 10.0, "long", bars)
    assert out["vp_tp_src"] == "node"
    assert out["tp"] == min(p for p in cands if 7.0 <= p - 100.0 <= 20.0) and out["tp"] > 100.0


def test_band_1_1_with_candidate_exactly_at_1r():
    sm = _sm(vp_tp_min_r=1.0, vp_tp_max_r=1.0)
    bars = _spikes([(90.0, 1000.0)])
    _, cands = sm.vp_candidates(100.0, "short", bars)
    assert 90.0 in cands
    out = sm._vp_target(100.0, 10.0, "short", bars)
    assert out["vp_tp_src"] == "node" and out["tp"] == 90.0 == sm._tp(100.0, 10.0, "short")


def test_record_keeps_default_tp_but_records_the_node():
    sm = _sm(mode="record")
    out = sm._vp_target(100.0, 10.0, "short", _spikes([(91.0, 1000.0)]))
    assert out["tp"] == 90.0 and out["vp_tp_src"] == "node" and out["vp_tp_px"] != 90.0


def test_entry_stop_carries_the_vp_fields_only_at_the_fill():
    sm = _sm(swing_stop_ticks=12)
    bars = _spikes([(91.0, 1000.0)])
    # a swing high at 104 left of the entry: stop 107, R 7 for a short at 100
    bars += [B(bars[-1].dt + timedelta(minutes=1), 101, 101, 101, 101, 1.0),
             B(bars[-1].dt + timedelta(minutes=2), 104, 104, 104, 104, 1.0),
             B(bars[-1].dt + timedelta(minutes=3), 102, 102, 102, 102, 1.0)]
    res = sm.entry_stop({"side": "short", "line": 100.0}, bars)
    assert res["stop"] == 107.0 and res["r"] == 7.0 and "vp_tp_src" in res
    prov = sm.entry_stop({"side": "short", "line": 100.0}, bars, vp=False)
    assert "vp_tp_src" not in prov and prov["tp"] == 93.0


# ----------------------------------------------------------------- (iv) candidate sets / day boundary
def test_poc_mode_only_the_poc():
    sm = _sm(vp_tp_cands="poc")
    bars = _spikes([(91.0, 1000.0), (80.0, 600.0)])
    prof, cands = sm.vp_candidates(100.0, "short", bars)
    assert cands == [prof.poc] == [91.0]


def test_prior_mode_uses_prior_rth_value_levels():
    sm = _sm(vp_tp_cands="prior")
    rth0 = datetime(2026, 3, 3, 9, 30)
    rth = [B(rth0 + timedelta(minutes=i), 0, 95.0 - (i % 5), 85.0 - (i % 5), 90.0, 100.0 + (i == 200) * 5000)
           for i in range(390)]
    eve = _spikes([(99.0, 10.0)])                          # the Globex day after it
    bars = rth + eve
    pr = sm.vp_profile(rth, 0.25)
    exp = sorted({p for p in (pr.vah, pr.poc, pr.val) if p < 100.0}, key=lambda p: 100.0 - p)
    _, cands = sm.vp_candidates(100.0, "short", bars)
    assert cands == exp and len(cands) >= 1
    # the buffer starts after that session's 09:30 -> the slice is incomplete -> no candidates
    _, none = sm.vp_candidates(100.0, "short", rth[10:] + eve)
    assert none == []
    assert sm._vp_target(100.0, 10.0, "short", rth[10:] + eve)["vp_tp_src"] == "none"


def test_no_bar_of_the_globex_day_yet_is_none():
    sm = _sm()
    bars = [B(datetime(2026, 3, 3, 16, 56) + timedelta(minutes=i), 91, 91, 91, 91, 1000.0) for i in range(4)]
    assert bars[-1].dt == datetime(2026, 3, 3, 16, 59)
    assert sm.vp_dev_bars(bars) == []                    # entry candle at 18:00 opens a new day
    out = sm._vp_target(100.0, 10.0, "short", bars)
    assert out["vp_tp_src"] == "none" and out["tp"] == 90.0
