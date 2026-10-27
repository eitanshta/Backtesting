"""T47 Wave E.3 (VP11) WO#14 step 3 — mechanics of the node stop from the v0.52.0 `record` runs (no outcome read).

  .venv/bin/python research/T47_volume_profile/battery/e3_mechanics.py

Reads ONLY fill_dt, side, market, entry, stop, tp, r, setup_dt and the vp_stop / vp_r columns of runs/E3/REC_<m>.csv.
  0. engine consistency: SweepStateMachine.vp_stop_node / _vp_stop on the bars before the entry candle reproduce the
     recorded fields on every fill.
  1. 20 fills (5 node-tighter, 5 node-wider, 5 swing-kept-by-cap, 5 none; Asia + London pooled, random.Random(1))
     re-derived with the exact-Fraction histogram + the pure-Python Gaussian/peak/edge search of e1_mechanics ->
     the node used, stop_node, R_node, ratio, decision re-decided by code -> defsample/definition_sample_VP11.csv
  2. firing counts per market x half -> results/E3/firing.json
  3. engine (unadjusted, at the fill) vs Wave-L Levels (roll-adjusted, dev at fill - 1 min): the outer edge of the
     node used; roll groups as E.1 -> results/E3/engine_vs_levels.json
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from src import volume_profile as vp                       # noqa: E402
from src.state_machine import SweepStateMachine            # noqa: E402
from e1_mechanics import brute_profile, brute_hvns, Bar     # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
RUNS, RES = HERE / "runs" / "E3", HERE / "results" / "E3"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
READ = ["fill_dt", "side", "market", "entry", "stop", "tp", "r", "setup_dt",
        "vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio"]


def load(m):
    df = pd.read_csv(RUNS / f"REC_{MKTS[m]}.csv", usecols=READ, keep_default_na=False)
    T = []
    for r in df.to_dict("records"):
        r["fill"] = datetime.fromisoformat(r["fill_dt"])
        for k in ("entry", "stop", "tp", "r", "vp_r_swing"):
            r[k] = float(r[k])
        for k in ("vp_stop_px", "vp_r_node", "vp_r_ratio"):
            r[k] = None if r[k] == "" else float(r[k])
        r["half"] = "IS" if r["fill"] < SPLIT else "HO"
        T.append(r)
    return T


def q(xs):
    return {f"p{int(p * 100)}": round(float(np.quantile(xs, p)), 3) for p in (.1, .5, .9)} if xs else None


def main():
    df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < RESERVE)]
    assert df.index[-1] < RESERVE
    idx = df.index
    BARS = [Bar(t.to_pydatetime(), o, h, l, c, v) for t, o, h, l, c, v in
            zip(idx, df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["volume"].values)]
    rolls = pd.Series({pd.Timestamp(k): v for k, v in
                       json.load(open(HERE / "counts.json"))["_meta"]["rolls"].items()}).sort_index()
    LV = vp.Levels(df, rolls=rolls)
    roll_dates = sorted({t.date() for t in rolls.index})
    sm = SweepStateMachine(stop_mode="swing_entry", vp_stop_mode="record", min_r_pts=12.0)

    def before(F):
        k = int(idx.searchsorted(F))
        return BARS[max(0, k - 4095):k]

    def roll_group(F):
        gx = vp.globex_day_start(F - timedelta(minutes=1))
        if any(gx < pd.Timestamp(rt).to_pydatetime() <= F for rt in rolls.index):
            return "roll_evening" if (F.date() in roll_dates and F.time() >= time(18, 0)) else "roll_day_after"
        return "non_roll"

    REC = {m: load(m) for m in MKTS}
    cons, agree, store = {}, {}, {}
    for m, T in REC.items():
        bad = []
        groups = {"non_roll": [], "roll_evening": [], "roll_day_after": []}
        for t in T:
            bb = before(t["fill"])
            f = sm._vp_stop(t["entry"], t["side"], t["r"], bb)
            rec = (t["vp_stop_src"], t["vp_stop_px"], None if t["vp_r_node"] is None else round(t["vp_r_node"], 6),
                   None if t["vp_r_ratio"] is None else round(t["vp_r_ratio"], 4))
            eng = (f["vp_stop_src"], f["vp_stop_px"], None if f["vp_r_node"] is None else round(f["vp_r_node"], 6),
                   None if f["vp_r_ratio"] is None else round(f["vp_r_ratio"], 4))
            if rec != eng:
                bad.append((t["fill_dt"], rec, eng))
            store[(m, t["fill_dt"])] = bb
            lp = LV.profile("dev", t["fill"] - timedelta(minutes=1))
            if lp is None:
                le = None
            elif t["side"] == "short":
                c = [n.upper_edge for n in lp.hvns() if n.upper_edge > t["entry"]]
                le = min(c) if c else None
            else:
                c = [n.lower_edge for n in lp.hvns() if n.lower_edge < t["entry"]]
                le = max(c) if c else None
            ee = None if t["vp_stop_px"] is None else (t["vp_stop_px"] - 3.0 if t["side"] == "short" else t["vp_stop_px"] + 3.0)
            groups[roll_group(t["fill"])].append(dict(fill_dt=t["fill_dt"], side=t["side"], engine_edge=ee, levels_edge=le,
                                                       equal=(ee == le), diff=None if (ee is None or le is None) else abs(ee - le)))
        cons[m] = dict(n=len(T), mismatches=len(bad), first=bad[:5])

        def summ(R):
            d = [x["diff"] for x in R if x["diff"] is not None]
            return dict(n=len(R), equal_share=round(sum(x["equal"] for x in R) / max(1, len(R)), 4),
                        both_present=len(d), exact=sum(1 for x in d if x == 0),
                        diff_q=dict(zip(("p50", "p90", "p99", "max"), [float(np.quantile(d, p)) for p in (.5, .9, .99)] + [max(d)]))
                        if d else None)
        agree[m] = {g: summ(R) for g, R in groups.items()}
        agree[m]["roll_fills"] = groups["roll_evening"] + groups["roll_day_after"]
        agree[m]["non_roll_unequal"] = [x for x in groups["non_roll"] if not x["equal"]][:20]
        print(m, cons[m]["n"], "mismatch", cons[m]["mismatches"], {g: agree[m][g] for g in groups}, flush=True)
    (RES / "engine_vs_levels.json").write_text(json.dumps(dict(
        note="engine = the outer edge of the node used, in-engine at the fill (not roll-adjusted); levels = the same "
             "selection on Levels(bars, rolls).profile('dev', fill_dt - 1 min) (roll-adjusted); groups as E.1",
        engine_consistency=cons, markets=agree), indent=1, default=str))

    # ---------------------------------------------------------------- firing (step 3.2)
    RB = ([(0, .5), (.5, 1.0), (1.0, 1.5), (1.5, 2.0 + 1e-9), (2.0 + 1e-9, 1e9)], ["<.5", ".5-1", "1-1.5", "1.5-2", ">2"])
    fire = {}
    for m, T in REC.items():
        for h in ("ALL", "IS", "HO"):
            S = [t for t in T if h == "ALL" or t["half"] == h]
            nd = [t for t in S if t["vp_stop_src"] == "node"]
            rat = [t["vp_r_ratio"] for t in S if t["vp_r_ratio"] is not None]
            rej = [t for t in nd if t["vp_r_node"] < 12.0]
            hist = Counter()
            for x in rat:
                for (a, b), lab in zip(*RB):
                    if a <= x < b:
                        hist[lab] += 1
                        break
            fire[f"{m}_{h}"] = dict(
                n=len(S), src=dict(Counter(t["vp_stop_src"] for t in S)),
                node_share=round(len(nd) / max(1, len(S)), 4),
                node_tighter=sum(t["vp_r_ratio"] < 1 for t in nd), node_wider=sum(t["vp_r_ratio"] > 1 for t in nd),
                node_equal=sum(t["vp_r_ratio"] == 1 for t in nd),
                ratio_hist_all_with_node={lab: hist.get(lab, 0) for lab in RB[1]},
                would_be_floor_rejections=len(rej), of_which_R_sw_ge_12=sum(t["r"] >= 12.0 for t in rej),
                fill_R_sw_lt_12_in_S6=sum(t["r"] < 12.0 for t in S),
                R_node_node=q([t["vp_r_node"] for t in nd]), R_sw_node=q([t["r"] for t in nd]), R_sw_all=q([t["r"] for t in S]),
                R_after_node_rule=q([t["vp_r_node"] if t["vp_stop_src"] == "node" else t["r"] for t in S
                                     if not (t["vp_stop_src"] == "node" and t["vp_r_node"] < 12.0)]))
    (RES / "firing.json").write_text(json.dumps(fire, indent=1, default=str))

    # ---------------------------------------------------------------- 20 fills (step 3.1)
    pool = [(m, t) for m in ("ASIA", "LONDON") for t in REC[m]]
    cats = {"node_tighter": lambda t: t["vp_stop_src"] == "node" and t["vp_r_ratio"] < 1,
            "node_wider": lambda t: t["vp_stop_src"] == "node" and t["vp_r_ratio"] > 1,
            "swing_by_cap": lambda t: t["vp_stop_src"] == "swing",
            "none": lambda t: t["vp_stop_src"] == "none"}
    rng = random.Random(1)
    pick = []
    for cat, fn in cats.items():
        pick += [(cat, m, t) for m, t in rng.sample([x for x in pool if fn(x[1])], 5)]
    lines, rows, maxd, k_ok = [], [], {}, 0
    for cat, m, t in pick:
        bb = store[(m, t["fill_dt"])]
        dev = sm.vp_dev_bars(bb)
        prof, node = sm.vp_stop_node(t["entry"], t["side"], bb)
        eh = [(n.price, n.lower_edge, n.upper_edge, n.strength) for n in prof.hvns()]
        bp = brute_profile(dev)
        bh = brute_hvns(bp["prices"], bp["vols"])
        d = dict(n_hvn=abs(len(bh) - len(eh)), poc=abs(bp["poc"] - prof.poc))
        if len(bh) == len(eh):
            d["hvn_peak"] = max([abs(a[0] - b[0]) for a, b in zip(bh, eh)] or [0.0])
            d["hvn_edges"] = max([max(abs(a[1] - b[1]), abs(a[2] - b[2])) for a, b in zip(bh, eh)] or [0.0])
        for kk, v in d.items():
            maxd[kk] = max(maxd.get(kk, 0.0), v)
        # independent decision
        line, rsw = t["entry"], t["r"]
        if t["side"] == "short":
            c = [x[2] for x in bh if x[2] > line]
            edge = min(c) if c else None
            stop_n = None if edge is None else edge + 3.0
        else:
            c = [x[1] for x in bh if x[1] < line]
            edge = max(c) if c else None
            stop_n = None if edge is None else edge - 3.0
        if edge is None:
            dec = "none"
        else:
            rn = abs(stop_n - line)
            dec = "node" if rn <= 2.0 * rsw + 1e-9 else "swing"
        ok = dec == t["vp_stop_src"] and (stop_n == t["vp_stop_px"])
        k_ok += ok
        hv = "; ".join(f"{p:.2f}[{lo:.2f}-{hi:.2f}] s={s:.2f}" for p, lo, hi, s in eh)
        note = (f"[{cat}] {t['side']} line {line} swing stop {t['stop']} R_sw {rsw}; dev {len(dev)} bars POC {prof.poc}; "
                f"HVN {hv}; node used {None if node is None else (node.price, node.lower_edge, node.upper_edge)}; "
                f"stop_node {t['vp_stop_px']} R_node {t['vp_r_node']} ratio {t['vp_r_ratio']} -> {t['vp_stop_src']}"
                f"{' (R_node < 12: floor-rejected under node)' if t['vp_stop_src'] == 'node' and t['vp_r_node'] < 12 else ''}"
                f"; independent: outer edge {edge} stop {stop_n} -> {dec}")
        lines.append(f"{m:6s} {t['fill_dt'][:16]} {'y' if ok else 'N'} | {note}")
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market=m, side=t["side"], category=cat, line=line,
                         swing_stop=t["stop"], R_sw=rsw, hvns=hv,
                         node_used="" if node is None else f"{node.price}:{node.lower_edge}:{node.upper_edge}",
                         stop_node=t["vp_stop_px"], R_node=t["vp_r_node"], ratio=t["vp_r_ratio"], decision=t["vp_stop_src"],
                         matches_idea="y" if ok else "n",
                         note=note + " | checked by code on the user's behalf; TradingView visual check not done"))
    with (HERE / "defsample" / "definition_sample_VP11.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    (RES / "mechanics20.json").write_text(json.dumps(dict(
        selection="5 per category (node_tighter / node_wider / swing_by_cap / none) from ASIA+LONDON REC, random.Random(1)",
        rederive_max_abs_diff=maxd, definition_tally=f"{k_ok}/{len(pick)}", tradingview_visual_check="not done",
        print=lines), indent=1, default=str))
    print("\n".join(lines))
    print("rederive max |diff|", maxd, "tally", f"{k_ok}/{len(pick)}")


if __name__ == "__main__":
    main()
