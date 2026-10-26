"""T45 scoring — phantom re-score of the base trade lists per PREREG.md, trade-matched null, engine check.

  .venv/bin/python research/T45_range_used/score.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
ENGINE = {"ASIA": "PH_asia", "LONDON": "PH_london", "NEWYORK": "PH_ny_c2"}
DEFS = ("ru20", "ru10")


def load(name):
    out = []
    for r in csv.DictReader(open(HERE / "runs" / f"{name}.csv")):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill=r["fill_dt"], setup=r["setup_dt"], side=r["side"], net=float(r["net_rr"]),
                        rr=float(r["rr"]), win=r["outcome"] == "win", loss=r["outcome"] == "loss",
                        half="IS" if f < SPLIT else "HO", year=f.year))
    return out


def wr(L):
    d = sum(x["win"] or x["loss"] for x in L)
    return round(100 * sum(x["win"] for x in L) / d, 1) if d else None


def main():
    thr = json.loads((HERE / "thresholds.json").read_text())
    feats = json.loads((HERE / "features.json").read_text())
    res = {}
    for mk, name in CELLS.items():
        T = load(name)
        Fm = feats[mk]
        assert len(Fm) == len(T) and all(a["setup"] == b["setup"] and a["fill"] == b["fill"] for a, b in zip(Fm, T))
        net = np.array([x["net"] for x in T]); half = np.array([x["half"] for x in T])
        res[mk] = {"base": {h: round(float(net[(half == h) if h != "ALL" else slice(None)].sum()), 2)
                            for h in ("ALL", "IS", "HO")}, "n": len(T)}
        for d in DEFS:
            t = thr[mk][d]["thr"]
            flag = np.array([f[d] >= t for f in Fm])
            F = [x for x, g in zip(T, flag) if g]; K = [x for x, g in zip(T, flag) if not g]
            r = {"thr": t}
            for h in ("ALL", "IS", "HO"):
                Fh = [x for x in F if h == "ALL" or x["half"] == h]; Kh = [x for x in K if h == "ALL" or x["half"] == h]
                r[h] = dict(n_flag=len(Fh), flag_net=round(sum(x["net"] for x in Fh), 2), flag_wr=wr(Fh),
                            gain=round(-sum(x["net"] for x in Fh), 2), on=round(sum(x["net"] for x in Kh), 2),
                            kept_wr=wr(Kh), base_wr=wr(Fh + Kh),
                            flag_R_per_t=round(sum(x["net"] for x in Fh) / max(1, len(Fh)), 4),
                            kept_R_per_t=round(sum(x["net"] for x in Kh) / max(1, len(Kh)), 4))
                for sd in ("long", "short"):
                    Fs = [x for x in Fh if x["side"] == sd]; Ks = [x for x in Kh if x["side"] == sd]
                    r[h][sd] = dict(n_flag=len(Fs), flag_net=round(sum(x["net"] for x in Fs), 2), flag_wr=wr(Fs),
                                    kept_n=len(Ks), kept_net=round(sum(x["net"] for x in Ks), 2))
            r["years"] = {y: round(-sum(x["net"] for x in F if x["year"] == y), 2) for y in YEARS}
            r["years_ok"] = sum(1 for v in r["years"].values() if v >= -0.5)
            r["kept_gross_per_t"] = round(sum(x["rr"] for x in K) / max(1, len(K)), 4)
            # trade-matched null: same flagged count per half, random subsets of that half's trades
            rng = np.random.default_rng(1)
            D = 2000
            sims = {}
            for h in ("IS", "HO"):
                idx = np.flatnonzero(half == h); k = int((flag & (half == h)).sum())
                pick = np.argpartition(rng.random((D, len(idx))), k - 1, axis=1)[:, :k]
                sims[h] = -net[idx][pick].sum(axis=1)
            sims["ALL"] = sims["IS"] + sims["HO"]
            r["p"] = {h: round(float((1 + (sims[h] >= r[h]["gain"] - 1e-9).sum()) / (D + 1)), 4) for h in ("ALL", "IS", "HO")}
            # POST-HOC (not pre-registered): reverse direction, flagged trades BETTER than random
            r["p_reverse_posthoc"] = {h: round(float((1 + (sims[h] <= r[h]["gain"] + 1e-9).sum()) / (D + 1)), 4) for h in ("ALL", "IS", "HO")}
            s1 = (r["IS"]["gain"] >= -3 and r["HO"]["gain"] >= -3 and max(r["IS"]["gain"], r["HO"]["gain"]) > 0
                  and r["years_ok"] >= 4 and r["kept_gross_per_t"] > 0
                  and r["IS"]["n_flag"] >= 20 and r["HO"]["n_flag"] >= 20)
            if mk.startswith("NEWYORK"):
                s1 = s1 and r["IS"]["on"] > 0 and r["HO"]["on"] > 0
            r["stage1"] = bool(s1)
            r["stage2"] = bool(s1 and r["p"]["ALL"] <= .05 and r["p"]["IS"] <= .10 and r["p"]["HO"] <= .10)
            # descriptive: IS terciles of the feature
            v_is = np.array([f[d] for f, x in zip(Fm, T) if x["half"] == "IS"])
            c1, c2 = np.quantile(v_is, [1 / 3, 2 / 3])
            terc = {}
            for h in ("IS", "HO"):
                for name_, lo, hi in (("low", -1, c1), ("mid", c1, c2), ("high", c2, 1e9)):
                    S = [x for f, x in zip(Fm, T) if x["half"] == h and lo <= f[d] < hi]
                    terc[f"{h}_{name_}"] = dict(n=len(S), net=round(sum(x["net"] for x in S), 2), wr=wr(S),
                                                R_per_t=round(sum(x["net"] for x in S) / max(1, len(S)), 4))
            r["terciles"] = terc
            r["_flagset"] = {(x["fill"], x["side"]) for x in F}
            res[mk][d] = r
        if "ru20" in res[mk] and "ru10" in res[mk]:
            P, C = res[mk]["ru20"], res[mk]["ru10"]
            P["cousin_ok"] = bool(C["IS"]["gain"] > 0 and C["HO"]["gain"] > 0)
            P["PASS"] = bool(P["stage2"] and P["cousin_ok"])
            P["weak"] = bool(P["PASS"] and P["p"]["ALL"] > 0.05 / 3)
    # engine confirmation
    for mk, name in ENGINE.items():
        jp = HERE / "runs" / f"{name}.json"
        if not jp.exists():
            res[mk]["engine"] = "not run"; continue
        J = json.loads(jp.read_text())
        booked = load(name)
        ph = list(csv.DictReader(open(HERE / "runs" / f"{name}_phantoms.csv")))
        base = load(CELLS[mk])
        P = res[mk]["ru20"]
        base_keys = [(x["fill"], x["side"], x["net"]) for x in base if (x["fill"], x["side"]) not in P["_flagset"]]
        book_keys = [(x["fill"], x["side"], x["net"]) for x in booked]
        ph_set = {(p["fill_dt"], p["side"]) for p in ph}
        res[mk]["engine"] = dict(code_version=J["code_version"], booked_n=len(booked),
                                 booked_net=round(sum(x["net"] for x in booked), 2),
                                 phantom_n=len(ph), phantom_net=round(sum(float(p["net_rr"]) for p in ph), 2),
                                 rescore_flag_n=P["ALL"]["n_flag"], rescore_flag_net=P["ALL"]["flag_net"],
                                 rescore_on=P["ALL"]["on"],
                                 booked_equals_base_minus_flagged=book_keys == base_keys,
                                 phantoms_equal_flagged=ph_set == P["_flagset"])
    for mk in res:
        for d in DEFS:
            res[mk][d].pop("_flagset", None)
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=str))
    for mk in res:
        print(f"\n== {mk}  base {res[mk]['base']}  n {res[mk]['n']}")
        for d in DEFS:
            r = res[mk][d]
            print(f" {d} thr {r['thr']:.4f}: " + " | ".join(
                f"{h} flag {r[h]['n_flag']}t {r[h]['flag_net']:+.1f}R wr {r[h]['flag_wr']} gain {r[h]['gain']:+.1f} ON {r[h]['on']:+.1f} p {r['p'][h]}"
                for h in ("ALL", "IS", "HO")))
            print(f"    years {r['years']} ok {r['years_ok']}  kept gross/t {r['kept_gross_per_t']}  s1 {r['stage1']} s2 {r['stage2']}"
                  + f" p_rev(post-hoc) {r['p_reverse_posthoc']}" + (f" cousin_ok {r.get('cousin_ok')} PASS {r.get('PASS')}" if d == "ru20" else ""))
            for h in ("ALL", "IS", "HO"):
                print(f"    {h} sides: " + "  ".join(f"{sd} flag {r[h][sd]['n_flag']}t {r[h][sd]['flag_net']:+.1f} (wr {r[h][sd]['flag_wr']}) kept {r[h][sd]['kept_n']}t {r[h][sd]['kept_net']:+.1f}" for sd in ("long", "short")))
            print("    terciles: " + "  ".join(f"{k} {v['n']}t {v['net']:+.1f} ({v['R_per_t']:+.3f}/t)" for k, v in r["terciles"].items()))
        if "engine" in res[mk]:
            print("  engine:", res[mk]["engine"])


if __name__ == "__main__":
    main()
