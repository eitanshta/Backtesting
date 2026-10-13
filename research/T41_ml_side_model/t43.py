"""T43: phantom S6 trades when the frozen 5m HMM state changed, or was volatile, in the last X minutes.

Runs per prereg_t43.md. The HMM is fitted on IS candles only. The forward-only filter runs to the
reserve. Re-scores the engine trades with the phantom arm, per market and per half, and applies a
family null.

Usage: .venv/bin/python research/T41_ml_side_model/t43.py
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from scripts.bar_window import load_window, SOURCES                      # noqa: E402
from scripts.version_report import RESERVE, SPLIT                         # noqa: E402
from build_dataset import to_arrays, session_table, EPOCH                 # noqa: E402
from build_mtf import candles                                             # noqa: E402
from t42 import obs_5m, fit_hmm, filtered                                 # noqa: E402

KS = (2, 3, 4)
XS = (15, 30, 60)
MKTS = {"ASIA": ("S6", "ASIA"), "LONDON": ("S6", "LONDON"), "NEWYORK": ("NY", "NEWYORK")}


def main():
    ds = pd.read_parquet(HERE / "features" / "dataset_real.parquet")
    bars, _ = load_window(EPOCH, RESERVE, SOURCES)
    assert bars[-1].dt < RESERVE
    T, O, H, L, C, V = to_arrays(bars); sess = session_table(T)
    end, o, h, l, c, v = candles(T, O, H, L, C, V, 5, sess)
    X = obs_5m(c, h, l)
    first = int(np.argmax(np.isfinite(X).all(axis=1)))
    assert np.isfinite(X[first:]).all()
    split_min = int((pd.Timestamp(SPLIT) - pd.Timestamp(EPOCH)).total_seconds() // 60)
    n_is = int(np.searchsorted(end, split_min, side="right"))         # candles ending <= SPLIT
    dec = ((pd.to_datetime(ds["dec_dt"]) - pd.Timestamp(EPOCH)).dt.total_seconds() // 60).astype(np.int64).values
    close_t = dec + 1
    j = np.searchsorted(end, close_t, side="right") - 1
    flags = {}; meta = {}
    for k in KS:
        m, ll = fit_hmm(X[first:n_is], k)                              # same fit as T42 (IS candles only)
        st = np.full(len(X), -1)
        st[first:] = filtered(m, X[first:]).argmax(axis=1)
        chg = np.zeros(len(X), bool); chg[first + 1:] = st[first + 1:] != st[first:-1]
        volst = st == k - 1
        cchg = np.concatenate([[0], np.cumsum(chg)]); cvol = np.concatenate([[0], np.cumsum(volst)])
        meta[k] = {"loglik": round(ll, 1), "switches_per_day": round(float(chg[first:].mean() * 276), 2),
                   "vol_share": round(float(volst[first:].mean()), 3)}
        for x in XS:
            j0 = np.minimum(np.searchsorted(end, close_t - x, side="right"), j)   # first candle in window
            ok = j0 > first
            flags[f"switch{x}_k{k}"] = ok & ((cchg[j + 1] - cchg[j0]) > 0)
            flags[f"vol{x}_k{k}"] = ok & ((cvol[j + 1] - cvol[j0]) > 0)
    print("hmm:", meta, flush=True)

    rr = ds["rr"].values.astype(float); y = ds["y"].values
    half = ds["half"].values
    out = {"meta": meta, "cells": {}}
    stat = {}
    for mk, (cell, mname) in MKTS.items():
        mm = (ds["cell"] == cell).values & (ds["market"] == mname).values
        out["cells"][mk] = {}
        for name, f in flags.items():
            row = {"share_flagged": round(float(f[mm].mean()), 3)}
            dR = []
            for hf in ("IS", "HO"):
                s = mm & (half == hf)
                fl = s & f
                row[hf] = {"n": int(s.sum()), "n_flag": int(fl.sum()), "R_all": round(float(rr[s].sum()), 1),
                           "dR": round(float(-rr[fl].sum()), 1),
                           "wr_flag": round(float(np.nanmean(y[fl])), 3) if fl.any() else None}
                dR.append(-rr[fl].sum())
            row["stage1"] = bool(all(d > 0 for d in dR) and all(row[hf]["n_flag"] >= 20 for hf in ("IS", "HO"))
                                 and all((row[hf]["wr_flag"] or 1) < 0.5 for hf in ("IS", "HO")))
            row["stat"] = round(float(min(dR)), 2)
            out["cells"][mk][name] = row
        stat[mk] = mm

    # family null per market: circular shift of rr inside (market, side, half) streams; max over cells
    rng = np.random.default_rng(0)
    names = list(flags)
    F = np.array([flags[n] for n in names])
    order = np.argsort(pd.to_datetime(ds["fill_dt"]).values, kind="stable")
    for mk, mm in stat.items():
        streams = []
        for hf in ("IS", "HO"):
            for sd in ds["side_str"].unique():
                idx = order[(mm & (half == hf) & (ds["side_str"].values == sd))[order]]
                if len(idx) > 10:
                    streams.append(idx)
        obs = np.array([out["cells"][mk][n]["stat"] for n in names])
        is_m = mm & (half == "IS"); ho_m = mm & (half == "HO")
        mx = np.empty(2000)
        for d in range(2000):
            r2 = rr.copy()
            for idx in streams:
                r2[idx] = np.roll(rr[idx], int(rng.integers(1, len(idx))))
            a = -(F[:, is_m] * r2[is_m]).sum(axis=1); b = -(F[:, ho_m] * r2[ho_m]).sum(axis=1)
            mx[d] = np.minimum(a, b).max()
        for i, n in enumerate(names):
            out["cells"][mk][n]["p_family"] = round(float((1 + (mx >= obs[i]).sum()) / 2001), 4)
            out["cells"][mk][n]["full_pass"] = bool(out["cells"][mk][n]["stage1"] and out["cells"][mk][n]["p_family"] <= 0.05)
        out[f"null_max_mean_{mk}"] = round(float(mx.mean()), 2)

    (HERE / "results_t43.json").write_text(json.dumps(out, indent=1))
    for mk in MKTS:
        print(f"\n== {mk}  (null mean of max-cell stat {out[f'null_max_mean_{mk}']})")
        print(f"{'cell':14s} {'flag%':>6s} {'IS n/dR/wr':>20s} {'HO n/dR/wr':>20s}  st1  p")
        for n in names:
            r = out["cells"][mk][n]
            fmt = lambda h: f"{r[h]['n_flag']}/{r[h]['dR']:+.1f}/{r[h]['wr_flag']}"
            print(f"{n:14s} {r['share_flagged']:6.2f} {fmt('IS'):>20s} {fmt('HO'):>20s}  {'Y' if r['stage1'] else '.'}   {r['p_family']}"
                  + ("  FULL PASS" if r["full_pass"] else ""))


if __name__ == "__main__":
    main()
