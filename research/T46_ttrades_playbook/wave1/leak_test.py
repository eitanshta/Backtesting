"""T46 W1 check 2: leak / prefix test. Every state is recomputed on arrays TRUNCATED right after the test bar
(future bars removed; for the day/week states a 21-day look-back slice, for C3 the full prefix from the engine's
first bar) and must equal the full-stream value at that bar. 100 base setups per market + 100 random bars."""
import csv, json, random, sys
from datetime import datetime
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from features import load_bars, compute_all, c3_replica, b2_depth, b4_run, ENGINE_START

A = load_bars(); dt = A["dt"]; N = len(dt)
F = compute_all(A)
lo, hi, kind, t3, nce, nin = c3_replica(A)
rng = random.Random(46)
pts = []
for mk in ("ASIA", "LONDON", "NEWYORK"):
    rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
    pts += [(np.datetime64(r["setup_dt"], "m"), r["side"]) for r in rng.sample(rows, 100)]
i_lo = int(np.searchsorted(dt, np.datetime64("2020-01-03", "m")))
pts += [(dt[i], rng.choice(("long", "short"))) for i in rng.sample(range(i_lo, N), 100)]

def keys(F):
    out = {}
    for k in ("a1_flag", "a1_cousin", "a1_rep_closure", "a5_flag", "a2_flag", "a2_cousin_pw", "a2_rep_last"):
        out[k] = F[k]
    for mk in ("ASIA", "LONDON", "NEWYORK"):
        out[f"a4_{mk}"] = F[f"a4_{mk}"]; out[f"a4c_{mk}"] = F[f"a4c_{mk}"]
        for t in ("a3", "a3c1"):
            out[f"{t}_{mk}_state"] = F[f"{t}_{mk}"]["state"]; out[f"{t}_{mk}_first"] = F[f"{t}_{mk}"]["first"]
    return out

full = keys(F)
bad = {}; checked = 0
for t, side in pts:
    i = int(np.searchsorted(dt, t)); assert dt[i] == t
    a = int(np.searchsorted(dt, t - np.timedelta64(21, "D")))
    T = {k: v[a:i + 1] for k, v in A.items()}
    G = keys(compute_all(T))
    for k in full:
        checked += 1
        if G[k][-1] != full[k][i]:
            bad.setdefault(k, []).append(str(t))
    for sd in ("long", "short"):
        checked += 2
        if b2_depth(T, len(T["c"]) - 1, sd) != b2_depth(A, i, sd):
            bad.setdefault("b2", []).append(str(t))
        if b4_run(T, len(T["c"]) - 1, sd) != b4_run(A, i, sd):
            bad.setdefault("b4", []).append(str(t))
# C3: full prefix (engine start -> t), 30 points
c3_bad = 0
for t, _ in rng.sample(pts, 30):
    i = int(np.searchsorted(dt, t))
    L, H, K, T3, NCE, NIN = c3_replica(A, i_to=i + 1)
    same = (K[i] == kind[i]) and (K[i] == 0 or (L[i] == lo[i] and H[i] == hi[i] and NCE[i] == nce[i] and NIN[i] == nin[i] and T3[i] == t3[i]))
    c3_bad += not same
res = dict(points=len(pts), state_checks=checked, mismatches={k: len(v) for k, v in bad.items()}, examples={k: v[:3] for k, v in bad.items()},
           c3_prefix_points=30, c3_mismatches=c3_bad)
print(json.dumps(res, indent=1))
(HERE / "leak_test.json").write_text(json.dumps(res, indent=1))
