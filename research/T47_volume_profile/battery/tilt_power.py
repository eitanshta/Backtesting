"""T47 WO#1 step 5b — VP1 size-tilt planted-effect power (PREREG §1.6 / §2.7). No real weight is scored.

Per market, 200 reps: the REAL multiset of vp1_n2 values (features_<M>.csv, values only — never joined to the
trades) is assigned to the base trades at RANDOM; weights 0.5 / 1.0 / 1.5 (n = 0 / 1 / >= 2) renormalised to mean
1; a copy of the base net R gets +delta R/t on the trades whose random n >= 1; the §2.7 tilt rule is run on it:
  gain_h = sum (w - 1) * net over half h (tilt - base); pass = gain_IS >= 0 and gain_HO >= 0 and one > 0,
  >= 4/7 years (2020-2026) gain_y >= -0.5, tilted-stream max drawdown <= 1.5 x base in each half,
  p_ALL <= .05, p_IS <= .10, p_HO <= .10 with p = (k+1)/(D+1) over weight shuffles within year x side strata.
Inside this power loop D = 300 shuffles (the real rule uses 1,000, seed 7) — declared. The 4-pt cousin is not
simulated, so the detection rate is an upper bound. Reads net_rr of the base list (allowed for this script only).
"""
import json, sys, time as _t
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
LISTS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
REPS, SHUF, SEED = 200, 300, 1
DELTAS = [0.0, 0.10, 0.20, 0.30]


def wmap(n):
    return np.where(n == 0, 0.5, np.where(n == 1, 1.0, 1.5))


def maxdd(x):
    c = np.cumsum(x)
    peak = np.maximum.accumulate(np.r_[0.0, c])[1:]
    return float(np.max(peak - c)) if len(c) else 0.0


def setup(mk):
    T = pd.read_csv(ROOT / "research/T45_range_used/runs" / f"{LISTS[mk]}.csv", usecols=["fill_dt", "side", "net_rr"])
    T["fill"] = pd.to_datetime(T["fill_dt"])
    T = T.sort_values("fill", kind="stable").reset_index(drop=True)
    nvals = pd.read_csv(HERE / f"features_{mk}.csv", usecols=["vp1_n2"])["vp1_n2"].to_numpy()   # the multiset only
    assert len(nvals) == len(T)
    half = np.where(T["fill"] < SPLIT, 0, 1)
    year = T["fill"].dt.year.to_numpy()
    side = (T["side"] == "long").to_numpy().astype(int)
    strata = (year - 2020) * 2 + side
    return dict(net=T["net_rr"].to_numpy(float), half=half, year=year, strata=strata, nvals=nvals)


def run_delta(D, delta, rng, reps=REPS):
    net0, half, year, strata, nvals = D["net"], D["half"], D["year"], D["strata"], D["nvals"]
    n = len(net0)
    sidx = np.argsort(strata, kind="stable")
    hits = dict(full=0, p_all=0, null_rule=0, stage1=0)
    for _ in range(reps):
        nr = rng.permutation(nvals)
        w = wmap(nr); w = w / w.mean()
        net = net0 + delta * (nr >= 1)
        g = {"IS": float(((w - 1) * net)[half == 0].sum()), "HO": float(((w - 1) * net)[half == 1].sum())}
        g["ALL"] = g["IS"] + g["HO"]
        gy = [float(((w - 1) * net)[year == y].sum()) for y in YEARS]
        dd_ok = all(maxdd((w * net)[half == h]) <= 1.5 * maxdd(net[half == h]) for h in (0, 1))
        s1 = g["IS"] >= 0 and g["HO"] >= 0 and max(g["IS"], g["HO"]) > 0 and sum(x >= -0.5 for x in gy) >= 4 and dd_ok
        order = np.argsort(strata[None, :] + rng.random((SHUF, n)), axis=1)
        Wn = np.empty((SHUF, n)); Wn[:, sidx] = w[order]
        contrib = (Wn - 1) * net[None, :]
        gn = {"IS": contrib[:, half == 0].sum(1), "HO": contrib[:, half == 1].sum(1)}
        gn["ALL"] = gn["IS"] + gn["HO"]
        p = {h: (1 + int((gn[h] >= g[h] - 1e-9).sum())) / (SHUF + 1) for h in ("ALL", "IS", "HO")}
        nr_ok = p["ALL"] <= .05 and p["IS"] <= .10 and p["HO"] <= .10
        hits["p_all"] += p["ALL"] <= .05; hits["null_rule"] += nr_ok; hits["stage1"] += s1; hits["full"] += s1 and nr_ok
    return {k: round(v / reps, 3) for k, v in hits.items()}


def main():
    t0 = _t.time()
    out = {"reps": REPS, "shuffles_in_loop": SHUF, "seed": SEED, "deltas": DELTAS, "markets": {}}
    for mk in LISTS:
        D = setup(mk)
        rng = np.random.default_rng(SEED)
        nv = D["nvals"]
        res = {"n": len(nv), "n_hist": {"0": int((nv == 0).sum()), "1": int((nv == 1).sum()), "2": int((nv == 2).sum()),
                                        "3+": int((nv >= 3).sum())},
               "share_ge2": round(float((nv >= 2).mean()), 4), "share_ge1": round(float((nv >= 1).mean()), 4),
               "detection": {}}
        for d in DELTAS:
            res["detection"][str(d)] = run_delta(D, d, rng)
            print(mk, d, res["detection"][str(d)], f"{_t.time() - t0:.0f}s", flush=True)
        # bisect the delta at which the FULL rule reaches 80 % (100 reps per probe, declared)
        lo, hi = 0.0, 1.0
        top = run_delta(D, hi, rng, reps=100)["full"]
        if top < 0.8:
            res["delta80_full"] = f"> {hi} (full-rule detection {top} at delta {hi})"
        else:
            for _ in range(7):
                mid = (lo + hi) / 2
                if run_delta(D, mid, rng, reps=100)["full"] >= 0.8: hi = mid
                else: lo = mid
            res["delta80_full"] = round(hi, 4)
        res["delta80_note"] = "bisection with 100 reps per probe, 300 shuffles"
        print(mk, "delta80", res["delta80_full"], flush=True)
        out["markets"][mk] = res
    out["seconds"] = round(_t.time() - t0, 1)
    (HERE / "power" / "tilt_power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
