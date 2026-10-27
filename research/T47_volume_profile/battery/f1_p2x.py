"""T47 Wave F.1 (VP-X1) WO#19 — cell tables, P2-X diagnostics (RECL vs OFF, RECL_b vs OFF), next-open stress row and
the re-score nulls.

  .venv/bin/python research/T47_volume_profile/battery/f1_p2x.py

Inputs: runs/F1/{OFF,RECL,RECL_a,RECL_b,RECL_f}_<m>.csv (v0.54.0, t27_c1 --trades-out), runs/F1/{REC,RECX}_<m>.csv
(record runs: which OFF trades the exit fires on), results/F1/rescore_{REC,RECX}[_nextopen]_<M>.csv and
null_sims_{REC,RECX}_<M>.npy (rescore_vpx1.py). Conventions as e3_p2x (WR = W/(W+L); dd on the net sequence; tail =
top-5 % rr ON - OFF; stress = 2 ticks on stop losses / 4 on every flatten incl. vp_reclaim instead of the 1-tick base).
-> results/F1/cells.json, results/F1/p2x.json, results/F1/rescore_null.json
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS, RES = HERE / "runs" / "F1", HERE / "results" / "F1"
PV, TICK, COMM = 20.0, 0.25, 2.86
SPLIT = "2023-06-01"
HALVES = ("ALL", "IS", "HO")
MK = {"asia": "ASIA", "london": "LONDON", "ny_c2": "NEWYORK", "ny_noc2": "NEWYORK_noc2"}
CELLS = ("OFF", "RECL", "RECL_a", "RECL_b", "RECL_f")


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


def ek(k):
    return {"TP": "target", "SL": "stop", "max_hold": "max_hold", "vp_reclaim": "vp_reclaim"}.get(k, "flatten")


def table(T):
    out = {}
    for h in HALVES:
        S = H(T, h)
        net = sum(t["net_rr"] for t in S)
        months = defaultdict(float)
        for t in S:
            months[t["fill_dt"][:7]] += t["net_rr"]
        F = [t for t in S if t.get("vpx_fired") == "1"]
        NF = [t for t in S if t.get("vpx_fired") != "1"]
        out[h] = dict(n=len(S), wr=wr(S), gross=round(sum(t["rr"] for t in S), 2), net=round(net, 2),
                      per=round(net / len(S), 4) if S else None,
                      gross_per=round(sum(t["rr"] for t in S) / len(S), 4) if S else None,
                      maxdd=round(maxdd([t["net_rr"] for t in S]), 2), max_consec_losses=mcl(S),
                      worst3_months=[(k, round(v, 2)) for k, v in sorted(months.items(), key=lambda kv: kv[1])[:3]],
                      years={y: round(sum(t["net_rr"] for t in S if t["fill_dt"][:4] == str(y)), 2)
                             for y in range(2020, 2027)} if h == "ALL" else None,
                      sides={sd: dict(n=sum(t["side"] == sd for t in S),
                                      net=round(sum(t["net_rr"] for t in S if t["side"] == sd), 2)) for sd in ("long", "short")},
                      exit_mix=dict(Counter(ek(t["exit_kind"]) for t in S)),
                      fired=len(F), fired_net=round(sum(t["net_rr"] for t in F), 2),
                      bars_held_fired=round(float(np.mean([int(t["bars_held"]) for t in F])), 2) if F else None,
                      bars_held_not=round(float(np.mean([int(t["bars_held"]) for t in NF])), 2) if NF else None,
                      stress_net=round(sum(stressed(t) for t in S), 2))
    return out


def p2x(C, T, on, m, rec_tag):
    off_T, on_T = T["OFF"], T[on]
    r = {}
    g = {h: round(C[on][h]["net"] - C["OFF"][h]["net"], 2) for h in HALVES}
    yd = {y: round(C[on]["ALL"]["years"][y] - C["OFF"]["ALL"]["years"][y], 2) for y in range(2020, 2027)}
    r["1_gain"] = dict(gain=g, years_diff=yd, years_not_worse=sum(v >= -0.5 for v in yd.values()),
                       on_gross_per_t={h: C[on][h]["gross_per"] for h in HALVES})
    top = lambda X: sum(sorted((t["rr"] for t in X), reverse=True)[:max(1, len(X) // 20)])
    best = max(yd, key=yd.get)
    r["2_tail"] = dict(top5_rr_on=round(top(on_T), 2), top5_rr_off=round(top(off_T), 2),
                       tail_gain=round(top(on_T) - top(off_T), 2), gain=g["ALL"],
                       tail_share_of_gain=round((top(on_T) - top(off_T)) / g["ALL"], 3) if g["ALL"] else None,
                       best_year=best, best_year_diff=yd[best], gain_without_best_year=round(g["ALL"] - yd[best], 2))
    r["3_drawdown"] = {h: dict(dd_on=C[on][h]["maxdd"], dd_off=C["OFF"][h]["maxdd"],
                               ratio=round(C[on][h]["maxdd"] / C["OFF"][h]["maxdd"], 3),
                               mcl_on=C[on][h]["max_consec_losses"], mcl_off=C["OFF"][h]["max_consec_losses"],
                               worst3_on=C[on][h]["worst3_months"]) for h in HALVES}
    r["4_stress"] = {h: dict(on=C[on][h]["stress_net"], off=C["OFF"][h]["stress_net"],
                             diff=round(C[on][h]["stress_net"] - C["OFF"][h]["stress_net"], 2)) for h in HALVES}
    ko = {(t["setup_dt"], t["side"]): t for t in off_T}
    kn = {(t["setup_dt"], t["side"]): t for t in on_T}
    dec = {}
    for h in HALVES:
        sh = [(ko[k], kn[k]) for k in ko if k in kn and (h == "ALL" or ko[k]["half"] == h)]
        fsh = [(a, b) for a, b in sh if b.get("vpx_fired") == "1"]
        nsh = [(a, b) for a, b in sh if b.get("vpx_fired") != "1"]
        lost = [ko[k] for k in ko if k not in kn and (h == "ALL" or ko[k]["half"] == h)]
        adm = [kn[k] for k in kn if k not in ko and (h == "ALL" or kn[k]["half"] == h)]
        d = lambda P: round(sum(b["net_rr"] - a["net_rr"] for a, b in P), 2)
        dec[h] = dict(shared_n=len(sh), shared_dR=d(sh), shared_fired_n=len(fsh), shared_fired_dR=d(fsh),
                      shared_not_fired_n=len(nsh), shared_not_fired_dR=d(nsh),
                      lost_n=len(lost), lost_off_net=round(sum(t["net_rr"] for t in lost), 2),
                      admitted_n=len(adm), admitted_on_net=round(sum(t["net_rr"] for t in adm), 2),
                      decomposed_gain=round(d(sh) - sum(t["net_rr"] for t in lost) + sum(t["net_rr"] for t in adm), 2))
    r["5_slot_split"] = dec
    # 6: the fired trades (record run on the OFF list) — their OFF outcome and their ON net (shared)
    rec = {(x["setup_dt"], x["side"]): x for x in csv.DictReader(open(RUNS / f"{rec_tag}_{m}.csv"))}
    fired = [(ko[k], rec[k], kn.get(k)) for k in ko if rec[k]["vpx_fired"] == "1"]
    out6 = {}
    for h in HALVES:
        F = [x for x in fired if h == "ALL" or x[0]["half"] == h]

        def summ(G):
            oc = Counter(ek(a["exit_kind"]) for a, _, _ in G)
            on_present = [c for _, _, c in G if c is not None]
            return dict(n=len(G), off_outcome=dict(oc), off_net=round(sum(a["net_rr"] for a, _, _ in G), 2),
                        on_net_shared=round(sum(c["net_rr"] for c in on_present), 2), on_shared_n=len(on_present),
                        off_net_of_shared=round(sum(a["net_rr"] for a, _, c in G if c is not None), 2))
        out6[h] = dict(all=summ(F),
                       by_poc_side={s: summ([x for x in F if x[1]["vpx_poc_side"] == s]) for s in ("target", "stop", "at")},
                       by_bars={lab: summ([x for x in F if lo <= int(x[1]["vpx_bars_to_reclaim"]) <= hi])
                                for lab, lo, hi in (("1-5", 1, 5), ("6-15", 6, 15), ("16-60", 16, 60), (">60", 61, 10 ** 9))})
    r["6_fired_trades"] = out6
    r["7_cousin_shape"] = {c: {h: C[c][h]["net"] for h in HALVES} for c in CELLS}
    # 8: next-open stress row (re-score on the OFF list): close-exit vs next-open exit
    M = MK[m]
    cl = list(csv.DictReader(open(RES / f"rescore_{rec_tag}_{M}.csv")))
    no = list(csv.DictReader(open(RES / f"rescore_{rec_tag}_nextopen_{M}.csv")))
    r["8_next_open"] = {h: dict(close_exit_net=round(sum(float(x["net_rr"]) for x in cl if h == "ALL" or x["half"] == h), 2),
                                next_open_net=round(sum(float(x["net_rr"]) for x in no if h == "ALL" or x["half"] == h), 2),
                                off_net=C["OFF"][h]["net"],
                                next_open_kinds=dict(Counter(x["exit_kind"] for x in no if x["fired"] == "1"
                                                             and (h == "ALL" or x["half"] == h))))
                        for h in HALVES}
    return r


def rescore_null(T, m, rec_tag, on):
    M = MK[m]
    RS = list(csv.DictReader(open(RES / f"rescore_{rec_tag}_{M}.csv")))
    OFF = {(t["fill_dt"], t["side"]): t for t in T["OFF"]}
    ON = {(t["fill_dt"], t["side"]): t for t in T[on]}
    sims = np.load(RES / f"null_sims_{rec_tag}_{M}.npy")
    for x in RS:
        x["net"] = float(x["net_rr"]); x["d"] = x["net"] - OFF[(x["fill_dt"], x["side"])]["net_rr"]
    o = {}
    for i, h in enumerate(HALVES):
        S = [x for x in RS if h == "ALL" or x["half"] == h]
        net = sum(x["net"] for x in S)
        k = int((sims[i] >= net - 1e-9).sum())
        w = sum(x["outcome"] == "win" for x in S); l = sum(x["outcome"] == "loss" for x in S)
        ch = [x["d"] for x in S if x["fired"] == "1"]
        o[h] = dict(net=round(net, 2), off_net=round(sum(OFF[(x["fill_dt"], x["side"])]["net_rr"] for x in S), 2),
                    wr=round(100 * w / max(1, w + l), 2), exit_mix=dict(Counter(x["exit_kind"] for x in S)),
                    sides={sd: round(sum(x["net"] for x in S if x["side"] == sd), 2) for sd in ("long", "short")},
                    null_mean=round(float(sims[i].mean()), 2), null_sd=round(float(sims[i].std(ddof=1)), 2),
                    k=k, p=round((k + 1) / (len(sims[i]) + 1), 4), fired_n=len(ch), fired_dR_sum=round(sum(ch), 2),
                    fired_dR_q={q: round(float(np.quantile(ch, q)), 3) for q in (.05, .25, .5, .75, .95)} if ch else None)
    o["years"] = {y: round(sum(x["net"] for x in RS if x["fill_dt"][:4] == str(y)), 2) for y in range(2020, 2027)}
    sh = [x for x in RS if x["fired"] == "1" and (x["fill_dt"], x["side"]) in ON]
    mism = [x for x in sh if (x["outcome"], x["exit_kind"], round(float(x["rr"]), 4), x["exit_dt"])
            != (ON[(x["fill_dt"], x["side"])]["outcome"], ON[(x["fill_dt"], x["side"])]["exit_kind"],
                round(ON[(x["fill_dt"], x["side"])]["rr"], 4), ON[(x["fill_dt"], x["side"])]["exit_dt"])]
    o["engine_agreement_shared_fired"] = dict(n=len(sh), mismatches=len(mism),
                                              first=[(x["fill_dt"], x["exit_kind"], x["rr"]) for x in mism[:5]],
                                              rescore_net=round(sum(x["net"] for x in sh), 2),
                                              engine_net=round(sum(ON[(x["fill_dt"], x["side"])]["net_rr"] for x in sh), 2))
    return o


def main():
    cells, p, nul = {}, {}, {}
    for m in MK:
        T = {c: load(f"{c}_{m}") for c in CELLS}
        C = {c: {"stamp": json.load(open(RUNS / f"{c}_{m}.json"))["code_version"], **table(T[c])} for c in CELLS}
        cells[m] = C
        p[m] = {"RECL": p2x(C, T, "RECL", m, "REC"), "RECL_b": p2x(C, T, "RECL_b", m, "RECX")}
        nul[m] = {"RECL": rescore_null(T, m, "REC", "RECL"), "RECL_b": rescore_null(T, m, "RECX", "RECL_b")}
    (RES / "cells.json").write_text(json.dumps(cells, indent=1, default=str))
    (RES / "p2x.json").write_text(json.dumps(p, indent=1, default=str))
    (RES / "rescore_null.json").write_text(json.dumps(nul, indent=1, default=str))
    for m in MK:
        print("=====", m)
        for c, v in cells[m].items():
            a, i, h = v["ALL"], v["IS"], v["HO"]
            print(f" {c:7s} {v['stamp']} n {a['n']} ({i['n']}/{h['n']}) WR {a['wr']} g {a['gross']} net {a['net']} "
                  f"({i['net']}/{h['net']}) R/t {a['per']} dd {a['maxdd']}/{i['maxdd']}/{h['maxdd']} mcl {a['max_consec_losses']} "
                  f"exits {a['exit_mix']} fired {a['fired']} ({a['fired_net']}) held F/N {a['bars_held_fired']}/{a['bars_held_not']} "
                  f"stress {a['stress_net']}/{i['stress_net']}/{h['stress_net']} sides {a['sides']} yrs {a['years']} worst3 {a['worst3_months']}")


if __name__ == "__main__":
    main()
