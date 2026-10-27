"""T47 Wave E, WO#10 steps 1-2 — VP10 engine cell tables and P2-X diagnostics (ON = NODE_<m> vs OFF_<m>).

  .venv/bin/python research/T47_volume_profile/battery/e1_p2x.py

Reads the t27_c1 trade lists in runs/E1/ (v0.50.0+31b9df9). Net R per trade = the csv net_rr (t27_c1 / src.perf
friction). Conventions follow scripts/p2x_guards.py: concentration tail = top-5 % rr sum ON - top-5 % rr sum OFF;
best year = the year of the largest ON-OFF net difference; slippage stress = 2 ticks on stop losses, 4 ticks on
flattens (replacing the 1-tick base slip), commission unchanged, applied to ON and OFF alike.
-> results/E1/cells.json, results/E1/p2x.json
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs" / "E1"
RES = HERE / "results" / "E1"
PV, TICK, COMM = 20.0, 0.25, 2.86
SPLIT = "2023-06-01"
HALVES = ("ALL", "IS", "HO")
MK = ("asia", "london", "ny_c2", "ny_noc2")
CELLS = {m: ["OFF", "NODE", "NODE_a", "NODE_b"] + (["NODE_c", "NODE_lo", "NODE_hi"] if m in ("asia", "london") else [])
         for m in MK}


def load(name):
    T = []
    for r in csv.DictReader(open(RUNS / f"{name}.csv")):
        for k in ("entry", "stop", "tp", "r", "rr", "net_rr"):
            r[k] = float(r[k])
        r["half"] = "IS" if r["fill_dt"] < SPLIT else "HO"
        T.append(r)
    return T


def stamp(name):
    d = json.load(open(RUNS / f"{name}.json"))
    return d["code_version"], d["override"], d["last_bar"]


def H(T, h):
    return T if h == "ALL" else [t for t in T if t["half"] == h]


def maxdd(xs):
    pk = cum = dd = 0.0
    for x in xs:
        cum += x; pk = max(pk, cum); dd = max(dd, pk - cum)
    return dd


def maxcl(T):
    best = cur = 0
    for t in T:
        cur = cur + 1 if t["outcome"] == "loss" else 0
        best = max(best, cur)
    return best


def stressed(t):
    sl = 2.0 if t["outcome"] == "loss" else (4.0 if t["outcome"] == "flatten" else 0.0)
    return t["rr"] - (COMM + sl * TICK * PV) / (t["r"] * PV)


def table(T):
    out = {}
    for h in HALVES:
        S = H(T, h)
        w = sum(t["outcome"] == "win" for t in S); l = sum(t["outcome"] == "loss" for t in S)
        net = sum(t["net_rr"] for t in S)
        months = defaultdict(float)
        for t in S:
            months[t["fill_dt"][:7]] += t["net_rr"]
        node = [t for t in S if t.get("vp_tp_src") == "node"]
        n12 = [t for t in node if abs(t["tp"] - t["entry"]) < 12.0]
        out[h] = dict(
            n=len(S), wr=round(100 * w / max(1, w + l), 2), gross=round(sum(t["rr"] for t in S), 2), net=round(net, 2),
            per=round(net / max(1, len(S)), 4), gross_per=round(sum(t["rr"] for t in S) / max(1, len(S)), 4),
            maxdd=round(maxdd([t["net_rr"] for t in S]), 2), max_consec_losses=maxcl(S),
            worst3_months=[(k, round(v, 2)) for k, v in sorted(months.items(), key=lambda kv: kv[1])[:3]],
            years={y: round(sum(t["net_rr"] for t in S if t["fill_dt"][:4] == str(y)), 2) for y in range(2020, 2027)}
            if h == "ALL" else None,
            sides={sd: dict(n=sum(t["side"] == sd for t in S), net=round(sum(t["net_rr"] for t in S if t["side"] == sd), 2))
                   for sd in ("long", "short")},
            exit_mix=dict(Counter(t["exit_kind"] for t in S)),
            node_n=len(node), node_vp_tp_r_mean=round(sum(float(t["vp_tp_r"]) for t in node) / len(node), 4) if node else None,
            node_lt12_n=len(n12), node_lt12_net=round(sum(t["net_rr"] for t in n12), 2),
            stress_net=round(sum(stressed(t) for t in S), 2))
    return out


def p2x(off, on, m, cells):
    r = {}
    g = {h: round(sum(t["net_rr"] for t in H(on, h)) - sum(t["net_rr"] for t in H(off, h)), 2) for h in HALVES}
    yd = {y: round(sum(t["net_rr"] for t in on if t["fill_dt"][:4] == str(y))
                   - sum(t["net_rr"] for t in off if t["fill_dt"][:4] == str(y)), 2) for y in range(2020, 2027)}
    r["1_gain"] = dict(gain=g, years_diff=yd, years_not_worse=sum(v >= -0.5 for v in yd.values()),
                       on_gross_per_t={h: round(sum(t["rr"] for t in H(on, h)) / max(1, len(H(on, h))), 4) for h in HALVES})
    top = lambda T: sum(sorted((t["rr"] for t in T), reverse=True)[:max(1, len(T) // 20)])
    best = max(yd, key=yd.get)
    r["2_concentration"] = dict(top5_rr_on=round(top(on), 2), top5_rr_off=round(top(off), 2),
                                tail_gain=round(top(on) - top(off), 2), gain=g["ALL"],
                                tail_share_of_gain=round((top(on) - top(off)) / g["ALL"], 3) if g["ALL"] else None,
                                best_year=best, best_year_diff=yd[best], gain_without_best_year=round(g["ALL"] - yd[best], 2))
    r["3_drawdown"] = {h: dict(dd_on=round(maxdd([t["net_rr"] for t in H(on, h)]), 2),
                               dd_off=round(maxdd([t["net_rr"] for t in H(off, h)]), 2),
                               ratio=round(maxdd([t["net_rr"] for t in H(on, h)]) / max(1e-9, maxdd([t["net_rr"] for t in H(off, h)])), 3),
                               mcl_on=maxcl(H(on, h)), mcl_off=maxcl(H(off, h)),
                               worst3_on=cells["NODE"][h]["worst3_months"], worst3_off=cells["OFF"][h]["worst3_months"])
                       for h in HALVES}
    r["4_slippage_stress"] = {h: dict(on=round(sum(stressed(t) for t in H(on, h)), 2),
                                      off=round(sum(stressed(t) for t in H(off, h)), 2),
                                      diff=round(sum(stressed(t) for t in H(on, h)) - sum(stressed(t) for t in H(off, h)), 2))
                              for h in HALVES}
    ko = {(t["setup_dt"], t["side"]): t for t in off}
    kn = {(t["setup_dt"], t["side"]): t for t in on}
    assert len(ko) == len(off) and len(kn) == len(on), "duplicate (setup_dt, side) keys"
    shared = [(ko[k], kn[k]) for k in ko if k in kn]
    lost = [ko[k] for k in ko if k not in kn]
    adm = [kn[k] for k in kn if k not in ko]
    dec = {}
    for h in HALVES:
        S = [(a, b) for a, b in shared if h == "ALL" or a["half"] == h]
        L = H(lost, h); A = H(adm, h)
        d = sum(b["net_rr"] - a["net_rr"] for a, b in S)
        dec[h] = dict(shared_n=len(S), shared_off_net=round(sum(a["net_rr"] for a, b in S), 2),
                      shared_on_net=round(sum(b["net_rr"] for a, b in S), 2), shared_delta=round(d, 2),
                      shared_delta_per_t=round(d / max(1, len(S)), 4),
                      shared_same_fill=sum(a["fill_dt"] == b["fill_dt"] for a, b in S),
                      lost_n=len(L), lost_off_net=round(sum(t["net_rr"] for t in L), 2),
                      admitted_n=len(A), admitted_on_net=round(sum(t["net_rr"] for t in A), 2),
                      decomposed_gain=round(d - sum(t["net_rr"] for t in L) + sum(t["net_rr"] for t in A), 2))
    r["5_slot_split"] = dec
    r["6_cousin_shape"] = {c: {h: cells[c][h]["net"] for h in HALVES} for c in
                           ["OFF", "NODE_lo", "NODE", "NODE_hi", "NODE_a", "NODE_b", "NODE_c"] if c in cells}
    B = [("0.7-0.8", .7 - 1e-9, .8), ("0.8-1.0", .8, 1.0), ("1.0-1.5", 1.0, 1.5), ("1.5-2.0", 1.5, 2.0 + 1e-9)]
    bk = {}
    for h in HALVES:
        for lab, a_, b_ in B:
            S = [(a, b) for a, b in shared if (h == "ALL" or a["half"] == h) and b.get("vp_tp_src") == "node"
                 and a_ <= float(b["vp_tp_r"]) < b_]
            d = sum(b["net_rr"] - a["net_rr"] for a, b in S)
            bk[f"{h}_{lab}"] = dict(n=len(S), delta=round(d, 2), delta_per_t=round(d / max(1, len(S)), 4),
                                    on_wr=round(100 * sum(b["outcome"] == "win" for a, b in S)
                                                / max(1, sum(b["outcome"] in ("win", "loss") for a, b in S)), 1),
                                    off_wr=round(100 * sum(a["outcome"] == "win" for a, b in S)
                                                 / max(1, sum(a["outcome"] in ("win", "loss") for a, b in S)), 1))
        S = [(a, b) for a, b in shared if (h == "ALL" or a["half"] == h) and b.get("vp_tp_src") != "node"]
        bk[f"{h}_non_node"] = dict(n=len(S), delta=round(sum(b["net_rr"] - a["net_rr"] for a, b in S), 2))
    r["7_distance_buckets_shared"] = bk
    return r


def main():
    cells, out = {}, {}
    for m in MK:
        C = {}
        for c in CELLS[m]:
            name = f"{c}_{m}"
            T = load(name)
            C[c] = table(T)
            C[c]["stamp"], C[c]["override"], C[c]["last_bar"] = stamp(name)
            C[c]["_T"] = T
        out[m] = p2x(C["OFF"]["_T"], C["NODE"]["_T"], m, C)
        for c in C:
            C[c].pop("_T")
        cells[m] = C
    (RES / "cells.json").write_text(json.dumps(cells, indent=1, default=str))
    (RES / "p2x.json").write_text(json.dumps(out, indent=1, default=str))
    for m in MK:
        print(f"\n===== {m}")
        for c, v in cells[m].items():
            print(f" {c:8s} {v['stamp']} " + " | ".join(
                f"{h} {v[h]['n']}t WR {v[h]['wr']} g {v[h]['gross']:+.1f} net {v[h]['net']:+.1f} ({v[h]['per']:+.4f}) "
                f"dd {v[h]['maxdd']} mcl {v[h]['max_consec_losses']}" for h in HALVES))
            a = v["ALL"]
            print(f"          yrs {a['years']} sides {a['sides']} exits {a['exit_mix']} node {a['node_n']} "
                  f"mean_r {a['node_vp_tp_r_mean']} lt12 {a['node_lt12_n']} ({a['node_lt12_net']:+.1f}) "
                  f"worst3 {a['worst3_months']} stress {a['stress_net']}")
        print(json.dumps(out[m], indent=None, default=str))


if __name__ == "__main__":
    main()
