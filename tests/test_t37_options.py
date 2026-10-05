"""T37 (v0.47.0) options: filter_action (skip | phantom), ext_flags_file, tp_fraction,
and the trade-matched phantom null (scripts/sweep_tools.py phantom-null)."""
import csv
import json
import subprocess
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.signal_scanner import load_bars          # noqa: E402
from src import perf                                    # noqa: E402
from src.ext_flags import load_ext_flags, ExtFlags     # noqa: E402
from src.sim_engine import PaperSimEngine               # noqa: E402
from src.state_machine import SweepStateMachine         # noqa: E402

NQ_3MO = ROOT / "data" / "NQ_1m_3mo.csv"


def overnight(dt) -> bool:
    return not (time(9, 30) <= dt.time() < time(16, 0))


def _run(bars, **kw):
    eng = PaperSimEngine(in_session=overnight, **kw)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng


def _key(t):
    return (t["fill_dt"], t["side"], t["entry"], t["exit_dt"], round(t["rr"], 9))


def _flags(tmp_path, body, name="flags.csv"):
    p = tmp_path / name
    p.write_text("start_et,end_et,side,label\n" + body)
    return p


@pytest.fixture(scope="module")
def bars():
    if not NQ_3MO.exists():
        pytest.skip("NQ_1m_3mo.csv not present")
    return load_bars(str(NQ_3MO))


# ----------------------------------------------------------------- defaults
def test_defaults_are_off():
    sm = SweepStateMachine()
    assert sm.filter_action == "skip" and sm.ext_flags is None
    eng = PaperSimEngine(in_session=overnight)
    assert eng.tp_fraction == 1.0 and eng.phantoms == []
    with pytest.raises(AssertionError):
        SweepStateMachine(filter_action="drop")
    with pytest.raises(AssertionError):
        PaperSimEngine(in_session=overnight, tp_fraction=0.0)


# ----------------------------------------------------------------- ext flags
def test_ext_flags_half_open_sides_labels(tmp_path):
    p = _flags(tmp_path, "2024-03-05 18:00,2024-03-06 18:00,short,a\n"
                         "# comment line\n"
                         "2024-03-06 02:00,2024-03-06 03:00,both,b\n")
    f = load_ext_flags(p)
    assert f.match("short", datetime(2024, 3, 5, 18, 0)) == "a"        # start inclusive
    assert f.match("short", datetime(2024, 3, 6, 18, 0)) is None       # end exclusive
    assert f.match("short", datetime(2024, 3, 5, 17, 59)) is None
    assert f.match("long", datetime(2024, 3, 5, 20, 0)) is None        # side mismatch
    assert f.match("long", datetime(2024, 3, 6, 2, 30)) == "b"         # both -> long
    assert f.match("short", datetime(2024, 3, 6, 2, 30)) in ("a", "b")
    only_b = load_ext_flags(p, "b")
    assert only_b.match("short", datetime(2024, 3, 5, 20, 0)) is None
    assert only_b.match("short", datetime(2024, 3, 6, 2, 30)) == "b"


def test_ext_flags_overlap_scan_and_errors(tmp_path):
    f = ExtFlags([(datetime(2024, 1, 1), datetime(2024, 2, 1), "short", "long_iv"),
                  (datetime(2024, 1, 5), datetime(2024, 1, 6), "short", "short_iv")])
    assert f.match("short", datetime(2024, 1, 20)) == "long_iv"        # found behind a later start
    with pytest.raises(ValueError):
        ExtFlags([(datetime(2024, 1, 2), datetime(2024, 1, 1), "short", "x")])
    with pytest.raises(ValueError):
        ExtFlags([(datetime(2024, 1, 1), datetime(2024, 1, 2), "sell", "x")])
    bad = tmp_path / "bad.csv"
    bad.write_text("start,end,side\n")
    with pytest.raises(ValueError):
        load_ext_flags(bad)


def test_ext_flag_skip_removes_the_side(bars, tmp_path):
    p = _flags(tmp_path, "2000-01-01 00:00,2100-01-01 00:00,short,all\n")
    base = _run(bars)
    eng = PaperSimEngine(in_session=overnight, ext_flags_file=str(p))
    ev = []
    eng.on_event = lambda k, d: ev.append((k, d))
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    assert all(t["side"] == "long" for t in eng.trades) and eng.trades
    assert any(k == "setup_filtered" and d.get("gate") == "ext_flag" for k, d in ev)
    assert not eng.phantoms
    # skip frees the slot: longs can appear that the base never took (substitution)
    assert len(eng.trades) >= sum(1 for t in base.trades if t["side"] == "long")


