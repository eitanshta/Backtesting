"""T47 Wave E.3 (VP11) WO#15 steps 2-3 — cell tables and P2-X diagnostics (NODE vs OFF, (c) vs OFF) per market.

  .venv/bin/python research/T47_volume_profile/battery/e3_p2x.py

Inputs runs/E3/{V521OFF,NODE,NODE_a,NODE_b,NODE_c,NODE_r}_<m>.csv (v0.52.1+bf6b39a, t27_c1 --trades-out, net_rr with the
t27_c1 friction) + runs/E3/VETO_<m>.csv (the fill-time floor vetoes of the NODE run, e3_events.py).
Conventions as e1_p2x (WR = W/(W+L); dd on the net sequence in exit order; tail = top-5 % rr ON - top-5 % rr OFF;
best year = largest ON-OFF year; stress = 2 ticks on stops / 4 on flattens instead of the 1-tick base slip).
Decomposition on (setup_dt, side): dropped = OFF trades not in ON whose fill matches a floor veto of the ON run (the
veto part = -their OFF net); lost = other OFF-only trades (slot); admitted = ON-only; shared changed = stop differs
(tighter / wider node stops) -> dR; shared unchanged -> dR (should be ~0).
-> results/E3/cells.json, results/E3/p2x.json
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS, RES = HERE / "runs" / "E3", HERE / "results" / "E3"
PV, TICK, COMM = 20.0, 0.25, 2.86
SPLIT = "2023-06-01"
HALVES = ("ALL", "IS", "HO")
MK = ("asia", "london", "ny_c2", "ny_noc2")
CELLS = ("V521OFF", "NODE", "NODE_a", "NODE_b", "NODE_c", "NODE_r")


def load(name):
    T = []
    for r in csv.DictReader(open(RUNS / f"{name}.csv")):
        for k in ("entry", "stop", "tp", "r", "rr", "net_rr"):
            r[k] = float(r[k])
        r["half"] = "IS" if r["fill_dt"] < SPLIT else "HO"
        T.append(r)
    return T


def H(T, h):
    return T if h == "ALL" else [t for t in T if t["half"] == h]


def maxdd(xs):
    pk = cum = dd = 0.0
    for x in xs:
        cum += x; pk = max(pk, cum); dd = max(dd, pk - cum)
    return dd


def mcl(T):
    b = c = 0
    for t in T:
        c = c + 1 if t["outcome"] == "loss" else 0
        b = max(b, c)
    return b


def wr(T):
    w = sum(t["outcome"] == "win" for t in T); l = sum(t["outcome"] == "loss" for t in T)
    return round(100 * w / (w + l), 2) if (w + l) else None


def stressed(t):
    sl = 2.0 if t["outcome"] == "loss" else (4.0 if t["outcome"] == "flatten" else 0.0)
    return t["rr"] - (COMM + sl * TICK * PV) / (t["r"] * PV)


def q(xs):
    return {f"p{int(p * 100)}": round(float(np.quantile(xs, p)), 2) for p in (.1, .5, .9)} if xs else None


def ek(k):
    return {"TP": "target", "SL": "stop", "max_hold": "max_hold"}.get(k, "flatten")


def table(T, meta):
    out = {"stamp": meta["code_version"], "override": meta["override"],
           "rejected_by_reason": meta.get("rejected_by_reason")}
    for h in HALVES:
        S = H(T, h)
        net = sum(t["net_rr"] for t in S)
        months = defaultdict(float)
        for t in S:
            months[t["fill_dt"][:7]] += t["net_rr"]
        nd = [t for t in S if t.get("vp_stop_src") == "node"]
        out[h] = dict(n=len(S), wr=wr(S), gross=round(sum(t["rr"] for t in S), 2), net=round(net, 2),
                      per=round(net / len(S), 4) if S else None,
                      gross_per=round(sum(t["rr"] for t in S) / len(S), 4) if S else None,
                      maxdd=round(maxdd([t["net_rr"] for t in S]), 2), max_consec_losses=mcl(S),
                      worst3_months=[(k, round(v, 2)) for k, v in sorted(months.items(), key=lambda kv: kv[1])[:3]],
                      years={y: round(sum(t["net_rr"] for t in S if t["fill_dt"][:4] == str(y)), 2)
                             for y in range(2020, 2027)} if h == "ALL" else None,
                      sides={sd: dict(n=sum(t["side"] == sd for t in S),
                                      net=round(sum(t["net_rr"] for t in S if t["side"] == sd), 2)) for sd in ("long", "short")},
                      exit_mix=dict(Counter(ek(t["exit_kind"]) for t in S)), R=q([t["r"] for t in S]),
                      node_stop_n=len(nd), node_stop_share=round(len(nd) / len(S), 4) if S else None,
                      node_tighter=sum(float(t["vp_r_ratio"]) < 1 for t in nd),
                      node_wider=sum(float(t["vp_r_ratio"]) > 1 for t in nd),
                      fallbacks_swing_floor=sum(t.get("vp_stop_src") == "swing_floor" for t in S),
                      stress_net=round(sum(stressed(t) for t in S), 2))
    return out


def p2x(off, on, C, on_name, m):
    r = {}
    g = {h: round(C[on_name][h]["net"] - C["V521OFF"][h]["net"], 2) for h in HALVES}
    yd = {y: round(C[on_name]["ALL"]["years"][y] - C["V521OFF"]["ALL"]["years"][y], 2) for y in range(2020, 2027)}
    r["1_gain"] = dict(gain=g, years_diff=yd, years_not_worse=sum(v >= -0.5 for v in yd.values()),
                       on_gross_per_t={h: C[on_name][h]["gross_per"] for h in HALVES})
    top = lambda T: sum(sorted((t["rr"] for t in T), reverse=True)[:max(1, len(T) // 20)])
    best = max(yd, key=yd.get)
    r["2_tail"] = dict(top5_rr_on=round(top(on), 2), top5_rr_off=round(top(off), 2), tail_gain=round(top(on) - top(off), 2),
                       gain=g["ALL"], tail_share_of_gain=round((top(on) - top(off)) / g["ALL"], 3) if g["ALL"] else None,
                       best_year=best, best_year_diff=yd[best], gain_without_best_year=round(g["ALL"] - yd[best], 2))
    r["3_drawdown"] = {h: dict(dd_on=C[on_name][h]["maxdd"], dd_off=C["V521OFF"][h]["maxdd"],
                               ratio=round(C[on_name][h]["maxdd"] / C["V521OFF"][h]["maxdd"], 3),
                               mcl_on=C[on_name][h]["max_consec_losses"], mcl_off=C["V521OFF"][h]["max_consec_losses"],
                               worst3_on=C[on_name][h]["worst3_months"], worst3_off=C["V521OFF"][h]["worst3_months"])
                       for h in HALVES}
    r["4_stress"] = {h: dict(on=C[on_name][h]["stress_net"], off=C["V521OFF"][h]["stress_net"],
                             diff=round(C[on_name][h]["stress_net"] - C["V521OFF"][h]["stress_net"], 2)) for h in HALVES}
    veto = set()
    if on_name == "NODE":
        veto = {(row["dt"], row["side"], float(row["line"])) for row in csv.DictReader(open(RUNS / f"VETO_{m}.csv"))}
    ko = {(t["setup_dt"], t["side"]): t for t in off}
    kn = {(t["setup_dt"], t["side"]): t for t in on}
    assert len(ko) == len(off) and len(kn) == len(on)
    dec = {}
    rb = {}
    for h in HALVES:
        sh = [(ko[k], kn[k]) for k in ko if k in kn and (h == "ALL" or ko[k]["half"] == h)]
        oonly = [ko[k] for k in ko if k not in kn and (h == "ALL" or ko[k]["half"] == h)]
        dropped = [t for t in oonly if (t["fill_dt"], t["side"], t["entry"]) in veto]
        lost = [t for t in oonly if (t["fill_dt"], t["side"], t["entry"]) not in veto]
        adm = [kn[k] for k in kn if k not in ko and (h == "ALL" or kn[k]["half"] == h)]
        chg = [(a, b) for a, b in sh if a["stop"] != b["stop"]]
        unc = [(a, b) for a, b in sh if a["stop"] == b["stop"]]
        tight = [(a, b) for a, b in chg if b["r"] < a["r"]]
        wide = [(a, b) for a, b in chg if b["r"] > a["r"]]
        d = lambda P: round(sum(b["net_rr"] - a["net_rr"] for a, b in P), 2)
        dec[h] = dict(dropped_veto_n=len(dropped), dropped_off_net=round(sum(t["net_rr"] for t in dropped), 2),
                      veto_part=round(-sum(t["net_rr"] for t in dropped), 2),
                      changed_n=len(chg), stop_part=d(chg), tighter_n=len(tight), tighter_dR=d(tight),
                      wider_n=len(wide), wider_dR=d(wide), unchanged_n=len(unc), unchanged_dR=d(unc),
                      unchanged_same_fill=sum(a["fill_dt"] == b["fill_dt"] for a, b in unc),
                      lost_n=len(lost), lost_off_net=round(sum(t["net_rr"] for t in lost), 2),
                      admitted_n=len(adm), admitted_on_net=round(sum(t["net_rr"] for t in adm), 2),
                      decomposed_gain=round(-sum(t["net_rr"] for t in dropped) + d(chg) + d(unc)
                                            - sum(t["net_rr"] for t in lost) + sum(t["net_rr"] for t in adm), 2))
        for lab, lo, hi in (("<.5", 0, .5), (".5-1", .5, 1.0), ("1-1.5", 1.0, 1.5), ("1.5-2", 1.5, 2.0 + 1e-9),
                            (">2", 2.0 + 1e-9, 1e9)):
            P = [(a, b) for a, b in chg if lo <= b["r"] / a["r"] < hi]
            rb[f"ratio_{h}_{lab}"] = dict(n=len(P), dR=d(P), per=round(d(P) / len(P), 4) if P else None)
        for lab, lo, hi in (("12-15", 12, 15), ("15-20", 15, 20), ("20-30", 20, 30), (">30", 30, 1e9)):
            P = [(a, b) for a, b in chg if lo <= b["r"] < hi]
            rb[f"Rnode_{h}_{lab}"] = dict(n=len(P), dR=d(P), per=round(d(P) / len(P), 4) if P else None)
    r["5_decomposition"] = dec
    r["6_cousin_shape"] = {c: {h: C[c][h]["net"] for h in HALVES} for c in ("V521OFF", "NODE_b", "NODE", "NODE_a", "NODE_c", "NODE_r")}
    r["7_dR_buckets_changed"] = rb
    return r


def main():
    cells, out = {}, {}
    for m in MK:
        C, T = {}, {}
        for c in CELLS:
            T[c] = load(f"{c}_{m}")
            C[c] = table(T[c], json.load(open(RUNS / f"{c}_{m}.json")))
        cells[m] = C
        out[m] = {"NODE": p2x(T["V521OFF"], T["NODE"], C, "NODE", m), "NODE_c": p2x(T["V521OFF"], T["NODE_c"], C, "NODE_c", m)}
    (RES / "cells.json").write_text(json.dumps(cells, indent=1, default=str))
    (RES / "p2x.json").write_text(json.dumps(out, indent=1, default=str))
    for m in MK:
        print(f"\n===== {m}")
        for c, v in cells[m].items():
            print(f" {c:8s} {v['stamp']} rej {v['rejected_by_reason']}")
            for h in HALVES:
                x = v[h]
                print(f"   {h}: n {x['n']} WR {x['wr']} g {x['gross']:+.1f} net {x['net']:+.1f} ({x['per']:+.4f}) dd {x['maxdd']} "
                      f"mcl {x['max_consec_losses']} exits {x['exit_mix']} R {x['R']} node {x['node_stop_n']} ({x['node_stop_share']}) "
                      f"T/W {x['node_tighter']}/{x['node_wider']} fb {x['fallbacks_swing_floor']} stress {x['stress_net']} "
                      f"sides {x['sides']} worst3 {x['worst3_months']}")
            print(f"   years {v['ALL']['years']}")
        for arm in ("NODE", "NODE_c"):
            print(f" -- P2X {arm}: {json.dumps(out[m][arm], default=str)}")


if __name__ == "__main__":
    main()
