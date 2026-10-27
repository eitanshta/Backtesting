"""T47.VP12-E (v0.53.0): strategy_mode vp_level — first tap of a prior value level, the level as the entry
(PREREG_E §E.4). Synthetic: a prior overnight (VA ~[86,114]) and a prior RTH (VA ~[93,107]) built from flat bars,
then an evening session trading 99-101 (no level touched) with the Asia window 20:00-00:00.
"""
import sys
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.hybrid_engine import HybridTickEngine         # noqa: E402
from src.sim_engine import PaperSimEngine               # noqa: E402
from src.state_machine import SweepStateMachine, VPL_COLS   # noqa: E402


@dataclass
class B:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 100.0


ON0 = datetime(2026, 3, 2, 18, 0)          # prior overnight 03-02 18:00 -> 03-03 09:29
RTH0 = datetime(2026, 3, 3, 9, 30)         # prior RTH 03-03 09:30 -> 15:59
EVE0 = datetime(2026, 3, 3, 18, 0)         # the Globex day being traded
W0 = datetime(2026, 3, 3, 20, 0)


def asia(dt):
    return dt.time() >= time(20, 0)


def history():
    on = [B(ON0 + timedelta(minutes=i), 100, 120, 80, 100) for i in range(120)]
    rth = [B(RTH0 + timedelta(minutes=i), 100, 110, 90, 100) for i in range(390)]
    eve = [B(EVE0 + timedelta(minutes=i), 100, 101, 99, 100) for i in range(120)]      # 18:00 -> 19:59
    return on + rth + eve


def _sm(**kw):
    return SweepStateMachine(strategy_mode="vp_level", **kw)


def feed(sm, bars, sess=asia):
    ev = []
    for b in bars:
        ev += sm.on_bar(b, sess(b.dt))
    return ev


def first_window_bar(i=0, **kw):
    return B(W0 + timedelta(minutes=i), 100, 101, 99, 100, **kw)


def levels(sm):
    return {(lv["profile"], lv["kind"]): lv for lv in sm._vpl_levels}


def test_defaults_guards_and_hybrid_refuses():
    sm = SweepStateMachine()
    assert sm.vp_lvl_profiles == ["prior_rth", "prior_on"] and sm.vp_lvl_stop_pts == 12.0
    assert (sm.vp_lvl_stop_mode, sm.vp_lvl_target, sm.vp_lvl_add_poc, sm.vp_lvl_first_only) == ("fixed", "1r", False, True)
    with pytest.raises(AssertionError):
        SweepStateMachine(strategy_mode="vp_level", vp_stop_mode="record", stop_mode="swing_entry")
    with pytest.raises(AssertionError):
        SweepStateMachine(vp_lvl_profiles="prior_week")
    with pytest.raises(NotImplementedError):
        HybridTickEngine(in_session=asia, strategy_mode="vp_level")


def test_orders_at_nearest_untouched_levels_inside():
    sm = _sm()
    ev = feed(sm, history() + [first_window_bar()])
    L = levels(sm)
    assert {k for k in L} == {("rth", "vah"), ("rth", "val"), ("on", "vah"), ("on", "val")}
    assert L[("rth", "vah")]["price"] < L[("on", "vah")]["price"] and L[("rth", "val")]["price"] > L[("on", "val")]["price"]
    o = sm._vpl_orders
    assert o["short"]["line"] == L[("rth", "vah")]["price"] > 100 and o["long"]["line"] == L[("rth", "val")]["price"] < 100
    assert o["short"]["r"] == 12.0 and o["short"]["vpl_profile"] == "rth" and o["short"]["vpl_kind"] == "vah"
    assert any(e["type"] == "vpl_levels" and e["touched_before"] == 0 for e in ev)


def test_touched_level_never_replaces_and_fill_at_level():
    sm = _sm()
    feed(sm, history() + [first_window_bar()])
    L = levels(sm)
    vah = L[("rth", "vah")]["price"]
    ev = sm.on_bar(B(W0 + timedelta(minutes=1), 100, vah + 0.25, 99.5, 100), True)
    t = [e for e in ev if e["type"] == "touch"]
    assert len(t) == 1 and t[0]["line"] == vah and t[0]["vpl_gap_fill"] == 0 and t[0]["stop"] == vah + 12.0
    assert t[0]["tp"] == vah - 12.0 and t[0]["vpl_fill_idx_day"] == 1
    sm.on_bar(B(W0 + timedelta(minutes=2), 100, 100.5, 99.5, 100), True)
    assert sm._vpl_orders["short"]["line"] == L[("on", "vah")]["price"]          # the touched RTH VAH is dead


def test_both_touch_kills_both():
    sm = _sm()
    feed(sm, history() + [first_window_bar()])
    L = levels(sm)
    ev = sm.on_bar(B(W0 + timedelta(minutes=1), 100, L[("rth", "vah")]["price"], L[("rth", "val")]["price"], 100), True)
    assert not any(e["type"] == "touch" for e in ev) and any(e["type"] == "vpl_both_touch" for e in ev)
    sm.on_bar(B(W0 + timedelta(minutes=2), 100, 100.5, 99.5, 100), True)
    assert sm._vpl_orders["short"]["line"] == L[("on", "vah")]["price"]
    assert sm._vpl_orders["long"]["line"] == L[("on", "val")]["price"]


