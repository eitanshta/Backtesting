"""T47.VP-F (v0.55.0): vp_bal_stop_after_loss — the E.2 balance-fade family with "stop after the k-th losing exit of
the Globex day" (PREREG_F §F.4). k = 0 is the E.2 family unchanged; a loss caps the night at k = 1; k = 2 allows one
more; the next Globex day resets the counter."""
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from scripts.signal_scanner import load_bars          # noqa: E402
from src.sim_engine import PaperSimEngine               # noqa: E402
from src.state_machine import SweepStateMachine         # noqa: E402
from test_t47_vp13 import B, balanced, NB, TN, T0      # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"


def eng(k):
    return PaperSimEngine(in_session=lambda dt: True, strategy_mode="vp_balance", vp_bal_min_bars=NB,
                          min_r_pts=12.0, same_bar_tp="defer", vp_bal_stop_after_loss=k)


def run_loss(e):
    """balanced profile -> short fill at VAH -> stopped out on the next bar; returns the bars fed after the loss."""
    for b in balanced():
        e.on_bar(b)
    o = e.sm._vpb_orders["short"]
    e.on_bar(B(TN, 100.0, o["line"] + 0.5, 100.0, o["line"]))                      # fill
    e.on_bar(B(TN + timedelta(minutes=1), o["line"], o["stop"] + 1, o["line"] - 1, o["stop"]))   # stop
    assert e.trades and e.trades[-1]["exit_kind"] == "SL" and e.trades[-1]["vpb_losses_day"] == 0
    return o


def test_default_is_zero_and_guard():
    assert SweepStateMachine().vp_bal_stop_after_loss == 0
    with pytest.raises(AssertionError):
        SweepStateMachine(vp_bal_stop_after_loss=-1)


def test_k1_no_order_after_the_first_loss_until_the_next_day():
    e = eng(1)
    run_loss(e)
    assert e.sm._vpb_orders is None and e.sm.vpb_stats["loss_cap_bars"] >= 1
    for i in range(2, 6):
        e.on_bar(B(TN + timedelta(minutes=i), 100, 101, 99, 100))
        assert e.sm._vpb_orders is None
    # the next Globex day: the counter starts again (orders return once the new day's profile qualifies)
    nxt = [B(datetime(2026, 3, 4, 20, 0) + timedelta(minutes=i), b.o, b.h, b.l, b.c, b.v)
           for i, b in enumerate(balanced(start=datetime(2026, 3, 4, 20, 0)))]
    for b in nxt:
        e.on_bar(b)
    assert e.sm._vpb_orders is not None


def test_k2_allows_one_more_loss():
    e = eng(2)
    run_loss(e)
    assert e.sm._vpb_losses[e.sm._vpb_night] == 1 and e.sm.vpb_stats["loss_cap_bars"] == 0
    assert e.sm._vpb_orders is not None or e.sm.vpb_stats["bars_eval"] > 0      # still evaluated / placing
    e.sm._vpb_losses[e.sm._vpb_night] = 2                                        # a second loss that day
    e.on_bar(B(TN + timedelta(minutes=2), 100, 101, 99, 100))
    assert e.sm._vpb_orders is None and e.sm.vpb_stats["loss_cap_bars"] == 1


def test_winning_exit_does_not_count():
    sm = SweepStateMachine(strategy_mode="vp_balance", vp_bal_stop_after_loss=1)
    sm.vpb_note_exit(datetime(2026, 3, 3, 21, 0), 1.0)
    sm.vpb_note_exit(datetime(2026, 3, 3, 21, 30), 0.0)
    assert sm._vpb_losses == {}
    sm.vpb_note_exit(datetime(2026, 3, 3, 21, 45), -0.2)                         # a negative flatten counts
    assert sum(sm._vpb_losses.values()) == 1


@pytest.fixture(scope="module")
def bars():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))[:40000]


def _run(bars, **kw):
    e = PaperSimEngine(in_session=lambda dt: dt.time() >= time(20, 0), strategy_mode="vp_balance",
                       min_r_pts=12.0, same_bar_tp="defer", **kw)
    for b in bars:
        e.on_bar(b)
    e.finalize()
    return e


KEYS = ("fill_dt", "side", "entry", "stop", "tp", "r", "exit_dt", "exit_kind", "rr", "setup_dt")


def test_k0_is_the_e2_family_and_k1_only_removes(bars):
    a, b = _run(bars), _run(bars, vp_bal_stop_after_loss=0)
    key = lambda E: [tuple(t[k] for k in KEYS) for t in E.trades]
    assert len(a.trades) > 0 and key(a) == key(b)
    c = _run(bars, vp_bal_stop_after_loss=1)
    assert len(c.trades) < len(a.trades)
    from src.volume_profile import globex_day_start
    first_loss = {}
    for t in sorted(c.trades, key=lambda t: t["exit_dt"]):
        d = globex_day_start(t["fill_dt"])
        if t["rr"] < 0 and d not in first_loss:
            first_loss[d] = t["exit_dt"]
    assert first_loss
    for t in c.trades:          # no fill after the day's first losing exit
        d = globex_day_start(t["fill_dt"])
        assert d not in first_loss or t["fill_dt"] <= first_loss[d]
