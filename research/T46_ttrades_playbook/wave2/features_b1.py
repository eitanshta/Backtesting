"""T46 W2 WO#8 step 4: B1 per-base-trade features from bars only (no outcome column read).
run per the engine's _protected_swing (doji ends it), ob_open = first run candle's open, cisd_level = run's
lowest low (short) / highest high (long), line_s6 = S.l (short) / S.h (long), delta = ob_open − line_s6 (price),
bucket no_run / line_eq / line_above_S6 / line_below_S6 (price relation), trigger_at_setup = S.c already beyond
ob_open in the trade direction. Prefix test: recomputed on arrays truncated at S (300 setups).
  .venv/bin/python research/T46_ttrades_playbook/wave2/features_b1.py"""
import csv, json, random, sys
from datetime import datetime
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "research/T46_ttrades_playbook/wave1"))
from features import load_bars
SPLIT = datetime(2023, 6, 1)
CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}

def feat(A, i, side):
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    up = (lambda k: c[k] > o[k]) if side == "short" else (lambda k: c[k] < o[k])
    end = i if up(i) else (i - 1 if up(i - 1) else None)
    line_s6 = l[i] if side == "short" else h[i]
    if end is None:
        return dict(run_len=0, ob_open="", cisd_level="", line_s6=line_s6, delta="", bucket="no_run", trigger_at_setup=0)
    k = end
    while k - 1 >= 0 and up(k - 1):
        k -= 1
    ob = o[k]; cisd = l[k:end + 1].min() if side == "short" else h[k:end + 1].max()
    d = round(ob - line_s6, 2)
    b = "line_eq" if d == 0 else ("line_above_S6" if d > 0 else "line_below_S6")
    tas = int(c[i] < ob) if side == "short" else int(c[i] > ob)
    return dict(run_len=end - k + 1, ob_open=ob, cisd_level=cisd, line_s6=line_s6, delta=d, bucket=b, trigger_at_setup=tas)

A = load_bars(); dt = A["dt"]
summary = {}; allrows = {}
for mk, name in CELLS.items():
    rows = []
    for r in csv.DictReader(open(ROOT / "research/T45_range_used/runs" / f"{name}.csv")):
        i = int(np.searchsorted(dt, np.datetime64(r["setup_dt"], "m"))); assert dt[i] == np.datetime64(r["setup_dt"], "m")
        f = feat(A, i, r["side"])
        rows.append(dict(setup_dt=r["setup_dt"], fill_dt=r["fill_dt"], market=r["market"], side=r["side"],
                         half="IS" if datetime.fromisoformat(r["fill_dt"]) < SPLIT else "HO", **f,
                         line_differs=int(f["bucket"] in ("line_above_S6", "line_below_S6"))))
    allrows[mk] = rows
    with open(HERE / f"features_b1_{mk}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    s = {}
    for h in ("ALL", "IS", "HO"):
        R = [x for x in rows if h == "ALL" or x["half"] == h]; n = len(R)
        s[h] = dict(n=n, **{b: round(sum(x["bucket"] == b for x in R) / n, 4) for b in ("no_run", "line_eq", "line_above_S6", "line_below_S6")},
                    line_differs=round(sum(x["line_differs"] for x in R) / n, 4),
                    trigger_at_setup=round(sum(x["trigger_at_setup"] for x in R) / n, 4),
                    run_len={k: round(sum((x["run_len"] == int(k)) if k != "3+" else (x["run_len"] >= 3) for x in R) / n, 4) for k in ("1", "2", "3+")},
                    by_side={sd: {b: sum(1 for x in R if x["side"] == sd and x["bucket"] == b) for b in ("no_run", "line_eq", "line_above_S6", "line_below_S6")} for sd in ("long", "short")})
    summary[mk] = s
    print(mk, json.dumps(s["ALL"]))
# prefix test
rng = random.Random(46); bad = 0
for mk in ("ASIA", "LONDON", "NEWYORK"):
    for r in rng.sample(allrows[mk], 100):
        i = int(np.searchsorted(dt, np.datetime64(r["setup_dt"], "m")))
        T = {k: v[max(0, i - 500):i + 1] for k, v in A.items()}
        g = feat(T, len(T["c"]) - 1, r["side"])
        bad += any(str(g[k]) != str(r[k]) for k in ("run_len", "ob_open", "cisd_level", "delta", "bucket", "trigger_at_setup"))
summary["prefix_test"] = dict(points=300, mismatches=bad)
print("prefix test 300 setups, mismatches", bad)
(HERE / "buckets_b1.json").write_text(json.dumps(summary, indent=1))
