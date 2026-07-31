"""Phase 0b: trade-level lead-lag scan — feature vs WIN, both halves.

Bar: Spearman(feature, win) SAME SIGN train+test, AND train-fit quintile WR
spread (Q5-Q1) same sign with |spread| >= 2pt in BOTH halves. NQ_* signed
features are the in-stream control (H1/H2 said ~no signal there) — a cross
feature is only interesting if it clears the bar AND beats the NQ control.

Usage:
  python research/corr_tickers/phase0b_tradelevel_scan.py --ds <dir> [--split 2026-02-01]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

TICKERS = ["ES", "YM", "RTY", "ZN", "ZB", "6J", "6E", "GC", "CL", "BTC", "NQ"]


def candidate_cols(df):
    cols = []
    for t in TICKERS:
        cols += [f"{t}_conf", f"{t}_newext5", f"{t}_div15", f"{t}_div60",
                 f"{t}_div240", f"{t}_div_sess",
                 f"{t}_mom15_signed", f"{t}_mom60_signed", f"{t}_mom240_signed"]
    return [c for c in cols if c in df.columns
            and not (c.startswith("NQ_div"))]  # NQ_div* == 0 by construction


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True)
    ap.add_argument("--split", default="2026-02-01")
    a = ap.parse_args()
    ds = Path(a.ds)

    df = pd.read_csv(ds / "trades_leadlag.csv", parse_dates=["fill_ts_et"])
    split = pd.Timestamp(a.split)
    tr = df[df.fill_ts_et < split]
    te = df[df.fill_ts_et >= split]
    print(f"trades: train {len(tr)} (WR {tr.win.mean():.3f}) / "
          f"test {len(te)} (WR {te.win.mean():.3f})\n")

    rows = []
    for c in candidate_cols(df):
        x_tr, x_te = tr[c], te[c]
        if x_tr.notna().sum() < 500 or x_te.notna().sum() < 500:
            continue
        rho_tr = spearmanr(x_tr, tr.win, nan_policy="omit").statistic
        rho_te = spearmanr(x_te, te.win, nan_policy="omit").statistic

        if x_tr.nunique() <= 2:      # binary feature: WR(1) - WR(0)
            sp_tr = tr.win[x_tr == 1].mean() - tr.win[x_tr == 0].mean()
            sp_te = te.win[x_te == 1].mean() - te.win[x_te == 0].mean()
            n_hi_tr, n_hi_te = int((x_tr == 1).sum()), int((x_te == 1).sum())
        else:
            qs = x_tr.quantile([0.2, 0.8]).values
            if qs[0] == qs[1]:
                continue
            sp_tr = tr.win[x_tr > qs[1]].mean() - tr.win[x_tr <= qs[0]].mean()
            sp_te = te.win[x_te > qs[1]].mean() - te.win[x_te <= qs[0]].mean()
            n_hi_tr, n_hi_te = int((x_tr > qs[1]).sum()), int((x_te > qs[1]).sum())

        rows.append(dict(feature=c, rho_tr=rho_tr, rho_te=rho_te,
                         q_spread_tr=sp_tr, q_spread_te=sp_te,
                         n_hi_tr=n_hi_tr, n_hi_te=n_hi_te))

    res = pd.DataFrame(rows)
    res["rho_same"] = np.sign(res.rho_tr) == np.sign(res.rho_te)
    res["sp_same"] = np.sign(res.q_spread_tr) == np.sign(res.q_spread_te)
    res["min_abs_sp"] = np.minimum(res.q_spread_tr.abs(), res.q_spread_te.abs())
    res["pass_bar"] = res.rho_same & res.sp_same & (res.min_abs_sp >= 0.02)
    res = res.sort_values("min_abs_sp", ascending=False)

    fmt = res.copy()
    for c in ("rho_tr", "rho_te", "q_spread_tr", "q_spread_te", "min_abs_sp"):
        fmt[c] = fmt[c].map(lambda v: f"{v:+.3f}" if pd.notna(v) else "  -  ")
    pd.set_option("display.width", 220)
    print("=== TOP 30 by min |quintile WR spread| ===")
    print(fmt.head(30).to_string(index=False))
    print(f"\nscanned {len(res)}   passing: {int(res.pass_bar.sum())}")
    if res.pass_bar.any():
        print("\n=== PASSING ===")
        print(fmt[res.pass_bar.values].to_string(index=False))
    res.to_csv(ds / "phase0b_scan.csv", index=False)
    print(f"-> {ds}/phase0b_scan.csv")


if __name__ == "__main__":
    main()
