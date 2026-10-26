"""T47 WO#1 check 3.2: leak / prefix test. For 100 random base setups per market (ASIA, LONDON, NEWYORK c2) + 100
random bars (2020-01-03 -> end, random side, line = the bar's low/high, R drawn from the base r's), BOTH Levels
(uniform, hlc3 1-pt) are REBUILT on bars[: S] inclusive with rolls[rolls.index <= S], and every level / feature /
flag is recomputed and compared exactly with the full-stream value (and, for base setups, with the features CSV).
Also asserts vp.window(kind, S, idx)[1] <= S + 1 min for every kind Levels.at returns."""
import csv, json, random, sys, time as _t
from datetime import datetime, time, timedelta
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from features import load_bars, Ctx, compute, vp
t0 = _t.time()
bars = load_bars(); rolls = vp.detect_rolls(bars)
print("last bar", bars.index[-1]); assert bars.index[-1] < datetime(2026, 10, 2)
full = Ctx(bars, rolls)
rng = random.Random(47)
pts = []
allr = []
for mk in ("ASIA", "LONDON", "NEWYORK"):
    rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
    allr += [float(r["R"]) for r in rows]
    for r in rng.sample(rows, 100):
        pts.append(dict(kind=mk, S=datetime.fromisoformat(r["setup_dt"]), side=r["side"], line=float(r["line"]),
                        R=float(r["R"]), ny=mk == "NEWYORK", csv=r))
i_lo = int(bars.index.searchsorted(datetime(2020, 1, 3)))
for i in rng.sample(range(i_lo, len(bars)), 100):
    S = bars.index[i].to_pydatetime(); sd = rng.choice(("long", "short"))
    pts.append(dict(kind="RANDOM", S=S, side=sd, line=float(bars["low"].values[i] if sd == "short" else bars["high"].values[i]),
                    R=rng.choice(allr), ny=time(9, 30) <= S.time() < time(16, 0), csv=None))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


bad, maxdiff, checks, csv_bad, win_bad = {}, 0.0, 0, {}, []
for n, p in enumerate(pts):
    S = p["S"]
    k = int(bars.index.searchsorted(S, side="right"))
    T = Ctx(bars.iloc[:k], rolls[rolls.index <= S])
    assert T.idx[-1] == S
    a = compute(full, S, p["side"], p["line"], p["R"], p["ny"])
    b = compute(T, S, p["side"], p["line"], p["R"], p["ny"])
    assert a.keys() == b.keys()
    for key in a:
        checks += 1
        if a[key] != b[key]:
            bad.setdefault(key, []).append(str(S))
        x, y = num(a[key]), num(b[key])
        if x is not None and y is not None:
            maxdiff = max(maxdiff, abs(x - y))
    if p["csv"] is not None:                       # full-stream compute == what features.py wrote
        for key in a:
            if str(a[key]) != p["csv"][key]:
                csv_bad.setdefault(key, []).append(str(S))
    for kind in vp.KINDS:
        w = vp.window(kind, S, bars.index)
        if w is not None and not (w[1] <= S + timedelta(minutes=1)):
            win_bad.append((kind, str(S)))
    if n % 50 == 0:
        print(n, f"{_t.time() - t0:.0f}s", flush=True)
res = dict(points=len(pts), by_kind={k: sum(p["kind"] == k for p in pts) for k in ("ASIA", "LONDON", "NEWYORK", "RANDOM")},
           fields_per_point=len(a), value_checks=checks, mismatches={k: len(v) for k, v in bad.items()},
           n_mismatches=sum(len(v) for v in bad.values()), examples={k: v[:3] for k, v in bad.items()},
           max_abs_diff=maxdiff, csv_vs_full_mismatches={k: len(v) for k, v in csv_bad.items()},
           window_end_violations=len(win_bad), window_examples=win_bad[:3],
           rolls_used="rolls[rolls.index <= S] (roll calendar as known data, PREREG §1.1)", seed=47,
           seconds=round(_t.time() - t0, 1))
print(json.dumps(res, indent=1))
(HERE / "leak_test.json").write_text(json.dumps(res, indent=1))
