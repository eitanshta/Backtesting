"""T44 step 1 (BEFORE any outcome): feature per base trade, the in-sample thresholds, and the
prefix/causality test. Reads ONLY setup_dt / side / fill_dt of the base trade lists -- never an
outcome column. Writes thresholds.json.

  .venv/bin/python research/T44_htf_wick/thresholds.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import load_arrays, feature_at, all_bars, minute_of   # noqa: E402

SPLIT = datetime(2023, 6, 1)
CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
QS = {"q67": 2 / 3, "q75": 0.75}            # phantom the top tercile / top quartile


def trade_features(A, name):
    df = pd.read_csv(HERE / "runs" / f"{name}.csv", usecols=["fill_dt", "setup_dt", "side"])
    df["setup_dt"] = pd.to_datetime(df["setup_dt"]); df["fill_dt"] = pd.to_datetime(df["fill_dt"])
    assert (df["setup_dt"] < df["fill_dt"]).all(), "setup must precede the fill"
    m = np.array([minute_of(d.to_pydatetime()) for d in df["setup_dt"]])
    i = np.searchsorted(A["T"], m)
    assert (A["T"][i] == m).all(), "setup bar not found"
    df["i"] = i
    f = [feature_at(A, int(k), s) for k, s in zip(i, df["side"])]
    df["run_pts"] = [x[0] for x in f]; df["vol24"] = [x[1] for x in f]; df["run_rel"] = [x[2] for x in f]
    df["half"] = np.where(df["fill_dt"] < SPLIT, "IS", "HO")
    return df


def main():
    A = load_arrays()
    print("bars", len(A["T"]), flush=True)
    rs, rl, vol = all_bars(A)
    out = {"definition": "run at the setup candle close; rel = run / vol24", "thresholds": {}, "dist": {},
           "leak_test": {}}
    for mk, name in CELLS.items():
        df = trade_features(A, name)
        # (a) vectorised all-bar arrays == per-trade local computation
        vec_pts = np.where(df["side"] == "short", rs[df["i"]], rl[df["i"]])
        vec_rel = vec_pts / vol[df["i"]]
        d_pts = float(np.nanmax(np.abs(vec_pts - df["run_pts"]))); d_rel = float(np.nanmax(np.abs(vec_rel - df["run_rel"])))
        # (b) prefix test: truncate the arrays right after the setup bar and recompute
        mism = 0
        for k, s, p, r in zip(df["i"], df["side"], df["run_pts"], df["run_rel"]):
            Ap = {key: v[:k + 1] for key, v in A.items()}
            p2, _, r2 = feature_at(Ap, int(k), s)
            if not (p2 == p and (r2 == r or (np.isnan(r2) and np.isnan(r)))):
                mism += 1
        out["leak_test"][mk] = {"n": len(df), "prefix_mismatch": mism, "vec_vs_local_max_abs_pts": d_pts,
                                "vec_vs_local_max_abs_rel": d_rel, "nan_rel": int(df["run_rel"].isna().sum())}
        IS = df[df["half"] == "IS"]
        out["thresholds"][mk] = {f"{form}_{q}": round(float(np.nanquantile(IS[f"run_{form}"], v)), 4)
                                 for form in ("rel", "pts") for q, v in QS.items()}
        out["dist"][mk] = {f"{form}_{h}": [round(float(x), 3) for x in np.nanquantile(df[df["half"] == h][f"run_{form}"],
                                                                                    [0.1, 0.25, 0.5, 0.67, 0.75, 0.9])]
                           for form in ("rel", "pts") for h in ("IS", "HO")}
        out["dist"][mk]["zero_share_IS"] = round(float((IS["run_pts"] == 0).mean()), 3)
        print(mk, out["leak_test"][mk], out["thresholds"][mk], flush=True)
    # (d) whole-array prefix test: vectorised arrays on a truncated copy equal the full arrays on that prefix
    cut = len(A["T"]) // 2 + 12345
    rs2, rl2, vol2 = all_bars({k: v[:cut] for k, v in A.items()})
    out["leak_test"]["vectorised_prefix_equal"] = bool(np.array_equal(rs2, rs[:cut]) and np.array_equal(rl2, rl[:cut])
                                                       and np.allclose(vol2, vol[:cut], equal_nan=True))
    (HERE / "thresholds.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["dist"], indent=1))
    print("vectorised prefix equal:", out["leak_test"]["vectorised_prefix_equal"])


if __name__ == "__main__":
    main()
