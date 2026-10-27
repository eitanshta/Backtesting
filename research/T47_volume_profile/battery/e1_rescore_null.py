"""T47 Wave E, WO#10 step 3 — the node re-score (rescore_vp10.py rescore -> results/E1/rescore_node_<M>.csv) against
the saved random-target null (results/E1/null_sims_<M>.npy, rows ALL/IS/HO, 1000 draws, seed 1): p = (k+1)/(D+1),
k = draws with net >= the re-score's net. Plus net per half / year / side, WR, exit mix, per-trade dR vs 1R, and the
agreement with the engine's shared trades (NODE_<m> vs OFF_<m>, joined on fill_dt + side). -> results/E1/rescore_null.json"""
import csv, json
from collections import Counter
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
RES, RUNS = HERE / "results" / "E1", HERE / "runs" / "E1"
MK = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
out = {}
for M, m in MK.items():
    RS = list(csv.DictReader(open(RES / f"rescore_node_{M}.csv")))
    OFF = {(r["fill_dt"], r["side"]): r for r in csv.DictReader(open(RUNS / f"OFF_{m}.csv"))}
    ON = {(r["fill_dt"], r["side"]): r for r in csv.DictReader(open(RUNS / f"NODE_{m}.csv"))}
    sims = np.load(RES / f"null_sims_{M}.npy")
    for r in RS:
        r["net"] = float(r["net_rr"]); r["d"] = r["net"] - float(OFF[(r["fill_dt"], r["side"])]["net_rr"])
    o = {}
    for i, h in enumerate(("ALL", "IS", "HO")):
        S = [r for r in RS if h == "ALL" or r["half"] == h]
        net = sum(r["net"] for r in S); w = sum(r["outcome"] == "win" for r in S); l = sum(r["outcome"] == "loss" for r in S)
        k = int((sims[i] >= net - 1e-9).sum())
        nd = [r["d"] for r in S if r["src"] == "node"]
        o[h] = dict(n=len(S), net=round(net, 2), off_net=round(sum(float(OFF[(r["fill_dt"], r["side"])]["net_rr"]) for r in S), 2),
                    wr=round(100 * w / max(1, w + l), 2), exit_mix=dict(Counter(r["exit_kind"] for r in S)),
                    sides={sd: round(sum(r["net"] for r in S if r["side"] == sd), 2) for sd in ("long", "short")},
                    null_mean=round(float(sims[i].mean()), 2), null_sd=round(float(sims[i].std(ddof=1)), 2),
                    k=k, p=round((k + 1) / (len(sims[i]) + 1), 4),
                    node_n=len(nd), node_dR_sum=round(sum(nd), 2),
                    node_dR_q={q: round(float(np.quantile(nd, q)), 3) for q in (.05, .25, .5, .75, .95)} if nd else None,
                    node_dR_counts=dict(pos=sum(x > 1e-9 for x in nd), zero=sum(abs(x) <= 1e-9 for x in nd), neg=sum(x < -1e-9 for x in nd)))
    o["years"] = {y: round(sum(r["net"] for r in RS if r["fill_dt"][:4] == str(y)), 2) for y in range(2020, 2027)}
    sh = [r for r in RS if (r["fill_dt"], r["side"]) in ON]
    mism = [r for r in sh if (r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), str(r["exit_dt"]))
            != (ON[(r["fill_dt"], r["side"])]["outcome"], ON[(r["fill_dt"], r["side"])]["exit_kind"],
                round(float(ON[(r["fill_dt"], r["side"])]["rr"]), 4), ON[(r["fill_dt"], r["side"])]["exit_dt"])]
    o["engine_agreement"] = dict(shared_n=len(sh), rescore_net_on_shared=round(sum(r["net"] for r in sh), 2),
                                 engine_net_on_shared=round(sum(float(ON[(r["fill_dt"], r["side"])]["net_rr"]) for r in sh), 2),
                                 per_trade_mismatches=len(mism), first=[(r["fill_dt"], r["outcome"], r["exit_kind"], r["rr"]) for r in mism[:5]])
    o["engine_agreement"]["diff"] = round(o["engine_agreement"]["rescore_net_on_shared"] - o["engine_agreement"]["engine_net_on_shared"], 2)
    out[M] = o
    print(M, json.dumps(o))
(RES / "rescore_null.json").write_text(json.dumps(out, indent=1))
