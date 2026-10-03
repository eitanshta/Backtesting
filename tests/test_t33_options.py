"""T33 (v0.44.0) options: side_mode, setup_wick_windows, key_level_filter (A3o), vol_measure."""
from datetime import datetime, timedelta
from types import SimpleNamespace

from src.state_machine import SweepStateMachine


def B(dt, o, h, l, c):
    return SimpleNamespace(dt=dt, o=o, h=h, l=l, c=c)


def test_defaults_are_off():
    sm = SweepStateMachine()
    assert sm.side_mode == "both" and sm._wick_wins == [] and sm.key_level_filter == "off"
    assert sm.vol_measure == "vol24"


def test_wick_windows_scope():
    sm = SweepStateMachine(setup_wick_max_pts=3.0, setup_wick_windows=[["02:00", "09:30"]])
    assert sm._wick_applies(datetime(2022, 1, 3, 2, 0))
    assert sm._wick_applies(datetime(2022, 1, 3, 9, 29))
    assert not sm._wick_applies(datetime(2022, 1, 3, 9, 30))
    assert not sm._wick_applies(datetime(2022, 1, 3, 21, 0))
    assert SweepStateMachine()._wick_applies(datetime(2022, 1, 3, 21, 0))


def test_key_level_htf_and_bar():
    sm = SweepStateMachine(key_level_filter="htf")
    assert sm._key_level_ok(B(datetime(2022, 1, 3, 3, 5), 1, 2, 0, 1), "short")   # empty pool stands down
    sm._day["prev"] = (110.0, 90.0)
    sm._kl_hour.update(start=datetime(2022, 1, 3, 3, 0), h=111.0, l=100.0)
    bar = B(datetime(2022, 1, 3, 3, 5), 108, 109, 107, 108)        # the hour raided 110, setup closes below
    assert sm._key_level_ok(bar, "short")
    assert not sm._key_level_ok(B(bar.dt, 108, 109, 107, 110.5), "short")   # closed above the level
    assert not sm._key_level_ok(bar, "long")                       # the hour never went under 90
    smb = SweepStateMachine(key_level_filter="bar")
    smb._day["prev"] = (110.0, 90.0)
    smb._kl_hour.update(start=bar.dt, h=111.0, l=100.0)
    assert not smb._key_level_ok(bar, "short")                     # the setup bar itself did not raid
    assert smb._key_level_ok(B(bar.dt, 108, 110.5, 107, 109), "short")


def test_vol_measures():
    sm = SweepStateMachine(vol_measure="tr120", tp_vol_mult=1.0)
    t = datetime(2022, 1, 3, 2, 0)
    for i in range(119):
        sm._tr120.append(4.0)
    assert sm._vol() == 0.0                                      # not ready
    sm._tr120.append(4.0)
    assert sm._vol() == 4.0
    assert sm._tp(100.0, 12.0, "long") == 104.0
    pd = SweepStateMachine(vol_measure="pdr", min_r_pts=12.0, min_r_vol_mult=0.1)
    assert pd._vol() == 0.0 and pd._floor() == 12.0
    pd._day["prev"] = (300.0, 100.0)
    assert pd._vol() == 200.0 and pd._floor() == 20.0


def test_side_mode_filters_before_install():
    sm = SweepStateMachine(side_mode="long", sweep_mode="reject_high")
    t = datetime(2022, 1, 3, 2, 0)
    sm.on_bar(B(t, 100, 101, 99, 100), True)
    ev = sm.on_bar(B(t + timedelta(minutes=1), 100, 102, 99.5, 100.5), True)   # sweeps the high, closes back
    gates = [e.get("gate") for e in ev if e["type"] == "setup_filtered"]
    assert gates == ["side"] and sm.state is None


def test_iccisd_ltf_fvg_option():
    assert SweepStateMachine().iccisd_ltf_fvg == "ltf"
    sm = SweepStateMachine(strategy_mode="iccisd", htf_c2_tf_min=60, iccisd_ltf_min=5, iccisd_ltf_fvg="1m")
    sm.fvg_down = {"lo": 99.0, "hi": 101.0, "dt": datetime(2022, 1, 3, 9, 50), "kind": "down",
                   "broken": False, "attempts": 0, "broken_dt": None}
    t = datetime(2022, 1, 3, 10, 0)
    for i in range(5):
        sm._ltf_update(B(t + timedelta(minutes=i), 100, 100.5, 99.5, 100))
    assert sm._ltf["feat"]["short"]["fvg_in"] is True        # judged against the standing 1m gap
