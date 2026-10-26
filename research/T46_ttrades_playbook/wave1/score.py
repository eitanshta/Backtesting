"""T46 Wave 1 — generic phantom scorer (PREREG §1; WO2). One market cell per call.

  .venv/bin/python research/T46_ttrades_playbook/wave1/score.py --market LONDON \
      --trades research/T45_range_used/runs/OFF_london.csv --flags flags/B2_LONDON.csv \
      [--cousin flags/B2_cousin_LONDON.csv] [--report name=flags/x.csv ...] \
      [--bucket-col depth_ticks --bucket-max 8] [--null strat|unstrat|both] [--save results.json]

Per-trade flag = ExtFlags.match(side, setup_dt). Phantom identity: G = -(sum of flagged net R), ON = base + G.
Stage-2 null: trade-matched, same flagged count per stratum drawn from that stratum's base trades, 2,000 draws,
seed 1. `strat` = market x half x side (PREREG §1.7, the judged one); `unstrat` = per half only (the T44/T45 null,
kept to reproduce T45). p = (k+1)/(D+1), k = draws with G_null >= G.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags   # noqa: E402

SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
HALVES = ("ALL", "IS", "HO")


def load(path):
    out = []
    for r in csv.DictReader(open(path)):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill=r["fill_dt"], setup=r["setup_dt"], side=r["side"], net=float(r["net_rr"]),
                        rr=float(r["rr"]), win=r["outcome"] == "win", loss=r["outcome"] == "loss",
                        half="IS" if f < SPLIT else "HO", year=f.year))
    return out


def flag_of(T, path):
    X = load_ext_flags(path)
    return np.array([X.match(t["side"], datetime.fromisoformat(t["setup"])) is not None for t in T])


def wr(L):
    d = sum(x["win"] or x["loss"] for x in L)
    return round(100 * sum(x["win"] for x in L) / d, 1) if d else None


def pick_sum(rng, vals, k, D):
    if k == 0:
        return np.zeros(D)
    pick = np.argpartition(rng.random((D, len(vals))), k - 1, axis=1)[:, :k]
    return vals[pick].sum(axis=1)


def null(T, flag, mode, D=2000, seed=1):
    net = np.array([x["net"] for x in T]); half = np.array([x["half"] for x in T]); side = np.array([x["side"] for x in T])
    rng = np.random.default_rng(seed)
    sims = {}
    for h in ("IS", "HO"):
        if mode == "unstrat":
            idx = np.flatnonzero(half == h)
            sims[h] = -pick_sum(rng, net[idx], int((flag & (half == h)).sum()), D)
        else:
            sims[h] = np.zeros(D)
            for sd in ("long", "short"):
                idx = np.flatnonzero((half == h) & (side == sd))
                sims[h] += -pick_sum(rng, net[idx], int((flag & (half == h) & (side == sd)).sum()), D)
    sims["ALL"] = sims["IS"] + sims["HO"]
    return sims


def stats(T, flag, market, nulls=("strat",), D=2000):
    F = [x for x, g in zip(T, flag) if g]; K = [x for x, g in zip(T, flag) if not g]
    r = {}
    for h in HALVES:
        Fh = [x for x in F if h == "ALL" or x["half"] == h]; Kh = [x for x in K if h == "ALL" or x["half"] == h]
        r[h] = dict(n=len(Fh) + len(Kh), n_flag=len(Fh), flag_net=round(sum(x["net"] for x in Fh), 2), flag_wr=wr(Fh),
                    gain=round(-sum(x["net"] for x in Fh), 2), base=round(sum(x["net"] for x in Fh + Kh), 2),
                    on=round(sum(x["net"] for x in Kh), 2), kept_wr=wr(Kh), base_wr=wr(Fh + Kh),
                    flag_R_per_t=round(sum(x["net"] for x in Fh) / max(1, len(Fh)), 4),
                    kept_R_per_t=round(sum(x["net"] for x in Kh) / max(1, len(Kh)), 4))
        for sd in ("long", "short"):
            Fs = [x for x in Fh if x["side"] == sd]; Ks = [x for x in Kh if x["side"] == sd]
            r[h][sd] = dict(n_flag=len(Fs), flag_net=round(sum(x["net"] for x in Fs), 2), flag_wr=wr(Fs),
                            kept_n=len(Ks), kept_net=round(sum(x["net"] for x in Ks), 2), kept_wr=wr(Ks))
    r["years"] = {y: round(-sum(x["net"] for x in F if x["year"] == y), 2) for y in YEARS}
    r["years_ok"] = sum(1 for v in r["years"].values() if v >= -0.5)
    r["kept_gross_per_t"] = round(sum(x["rr"] for x in K) / max(1, len(K)), 4)
    s1 = (r["IS"]["gain"] >= -3 and r["HO"]["gain"] >= -3 and max(r["IS"]["gain"], r["HO"]["gain"]) > 0
          and r["years_ok"] >= 4 and r["kept_gross_per_t"] > 0 and r["IS"]["n_flag"] >= 20 and r["HO"]["n_flag"] >= 20)
    if market.startswith("NEWYORK"):
        s1 = s1 and r["IS"]["on"] > 0 and r["HO"]["on"] > 0
    r["stage1"] = bool(s1)
    for mode in nulls:
        sims = null(T, flag, mode, D)
        r[f"p_{mode}"] = {h: round(float((1 + (sims[h] >= r[h]["gain"] - 1e-9).sum()) / (D + 1)), 4) for h in HALVES}
        r[f"p_reverse_posthoc_{mode}"] = {h: round(float((1 + (sims[h] <= r[h]["gain"] + 1e-9).sum()) / (D + 1)), 4)
                                          for h in HALVES}
        r[f"null_mean_{mode}"] = {h: round(float(sims[h].mean()), 2) for h in HALVES}
    p = r.get("p_strat") or r.get("p_unstrat")
    r["stage2"] = bool(s1 and p["ALL"] <= .05 and p["IS"] <= .10 and p["HO"] <= .10)
    return r


def buckets(T, market, col, bmax, features):
    feats = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(features))}
    out = {}
    for h in HALVES:
        for b in list(range(1, bmax)) + [f"{bmax}+"]:
            S = []
            for t in T:
                v = int(float(feats[(t["setup"], t["side"])][col]))
                if (h == "ALL" or t["half"] == h) and (v == b if isinstance(b, int) else v >= bmax):
                    S.append(t)
            out[f"{h}_{b}"] = dict(n=len(S), net=round(sum(x["net"] for x in S), 2), R_per_t=round(sum(x["net"] for x in S) / max(1, len(S)), 4), wr=wr(S))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", required=True)
    ap.add_argument("--trades", required=True)
    ap.add_argument("--flags", required=True)
    ap.add_argument("--cousin")
    ap.add_argument("--report", action="append", default=[], help="name=path")
    ap.add_argument("--null", default="strat", choices=["strat", "unstrat", "both"])
    ap.add_argument("--bucket-col"); ap.add_argument("--bucket-max", type=int, default=8)
    ap.add_argument("--features")
    ap.add_argument("--save")
    a = ap.parse_args()
    nulls = ("strat", "unstrat") if a.null == "both" else (a.null,)
    T = load(a.trades)
    res = {"market": a.market, "trades": a.trades, "flags": a.flags, "n": len(T),
           "base": {h: round(sum(x["net"] for x in T if h == "ALL" or x["half"] == h), 2) for h in HALVES}}
    res["primary"] = stats(T, flag_of(T, a.flags), a.market, nulls)
    if a.cousin:
        res["cousin"] = stats(T, flag_of(T, a.cousin), a.market, nulls)
        res["cousin_ok"] = bool(res["cousin"]["IS"]["gain"] > 0 and res["cousin"]["HO"]["gain"] > 0)
        res["PASS"] = bool(res["primary"]["stage2"] and res["cousin_ok"])
    for rp in a.report:
        name, path = rp.split("=", 1)
        res.setdefault("report", {})[name] = stats(T, flag_of(T, path), a.market, nulls)
    if a.bucket_col:
        res["buckets"] = buckets(T, a.market, a.bucket_col, a.bucket_max, a.features)
    if a.save:
        Path(a.save).write_text(json.dumps(res, indent=1, default=str))
    pr = lambda tag, r: print(f" {tag}: " + " | ".join(
        f"{h} flag {r[h]['n_flag']}t {r[h]['flag_net']:+.1f}R wr {r[h]['flag_wr']} G {r[h]['gain']:+.1f} ON {r[h]['on']:+.1f} "
        f"keptWR {r[h]['kept_wr']} ({r[h]['flag_R_per_t']:+.3f}/{r[h]['kept_R_per_t']:+.3f} R/t)" for h in HALVES)
        + f"\n    years {r['years']} ok {r['years_ok']} kept gross/t {r['kept_gross_per_t']} s1 {r['stage1']} s2 {r['stage2']}"
        + "".join(f"\n    p_{m} {r[f'p_{m}']} rev {r[f'p_reverse_posthoc_{m}']}" for m in nulls)
        + "".join(f"\n    {h} sides: " + "  ".join(f"{sd} flag {r[h][sd]['n_flag']}t {r[h][sd]['flag_net']:+.1f} (wr {r[h][sd]['flag_wr']}) kept {r[h][sd]['kept_n']}t {r[h][sd]['kept_net']:+.1f}" for sd in ("long", "short")) for h in HALVES))
    print(f"== {a.market} n {len(T)} base {res['base']}")
    pr("primary", res["primary"])
    if a.cousin:
        pr("cousin", res["cousin"]); print(f"  cousin_ok {res['cousin_ok']} PASS {res['PASS']}")
    for k, v in res.get("report", {}).items():
        pr(f"report {k}", v)
    if a.bucket_col:
        for h in HALVES:
            print(f"  {a.bucket_col} {h}: " + "  ".join(f"{k.split('_',1)[1]}: {v['n']}t {v['R_per_t']:+.3f} wr {v['wr']}" for k, v in res["buckets"].items() if k.startswith(h + "_")))


if __name__ == "__main__":
    main()
