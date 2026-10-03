"""T34.D4 — vol24-tilted sizing, re-scored on a fixed trade list (sizing never changes which trades are taken
with one contract-equivalent position, so the re-score is exact in R units).

  python scripts/d4_vol_sizing.py --trades reports/grid_sweep/T34/OFF_asia.csv [--mode median|tercile]

median : weight 1.5 if the trade's vol24 at fill >= the median vol24 of the cell's IS trades, else 0.5
tercile: 1.5 above the IS upper tercile, 0.5 below the IS lower tercile, 1.0 between (cousin)
Weights are renormalised to mean 1.0 over the whole trade list (size-neutral). Null: the same weights
shuffled among trades within each calendar year, 1000 draws; p = (k+1)/(n+1) on ALL / IS / HO.
"""
import argparse
import csv
import json
import random
import statistics as S

PV, TICK, COMM = 20.0, 0.25, 2.86


def net1(t):
    r = float(t["r"]) * PV
    sl = TICK * PV if t["outcome"] in ("loss", "flatten") else 0.0
    return float(t["rr"]) - (COMM + sl) / r


def dd(xs):
    m = c = 0.0
    pk = 0.0
    for x in xs:
        c += x
        pk = max(pk, c)
        m = max(m, pk - c)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--mode", default="median", choices=["median", "tercile"])
    ap.add_argument("--save")
    a = ap.parse_args()
    T = list(csv.DictReader(open(a.trades)))
    isv = sorted(float(t["vol24"]) for t in T if t["fill_dt"] < "2023-06-01")
    if a.mode == "median":
        med = S.median(isv)
        w = [1.5 if float(t["vol24"]) >= med else 0.5 for t in T]
        cuts = {"median": med}
    else:
        lo, hi = isv[len(isv) // 3], isv[2 * len(isv) // 3]
        w = [1.5 if float(t["vol24"]) >= hi else (0.5 if float(t["vol24"]) < lo else 1.0) for t in T]
        cuts = {"lo": lo, "hi": hi}
    mw = sum(w) / len(w)
    w = [x / mw for x in w]
    x = [net1(t) for t in T]
    isk = [t["fill_dt"] < "2023-06-01" for t in T]
    yrs = [t["fill_dt"][:4] for t in T]

    def score(ws):
        out = {"ALL": sum(a * b for a, b in zip(ws, x))}
        out["IS"] = sum(a * b for a, b, k in zip(ws, x, isk) if k)
        out["HO"] = sum(a * b for a, b, k in zip(ws, x, isk) if not k)
        return out
    base, tilt = score([1.0] * len(T)), score(w)
    by_year = {y: (sum(b for b, yy in zip(x, yrs) if yy == y), sum(a * b for a, b, yy in zip(w, x, yrs) if yy == y))
               for y in sorted(set(yrs))}
    rng = random.Random(7)
    idx_by_y = {}
    for i, y in enumerate(yrs):
        idx_by_y.setdefault(y, []).append(i)
    ks = {"ALL": 0, "IS": 0, "HO": 0}
    n = 1000
    for _ in range(n):
        ws = list(w)
        for y, ids in idx_by_y.items():
            vals = [w[i] for i in ids]
            rng.shuffle(vals)
            for i, v in zip(ids, vals):
                ws[i] = v
        s = score(ws)
        for k in ks:
            ks[k] += s[k] >= tilt[k]
    p = {k: round((v + 1) / (n + 1), 3) for k, v in ks.items()}
    res = {"mode": a.mode, "cuts": cuts, "n": len(T), "base": base, "tilt": tilt, "p_shuffle": p,
           "dd_base": dd(x), "dd_tilt": dd([a * b for a, b in zip(w, x)]),
           "years_not_worse": sum(1 for b, t in by_year.values() if t >= b - 0.5), "by_year": by_year}
    print(json.dumps(res, indent=1, default=lambda v: round(v, 2)))
    if a.save:
        open(a.save, "w").write(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