# ----------------------------------------------------------------- phantom
def test_phantom_all_shorts_equals_base_longs(bars, tmp_path):
    p = _flags(tmp_path, "2000-01-01 00:00,2100-01-01 00:00,short,all\n")
    base = _run(bars)
    ph = _run(bars, filter_action="phantom", ext_flags_file=str(p))
    assert [_key(t) for t in ph.trades] == [_key(t) for t in base.trades if t["side"] == "long"]
    assert sorted(map(_key, ph.trades + ph.phantoms)) == sorted(map(_key, base.trades))
    assert all(t["side"] == "short" and t["phantom"] == "ext_flag:all" for t in ph.phantoms)
    assert round(ph.realized_r, 6) == round(sum(t["rr"] for t in base.trades if t["side"] == "long"), 6)
    assert ph.n_win + ph.n_loss + ph.n_flat == len(ph.trades)


def test_phantom_partial_window_gain_is_minus_flagged_r(bars, tmp_path):
    # flag shorts only during one week: the sequence must still equal the base
    d0 = bars[len(bars) // 3].dt
    p = _flags(tmp_path, f"{d0:%Y-%m-%d %H:%M},{d0 + timedelta(days=7):%Y-%m-%d %H:%M},short,wk\n")
    base = _run(bars)
    ph = _run(bars, filter_action="phantom", ext_flags_file=str(p))
    assert ph.phantoms
    assert sorted(map(_key, ph.trades + ph.phantoms)) == sorted(map(_key, base.trades))
    flagged = sum(t["rr"] for t in ph.phantoms)
    assert abs((ph.realized_r - base.realized_r) + flagged) < 1e-9


def test_vol_cap_phantom_equals_uncapped_sequence(bars):
    base = _run(bars)                                       # no cap
    skip = _run(bars, max_r_vol_mult=1.0)
    ph = _run(bars, max_r_vol_mult=1.0, filter_action="phantom")
    assert len(skip.trades) < len(base.trades)               # the cap bites
    assert sorted(map(_key, ph.trades + ph.phantoms)) == sorted(map(_key, base.trades))
    assert ph.phantoms and all(t["phantom"] == "vol_cap" for t in ph.phantoms)


def test_phantom_events_kind(bars, tmp_path):
    p = _flags(tmp_path, "2000-01-01 00:00,2100-01-01 00:00,both,all\n")
    kinds = []
    eng = PaperSimEngine(in_session=overnight, filter_action="phantom", ext_flags_file=str(p),
                         on_event=lambda k, d: kinds.append(k), on_trade=lambda t: kinds.append("TRADE"))
    for b in bars[:20000]:
        eng.on_bar(b)
    assert "PHANTOM" in kinds and "phantom_open" in kinds
    assert "TRADE" not in kinds and "open" not in kinds and eng.realized_r == 0.0


# ----------------------------------------------------------------- tp_fraction
def B(dt, o, h, l, c):
    return SimpleNamespace(dt=dt, o=o, h=h, l=l, c=c)


def _pos_engine(frac, **kw):
    eng = PaperSimEngine(in_session=lambda dt: True, tp_fraction=frac, **kw)
    t0 = datetime(2024, 3, 5, 20, 0)
    ev = {"side": "long", "line": 100.0, "stop": 90.0, "tp": 110.0, "r": 10.0,
          "setup_dt": t0 - timedelta(minutes=3), "breakout_dt": t0 - timedelta(minutes=1)}
    fill = B(t0, 101, 105, 99.5, 104)
    eng.last_bar = fill
    eng._open(ev, fill)
    return eng, eng.positions[0], t0


def _step(eng, p, bar):
    closed = eng._walk_one(p, bar)
    eng.last_bar = bar
    return closed


def test_tp_fraction_runner_stopped_blends_to_2f_minus_1():
    eng, p, t0 = _pos_engine(0.5)
    assert not _step(eng, p, B(t0 + timedelta(minutes=1), 104, 111, 103, 110))   # target: half out
    assert p["tp_done"] and p["tp_part_rr"] == 0.5
    assert not _step(eng, p, B(t0 + timedelta(minutes=2), 110, 115, 108, 112))   # tp no longer exits
    assert _step(eng, p, B(t0 + timedelta(minutes=3), 100, 101, 89, 90))         # runner: original stop
    t = eng.trades[-1]
    assert t["rr"] == 0.0 and t["exit_kind"] == "TP+SL" and t["outcome"] == "flatten"
    assert t["slip_frac"] == 0.5


def test_tp_fraction_runner_flattened_at_hold_cap():
    eng, p, t0 = _pos_engine(2 / 3, max_hold_bars=3)
    _step(eng, p, B(t0 + timedelta(minutes=1), 104, 111, 103, 110))
    assert _step(eng, p, B(t0 + timedelta(minutes=2), 110, 125, 109, 120))      # span 3 = cap
    t = eng.trades[-1]
    assert abs(t["rr"] - (2 / 3 * 1.0 + 1 / 3 * 2.0)) < 1e-12
    assert t["exit_kind"] == "TP+max_hold" and t["outcome"] == "win"


def test_tp_fraction_both_in_range_bar_is_stop_first():
    eng, p, t0 = _pos_engine(0.5)
    assert _step(eng, p, B(t0 + timedelta(minutes=1), 100, 111, 89, 100))       # SL before TP
    assert eng.trades[-1]["rr"] == -1.0 and eng.trades[-1]["exit_kind"] == "SL"


def test_tp_fraction_one_is_unchanged(bars):
    base = _run(bars[:40000])
    one = _run(bars[:40000], tp_fraction=1.0)
    assert list(map(_key, one.trades)) == list(map(_key, base.trades))


def test_perf_slip_frac():
    win = {"outcome": "win", "rr": 0.0, "r": 10.0, "side": "long"}
    s0 = perf.summarize([win], point_value=20, commission_rt=0.0, slippage_ticks=1.0)
    s1 = perf.summarize([{**win, "slip_frac": 0.5}], point_value=20, commission_rt=0.0, slippage_ticks=1.0)
    assert s0["net_full_R"] == 0.0 and abs(s1["net_full_R"] + 0.5 * 0.25 * 20 / 200) < 1e-12


def test_hybrid_refuses_tp_fraction():
    pytest.importorskip("databento")
    from src.hybrid_engine import HybridTickEngine
    with pytest.raises(NotImplementedError):
        HybridTickEngine(in_session=overnight, tp_fraction=0.5)
    HybridTickEngine(in_session=overnight, filter_action="phantom")            # honoured


def test_backtest_sim_reads_the_keys(tmp_path, bars):
    from scripts.backtest_sim import run, phantoms_of
    p = _flags(tmp_path, "2000-01-01 00:00,2100-01-01 00:00,short,all\n")
    cfg = {"session": {"mode": "window", "start_et": "16:00", "end_et": "09:30"},
           "strategy": {"tick": 0.25, "min_successive_sweeps": 1, "min_r_pts": 0.0, "vol_gate_pts": 0.0,
                        "filter_action": "phantom", "ext_flags_file": str(p)}}
    trades, events, _ = run(bars[:30000], cfg)
    ph = phantoms_of(events)
    assert ph and all(e["side"] == "short" for e in ph) and all(t["side"] == "long" for t in trades)


# ----------------------------------------------------------------- phantom null
def test_phantom_null_tool(tmp_path):
    rows = []
    t0 = datetime(2021, 1, 4, 20, 0)
    for i in range(400):
        dt = t0 + timedelta(days=i * 5)
        rr = -1.0 if i % 10 == 0 else (1.0 if i % 2 else -1.0)
        rows.append({"fill_dt": dt, "side": "short" if i % 3 else "long", "market": "ASIA",
                     "r": 15.0, "rr": rr, "outcome": "win" if rr > 0 else "loss",
                     "setup_dt": dt - timedelta(minutes=5), "net_rr": rr})
    base = tmp_path / "base.csv"
    with base.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    flagged = tmp_path / "flagged.csv"
    with flagged.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fill_dt", "side"])
        for r in rows:
            if r["rr"] < 0 and r["side"] == "short":
                w.writerow([r["fill_dt"], r["side"]])
    out = tmp_path / "pn.json"
    cmd = [sys.executable, str(ROOT / "scripts/sweep_tools.py"), "phantom-null", "--trades", str(base),
           "--flagged", str(flagged), "--draws", "500", "--seed", "3", "--save", str(out)]
    subprocess.run(cmd, check=True, capture_output=True, cwd=ROOT)
    res = json.loads(out.read_text())
    a = res["rows"]["ASIA"]["pooled"]
    assert a["gain"] == a["n_flagged"] and a["p"] < 0.01             # all-loser flag beats random
    assert set(res["rows"]["ASIA"]) == {"pooled", "IS", "HO"}
    out2 = tmp_path / "pn2.json"
    subprocess.run(cmd[:-1] + [str(out2)], check=True, capture_output=True, cwd=ROOT)
    assert json.loads(out2.read_text())["rows"] == res["rows"]          # seedable
