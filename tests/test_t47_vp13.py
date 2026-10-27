"""T47.VP13 (v0.51.0): strategy_mode vp_balance — the Asia balance fade (PREREG_E §E.2).

Checks: default identity (the anchor test pins the engine); S6 setup keys are not consulted; a D-shaped
developing profile places a short at VAH and a long at VAL with stops beyond the range and the opposite
edge as target; shape != D cancels; R under the floor suppresses that side; a bar touching both levels
fills nothing; frozen keeps the first levels; shift_frac moves the entries by 0.25 x VA width; the 1r
target; orders rest only while the engine is flat; the tick engine refuses the mode.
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
from src.state_machine import SweepStateMachine, VPB_COLS   # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"
T0 = datetime(2026, 3, 3, 20, 0)          # inside the Globex day that opened 2026-03-03 18:00


@dataclass
class B:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 100.0


def balanced(start=T0, low_tail=False):
    """30 narrow bars stepping 70 -> 130 (a flat base; with low_tail the first one reaches 50 on 1 lot),
    then 5 bars at 99-101 (the centre mass -> POC 100, shape D). The centre bars never reach VAH / VAL,
    and the machine evaluates only from the 35th bar on (vp_bal_min_bars 35 in _sm)."""
    out = [B(start + timedelta(minutes=i), 70 + 2 * i, 72 + 2 * i, 70 + 2 * i, 71 + 2 * i) for i in range(30)]
    if low_tail:
        out[0] = B(start, 71.0, 72.0, 50.0, 71.0, 1.0)
    out += [B(start + timedelta(minutes=30 + i), 100.0, 101.0, 99.0, 100.0, 150.0) for i in range(5)]
    return out


NB = 35
TN = T0 + timedelta(minutes=NB)


def _sm(**kw):
    base = dict(strategy_mode="vp_balance", vp_bal_min_bars=NB, min_r_pts=12.0)
    return SweepStateMachine(**{**base, **kw})


def feed(sm, bars, in_session=True):
    ev = []
    for b in bars:
        ev += sm.on_bar(b, in_session)
    return ev


def test_defaults_and_guards():
    sm = SweepStateMachine()
    assert sm.strategy_mode == "default" and sm.vp_bal_orders == "refresh" and sm.vp_bal_target == "edge"
    assert (sm.vp_bal_band, sm.vp_bal_min_bars, sm.vp_bal_stop_pts, sm.vp_bal_shift_frac) == (0.30, 120, 3.0, 0.0)
    with pytest.raises(AssertionError):
        SweepStateMachine(strategy_mode="vp_balance", vp_tp_mode="record", stop_mode="swing_entry")
    with pytest.raises(AssertionError):
        SweepStateMachine(vp_bal_target="poc")
    with pytest.raises(NotImplementedError):
        HybridTickEngine(in_session=lambda dt: True, strategy_mode="vp_balance")


def test_d_shape_places_both_orders():
    sm = _sm()
    bars = balanced()
    ev = feed(sm, bars)
    prof = sm.vpb_profile(bars)
    assert prof.shape(0.30) == "D"
    o = sm._vpb_orders
    s, l = o["short"], o["long"]
    assert s["line"] == prof.vah and l["line"] == prof.val
    assert s["stop"] == 133.0 and l["stop"] == 67.0
    assert s["r"] == 133.0 - prof.vah and l["r"] == prof.val - 67.0 and s["r"] >= 12 and l["r"] >= 12
    assert s["tp"] == prof.val and l["tp"] == prof.vah                 # edge target = the opposite edge
    assert s["vpb_rng_hi"] == 130.0 and s["vpb_rng_lo"] == 70.0 and s["vpb_n_bars"] == NB
    places = [e for e in ev if e["type"] == "vpb_place"]
    assert {e["side"] for e in places} == {"short", "long"}
    # fewer than vp_bal_min_bars -> nothing placed
    sm2 = _sm(vp_bal_min_bars=NB + 1)
    feed(sm2, bars)
    assert sm2._vpb_orders is None


def test_shape_not_d_cancels():
    sm = _sm()
    feed(sm, balanced())
    assert sm._vpb_orders is not None
    vah = sm._vpb_orders["short"]["line"]
    # heavy volume high in the range (below VAH, so no fill) -> POC high -> P shape -> cancel
    heavy = [B(TN + timedelta(minutes=i), 112.0, 113.0, 112.0, 112.5, 5000.0) for i in range(3)]
    assert 113.0 < vah
    ev = feed(sm, heavy)
    assert not any(e["type"] == "touch" for e in ev)
    assert sm._vpb_orders is None
    assert any(e["type"] == "vpb_cancel" and e["reason"] == "shape" for e in ev)


def test_floor_suppresses_one_side():
    # a thin extension of the range LOW (tiny volume) moves only the long stop away
    bars = balanced(low_tail=True)
    sm = _sm()
    feed(sm, bars)
    s, l = sm._vpb_orders["short"], sm._vpb_orders["long"]
    floor = (s["r"] + l["r"]) / 2                                  # between the two Rs
    assert s["r"] < floor < l["r"]
    sm2 = _sm(min_r_pts=floor)
    feed(sm2, bars)
    assert sm2._vpb_orders["short"] is None and sm2._vpb_orders["long"] is not None
    assert sm2.vpb_stats["floor_short"] >= 1


def test_both_sides_touched_no_fill_and_single_touch_fills():
    sm = _sm()
    feed(sm, balanced())
    o = sm._vpb_orders
    ev = sm.on_bar(B(TN, 100.0, o["short"]["line"], o["long"]["line"], 100.0), True)
    assert not any(e["type"] == "touch" for e in ev)
    assert any(e["type"] == "vpb_both_touch" for e in ev) and sm.vpb_stats["both_touch"] == 1
    o = sm._vpb_orders
    ev = sm.on_bar(B(TN + timedelta(minutes=1), 100.0, o["short"]["line"] + 0.25, 99.0, 100.0), True)
    t = [e for e in ev if e["type"] == "touch"]
    assert len(t) == 1 and t[0]["side"] == "short" and t[0]["line"] == o["short"]["line"]
    assert t[0]["breakout_dt"] is None and t[0]["vpb_orders_night"] >= 2 and t[0]["setup_dt"] <= TN
    assert sm._vpb_orders is None                                 # the long is cancelled on the fill


def test_frozen_keeps_first_levels_refresh_moves():
    shift_bars = [B(TN + timedelta(minutes=i), 100.0, 101.0, 99.0, 100.0, 400.0) for i in range(4)]
    rf, fz = _sm(), _sm(vp_bal_orders="frozen")
    feed(rf, balanced()); feed(fz, balanced())
    first = dict(fz._vpb_orders["short"])
    feed(rf, shift_bars); feed(fz, shift_bars)
    assert fz._vpb_orders["short"]["line"] == first["line"] and fz._vpb_orders["short"]["setup_dt"] == first["setup_dt"]
    assert rf._vpb_orders["short"]["line"] < first["line"]          # the VA narrows: refresh follows it
    assert rf.vpb_stats["placements"] > fz.vpb_stats["placements"]


def test_shift_frac_moves_entries_by_quarter_va_width():
    # floor lowered so the outward short (entry nearer its stop) is still placed
    base, out, inn = _sm(min_r_pts=1.0), _sm(vp_bal_shift_frac=0.25, min_r_pts=1.0), \
        _sm(vp_bal_shift_frac=-0.25, min_r_pts=1.0)
    for sm in (base, out, inn):
        feed(sm, balanced())
    b = base._vpb_orders
    w = b["short"]["vpb_vah"] - b["short"]["vpb_val"]
    d = round(0.25 * w / 0.25) * 0.25
    assert out._vpb_orders["short"]["line"] == b["short"]["line"] + d
    assert out._vpb_orders["long"]["line"] == b["long"]["line"] - d
    assert inn._vpb_orders["short"]["line"] == b["short"]["line"] - d
    assert out._vpb_orders["short"]["stop"] == b["short"]["stop"]          # stops unchanged
    assert out._vpb_orders["short"]["tp"] == b["short"]["tp"]              # target stays the opposite edge


def test_1r_target():
    sm = _sm(vp_bal_target="1r")
    feed(sm, balanced())
    s, l = sm._vpb_orders["short"], sm._vpb_orders["long"]
    assert s["tp"] == s["line"] - s["r"] and l["tp"] == l["line"] + l["r"]


def test_out_of_session_cancels_and_no_orders_before_min_bars():
    sm = _sm()
    feed(sm, balanced())
    ev = sm.on_bar(B(TN, 100, 101, 99, 100), False)
    assert sm._vpb_orders is None and any(e["type"] == "vpb_cancel" for e in ev)


def test_engine_trade_and_orders_only_while_flat():
    eng = PaperSimEngine(in_session=lambda dt: True, strategy_mode="vp_balance", vp_bal_min_bars=NB,
                         min_r_pts=12.0, same_bar_tp="defer")
    for b in balanced():
        eng.on_bar(b)
    o = eng.sm._vpb_orders["short"]
    eng.on_bar(B(TN, 100.0, o["line"] + 0.5, 100.0, o["line"]))                 # fill short at VAH
    assert eng.positions and eng.positions[0]["entry"] == o["line"] and eng.positions[0]["tp"] == o["tp"]
    assert all(eng.positions[0].get(k) is not None for k in VPB_COLS)
    eng.on_bar(B(TN + timedelta(minutes=1), o["line"], o["line"], o["line"] - 1, o["line"] - 0.5))
    assert eng.sm._vpb_orders is None                                       # in a position: no orders
    eng.on_bar(B(TN + timedelta(minutes=2), o["line"] - 1, o["line"] - 1, o["tp"], o["tp"] + 1))   # target
    assert not eng.positions and eng.trades[-1]["exit_kind"] == "TP"
    assert eng.trades[-1]["rr"] == pytest.approx((o["line"] - o["tp"]) / o["r"])
    assert eng.sm._vpb_orders is not None                                   # re-armed at the exit bar's close
    eng.on_bar(B(TN + timedelta(minutes=3), 100.0, 100.5, 99.5, 100.0))
    assert len(eng.trades) == 1


@pytest.fixture(scope="module")
def bars():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))[:40000]


def _asia(dt):
    return time(20, 0) <= dt.time()


def _run(bars, **kw):
    eng = PaperSimEngine(in_session=_asia, strategy_mode="vp_balance", min_r_pts=12.0, same_bar_tp="defer", **kw)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng


KEYS = ("fill_dt", "side", "entry", "stop", "tp", "r", "exit_dt", "exit_kind", "rr", "setup_dt") + VPB_COLS


def test_s6_keys_not_consulted(bars):
    a = _run(bars)
    b = _run(bars, fvg_filter=True, sweep_mode="reject_high", stop_mode="swing_entry", swing_stop_ticks=12,
             htf_c2_tf_min=60, htf_c2_filter=True, entry_mode="break_retest")
    assert len(a.trades) > 0
    assert [tuple(t[k] for k in KEYS) for t in a.trades] == [tuple(t[k] for k in KEYS) for t in b.trades]


def test_min_bars_huge_gives_zero_trades(bars):
    assert _run(bars, vp_bal_min_bars=100000).trades == []


# ----------------------------------------------------------------- v0.51.1 (PREREG_E §E.2 ruling 1)
def test_close_through_the_level_places_nothing_on_that_side():
    bars = balanced() + [B(TN, 100.0, 131.0, 99.0, 131.0, 0.001)]      # closes AT the range high (>= VAH)
    sm = _sm(vp_bal_min_bars=NB + 1, min_r_pts=1.0)                     # first evaluation = that bar; floor off
    feed(sm, bars)
    prof = sm.vpb_profile(bars)
    assert bars[-1].c >= prof.vah
    assert sm._vpb_orders["short"] is None and sm._vpb_orders["long"] is not None
    assert sm.vpb_stats["outside_short"] == 1


def test_resting_order_cancelled_when_value_moves_below_the_close():
    sm = _sm()
    feed(sm, balanced())
    ev = []
    for i in range(3):                                                  # volume builds at 107: VAH falls
        ev += sm.on_bar(B(TN + timedelta(minutes=i), 107, 107.5, 106.5, 107.5, 3000.0), True)
    assert any(e["type"] == "vpb_cancel" and e["reason"] == "outside" and e["side"] == "short" for e in ev)
    assert not any(e["type"] == "touch" and e["side"] == "short" for e in ev)


def test_inside_close_then_touch_fills_at_the_level():
    sm = _sm()
    feed(sm, balanced())
    o = sm._vpb_orders["short"]
    ev = sm.on_bar(B(TN, 100.0, o["line"] + 0.25, 99.0, 100.0), True)
    t = [e for e in ev if e["type"] == "touch"][0]
    assert t["line"] == o["line"] and t["vpb_gap_fill"] == 0 and t["vpb_gap_pts"] == 0.0 and t["r"] == o["r"]


def test_gap_through_open_fills_at_the_open_with_r_recomputed():
    for target in ("edge", "1r"):
        sm = _sm(vp_bal_target=target, min_r_pts=1.0)
        feed(sm, balanced())
        o = sm._vpb_orders["short"]
        op = o["line"] + 2.0
        ev = sm.on_bar(B(TN, op, op + 1.0, op - 1.0, op), True)
        t = [e for e in ev if e["type"] == "touch"][0]
        assert t["line"] == op and t["vpb_gap_fill"] == 1 and t["vpb_gap_pts"] == 2.0
        assert t["stop"] == o["stop"] and t["r"] == o["stop"] - op
        assert t["tp"] == (o["tp"] if target == "edge" else op - t["r"])


def test_gap_fill_below_the_floor_is_rejected():
    sm = _sm()                                                          # floor 12; short R at the level 14.25
    feed(sm, balanced())
    o = sm._vpb_orders["short"]
    op = o["stop"] - 5.0                                                # actual R 5 < 12
    ev = sm.on_bar(B(TN, op, op + 1.0, op - 1.0, op), True)
    assert not any(e["type"] == "touch" for e in ev)
    assert any(e["type"] == "vpb_reject_floor_gap" for e in ev) and sm.vpb_stats["reject_floor_gap"] == 1
