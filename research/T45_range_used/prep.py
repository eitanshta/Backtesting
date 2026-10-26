"""T45 prep — features, per-market IS thresholds, ext-flag files, and the prefix/causality leak test.

Reads ONLY setup_dt / fill_dt / market / side from the base trade lists (no outcome column is read).

  .venv/bin/python research/T45_range_used/prep.py
"""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta

import numpy as np

from feature import HERE, load_bars, compute, naive_at, value_at, flag_intervals, NS

SPLIT = datetime(2023, 6, 1)
CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
Q = 2 / 3      # top tercile


def setups(name):
    out = []
    for r in csv.DictReader(open(HERE / "runs" / f"{name}.csv")):
        out.append(dict(setup=datetime.fromisoformat(r["setup_dt"]), fill=datetime.fromisoformat(r["fill_dt"]),
                        side=r["side"], market=r["market"]))
    return out


def main():
    dt, h, l = load_bars()
    print("bars", len(dt), dt[0], dt[-1], flush=True)
    F = compute(dt, h, l)
    thr = {}
    feats = {}
    for mk, name in CELLS.items():
        S = setups(name)
        vals = {n: np.array([value_at(dt, F[f"ru{n}"], s["setup"])[0] for s in S]) for n in NS}
        # the bar used is the setup bar itself (exists in the data)
        for s in S[:50]:
            _, b = value_at(dt, F["ru20"], s["setup"]); assert b == np.datetime64(s["setup"], "m")
        is_m = np.array([s["fill"] < SPLIT for s in S])
        thr[mk] = {}
        for n in NS:
            v = vals[n]; assert np.isfinite(v).all()
            t = float(np.quantile(v[is_m], Q))
            thr[mk][f"ru{n}"] = {"thr": round(t, 6), "IS_share_flagged": round(float((v[is_m] >= t).mean()), 4),
                                 "HO_share_flagged": round(float((v[~is_m] >= t).mean()), 4),
                                 "IS_quartiles": [round(float(x), 3) for x in np.quantile(v[is_m], [.25, .5, .75])],
                                 "HO_quartiles": [round(float(x), 3) for x in np.quantile(v[~is_m], [.25, .5, .75])],
                                 "n_IS": int(is_m.sum()), "n_HO": int((~is_m).sum())}
            rows = flag_intervals(dt, F[f"ru{n}"], t)
            with open(HERE / f"flags_{mk}_ru{n}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow(["start_et", "end_et", "side", "label"])
                for a, b in rows:
                    w.writerow([a, b, "both", f"ru{n}_top3"])
            thr[mk][f"ru{n}"]["flag_days"] = len(rows)
        feats[mk] = [dict(setup=str(s["setup"]), fill=str(s["fill"]), side=s["side"],
                          ru20=round(float(vals[20][i]), 6), ru10=round(float(vals[10][i]), 6))
                     for i, s in enumerate(S)]
    (HERE / "thresholds.json").write_text(json.dumps(thr, indent=1))
    (HERE / "features.json").write_text(json.dumps(feats))
    print(json.dumps(thr, indent=1))

    # ---- leak test 1: independent loop implementation on a prefix (bars <= t, last 60 days) ----
    rng = random.Random(45)
    pts = []
    for mk in ("ASIA", "LONDON", "NEWYORK"):
        pts += [datetime.fromisoformat(x["setup"]) for x in rng.sample(feats[mk], 100)]
    lo, hi = np.datetime64("2020-01-02T00:00"), dt[-1]
    idx = rng.sample(range(int(np.searchsorted(dt, lo)), len(dt)), 100)
    pts += [dt[i].astype(datetime) for i in idx]
    bad = 0; maxdiff = 0.0
    for t in pts:
        w = (dt >= np.datetime64(t - timedelta(days=60), "m")) & (dt <= np.datetime64(t, "m"))
        for n in NS:
            a = naive_at(dt[w], h[w], l[w], t, n)
            b, _ = value_at(dt, F[f"ru{n}"], t)
            d = abs(a - b); maxdiff = max(maxdiff, d)
            bad += d > 1e-9
    print(f"leak test 1 (independent loop on prefix): {len(pts)} points x {len(NS)} defs, mismatches {bad}, max |diff| {maxdiff:.2e}")
    # ---- leak test 2: the same vectorised code on TRUNCATED arrays (bars after t removed) ----
    bad2 = 0; maxd2 = 0.0
    for t in rng.sample(pts, 30):
        m = dt <= np.datetime64(t, "m")
        G = compute(dt[m], h[m], l[m])
        for n in NS:
            d = abs(G[f"ru{n}"][-1] - value_at(dt, F[f"ru{n}"], t)[0]); maxd2 = max(maxd2, d); bad2 += d > 1e-12
    print(f"leak test 2 (truncate bars after t, recompute): 30 points x {len(NS)} defs, mismatches {bad2}, max |diff| {maxd2:.2e}")
    (HERE / "leak_test.json").write_text(json.dumps({"test1_points": len(pts), "test1_mismatches": int(bad),
                                                      "test1_maxdiff": maxdiff, "test2_points": 30,
                                                      "test2_mismatches": int(bad2), "test2_maxdiff": maxd2}, indent=1))


if __name__ == "__main__":
    main()
