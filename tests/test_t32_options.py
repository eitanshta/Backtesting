"""T32 (v0.43.0) options: vol-relative floor / target / wick, A3 level sweep, K1-5m candles."""
from datetime import datetime, timedelta
from types import SimpleNamespace

from src.state_machine import SweepStateMachine


def B(dt, o, h, l, c):
    return SimpleNamespace(dt=dt, o=o, h=h, l=l, c=c)


def test_vol_floor_is_max_of_abs_and_relative():
    v = {"x": 10.0}
    sm = SweepStateMachine(min_r_pts=12.0, min_r_vol_mult=2.1, vol_fn=lambda: v["x"])
    assert sm._floor() == 21.0
    v["x"] = 5.0
    assert sm._floor() == 12.0           # absolute floor wins in low vol
    v["x"] = 0.0
    assert sm._floor() == 12.0           # vol unavailable -> the absolute floor
    assert SweepStateMachine(min_r_pts=12.0)._floor() == 12.0


def test_vol_target_distance_and_fallback():
    v = {"x": 8.92}
    sm = SweepStateMachine(tp_vol_mult=2.0, vol_fn=lambda: v["x"])
    assert sm._tp(100.0, 12.0, "short") == 100.0 - 17.75     # 17.84 rounded to the tick
    assert sm._tp(100.0, 12.0, "long") == 100.0 + 17.75
    v["x"] = 0.0
    assert sm._tp(100.0, 12.0, "long") == 112.0              # fallback: 1R


def test_level_sweep_short_and_long():
    sm = SweepStateMachine(sweep_ref="session_level")
    sm._day["prev"] = (110.0, 90.0)
    prev = B(datetime(2022, 1, 3, 3, 0), 105, 108, 104, 107)
    assert sm._level_sweep(prev, B(prev.dt, 107, 111, 106, 109)) == "short"
    assert sm._level_sweep(prev, B(prev.dt, 107, 109, 106, 108)) is None      # did not raid
    assert sm._level_sweep(prev, B(prev.dt, 107, 111, 106, 110.5)) is None    # closed above
    prev2 = B(prev.dt, 95, 96, 91, 92)
    assert sm._level_sweep(prev2, B(prev.dt, 92, 93, 89, 91)) == "long"
    only = SweepStateMachine(sweep_ref="session_only")
    only._day["prev"] = (110.0, 90.0)
    assert only._level_sweep(prev, B(prev.dt, 107, 111, 106, 109)) is None    # pd not in the pool


def test_session_levels_complete_at_window_end():
    sm = SweepStateMachine(sweep_ref="session_only")
    t = datetime(2022, 1, 3, 2, 0)
    for i in range(3):
        sm._sess_update(B(t + timedelta(minutes=i), 100, 101 + i, 99 - i, 100))
    assert sm.key_levels() == []                                              # London still forming
    sm._sess_update(B(datetime(2022, 1, 3, 9, 30), 100, 100, 100, 100))      # first NY bar
    assert ("london", 103, 97) in sm.key_levels()


def test_ltf_candles_aggregate_and_complete():
    sm = SweepStateMachine(strategy_mode="iccisd", htf_c2_tf_min=60, iccisd_ltf_min=5)
    t = datetime(2022, 1, 3, 10, 0)
    done = [sm._ltf_update(B(t + timedelta(minutes=i), 100 + i, 101 + i, 99 + i, 100.5 + i)) for i in range(5)]
    assert done[:4] == [None] * 4
    c = done[4]
    assert (c.dt, c.o, c.h, c.l, c.c) == (t, 100, 105, 99, 104.5)
    # a bucket missing its last minute completes when the next bucket starts
    sm._ltf_update(B(t + timedelta(minutes=5), 1, 2, 0, 1))
    c2 = sm._ltf_update(B(t + timedelta(minutes=10), 1, 2, 0, 1))
    assert c2 is not None and c2.dt == t + timedelta(minutes=5)
