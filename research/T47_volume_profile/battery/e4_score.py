"""T47 Wave E.4 (VP12-E) WO#17 — score the v0.53.0+c43a5f2 family runs (runs/E4/<cell>_<market>.csv, e4_run.py output,
t27_c1 friction in net_rr) and the pass-rule items for P per market. No engine change, reserve never loaded.

  .venv/bin/python research/T47_volume_profile/battery/e4_score.py

-> results/E4/score_cells.json (step 1: 18 cells x ALL/IS/HO + the S6 cells + the P breakdowns)
   results/E4/score_p2x.json   (step 2: pass-rule items per market)
Conventions: WR = W/(W+L); dd = max drawdown of cumulative net R in exit order; tail = top 5 % of P trades by rr;
stress = 2 ticks on stop losses and 4 on flattens instead of the 1-tick base slip (scripts/p2x_guards.py net1).
"Other side touched": the day's levels of the other side (engine helper vpl_levels on the bars before the day's first
in-window bar), touched (day low <= a long level / day high >= a short level) by the day's bars before the fill bar
(day = from 18:00; NY from 09:30).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES          # noqa: E402
from src.state_machine import SweepStateMachine             # noqa: E402
from src.volume_profile import globex_day_start             # noqa: E402

RUNS, RES = HERE / "runs" / "E4", HERE / "results" / "E4"
SPLIT = "2023-06-01"
HALVES = ("ALL", "IS", "HO")
PV, TICK, COMM = 20.0, 0.25, 2.86
MARKETS = ("asia", "london", "ny")
CELLS = ("P", "s", "t", "addpoc", "sp", "sm")
S6 = {"asia": "OFF_asia", "london": "OFF_london", "ny": "OFF_ny_c2"}
CAP2 = {"asia": (18.8, 30.4), "london": (45.5, 29.7), "ny": None}
WIN = {"asia": lambda t: t >= time(20), "london": lambda t: time(2) <= t < time(9, 30),
       "ny": lambda t: time(9, 30) <= t < time(16)}


def load(p):
    T = []
    for r in csv.DictReader(open(p)):
        for k in ("entry", "stop", "tp", "r", "rr", "net_rr"):
            r[k] = float(r[k])
        r["half"] = "IS" if r["fill_dt"] < SPLIT else "HO"
        r["fill"] = datetime.fromisoformat(r["fill_dt"])
        r["night"] = globex_day_start(r["fill"])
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
    return {"TP": "target", "SL": "stop", "max_hold": "max_hold"}.get(k, "flatten")


def table(T):
    out = {}
    for h in HALVES:
        S = H(T, h)
        net = sum(t["net_rr"] for t in S)
        months = defaultdict(float)
        for t in S:
            months[t["fill_dt"][:7]] += t["net_rr"]
        gp = [t for t in S if t.get("vpl_gap_fill") == "1"]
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
                      gap_fills=dict(n=len(gp), net=round(sum(t["net_rr"] for t in gp), 2)),
                      stress_net=round(sum(stressed(t) for t in S), 2))
    return out


def grp(T, key):
    out = {}
    for h in HALVES:
        S = H(T, h)
        for g in sorted({key(t) for t in T}, key=str):
            G = [t for t in S if key(t) == g]
            out[f"{h}_{g}"] = dict(n=len(G), net=round(sum(t["net_rr"] for t in G), 2),
                                   per=round(sum(t["net_rr"] for t in G) / len(G), 4) if G else None, wr=wr(G))
    return out


def main():
    stamps = {f"{c}_{m}": json.load(open(RES / f"counts_{c}_{m}.json"))["code_version"] for c in CELLS for m in MARKETS}
    cells = {}
    T = {}
    for m in MARKETS:
        for c in CELLS:
            T[(c, m)] = load(RUNS / f"{c}_{m}.csv")
            cells[f"{c}_{m}"] = {"stamp": stamps[f"{c}_{m}"], **table(T[(c, m)])}
        T[("S6", m)] = load(RUNS / f"{S6[m]}.csv")
        cells[f"S6_{m}"] = {"stamp": json.load(open(RUNS / f"{S6[m]}.json"))["code_version"], **table(T[("S6", m)])}

    # ---------------------------------------------------------------- P breakdowns
    bars, _ = load_window(datetime(2019, 12, 20), datetime(2026, 10, 2), SOURCES)
    assert bars[-1].dt < datetime(2026, 10, 2)
    import bisect
    dts = [b.dt for b in bars]
    sm = SweepStateMachine(strategy_mode="vp_level")
    brk = {}
    for m in MARKETS:
        P = T[("P", m)]
        cache = {}
        order = Counter()
        s6n = {t["night"] for t in T[("S6", m)]}
        for t in sorted(P, key=lambda x: x["fill_dt"]):
            order[t["night"]] += 1
            t["nth"] = "1st" if order[t["night"]] == 1 else ("2nd" if order[t["night"]] == 2 else "3rd+")
            day = t["night"]
            if day not in cache:
                j = bisect.bisect_left(dts, day)
                while not WIN[m](dts[j].time()):
                    j += 1
                first = bars[j]
                cache[day] = (sm.vpl_levels(bars[max(0, j - 4095):j], first.dt), first.dt)
            lv, first_dt = cache[day]
            start = datetime.combine(t["fill"].date(), time(9, 30)) if m == "ny" else day
            a, b = bisect.bisect_left(dts, start), bisect.bisect_left(dts, t["fill"])
            hi = max((x.h for x in bars[a:b]), default=-1e18)
            lo = min((x.l for x in bars[a:b]), default=1e18)
            other = [x for x in lv if x["side"] == ("long" if t["side"] == "short" else "short")]
            t["other_touched"] = any((lo <= x["price"]) if x["side"] == "long" else (hi >= x["price"]) for x in other)
            t["s6_night"] = day in s6n
        brk[m] = dict(profile_kind=grp(P, lambda t: f"{t['vpl_profile']}.{t['vpl_kind']}"),
                      fill_order=grp(P, lambda t: t["nth"]), side=grp(P, lambda t: t["side"]),
                      other_side_touched=grp(P, lambda t: t["other_touched"]))
        if m in ("asia", "london"):
            brk[m]["s6_also_fired_that_night"] = grp(P, lambda t: t["s6_night"])
    cells["P_breakdowns"] = brk
    (RES / "score_cells.json").write_text(json.dumps(cells, indent=1, default=str))

    # ---------------------------------------------------------------- pass-rule items
    p2x = {}
    for m in MARKETS:
        C = lambda c: cells[f"{c}_{m}"]
        P = T[("P", m)]
        r = {}
        r["1_net_years_gross"] = dict(net={h: C("P")[h]["net"] for h in HALVES}, years=C("P")["ALL"]["years"],
                                      years_ge_0=sum(v >= 0 for v in C("P")["ALL"]["years"].values()),
                                      gross_per_t={h: C("P")[h]["gross_per"] for h in HALVES})
        k5 = max(1, len(P) // 20)
        top = sorted(P, key=lambda t: t["rr"], reverse=True)[:k5]
        net = C("P")["ALL"]["net"]
        best = max(C("P")["ALL"]["years"], key=C("P")["ALL"]["years"].get)
        r["2_tail"] = dict(top5_n=k5, top5_net=round(sum(t["net_rr"] for t in top), 2),
                           top5_share_of_net=round(sum(t["net_rr"] for t in top) / net, 3) if net else None, net=net,
                           best_year=best, best_year_net=C("P")["ALL"]["years"][best],
                           net_without_best_year=round(net - C("P")["ALL"]["years"][best], 2))
        r["3_drawdown"] = {h: dict(dd=C("P")[h]["maxdd"], s6_dd=cells[f"S6_{m}"][h]["maxdd"],
                                   cap_2x_s6=round(2 * cells[f"S6_{m}"][h]["maxdd"], 2),
                                   mcl=C("P")[h]["max_consec_losses"], worst3=C("P")[h]["worst3_months"]) for h in HALVES}
        r["4_level_null"] = {h: {c: dict(n=C(c)[h]["n"], net=C(c)[h]["net"], per=C(c)[h]["per"], wr=C(c)[h]["wr"])
                                 for c in ("sm", "P", "sp")} for h in HALVES}
        r["4_P_above_both"] = {h: bool(C("P")[h]["net"] > C("sp")[h]["net"] and C("P")[h]["net"] > C("sm")[h]["net"])
                               for h in ("IS", "HO")}
        r["4_P_above_both_per_trade"] = {h: bool(C("P")[h]["per"] > C("sp")[h]["per"] and C("P")[h]["per"] > C("sm")[h]["per"])
                                         for h in ("IS", "HO")}
        r["4_monotone_in_shift_net"] = {h: ("up" if C("sm")[h]["net"] < C("P")[h]["net"] < C("sp")[h]["net"] else
                                            "down" if C("sm")[h]["net"] > C("P")[h]["net"] > C("sp")[h]["net"] else "no")
                                        for h in ("IS", "HO")}
        r["5_cousins"] = {c: {h: dict(n=C(c)[h]["n"], net=C(c)[h]["net"], per=C(c)[h]["per"]) for h in HALVES}
                          for c in ("s", "t", "addpoc")}
        r["6_stress"] = {h: C("P")[h]["stress_net"] for h in HALVES}
        r["7_n"] = {h: C("P")[h]["n"] for h in ("IS", "HO")}
        r["7_n_ge_20"] = all(C("P")[h]["n"] >= 20 for h in ("IS", "HO"))
        if m == "ny":
            r["8_ny_net_positive_both_halves"] = bool(C("P")["IS"]["net"] > 0 and C("P")["HO"]["net"] > 0)
        p2x[m] = r
    (RES / "score_p2x.json").write_text(json.dumps(p2x, indent=1, default=str))
    for k, v in cells.items():
        if k == "P_breakdowns":
            continue
        print(f"== {k} {v['stamp']}")
        for h in HALVES:
            x = v[h]
            print(f"  {h}: n {x['n']} WR {x['wr']} g {x['gross']:+.1f} net {x['net']:+.1f} ({x['per']}) dd {x['maxdd']} "
                  f"mcl {x['max_consec_losses']} exits {x['exit_mix']} gap {x['gap_fills']} L {x['sides']['long']} "
                  f"S {x['sides']['short']} stress {x['stress_net']} worst3 {x['worst3_months']}")
        print(f"  years {v['ALL']['years']}")
    print(json.dumps(brk))
    print(json.dumps(p2x))


if __name__ == "__main__":
    main()
