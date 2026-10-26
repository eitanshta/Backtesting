"""T46.C2 WO#13 analysis — per-run stats, occupancy accounting ON vs OFF, added-trade bootstrap, stage checks (raw).

  .venv/bin/python research/T46_ttrades_playbook/wave2/c2/analyze_c2.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs2"
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
MK = {"asia": "ASIA", "london": "LONDON", "ny_c2": "NEWYORK", "ny_noc2": "NEWYORK_noc2"}
TAGS = ("OFF", "ON", "ONLY", "MINAGE", "ANY")


def load(tag, m):
    p = RUNS / f"{tag}_{m}.csv"
    if not p.exists():
        return None
    out = []
    for r in csv.DictReader(open(p)):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill=r["fill_dt"], setup=r["setup_dt"], side=r["side"], net=float(r["net_rr"]), rr=float(r["rr"]),
                        r=float(r["r"]), outcome=r["outcome"], entry=r["entry"], src=r["gate_source"] or "None",
                        half="IS" if f < SPLIT else "HO", year=f.year))
    return out


def wr(L):
    d = sum(x["outcome"] in ("win", "loss") for x in L)
    return round(100 * sum(x["outcome"] == "win" for x in L) / d, 1) if d else None


def maxdd(L):
    pk = cum = dd = 0.0
    for x in sorted(L, key=lambda t: t["fill"]):
        cum += x["net"]; pk = max(pk, cum); dd = max(dd, pk - cum)
    return round(dd, 2)


def summ(T, J):
    s = {"n": len(T), "wr": wr(T), "net": round(sum(x["net"] for x in T), 2), "gross_per_t": round(sum(x["rr"] for x in T) / max(1, len(T)), 4)}
    for h in ("IS", "HO"):
        H = [x for x in T if x["half"] == h]
        s[h] = dict(n=len(H), net=round(sum(x["net"] for x in H), 2), wr=wr(H), dd=maxdd(H))
    s["years"] = {y: round(sum(x["net"] for x in T if x["year"] == y), 2) for y in YEARS}
    for sd in ("long", "short"):
        S = [x for x in T if x["side"] == sd]; s[sd] = dict(n=len(S), net=round(sum(x["net"] for x in S), 2))
    s["by_source"] = {}
    for src in sorted({x["src"] for x in T}):
        S = [x for x in T if x["src"] == src]
        s["by_source"][src] = {h: dict(n=len([x for x in S if h == "ALL" or x["half"] == h]),
                                      net=round(sum(x["net"] for x in S if h == "ALL" or x["half"] == h), 2),
                                      wr=wr([x for x in S if h == "ALL" or x["half"] == h]),
                                      gross_per_t=round(sum(x["rr"] for x in S if h == "ALL" or x["half"] == h) /
                                                        max(1, len([x for x in S if h == "ALL" or x["half"] == h])), 4))
                               for h in ("ALL", "IS", "HO")}
    rs = sorted(x["r"] for x in T)
    s["median_R"] = rs[len(rs) // 2] if rs else None
    s["share_R_lt_12"] = round(sum(v < 12 for v in rs) / max(1, len(rs)), 4)
    s["installed"] = J.get("setups_installed"); s["armed_by_source"] = J.get("armed_by_source"); s["code_version"] = J.get("code_version")
    s["no_gap_filtered"] = {k: v for k, v in (J.get("setup_filtered") or {}).items() if k.startswith("fvg|")}
    return s


def occupancy(ON, OFF):
    kon = {(x["setup"], x["side"]): x for x in ON}; koff = {(x["setup"], x["side"]): x for x in OFF}
    shared = set(kon) & set(koff)
    mism = [k for k in shared if (kon[k]["fill"], kon[k]["entry"], kon[k]["outcome"]) != (koff[k]["fill"], koff[k]["entry"], koff[k]["outcome"])]
    lost = [koff[k] for k in set(koff) - set(kon)]
    only_on = [kon[k] for k in set(kon) - set(koff)]
    added = [x for x in only_on if x["src"] == "ifvg"]
    other_new = [x for x in only_on if x["src"] != "ifvg"]
    o = {"shared": len(shared), "shared_mismatch": dict(n=len(mism), net_on=round(sum(kon[k]["net"] for k in mism), 2),
                                                          net_off=round(sum(koff[k]["net"] for k in mism), 2)),
         "lost": {h: dict(n=len([x for x in lost if h == "ALL" or x["half"] == h]), net=round(sum(x["net"] for x in lost if h == "ALL" or x["half"] == h), 2)) for h in ("ALL", "IS", "HO")},
         "added_ifvg": {h: dict(n=len([x for x in added if h == "ALL" or x["half"] == h]),
                                net=round(sum(x["net"] for x in added if h == "ALL" or x["half"] == h), 2),
                                wr=wr([x for x in added if h == "ALL" or x["half"] == h]),
                                gross_per_t=round(sum(x["rr"] for x in added if h == "ALL" or x["half"] == h) / max(1, len([x for x in added if h == "ALL" or x["half"] == h])), 4))
                        for h in ("ALL", "IS", "HO")},
         "new_non_ifvg": dict(n=len(other_new), net=round(sum(x["net"] for x in other_new), 2)),
         "ifvg_trades_total": len([x for x in ON if x["src"] == "ifvg"])}
    on_net = sum(x["net"] for x in ON); off_net = sum(x["net"] for x in OFF)
    o["reconcile"] = dict(on_minus_off=round(on_net - off_net, 2),
                          parts=round(sum(x["net"] for x in only_on) - sum(x["net"] for x in lost)
                                      + sum(kon[k]["net"] - koff[k]["net"] for k in mism), 2))
    return o, added


def bootstrap(added, OFF, D=5000, seed=1):
    rng = np.random.default_rng(seed)
    res = {}; sims = {}
    for h in ("IS", "HO"):
        pool = np.array([x["net"] for x in OFF if x["half"] == h]); k = len([x for x in added if x["half"] == h])
        obs = sum(x["net"] for x in added if x["half"] == h)
        sims[h] = np.array([pool[rng.integers(0, len(pool), k)].sum() for _ in range(D)]) if k else np.zeros(D)
        res[h] = dict(k=k, obs=round(obs, 2), p=round(float((1 + (sims[h] >= obs - 1e-9).sum()) / (D + 1)), 4),
                      p_rev=round(float((1 + (sims[h] <= obs + 1e-9).sum()) / (D + 1)), 4), null_mean=round(float(sims[h].mean()), 2))
    obs = sum(x["net"] for x in added); s = sims["IS"] + sims["HO"]
    res["ALL"] = dict(k=len(added), obs=round(obs, 2), p=round(float((1 + (s >= obs - 1e-9).sum()) / (D + 1)), 4),
                      p_rev=round(float((1 + (s <= obs + 1e-9).sum()) / (D + 1)), 4), null_mean=round(float(s.mean()), 2))
    return res


def main():
    res = {}
    for m, MKT in MK.items():
        R = {t: load(t, m) for t in TAGS}
        if R["OFF"] is None or R["ON"] is None:
            continue
        J = {t: json.loads((RUNS / f"{t}_{m}.json").read_text()) if (RUNS / f"{t}_{m}.json").exists() else {} for t in TAGS}
        S = {t: summ(R[t], J[t]) for t in TAGS if R[t] is not None}
        o = {"runs": S}
        boot = {}
        for t in ("ON", "ONLY", "MINAGE", "ANY"):
            if R[t] is None:
                continue
            occ, added = occupancy(R[t], R["OFF"])
            o[f"occupancy_{t}"] = occ
            boot[t] = bootstrap(added, R["OFF"])
        o["bootstrap"] = boot
        off, on = S["OFF"], S["ON"]
        d = {h: round(on[h]["net"] - off[h]["net"], 2) for h in ("IS", "HO")}
        yrs = sum(1 for y in YEARS if on["years"][y] >= off["years"][y] - 1e-9)
        add = o["occupancy_ON"]["added_ifvg"]
        s1 = (d["IS"] >= -3 and d["HO"] >= -3 and max(d.values()) > 0 and yrs >= 4 and on["gross_per_t"] > 0
              and add["IS"]["net"] > 0 and add["HO"]["net"] > 0 and add["IS"]["gross_per_t"] > 0 and add["HO"]["gross_per_t"] > 0)
        if MKT.startswith("NEWYORK"):
            s1 = s1 and on["IS"]["net"] > 0 and on["HO"]["net"] > 0
        chk = {"delta_ON_minus_OFF": d, "years_not_worse": yrs, "gross_per_t_ON": on["gross_per_t"], "stage1": bool(s1),
               "bootstrap_ON": boot["ON"]}
        if "ONLY" in S:
            chk["cousin_a_only_net"] = {h: S["ONLY"][h]["net"] for h in ("IS", "HO")}
        for t in ("MINAGE", "ANY"):
            if t in S:
                dd_ = {h: round(S[t][h]["net"] - off[h]["net"], 2) for h in ("IS", "HO")}
                chk[f"cousin_{t}_delta"] = dd_
                chk[f"cousin_{t}_sign_agrees"] = all((dd_[h] > 0) == (d[h] > 0) for h in ("IS", "HO"))
        yon = on["years"]; best = max(yon, key=yon.get)
        chk["tail"] = dict(gain=round(on["net"] - off["net"], 2), best_on_year=best,
                           gain_without_best_on_year=round((on["net"] - yon[best]) - (off["net"] - off["years"][best]), 2))
        chk["dd"] = {h: dict(on=on[h]["dd"], off=off[h]["dd"], ok=bool(on[h]["dd"] <= 2 * off[h]["dd"])) for h in ("IS", "HO")}
        o["checks"] = chk
        res[MKT] = o
        print(f"== {MKT}")
        for t, s in S.items():
            print(f"  {t:6s} n {s['n']:5d} wr {s['wr']} net {s['net']:+8.2f} IS {s['IS']['net']:+7.2f} HO {s['HO']['net']:+7.2f} dd {s['IS']['dd']}/{s['HO']['dd']} "
                  f"gross/t {s['gross_per_t']:+.4f} medR {s['median_R']} R<12 {s['share_R_lt_12']} inst {s['installed']} L {s['long']['net']:+.1f} S {s['short']['net']:+.1f} {s['code_version']}")
            print(f"         by_source { {k: (v['ALL']['n'], v['ALL']['net'], v['IS']['net'], v['HO']['net']) for k, v in s['by_source'].items()} } armed {s['armed_by_source']}")
            print(f"         years {s['years']}")
        for t in ("ON", "ONLY", "MINAGE", "ANY"):
            if f"occupancy_{t}" in o:
                oc = o[f"occupancy_{t}"]
                print(f"  occ {t}: shared {oc['shared']} mism {oc['shared_mismatch']} lost {oc['lost']} added {oc['added_ifvg']} new_non_ifvg {oc['new_non_ifvg']} reconcile {oc['reconcile']}")
                print(f"      bootstrap {boot[t]}")
        print(f"  checks: {json.dumps(chk, default=str)}")
    (HERE / "results_c2.json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
