"""T48.3 (B33) — floor-relative stop cap at the fill: flag = r > max(F, 2.0 * vol24), F = 18 (primary), 24 (cousin),
12 (report); diff_12_18 = flag12 & ~flag18 (report). vol24 == 0 -> no flag. Reads r / vol24 of the base lists only
(OUTCOME-FREE). Overlap vs T37.A PH_k200 phantoms on (fill_dt, side), reading only fill_dt, side.

  cd research/T48_backlog_leftovers && ../../.venv/bin/python features_cap.py
"""
import json

import numpy as np
import pandas as pd

from t48lib import HERE, ROOT, load_base, write_trade_flags, side_half_counts, MARKETS

EXPECT = {"cap18": {"ASIA": (170, 49, 121), "LONDON": (297, 132, 165), "NEWYORK": (870, 410, 460)},
          "cap24": {"ASIA": (94, 16, 78), "LONDON": (157, 55, 102), "NEWYORK": (560, 244, 316)},
          "cap12": {"ASIA": (317, None, None), "LONDON": (538, None, None), "NEWYORK": (1321, None, None)}}
PH = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny"}
EDGES = list(np.arange(0, 10.5, 0.5)) + [np.inf]

counts, expect, overlap, hist = {}, {}, {}, {}
for mk in MARKETS:
    T = load_base(mk)
    v = T.vol24.values
    ok = v > 0
    for F in (18, 24, 12):
        T[f"cap{F}"] = np.maximum(F, 2.0 * v)
        T[f"flag{F}"] = (ok & (T.r.values > T[f"cap{F}"].values)).astype(int)
    T["ratio"] = np.where(ok, T.r / np.where(ok, v, 1), np.nan)
    T["diff_12_18"] = ((T.flag12 == 1) & (T.flag18 == 0)).astype(int)
    cols = ["setup_dt", "fill_dt", "side", "market", "r", "vol24", "cap18", "cap24", "cap12", "ratio", "flag18",
            "flag24", "flag12", "diff_12_18"]
    T[cols].to_csv(HERE / "features" / f"features_cap_{mk}.csv", index=False)
    for stem, col in (("B33_cap18", "flag18"), ("B33_cap24", "flag24"), ("B33_cap12", "flag12"),
                      ("B33_diff1218", "diff_12_18")):
        write_trade_flags(HERE / "flags" / f"{stem}_{mk}.csv", T, T[col] == 1, stem)
    counts[mk] = {c: side_half_counts(T, T[c] == 1) for c in ("flag18", "flag24", "flag12", "diff_12_18")}
    counts[mk]["vol24_zero"] = int((~ok).sum())
    counts[mk]["plain_2vol24"] = int((ok & (T.r.values > 2.0 * v)).sum())
    counts[mk]["r_min"] = float(T.r.min())
    for c, F in (("cap18", "flag18"), ("cap24", "flag24"), ("cap12", "flag12")):
        e = EXPECT[c][mk]
        got = (counts[mk][F]["ALL"]["k"], counts[mk][F]["IS"]["k"], counts[mk][F]["HO"]["k"])
        expect[f"{c}_{mk}"] = {"expected": e, "found": got,
                               "match": all(a is None or a == b for a, b in zip(e, got))}
    # ratio histogram (counts only)
    hist[mk] = {}
    for h in ("ALL", "IS", "HO"):
        sub = T.ratio if h == "ALL" else T.ratio[T.half == h]
        cnt = pd.cut(sub, EDGES, right=False).value_counts().sort_index()
        hist[mk][h] = {f"[{iv.left:g},{iv.right:g})": int(n) for iv, n in cnt.items()}
    # overlap vs T37.A PH_k200 phantoms (read only fill_dt, side)
    P = pd.read_csv(ROOT / f"research/T37/A_stopcap/runs/PH_k200_{PH[mk]}_ph.csv", usecols=["fill_dt", "side"],
                    parse_dates=["fill_dt"])
    pset = set(zip(P.fill_dt, P.side))
    base_keys = set(zip(T.fill_dt, T.side))
    overlap[mk] = {"PH_k200_n": len(pset), "PH_k200_in_base_list": len(pset & base_keys)}
    for F in ("flag12", "flag18"):
        s = set(zip(T.fill_dt[T[F] == 1], T.side[T[F] == 1]))
        i = len(s & pset)
        overlap[mk][F] = {"n1_t48": len(s), "n2_t37": len(pset), "intersection": i,
                          "jaccard": round(i / len(s | pset), 4)}
    print(mk, {k: counts[mk][k]["ALL"]["k"] for k in ("flag18", "flag24", "flag12", "diff_12_18")},
          "vol24==0", counts[mk]["vol24_zero"], "overlap", overlap[mk])

print(json.dumps(expect, indent=0))
out = {"counts": counts, "expected_vs_found": expect, "ratio_hist": hist}
(HERE / "results" / "counts_B33.json").write_text(json.dumps(out, indent=1))
(HERE / "results" / "overlap_B33_vs_T37A.json").write_text(json.dumps(overlap, indent=1))
