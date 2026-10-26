"""T47 WO#7 Part B — VP1 confluence size tilt, exact re-score on the fixed base lists (PREREG §2.7).

w = 0.5 / 1.0 / 1.5 for n = 0 / 1 / >= 2 (cousin n4; report rows: prior-profiles-only n, 2-class 0.5 / 1.0), joined
on setup_dt + side, renormalised to mean 1 over each market list. gain = sum w*net - sum net (ALL / IS / HO, per year;
years_ok = gain_y >= -0.5); max drawdown tilted vs base per half; stage 1 (tilt) = gain_IS >= 0 and gain_HO >= 0 and
one > 0 and years_ok >= 4 and dd_tilt <= 1.5 x dd_base per half. Null: weights shuffled within year x side strata,
1,000 draws, seed 7, p = (k+1)/(n+1).

  .venv/bin/python research/T47_volume_profile/battery/tilt_score.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
LISTS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}


def maxdd(x):
    c = np.cumsum(x); pk = np.maximum.accumulate(np.r_[0.0, c])[1:]
    return float(np.max(np.r_[0.0, pk - c]))


def score(net, half, year, side, w, D=1000, seed=7):
    w = w / w.mean()
    out = {}
    for h in ("ALL", "IS", "HO"):
        m = np.ones(len(net), bool) if h == "ALL" else (half == h)
        out[h] = dict(base=round(float(net[m].sum()), 2), tilt=round(float((w * net)[m].sum()), 2),
                      gain=round(float(((w - 1) * net)[m].sum()), 2))
    out["years"] = {int(y): round(float(((w - 1) * net)[year == y].sum()), 2) for y in YEARS}
    out["years_ok"] = sum(1 for v in out["years"].values() if v >= -0.5)
    out["dd"] = {h: dict(base=round(maxdd(net[half == h]), 2), tilt=round(maxdd((w * net)[half == h]), 2)) for h in ("IS", "HO")}
    dd_ok = all(out["dd"][h]["tilt"] <= 1.5 * out["dd"][h]["base"] for h in ("IS", "HO"))
    gi, gh = out["IS"]["gain"], out["HO"]["gain"]
    out["stage1"] = bool(gi >= 0 and gh >= 0 and max(gi, gh) > 0 and out["years_ok"] >= 4 and dd_ok)
    rng = np.random.default_rng(seed)
    strata = [np.flatnonzero((year == y) & (side == s)) for y in YEARS for s in ("long", "short")]
    sims = {h: np.empty(D) for h in ("ALL", "IS", "HO")}
    for d in range(D):
        ws = w.copy()
        for idx in strata:
            if len(idx) > 1:
                ws[idx] = ws[rng.permutation(idx)]
        g = (ws - 1) * net
        sims["ALL"][d] = g.sum(); sims["IS"][d] = g[half == "IS"].sum(); sims["HO"][d] = g[half == "HO"].sum()
    out["p"] = {h: round(float((1 + (sims[h] >= out[h]["gain"] - 1e-9).sum()) / (D + 1)), 4) for h in ("ALL", "IS", "HO")}
    out["p_reverse"] = {h: round(float((1 + (sims[h] <= out[h]["gain"] + 1e-9).sum()) / (D + 1)), 4) for h in ("ALL", "IS", "HO")}
    return out


def main():
    res = {}
    for mk, name in LISTS.items():
        T = list(csv.DictReader(open(ROOT / "research/T45_range_used/runs" / f"{name}.csv")))
        F = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / f"features_{mk}.csv"))}
        net = np.array([float(t["net_rr"]) for t in T])
        half = np.array(["IS" if datetime.fromisoformat(t["fill_dt"]) < SPLIT else "HO" for t in T])
        year = np.array([datetime.fromisoformat(t["fill_dt"]).year for t in T])
        side = np.array([t["side"] for t in T])
        n = lambda col: np.array([int(F[(t["setup_dt"], t["side"])][col]) for t in T])
        n2, n4, n2p = n("vp1_n2"), n("vp1_n4"), n("vp1_n2_prior")
        three = lambda x: np.where(x == 0, 0.5, np.where(x == 1, 1.0, 1.5))
        rows = {"primary_n2": three(n2), "cousin_n4": three(n4), "prior_only_n2": three(n2p),
                "two_class_n2": np.where(n2 == 0, 0.5, 1.0)}
        res[mk] = {k: score(net, half, year, side, w.astype(float)) for k, w in rows.items()}
        res[mk]["n_hist"] = {"0": int((n2 == 0).sum()), "1": int((n2 == 1).sum()), "2+": int((n2 >= 2).sum())}
        for k, v in res[mk].items():
            if k == "n_hist":
                continue
            print(f"{mk:12s} {k:14s} base {v['ALL']['base']:+8.2f} tilt {v['ALL']['tilt']:+8.2f} gain ALL {v['ALL']['gain']:+7.2f} "
                  f"IS {v['IS']['gain']:+6.2f} HO {v['HO']['gain']:+6.2f} years_ok {v['years_ok']} dd {v['dd']} s1 {v['stage1']} "
                  f"p {v['p']} rev {v['p_reverse']}")
            print(f"{'':12s} years {v['years']}")
    (HERE / "results").mkdir(exist_ok=True)
    for mk in res:
        (HERE / "results" / f"results_VP1_{mk}.json").write_text(json.dumps(res[mk], indent=1))


if __name__ == "__main__":
    main()
