"""T36 (v0.46.0): the shadow setup ledger and the setup-flow gates.

The lookahead rule under test: a shadow entry's outcome may be used by a feature only
from the bar on which it resolved, never earlier; features at bar t use only bars <= t.
"""
import random
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from src.sim_engine import PaperSimEngine
from src.state_machine import SweepStateMachine


def B(dt, o, h, l, c):
    return SimpleNamespace(dt=dt, o=o, h=h, l=l, c=c)


T0 = datetime(2022, 1, 3, 20, 0)


def test_defaults_are_off():
    sm = SweepStateMachine()
    assert sm.flow is None and sm.setup_flow_source == "off" and sm.setup_flow_gate == "off"
    with pytest.raises(AssertionError):
        SweepStateMachine(setup_flow_gate="opp_flow", setup_flow_window_min=60)        # no source
    with pytest.raises(AssertionError):
        SweepStateMachine(setup_flow_source="setups", entry_mode="sweep_close")         # unsupported entry
    with pytest.raises(AssertionError):
        SweepStateMachine(setup_flow_source="setups", stop_mode="wick")                 # unsupported stop


def _long_sequence():
    """prev, setup (sweeps the low, closes back above), break above the line, retest touch, run to TP."""
    m = lambda k: T0 + timedelta(minutes=k)
    return [B(m(0), 100.0, 101.0, 99.0, 100.0),
            B(m(1), 100.0, 101.0, 98.0, 100.5),        # long setup: low 98 < 99, close 100.5 > 99; line = 101
            B(m(2), 100.5, 102.0, 100.0, 101.5),       # close 101.5 > 101 -> trigger (setup bar's low 98 is a pivot)
            B(m(3), 101.5, 102.0, 100.75, 101.25),     # touches 101 -> fill; stop = 98 - 3 = 95, R = 6, TP = 107
            B(m(4), 101.25, 103.0, 101.0, 102.5),
            B(m(5), 102.5, 107.5, 102.0, 107.0)]       # TP printed -> win resolves on this bar


def test_shadow_outcome_is_resolved_by_the_strategy_rules():
    sm = SweepStateMachine(sweep_mode="reject_high", stop_mode="swing_entry", swing_stop_ticks=12,
                           setup_flow_source="setups")
    bars = _long_sequence()
    seen = {}
    for b in bars:
        sm.on_bar(b, True)
        seen[b.dt] = sm.flow.features("long", b.dt, 60)
    e = sm.flow.entries
    assert len(e) >= 1
    e0 = next(x for x in e if x["setup_dt"] == bars[1].dt and x["side"] == "long")
    assert e0["line"] == 101.0 and e0["trigger_dt"] == bars[2].dt and e0["fill_dt"] == bars[3].dt
    assert e0["entry"] == 101.0 and e0["stop"] == 95.0 and e0["r"] == 6.0 and e0["tp"] == 107.0
    assert e0["outcome"] == "win" and e0["resolved_dt"] == bars[5].dt
    # the outcome is visible from the bar it resolved on, and not before
    assert seen[bars[4].dt]["w_same"] == 0
    assert seen[bars[5].dt]["w_same"] == 1 and seen[bars[5].dt]["n_same"] >= 1


def _walk(n, seed=7, start=T0):
    rng = random.Random(seed)
    px, out = 15000.0, []
    for k in range(n):
        dt = start + timedelta(minutes=k)
        o = px
        c = o + rng.gauss(0, 4)
        h = max(o, c) + abs(rng.gauss(0, 3))
        l = min(o, c) - abs(rng.gauss(0, 3))
        out.append(B(dt, o, h, l, c))
        px = c
    return out


def _run(bars, source="sweeps", window=120):
    sm = SweepStateMachine(sweep_mode="reject_high", stop_mode="swing_entry", swing_stop_ticks=12,
                           min_r_pts=5.0, setup_flow_source=source, setup_flow_window_min=window)
    sm.flow.archive = []
    snaps = []
    for b in bars:
        sm.on_bar(b, True)
        snaps.append({sd: sm.flow.features(sd, b.dt, window) for sd in ("long", "short")})
    return sm, snaps


def test_features_at_t_use_only_bars_up_to_t():
    bars = _walk(900)
    sm, full = _run(bars)
    entries = sm.flow.all_entries()
    assert sum(1 for e in entries if e["outcome"] in ("win", "loss")) > 10, "the walk must resolve some shadows"
    # (1) prefix invariance: a ledger fed only bars[:t+1] gives the same features at t
    for t in (120, 333, 600, 899):
        _, part = _run(bars[:t + 1])
        assert part[t] == full[t], t
    # (2) a resolution is counted only from its own bar: at every t the win/loss counts equal the
    #     number of entries with resolved_dt in (t - window, t]
    for t in (150, 400, 777):
        now = bars[t].dt
        lo = now - timedelta(minutes=120)
        for sd in ("long", "short"):
            exp_w = sum(1 for e in entries if e["side"] == sd and e["outcome"] == "win" and lo < e["resolved_dt"] <= now)
            exp_l = sum(1 for e in entries if e["side"] == sd and e["outcome"] == "loss" and lo < e["resolved_dt"] <= now)
            assert full[t][sd]["w_same"] == exp_w and full[t][sd]["l_same"] == exp_l, (t, sd)
    # (3) nothing resolves before it fills, nothing fills before it triggers, nothing triggers on its setup bar
    for e in entries:
        if e["trigger_dt"] is not None:
            assert e["trigger_dt"] > e["setup_dt"]
        if e["fill_dt"] is not None:
            assert e["fill_dt"] > e["trigger_dt"]
        if e["outcome"] in ("win", "loss", "flat"):
            assert e["resolved_dt"] >= e["fill_dt"]


