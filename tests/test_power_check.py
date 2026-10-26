"""scripts/power_check.py (MDE + positive control for phantom screens) and scripts/definition_sample.py."""
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import power_check as pc            # noqa: E402
from scripts import definition_sample as ds      # noqa: E402

COLS = ["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind",
        "bars_held", "vol24", "setup_dt", "net_rr"]


def _base(tmp_path, n_half=500, wr=0.53, seed=7):
    """Synthetic single-market base list: +1/-1R outcomes, NQ-like friction, half IS / half HO."""
    rng = np.random.default_rng(seed)
    rows = []
    for start in (datetime(2020, 1, 2, 3), datetime(2023, 6, 2, 3)):
        for i in range(n_half):
            fill = start + timedelta(hours=40 * i)
            win = rng.random() < wr
            rr = 1.0 if win else -1.0
            rows.append(dict(zip(COLS, [fill.isoformat(sep=" "), "", "long" if i % 2 else "short", "LONDON",
                                        0, 0, 0, 13.0, rr, "win" if win else "loss", "TP" if win else "SL", 10,
                                        2.0, (fill - timedelta(minutes=20)).isoformat(sep=" "),
                                        rr - (0.011 if win else 0.030)])))
    p = tmp_path / "OFF_x.csv"
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    return p, rows


def _halves(T):
    sel = {h: T["half"] == h for h in ("IS", "HO")}
    return ({h: T["net"][sel[h]] for h in sel}, {h: T["rr"][sel[h]] for h in sel},
            {h: T["year"][sel[h]] for h in sel}, {h: T["win"][sel[h]] for h in sel})


def test_mde_closed_form(tmp_path):
    p, _ = _base(tmp_path)
    T = pc.load_trades(p)
    net_h, *_ = _halves(T)
    m = pc.mde(net_h, {"IS": 150, "HO": 150})
    s = net_h["IS"].std(ddof=1)
    sd_g = np.sqrt(150 * s * s * 350 / 499)
    assert m["IS"]["sd_gain"] == pytest.approx(sd_g, abs=0.01)
    assert m["IS"]["mde_total"] == pytest.approx(2.4865 * sd_g, abs=0.02)
    assert m["IS"]["mde_per_trade"] == pytest.approx(2.4865 * sd_g / (150 * 350 / 500), abs=1e-3)
    assert m["ALL"]["k"] == 300 and m["ALL"]["n"] == 1000
    assert pc.mde(net_h, {"IS": 0, "HO": 0})["IS"]["mde_per_trade"] == float("inf")


def test_positive_control_size_and_power(tmp_path):
    """Shift 0 fires at ~alpha; a planted gap of the analytic MDE is found ~80 % on p_ALL; a large one always."""
    p, _ = _base(tmp_path)
    T = pc.load_trades(p)
    net_h, rr_h, yr_h, win_h = _halves(T)
    k = {"IS": 160, "HO": 160}
    mde_pt = pc.mde(net_h, k)["ALL"]["mde_per_trade"]
    a0 = pc.positive_control(net_h, rr_h, yr_h, win_h, k, 0.0, reps=300, draws=500, seed=3)
    a1 = pc.positive_control(net_h, rr_h, yr_h, win_h, k, mde_pt, reps=300, draws=500, seed=3)
    a3 = pc.positive_control(net_h, rr_h, yr_h, win_h, k, 3 * mde_pt, reps=100, draws=500, seed=3)
    assert a0["det_null_all"] <= 0.10
    assert 0.65 <= a1["det_null_all"] <= 0.92
    assert a3["det_null_all"] == 1.0 and a3["det_full"] >= 0.95
    assert a1["det_full"] <= a1["det_stage2_null"] <= a1["det_null_all"]       # conjunctions only lose power
    again = pc.positive_control(net_h, rr_h, yr_h, win_h, k, mde_pt, reps=300, draws=500, seed=3)
    assert again == a1                                                         # deterministic seed


def test_flip_plant_lowers_wins(tmp_path):
    p, _ = _base(tmp_path)
    T = pc.load_trades(p)
    net_h, rr_h, yr_h, win_h = _halves(T)
    k = {"IS": 160, "HO": 160}
    r = pc.positive_control(net_h, rr_h, yr_h, win_h, k, 0.0, flip=0.5, reps=50, draws=300, seed=2)
    # half of ~53 % winners flipped -> gap ~0.53 R/t -> G above null ~ 0.53 * sum k(1-k/n) ~ 115R
    assert 80 < r["mean_excess_G"] < 150 and r["det_full"] >= 0.9


def test_screen_matches_t45_null(tmp_path):
    """Flagging the worst trades must give p near its floor; flagging the best, p near 1."""
    p, _ = _base(tmp_path)
    T = pc.load_trades(p)
    net_h, rr_h, yr_h, _ = _halves(T)
    rng = np.random.default_rng(1)
    k = {"IS": 100, "HO": 100}
    nidx = {h: pc.null_index(len(net_h[h]), k[h], 1000, rng) for h in k}
    worst = {h: np.isin(np.arange(len(net_h[h])), np.argsort(net_h[h])[:100]) for h in k}
    best = {h: np.isin(np.arange(len(net_h[h])), np.argsort(net_h[h])[-100:]) for h in k}
    rw = pc.screen(net_h, rr_h, yr_h, worst, nidx)
    rb = pc.screen(net_h, rr_h, yr_h, best, nidx)
    assert rw["p"]["ALL"] == pytest.approx(1 / 1001) and rw["full"]
    assert rb["p"]["ALL"] > 0.99 and not rb["null_all"]


def test_cli_flagged_join_and_save(tmp_path):
    p, rows = _base(tmp_path, n_half=200)
    fl = tmp_path / "ph.csv"
    with open(fl, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fill_dt", "side"])
        for r in rows[:30] + rows[200:250]:
            w.writerow([r["fill_dt"], r["side"]])
    out_json = tmp_path / "pw.json"
    out = pc.main(["--trades", str(p), "--flagged", str(fl), "--reps", "40", "--draws", "200",
                   "--no-search", "--save", str(out_json)])
    assert out["LONDON"]["k_by_half"] == {"IS": 30, "HO": 50}
    assert json.loads(out_json.read_text())["markets"]["LONDON"]["mde"]["ALL"]["k"] == 80
    out2 = pc.main(["--trades", str(p), "--flag-frac", "0.25", "--reps", "20", "--draws", "200", "--no-search"])
    assert out2["LONDON"]["k_by_half"] == {"IS": 50, "HO": 50}


def test_definition_sample_hides_outcomes(tmp_path):
    p, rows = _base(tmp_path, n_half=50)
    feats = tmp_path / "feats.csv"
    with open(feats, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS + ["ru20"])
        w.writeheader()
        for i, r in enumerate(rows):
            w.writerow({**r, "ru20": i / len(rows)})
    out = tmp_path / "sample.csv"
    res = ds.main(["--features", str(feats), "--value-col", "ru20", "--threshold", "0.8", "--out", str(out)])
    got = list(csv.DictReader(open(out)))
    assert len(got) == 20 and sum(int(r["flagged"]) for r in got) == 10
    assert set(got[0]) == set(ds.OUT_COLS)                        # no net_rr / rr / outcome
    assert all((float(r["value"]) >= 0.8) == (r["flagged"] == "1") for r in got)
    assert [r["setup_dt"] for r in got] == sorted(r["setup_dt"] for r in got)
    assert res == ds.sample(list(csv.DictReader(open(feats))), "ru20", 0.8)  # deterministic
