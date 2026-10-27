"""T47 E.3 WO#15 step 4 — node re-score (results/E3/rescore_node[_c]_<M>.csv, rescore_vp11.py) vs the saved random
stop-ratio nulls (null_sims_<M>.npy primary; null_sims_c_<M>.npy fallback convention): p = (k+1)/(D+1), k = draws with
net >= the re-score's net; net per half / year / side, WR, exit mix, per-trade dR vs OFF; agreement with the engine's
shared trades (NODE / NODE_c runs, joined on fill_dt + side). -> results/E3/rescore_null.json"""
import csv, json
from collections import Counter
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
RES, RUNS = HERE / "results" / "E3", HERE / "runs" / "E3"
MK = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
out = {}
for arm, suf, cell in (("NODE", "", "NODE"), ("NODE_c", "_c", "NODE_c")):
    for M, m in MK.items():
        RS = list(csv.DictReader(open(RES / f"rescore_node{suf}_{M}.csv")))
        OFF = {(r["fill_dt"], r["side"]): r for r in csv.DictReader(open(RUNS / f"V521OFF_{m}.csv"))}
        ON = {(r["fill_dt"], r["side"]): r for r in csv.DictReader(open(RUNS / f"{cell}_{m}.csv"))}
        sims = np.load(RES / f"null_sims{suf}_{M}.npy")
        for r in RS:
            r["net"] = float(r["net_rr"]); r["d"] = r["net"] - float(OFF[(r["fill_dt"], r["side"])]["net_rr"])
        o = {}
        for i, h in enumerate(("ALL", "IS", "HO")):
            S = [r for r in RS if h == "ALL" or r["half"] == h]
            net = sum(r["net"] for r in S)
            k = int((sims[i] >= net - 1e-9).sum())
            w = sum(r["outcome"] == "win" for r in S); l = sum(r["outcome"] == "loss" for r in S)
            ch = [r["d"] for r in S if r["src"] == "node"]
            o[h] = dict(n_rows=len(S), rejected_floor=sum(r["outcome"] == "rejected_floor" for r in S), net=round(net, 2),
                        off_net=round(sum(float(OFF[(r["fill_dt"], r["side"])]["net_rr"]) for r in S), 2),
                        wr=round(100 * w / max(1, w + l), 2), exit_mix=dict(Counter(r["exit_kind"] or "rejected" for r in S)),
                        sides={sd: round(sum(r["net"] for r in S if r["side"] == sd), 2) for sd in ("long", "short")},
                        null_mean=round(float(sims[i].mean()), 2), null_sd=round(float(sims[i].std(ddof=1)), 2),
                        k=k, p=round((k + 1) / (len(sims[i]) + 1), 4),
                        node_rows=len(ch), node_dR_sum=round(sum(ch), 2),
                        node_dR_q={qq: round(float(np.quantile(ch, qq)), 3) for qq in (.05, .25, .5, .75, .95)} if ch else None)
        o["years"] = {y: round(sum(r["net"] for r in RS if r["fill_dt"][:4] == str(y)), 2) for y in range(2020, 2027)}
        sh = [r for r in RS if (r["fill_dt"], r["side"]) in ON]
        mism = [r for r in sh if (r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), str(r["exit_dt"]))
                != (ON[(r["fill_dt"], r["side"])]["outcome"], ON[(r["fill_dt"], r["side"])]["exit_kind"],
                    round(float(ON[(r["fill_dt"], r["side"])]["rr"]), 4), ON[(r["fill_dt"], r["side"])]["exit_dt"])]
        rej_in_on = sum(1 for r in RS if r["outcome"] == "rejected_floor" and (r["fill_dt"], r["side"]) in ON)
        o["engine_agreement"] = dict(shared_n=len(sh), per_trade_mismatches=len(mism),
                                     first=[(r["fill_dt"], r["outcome"], r["rr"]) for r in mism[:5]],
                                     rescore_net_on_shared=round(sum(r["net"] for r in sh), 2),
                                     engine_net_on_shared=round(sum(float(ON[(r["fill_dt"], r["side"])]["net_rr"]) for r in sh), 2),
                                     rescore_rejected_but_traded_in_engine=rej_in_on)
        out[f"{arm}_{M}"] = o
        print(arm, M, json.dumps({h: {kk: o[h][kk] for kk in ("n_rows", "rejected_floor", "net", "off_net", "wr", "null_mean", "null_sd", "p", "node_dR_sum")} for h in ("ALL", "IS", "HO")}), o["engine_agreement"])
(RES / "rescore_null.json").write_text(json.dumps(out, indent=1))
