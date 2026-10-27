"""T47 Wave E.2 (VP13) WO#13 — score the v0.51.1 family runs (runs/E2/<cell>.csv, e2_run.py output, t27_c1 friction
in net_rr) and the P2-X / pass-rule items for the Asia primary. No engine run.

  .venv/bin/python research/T47_volume_profile/battery/e2_score.py

-> results/E2/score_cells.json (step 1 + 3), results/E2/score_p2x.json (step 2)
Conventions: WR = wins / (wins + losses); dd = max drawdown of the cumulative net R in exit order; stress = 2 ticks on
stop losses and 4 on flattens instead of the 1-tick base slip, commission unchanged, no entry slippage (limits; gap
fills already at the open) — scripts/p2x_guards.py's net1; tail = top 5 % of trades by rr.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
import sys
sys.path.insert(0, str(ROOT))
from src.volume_profile import globex_day_start      # noqa: E402

RUNS, RES = HERE / "runs" / "E2", HERE / "results" / "E2"
SPLIT = "2023-06-01"
HALVES = ("ALL", "IS", "HO")
PV, TICK, COMM = 20.0, 0.25, 2.86
CELLS = ["P", "f", "t", "n", "sp", "sm", "L", "w19"]
S6 = {"asia": RUNS / "OFF_asia.csv", "london": RUNS / "OFF_london.csv"}


def load(p):
    T = []
    for r in csv.DictReader(open(p)):
        for k in ("entry", "stop", "tp", "r", "rr", "net_rr"):
            r[k] = float(r[k])
        r["half"] = "IS" if r["fill_dt"] < SPLIT else "HO"
        r["night"] = globex_day_start(datetime.fromisoformat(r["fill_dt"]))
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


def stressed(t):
    sl = 2.0 if t["outcome"] == "loss" else (4.0 if t["outcome"] == "flatten" else 0.0)
    return t["rr"] - (COMM + sl * TICK * PV) / (t["r"] * PV)


def wr(T):
    w = sum(t["outcome"] == "win" for t in T); l = sum(t["outcome"] == "loss" for t in T)
    return round(100 * w / (w + l), 2) if (w + l) else None


def ek(k):
    return {"TP": "target", "SL": "stop", "max_hold": "max_hold"}.get(k, "flatten")


def table(T):
    out = {}
    for h in HALVES:
        S = H(T, h)
        net = sum(t["net_rr"] for t in S)
        months = defaultdict(float)
        for t in S:
            months[t["fill_dt"][:7]] += t["net_rr"]
        gp = [t for t in S if t.get("vpb_gap_fill") == "1"]
        out[h] = dict(n=len(S), wr=wr(S), gross=round(sum(t["rr"] for t in S), 2), net=round(net, 2),
                      per=round(net / len(S), 4) if S else None,
                      gross_per=round(sum(t["rr"] for t in S) / len(S), 4) if S else None,
                      maxdd=round(maxdd([t["net_rr"] for t in S]), 2), max_consec_losses=mcl(S),
                      worst3_months=[(k, round(v, 2)) for k, v in sorted(months.items(), key=lambda kv: kv[1])[:3]],
                      years={y: round(sum(t["net_rr"] for t in S if t["fill_dt"][:4] == str(y)), 2)
                             for y in range(2020, 2027)} if h == "ALL" else None,
                      sides={sd: dict(n=sum(t["side"] == sd for t in S),
                                      net=round(sum(t["net_rr"] for t in S if t["side"] == sd), 2),
                                      wr=wr([t for t in S if t["side"] == sd])) for sd in ("long", "short")},
                      exit_mix=dict(Counter(ek(t["exit_kind"]) for t in S)),
                      mean_target_R=round(sum(abs(t["tp"] - t["entry"]) / t["r"] for t in S) / len(S), 4) if S else None,
                      gap_fills=dict(n=len(gp), net=round(sum(t["net_rr"] for t in gp), 2)),
                      stress_net=round(sum(stressed(t) for t in S), 2))
    return out


def bucket(T, key, edges, labels):
    out = {}
    for h in HALVES:
        S = H(T, h)
        for (a, b), lab in zip(edges, labels):
            B = [t for t in S if a <= key(t) < b]
            out[f"{h}_{lab}"] = dict(n=len(B), net=round(sum(t["net_rr"] for t in B), 2),
                                     per=round(sum(t["net_rr"] for t in B) / len(B), 4) if B else None, wr=wr(B))
    return out


def main():
    cells = {c: table(load(RUNS / f"{c}.csv")) for c in CELLS}
    for c in CELLS:
        cells[c]["stamp"] = json.load(open(RES / f"counts_{c}.json"))["code_version"]
    for m, p in S6.items():
        cells[f"S6_{m}"] = table(load(p))
        cells[f"S6_{m}"]["stamp"] = json.load(open(RUNS / f"OFF_{m}.json"))["code_version"]
    (RES / "score_cells.json").write_text(json.dumps(cells, indent=1, default=str))

    P, s6 = load(RUNS / "P.csv"), load(S6["asia"])
    C = cells
    r = {}
    r["1_net_years_gross"] = dict(net={h: C["P"][h]["net"] for h in HALVES},
                                  years=C["P"]["ALL"]["years"],
                                  years_ge_0=sum(v >= 0 for v in C["P"]["ALL"]["years"].values()),
                                  gross_per_t={h: C["P"][h]["gross_per"] for h in HALVES})
    k5 = max(1, len(P) // 20)
    top = sorted(P, key=lambda t: t["rr"], reverse=True)[:k5]
    best = max(C["P"]["ALL"]["years"], key=C["P"]["ALL"]["years"].get)
    r["2_tail"] = dict(top5_n=k5, top5_net=round(sum(t["net_rr"] for t in top), 2),
                       top5_rr=round(sum(t["rr"] for t in top), 2), net=C["P"]["ALL"]["net"],
                       top5_share_of_net=round(sum(t["net_rr"] for t in top) / C["P"]["ALL"]["net"], 3)
                       if C["P"]["ALL"]["net"] else None,
                       best_year=best, best_year_net=C["P"]["ALL"]["years"][best],
                       net_without_best_year=round(C["P"]["ALL"]["net"] - C["P"]["ALL"]["years"][best], 2))
    r["3_drawdown"] = {h: dict(dd=C["P"][h]["maxdd"], cap_2x_S6={"IS": 18.8, "HO": 30.4}.get(h),
                               s6_dd=C["S6_asia"][h]["maxdd"], mcl=C["P"][h]["max_consec_losses"],
                               worst3=C["P"][h]["worst3_months"]) for h in HALVES}
    r["4_level_null"] = {h: {c: dict(n=C[c][h]["n"], net=C[c][h]["net"], per=C[c][h]["per"], wr=C[c][h]["wr"])
                             for c in ("sm", "P", "sp")} for h in HALVES}
    r["5_cousins"] = {c: {h: dict(n=C[c][h]["n"], net=C[c][h]["net"], per=C[c][h]["per"]) for h in HALVES}
                      for c in ("f", "t", "n")}
    r["6_stress"] = {h: C["P"][h]["stress_net"] for h in HALVES}
    r["7_n"] = {h: C["P"][h]["n"] for h in ("IS", "HO")}
    # 8 descriptives
    order = Counter()
    for t in sorted(P, key=lambda t: t["fill_dt"]):
        order[t["night"]] += 1
        t["nth"] = order[t["night"]]
    d = {}
    d["shape_pos"] = bucket(P, lambda t: float(t["vpb_shape_pos"]), [(.35 - 1e-9, .45), (.45, .55), (.55, .65 + 1e-9)],
                            [".35-.45", ".45-.55", ".55-.65"])
    d["target_R"] = bucket(P, lambda t: abs(t["tp"] - t["entry"]) / t["r"], [(0, 1), (1, 1.5), (1.5, 2.5), (2.5, 1e9)],
                           ["<1R", "1-1.5R", "1.5-2.5R", ">2.5R"])
    d["R_pts"] = bucket(P, lambda t: t["r"], [(12, 15), (15, 25), (25, 45), (45, 1e9)], ["12-15", "15-25", "25-45", ">45"])
    d["nth_fill"] = bucket(P, lambda t: t["nth"], [(1, 2), (2, 3), (3, 1e9)], ["1st", "2nd", "3rd+"])
    d["side"] = bucket(P, lambda t: 0 if t["side"] == "long" else 1, [(0, 1), (1, 2)], ["long", "short"])
    s6w = [(datetime.fromisoformat(t["fill_dt"]), datetime.fromisoformat(t["exit_dt"])) for t in s6]
    inside = [t for t in P if any(a <= datetime.fromisoformat(t["fill_dt"]) <= b for a, b in s6w)]
    fam_n, s6_n = {t["night"] for t in P}, {t["night"] for t in s6}
    both = fam_n & s6_n
    d["inside_open_S6"] = dict(n=len(inside), net=round(sum(t["net_rr"] for t in inside), 2), wr=wr(inside))
    d["nights"] = dict(
        both_fill_nights=len(both), family_only_nights=len(fam_n - s6_n), s6_only_nights=len(s6_n - fam_n),
        family_net_on_both=round(sum(t["net_rr"] for t in P if t["night"] in both), 2),
        family_net_on_family_only=round(sum(t["net_rr"] for t in P if t["night"] not in s6_n), 2),
        s6_net_on_both=round(sum(t["net_rr"] for t in s6 if t["night"] in both), 2),
        s6_net_on_s6_only=round(sum(t["net_rr"] for t in s6 if t["night"] not in fam_n), 2),
        s6_n_on_both=sum(t["night"] in both for t in s6), s6_n_on_s6_only=sum(t["night"] not in fam_n for t in s6),
        family_n_on_both=sum(t["night"] in both for t in P), family_n_on_family_only=sum(t["night"] not in s6_n for t in P))
    r["8_descriptive"] = d
    (RES / "score_p2x.json").write_text(json.dumps(r, indent=1, default=str))
    for c in CELLS + ["S6_asia", "S6_london"]:
        v = C[c]
        print(f"== {c} {v['stamp']}")
        for h in HALVES:
            x = v[h]
            print(f"  {h}: n {x['n']} WR {x['wr']} gross {x['gross']:+.1f} net {x['net']:+.1f} ({x['per']}) dd {x['maxdd']} "
                  f"mcl {x['max_consec_losses']} exits {x['exit_mix']} tgtR {x['mean_target_R']} gap {x['gap_fills']} "
                  f"L {x['sides']['long']} S {x['sides']['short']} stress {x['stress_net']} worst3 {x['worst3_months']}")
        print(f"  years {v['ALL']['years']}")
    print(json.dumps(r, indent=1, default=str))


if __name__ == "__main__":
    main()
