"""Fresh-year OOS validation of the ZN fresh-extreme flag on 2024-25 —
data NEVER touched during discovery (the step that killed A1 and E2).

Split 2024-11-27 (the established prior-year split). Reports WR delta and
matched-risk sizing dR per half for ZN_ne{3,5} and their lag-1 variants.

Usage: python research/corr_tickers/oos_prior_year.py --trades <prior_run>/trades.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"
SPLIT = pd.Timestamp("2024-11-27")


def maxdd(cum):
    peak = np.maximum.accumulate(cum)
    return float((peak - cum).max()) if len(cum) else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--zn", default="ZN_1m_prior12mo")
    ap.add_argument("--nq", default="NQ_1m_prior12mo")
    ap.add_argument("--split", default="2024-11-27")
    a = ap.parse_args()
    split = pd.Timestamp(a.split)

    nq_idx = pd.DatetimeIndex(pd.read_csv(DATA / f"{a.nq}.csv", usecols=["datetime"],
                                          parse_dates=["datetime"])["datetime"])
    zn = pd.read_csv(DATA / f"{a.zn}.csv", usecols=["datetime", "close"],
                     parse_dates=["datetime"]).set_index("datetime")["close"].sort_index()
    zn = zn[~zn.index.duplicated(keep="last")]

    c = zn.reindex(nq_idx).ffill()
    sid = pd.Series((nq_idx - pd.Timedelta(hours=16)).date, index=nq_idx)
    cmin = c.groupby(sid).cummin()
    cmax = c.groupby(sid).cummax()

    tr = pd.read_csv(a.trades, parse_dates=["fill_ts_et", "setup_dt"])
    tr["win"] = (tr.rr > 0).astype(int)
    is_long = (tr.side == "long").values
    m = tr.setup_dt

    for w in (3, 5):
        for lag in (0, 1):
            nl = (cmin < cmin.shift(w)).shift(lag).reindex(m).values
            nh = (cmax > cmax.shift(w)).shift(lag).reindex(m).values
            tr[f"zn_ne{w}_l{lag}"] = np.where(is_long, nl, nh).astype(float)

    print(f"prior-year trades: {len(tr)}  ({tr.fill_ts_et.min()} -> {tr.fill_ts_et.max()})")
    for col in ("zn_ne5_l0", "zn_ne3_l0", "zn_ne5_l1", "zn_ne3_l1"):
        print(f"\n--- {col} ---")
        for half, d in (("H1", tr[tr.fill_ts_et < split]),
                        ("H2", tr[tr.fill_ts_et >= split])):
            f = d[col].fillna(0).values
            hi, lo = d[f == 1], d[f == 0]
            w_raw = np.where(f == 1, 2.0, 1.0)
            w_mat = w_raw * (len(d) / w_raw.sum())
            dR = float((d.rr * w_mat).sum() - d.rr.sum())
            base_dd = maxdd(np.concatenate([[0.0], d.rr.cumsum().values]))
            var_dd = maxdd(np.concatenate([[0.0], (d.rr * w_mat).cumsum().values]))
            print(f"  {half}: WR {hi.win.mean():.3f} (n={len(hi):>4}) vs {lo.win.mean():.3f} "
                  f"(n={len(lo):>4})  dWR {hi.win.mean()-lo.win.mean():+.3f}  "
                  f"rr_hi {hi.rr.mean():+.3f} rr_lo {lo.rr.mean():+.3f}  "
                  f"matched dR {dR:+6.1f}R  dd {base_dd:.1f}->{var_dd:.1f}")

    # quarterly for the headline flag
    print("\n--- zn_ne5_l0 quarterly ---")
    tr["q"] = tr.fill_ts_et.dt.to_period("Q").astype(str)
    for q, d in tr.groupby("q"):
        f = d["zn_ne5_l0"].fillna(0).values
        hi, lo = d[f == 1], d[f == 0]
        if len(hi) < 3:
            print(f"  {q}: flagged n={len(hi)} (too few)")
            continue
        print(f"  {q}: WR {hi.win.mean():.3f} (n={len(hi):>3}) vs {lo.win.mean():.3f}  "
              f"dWR {hi.win.mean()-lo.win.mean():+.3f}")


if __name__ == "__main__":
    main()