def test_gap_through_fills_at_the_open():
    sm = _sm()
    feed(sm, history() + [first_window_bar()])
    vah = levels(sm)[("rth", "vah")]["price"]
    op = vah + 2.0
    ev = sm.on_bar(B(W0 + timedelta(minutes=1), op, op + 1, op - 0.5, op), True)
    t = [e for e in ev if e["type"] == "touch"][0]
    assert t["line"] == op and t["vpl_gap_fill"] == 1 and t["vpl_gap_pts"] == 2.0
    assert t["stop"] == op + 12.0 and t["tp"] == op - 12.0 and t["r"] == 12.0


def test_va_half_stop_and_poc_target():
    sm = _sm(vp_lvl_stop_mode="va_half")
    feed(sm, history() + [first_window_bar()])
    L = levels(sm)
    w = L[("rth", "vah")]["va_width"]
    assert sm._vpl_orders["short"]["r"] == max(12.0, 0.5 * w)
    t = _sm(vp_lvl_target="poc")
    feed(t, history() + [first_window_bar()])
    vah, poc = levels(t)[("rth", "vah")]["price"], levels(t)[("rth", "vah")]["poc"]
    ev = t.on_bar(B(W0 + timedelta(minutes=1), 100, vah + 0.25, 99.5, 100), True)
    tch = [e for e in ev if e["type"] == "touch"][0]
    assert poc < vah and tch["tp"] == poc                                         # rotation to the POC
    p = _sm(vp_lvl_add_poc=True, vp_lvl_target="poc", vp_lvl_profiles="prior_rth")
    feed(p, history()[:-120] + [B(EVE0 + timedelta(minutes=i), 95, 96, 94, 95) for i in range(120)]
         + [B(W0, 95, 96, 94, 95)])
    o = p._vpl_orders["short"]
    assert o["vpl_kind"] == "poc" and o["line"] == levels(p)[("rth", "poc")]["price"]
    ev = p.on_bar(B(W0 + timedelta(minutes=1), 95, o["line"] + 0.25, 94.5, 95), True)
    tch = [e for e in ev if e["type"] == "touch"][0]
    assert tch["tp"] == tch["line"] - 12.0                                         # POC not beyond itself -> 1R


def test_shift_moves_order_levels():
    base, out, inn = _sm(), _sm(vp_lvl_shift_frac=0.25), _sm(vp_lvl_shift_frac=-0.25)
    for sm in (base, out, inn):
        feed(sm, history() + [first_window_bar()])
    lb = levels(base)[("rth", "vah")]
    d = round(0.25 * lb["va_width"] / 0.25) * 0.25
    assert levels(out)[("rth", "vah")]["price"] == lb["price"] + d
    assert levels(out)[("rth", "val")]["price"] == levels(base)[("rth", "val")]["price"] - d
    assert levels(inn)[("rth", "vah")]["price"] == lb["price"] - d


def test_close_outside_places_nothing_on_that_level():
    sm = _sm(vp_lvl_first_only=False)
    vah = None
    feed(sm, history() + [first_window_bar()])
    vah = levels(sm)[("rth", "vah")]["price"]
    sm.on_bar(B(W0 + timedelta(minutes=1), 100, 100.5, 99.5, 100), True)
    sm._vpl_orders = None                                                          # flat, nothing resting
    sm.on_bar(B(W0 + timedelta(minutes=2), vah + 1, vah + 1.5, vah + 0.5, vah + 1), True)
    assert sm._vpl_orders["short"]["line"] == levels(sm)[("on", "vah")]["price"]  # RTH VAH below the close


def test_ny_orders_only_from_ten():
    ny = lambda dt: time(9, 30) <= dt.time() < time(16, 0)
    sm = _sm()
    on = [B(datetime(2026, 3, 3, 18, 0) + timedelta(minutes=i), 100, 120, 80, 100) for i in range(120)]
    rth_prev = [B(datetime(2026, 3, 3, 9, 30) + timedelta(minutes=i), 100, 110, 90, 100) for i in range(390)]
    on2 = [B(datetime(2026, 3, 3, 20, 0) + timedelta(minutes=i), 100, 101, 99, 100) for i in range(13 * 60 + 30)]
    day = [B(datetime(2026, 3, 4, 9, 30) + timedelta(minutes=i), 100, 100.5, 99.5, 100) for i in range(40)]
    ev = feed(sm, rth_prev + on + on2 + day, ny)
    places = [e for e in ev if e["type"] == "vpl_place"]
    assert places and min(e["dt"] for e in places) == datetime(2026, 3, 4, 9, 59)
    assert any(lv["profile"] == "on" for lv in sm._vpl_levels)


def test_empty_profiles_no_levels():
    sm = _sm(vp_lvl_profiles="")
    feed(sm, history() + [first_window_bar()])
    assert sm._vpl_levels == [] and sm._vpl_orders is None


def test_engine_trade_record():
    eng = PaperSimEngine(in_session=asia, strategy_mode="vp_level", same_bar_tp="defer", min_r_pts=12.0)
    for b in history() + [first_window_bar()]:
        eng.on_bar(b)
    vah = eng.sm._vpl_orders["short"]["line"]
    eng.on_bar(B(W0 + timedelta(minutes=1), 100, vah + 0.25, 99.5, vah))
    assert eng.positions and eng.positions[0]["entry"] == vah
    assert all(eng.positions[0].get(k) is not None for k in VPL_COLS)
    eng.on_bar(B(W0 + timedelta(minutes=2), vah, vah, vah - 13, vah - 12.5))         # target
    assert eng.trades and eng.trades[-1]["exit_kind"] == "TP"