def test_gate_fires_on_opposite_flow_and_records_features():
    m = lambda k: T0 + timedelta(minutes=k)
    seq = [B(m(0), 100.0, 101.0, 99.0, 100.0),
           B(m(1), 100.0, 102.0, 99.5, 100.5),       # SHORT setup (high 102 > 101, close back below 101)
           B(m(2), 100.5, 101.0, 99.6, 100.0),       # no sweep (low 99.6 holds above 99.5)
           B(m(3), 100.0, 100.5, 98.0, 99.8)]        # LONG setup (low 98 < 99.6, close 99.8 > 99.6)
    sm = SweepStateMachine(sweep_mode="reject_high", stop_mode="swing_entry", setup_flow_source="setups",
                           setup_flow_gate="opp_flow", setup_flow_window_min=60, setup_flow_min=1)
    ev = []
    for b in seq:
        ev += sm.on_bar(b, True)
    filt = [e for e in ev if e["type"] == "setup_filtered"]
    assert len(filt) == 1 and filt[0]["side"] == "long" and filt[0]["gate"] == "setup_flow"
    assert filt[0]["why"] == "opp_flow" and filt[0]["flow_n_opp"] == 1 and filt[0]["flow_n_same"] == 0
    assert sm.state is not None and sm.state[1]["side"] == "short"     # the short setup lives on
    # the filtered setup is still in the ledger (the gate never changes what the ledger sees)
    assert [e["side"] for e in sm.flow.entries] == ["short", "long"]
    # with the gate off the long installs and carries the same features
    sm2 = SweepStateMachine(sweep_mode="reject_high", stop_mode="swing_entry", setup_flow_source="setups",
                            setup_flow_window_min=60)
    for b in seq:
        sm2.on_bar(b, True)
    assert sm2.state[1]["side"] == "long" and sm2.state[1]["flow_n_opp"] == 1


def test_same_loss_and_opp_win_gates():
    sm = SweepStateMachine(stop_mode="swing_entry", setup_flow_source="setups", setup_flow_gate="same_loss",
                           setup_flow_window_min=240, setup_flow_min=2)
    assert sm._flow_reject({"n_same": 3, "n_opp": 0, "w_same": 0, "l_same": 2, "w_opp": 0, "l_opp": 0}) == "same_loss"
    assert sm._flow_reject({"n_same": 3, "n_opp": 0, "w_same": 1, "l_same": 2, "w_opp": 0, "l_opp": 0}) is None
    assert sm._flow_reject({"n_same": 3, "n_opp": 0, "w_same": 0, "l_same": 1, "w_opp": 0, "l_opp": 0}) is None
    sm = SweepStateMachine(stop_mode="swing_entry", setup_flow_source="setups", setup_flow_gate="opp_win",
                           setup_flow_window_min=240, setup_flow_min=2)
    assert sm._flow_reject({"n_same": 0, "n_opp": 2, "w_same": 0, "l_same": 0, "w_opp": 2, "l_opp": 0}) == "opp_win"
    assert sm._flow_reject({"n_same": 0, "n_opp": 2, "w_same": 0, "l_same": 0, "w_opp": 2, "l_opp": 1}) is None


def test_engine_identity_with_ledger_on_and_gate_off():
    bars = _walk(3000, seed=11)
    kw = dict(in_session=lambda dt: True, sweep_mode="reject_high", stop_mode="swing_entry",
              swing_stop_ticks=12, min_r_pts=5.0, same_bar_tp="defer")
    a = PaperSimEngine(**kw)
    b = PaperSimEngine(**kw, setup_flow_source="setups", setup_flow_window_min=60)
    for x in bars:
        a.on_bar(x)
        b.on_bar(x)
    a.finalize()
    b.finalize()
    assert len(a.trades) > 5
    assert [(t["fill_dt"], t["rr"]) for t in a.trades] == [(t["fill_dt"], t["rr"]) for t in b.trades]
    assert all(t["flow_n_same"] is not None for t in b.trades) and all(t["flow_n_same"] is None for t in a.trades)
    # the ledger resolved more setups than the single-position engine traded
    rc = b.sm.flow.resolved_counts
    assert rc["win"] + rc["loss"] > len(b.trades)
