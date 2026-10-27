"""T47 Wave F.4 (VP-F) WO#21 — counts / MDE (Part A) and the Asia scoring (Part B) of the capped balance-fade family.

  .venv/bin/python research/T47_volume_profile/battery/f4_score.py

Inputs runs/F4/{P0,k1,k2}.csv (f4_run.py, v0.55.0) and runs/F4/OFF_asia.csv (S6 Asia). Table / stress conventions
are e2_score.py's (imported). -> results/F4/score.json
"""
import csv, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[2]))
from e2_score import load, table, H, HALVES          # noqa: E402
RUNS, RES = HERE / "runs" / "F4", HERE / "results" / "F4"
out = {"partA": {}, "cells": {}, "items": {}}
for c in ("P0", "k1", "k2"):
    cnt = json.load(open(RES / f"counts_{c}.json"))
    out["partA"][c] = {h: {k: cnt[h][k] for k in ("nights_with_order", "orders_per_night", "fills_per_night_dist", "trades",
                                                 "long", "short", "exit_kinds")} for h in HALVES}
    out["partA"][c]["stamp"] = cnt["code_version"]
    out["partA"][c]["mde"] = {h: dict(n=cnt[h]["trades"], n_ge_20=cnt[h]["trades"] >= 20,
                                      per_trade=round(2.49 * sd / math.sqrt(cnt[h]["trades"]), 4),
                                      total=round(2.49 * sd * math.sqrt(cnt[h]["trades"]), 2))
                              for h, sd in (("IS", .968), ("HO", .972))}
T = {c: load(RUNS / f"{c}.csv") for c in ("P0", "k1", "k2")}
T["S6"] = load(RUNS / "OFF_asia.csv")
for c, X in T.items():
    out["cells"][c] = table(X)
C = out["cells"]
for c in ("k1", "k2"):
    X = T[c]
    r = {}
    r["1_net_both_halves_positive"] = bool(C[c]["IS"]["net"] > 0 and C[c]["HO"]["net"] > 0)
    r["2_years_ge_0"] = sum(v >= 0 for v in C[c]["ALL"]["years"].values())
    r["3_gross_per_t"] = {h: C[c][h]["gross_per"] for h in HALVES}
    k5 = max(1, len(X) // 20)
    top = sorted(X, key=lambda t: t["rr"], reverse=True)[:k5]
    net = C[c]["ALL"]["net"]
    best = max(C[c]["ALL"]["years"], key=C[c]["ALL"]["years"].get)
    r["4_tail"] = dict(top5_n=k5, top5_net=round(sum(t["net_rr"] for t in top), 2),
                       top5_share_of_net=round(sum(t["net_rr"] for t in top) / net, 3) if net else None,
                       best_year=best, net_without_best_year=round(net - C[c]["ALL"]["years"][best], 2))
    r["5_dd_vs_2xS6"] = {h: dict(dd=C[c][h]["maxdd"], cap=round(2 * C["S6"][h]["maxdd"], 2),
                                 within=bool(C[c][h]["maxdd"] <= 2 * C["S6"][h]["maxdd"])) for h in ("IS", "HO")}
    r["6_level_null"] = "inherited from E.2 (not re-run): E.2 P was not above both shifts in either half"
    r["7_cousin_k2_sign"] = {h: C["k2"][h]["net"] for h in HALVES}
    r["8_stress"] = {h: C[c][h]["stress_net"] for h in HALVES}
    r["9_n_ge_20"] = {h: C[c][h]["n"] for h in ("IS", "HO")}
    # decomposition vs E.2 P (P0): the cap only removes trades
    kp = {(t["fill_dt"], t["side"]): t for t in T["P0"]}
    kc = {(t["fill_dt"], t["side"]): t for t in X}
    shared_same = all(kp[k]["exit_dt"] == kc[k]["exit_dt"] and kp[k]["rr"] == kc[k]["rr"] for k in kc if k in kp)
    dec = {}
    for h in HALVES:
        rem = [kp[k] for k in kp if k not in kc and (h == "ALL" or kp[k]["half"] == h)]
        new = [kc[k] for k in kc if k not in kp and (h == "ALL" or kc[k]["half"] == h)]
        dec[h] = dict(removed_n=len(rem), removed_P_net=round(sum(t["net_rr"] for t in rem), 2),
                      added_n=len(new), gain=round(C[c][h]["net"] - C["P0"][h]["net"], 2),
                      minus_removed_net=round(-sum(t["net_rr"] for t in rem), 2))
    dec["shared_trades_identical"] = shared_same
    r["decomposition_vs_P"] = dec
    out["items"][c] = r
(RES / "score.json").write_text(json.dumps(out, indent=1, default=str))
for c in ("P0", "k1", "k2", "S6"):
    v = C[c]
    print(f"== {c}")
    for h in HALVES:
        x = v[h]
        print(f"  {h}: n {x['n']} WR {x['wr']} g {x['gross']:+.1f} net {x['net']:+.1f} ({x['per']}) dd {x['maxdd']} mcl "
              f"{x['max_consec_losses']} exits {x['exit_mix']} L {x['sides']['long']} S {x['sides']['short']} stress "
              f"{x['stress_net']} worst3 {x['worst3_months']}")
    print("  years", v["ALL"]["years"])
print(json.dumps(out["partA"], default=str))
print(json.dumps(out["items"], default=str))
