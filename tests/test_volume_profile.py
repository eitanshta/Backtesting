"""T47 volume-profile tool (src/volume_profile.py): histogram, value area, windows, causality."""
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import volume_profile as vp        # noqa: E402


def _bars(rows):
    idx = pd.DatetimeIndex([r[0] for r in rows])
    return pd.DataFrame({"open": [r[2] for r in rows], "high": [r[1] for r in rows],
                         "low": [r[2] for r in rows], "close": [r[3] for r in rows],
                         "volume": [r[4] for r in rows]}, index=idx)


def test_uniform_histogram_spreads_volume_over_ticks():
    p, v = vp.histogram([101.0], [100.0], [100.5], [50.0])
    assert list(p) == [100.0, 100.25, 100.5, 100.75, 101.0]
    assert np.allclose(v, 10.0)
    assert v.sum() == pytest.approx(50.0)


def test_close_alloc_puts_all_volume_on_close():
    p, v = vp.histogram([101.0, 101.0], [100.0, 100.0], [100.5, 100.5], [30.0, 10.0], alloc="close")
    assert v[list(p).index(100.5)] == pytest.approx(40.0)
    assert v.sum() == pytest.approx(40.0)


def test_value_area_holds_70pct_and_contains_poc():
    vols = np.array([1, 2, 5, 20, 9, 3, 1, 1], float)
    poc, lo, hi = vp.value_area(vols)
    assert poc == 3
    assert lo <= poc <= hi
    assert vols[lo:hi + 1].sum() >= 0.7 * vols.sum()
    # minimal: dropping the smaller edge row falls under 70 %
    smaller = min(vols[lo], vols[hi])
    assert vols[lo:hi + 1].sum() - smaller < 0.7 * vols.sum()


def test_poc_tie_goes_to_middle():
    poc, _, _ = vp.value_area(np.array([5, 1, 5, 1, 5], float))
    assert poc == 2


def test_hvn_found_with_edges():
    prices = np.arange(0, 100, 0.25)
    vols = np.exp(-0.5 * ((prices - 30) / 2) ** 2) * 100 + np.exp(-0.5 * ((prices - 70) / 2) ** 2) * 60
    prof = vp.Profile(prices, vols)
    nodes = prof.hvns(sigma_pts=0.5)
    assert [round(n.price) for n in nodes] == [30, 70]
    assert nodes[0].lower_edge < 30 < nodes[0].upper_edge
    assert any(abs(x - 50) < 5 for x in prof.lvns(sigma_pts=0.5))


def test_windows():
    idx = pd.date_range("2024-03-04 09:30", "2024-03-05 16:00", freq="1min")   # Mon-Tue
    # Tuesday 03:00 (London): dev starts Monday 18:00; prev_rth = Monday's cash session
    ts = datetime(2024, 3, 5, 3, 0)
    assert vp.window("dev", ts, idx)[0] == datetime(2024, 3, 4, 18, 0)
    assert vp.window("dev4", ts, idx)[0] == datetime(2024, 3, 4, 16, 0)
    assert vp.window("prev_rth", ts, idx) == (datetime(2024, 3, 4, 9, 30), datetime(2024, 3, 4, 16, 0))
    # Monday 21:00 (Asia): prev_rth is that same Monday
    assert vp.window("prev_rth", datetime(2024, 3, 4, 21, 0), idx)[0] == datetime(2024, 3, 4, 9, 30)
    # Week: Wed 2024-03-06 -> Sun 03-03 18:00 .. Fri 03-01? no: the last COMPLETED week
    s, e = vp.window("prev_week", datetime(2024, 3, 6, 12, 0), idx)
    assert (s, e) == (datetime(2024, 2, 25, 18, 0), datetime(2024, 3, 1, 17, 0))
    # Friday 18:30 the week just closed is the previous week
    s, e = vp.window("prev_week", datetime(2024, 3, 8, 18, 30), idx)
    assert e == datetime(2024, 3, 8, 17, 0)


def test_levels_are_causal():
    """A bar after ts must not change any level known at ts."""
    rng = np.random.default_rng(0)
    idx = pd.date_range("2024-03-04 18:00", periods=600, freq="1min")
    c = 100 + np.cumsum(rng.normal(0, 0.5, len(idx)))
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c,
                       "volume": rng.integers(1, 100, len(idx)).astype(float)}, index=idx)
    ts = idx[300].to_pydatetime()
    a = vp.Levels(df).at(ts, kinds=("dev",))
    df2 = df.copy()
    df2.iloc[301:, df2.columns.get_loc("volume")] *= 50
    df2.iloc[301:, df2.columns.get_loc("high")] += 40
    b = vp.Levels(df2).at(ts, kinds=("dev",))
    assert a["dev"].levels() == b["dev"].levels()
    assert a["vwap"] == b["vwap"]


def test_confluence_counts_levels_within_tol():
    prices = np.arange(0, 20, 0.25)
    vols = np.exp(-0.5 * ((prices - 10) / 1.5) ** 2)
    lv = {"dev": vp.Profile(prices, vols), "prev_rth": vp.Profile(prices + 0.5, vols)}
    hits = vp.confluence(lv, 10.0, tol=1.0)
    assert "dev.poc" in hits and "prev_rth.poc" in hits


def test_roll_is_detected_and_older_bars_shifted():
    idx = pd.date_range("2024-03-12 18:00", periods=240, freq="1min")
    c = np.full(len(idx), 100.0)
    c[120:] += 250.0                                    # roll jump at bar 120
    df = pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c,
                       "volume": np.full(len(idx), 10.0)}, index=idx)
    rolls = vp.detect_rolls(df)
    assert list(rolls.index) == [idx[120]] and rolls.iloc[0] == pytest.approx(250.0)
    lv = vp.Levels(df).at(idx[-1].to_pydatetime(), kinds=("dev",))
    # every bar of the night is seen in the new contract: one value cluster around 350
    assert lv["dev"].poc == pytest.approx(350.0, abs=0.5)
    assert lv["vwap"]["vwap"] == pytest.approx(350.0, abs=0.5)
    # before the roll nothing is shifted
    early = vp.Levels(df).at(idx[100].to_pydatetime(), kinds=("dev",))
    assert early["dev"].poc == pytest.approx(100.0, abs=0.5)


def test_rows_group_ticks():
    p, v = vp.histogram([101.75], [100.0], [101.0], [80.0], row_pts=1.0)
    assert list(p) == [100.0, 101.0] and v.sum() == pytest.approx(80.0)


def test_value_area_tie_survives_float_noise():
    """T47 §7b: a symmetric profile whose neighbour sums differ only by float noise must grow both sides."""
    base = np.array([1.0, 2.0, 3.0, 5.0, 3.0, 2.0, 1.0])
    noisy = base.copy()
    noisy[2] += 1e-13          # cumsum-style noise on one side of an exact tie
    assert vp.value_area(noisy) == vp.value_area(base)
    poc, lo, hi = vp.value_area(noisy)
    assert poc == 3 and poc - lo == hi - poc
