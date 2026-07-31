"""Screen the ZN-flag sizing overlay ("double down when ZN printed a fresh
session extreme in the sweep direction within the last N min").

Sizing does NOT alter the single-position trade stream, so weighting the
baseline trades post-hoc is in-engine-exact (F1 precedent). Judged BOTH ways:
  raw     — boost flagged trades to B contracts (what "double down" does)
  matched — same but all weights scaled so TOTAL risk units == baseline
            (pure allocation skill, no leverage credit)
Gate: matched net-R >= baseline in BOTH halves, better in >=1, and matched
max-DD not materially worse. Variants: window 3m/5m, lag0/lag1, B in {1.5,2}.

Usage: python research/corr_tickers/eval_zn_sizing.py --flags <run>/zn_deepdive_flags.csv
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

SPLIT = pd.Timestamp("2026-02-01")


def maxdd(cum: np.ndarray) -> float:
    peak = np.maximum.accumulate(cum)
    return float((peak - cum).max()) if len(cum) else 0.0


def stats(rr: pd.Series, w: np.ndarray) -> dict:
    wr_ = rr * w
    cum = wr_.cumsum().values
    return dict(netR=wr_.sum(), dd=maxdd(np.concatenate([[0.0], cum])),
                risk_units=w.sum())


def eval_variant(tr: pd.DataFrame, flag: str, boost: float):
    print(f"--- flag={flag}  boost x{boost} ---")
    rows = {}
    for half, d in (("train", tr[tr.fill_ts_et < SPLIT]),
                    ("test", tr[tr.fill_ts_et >= SPLIT])):
        f = d[flag].fillna(0).values
        w_base = np.ones(len(d))
        w_raw = np.where(f == 1, boost, 1.0)
        w_mat = w_raw * (w_base.sum() / w_raw.sum())
        b = stats(d.rr, w_base)
        r = stats(d.rr, w_raw)
        m = stats(d.rr, w_mat)
        rows[half] = (b, r, m)
        print(f"  {half:<5} base netR {b['netR']:+7.1f} dd {b['dd']:5.1f} | "
              f"raw {r['netR']:+7.1f} dd {r['dd']:5.1f} (risk +{(r['risk_units']/b['risk_units']-1)*100:.1f}%) | "
              f"matched {m['netR']:+7.1f} dd {m['dd']:5.1f}  dR_matched {m['netR']-b['netR']:+6.1f}")
    ok = all(rows[h][2]["netR"] - rows[h][0]["netR"] > 0 for h in ("train", "test"))
    dd_ok = all(rows[h][2]["dd"] - rows[h][0]["dd"] < 5.0 for h in ("train", "test"))
    print(f"  matched-risk gate: netR better both halves: {ok}   dd within +5R: {dd_ok}\n")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--flags", required=True)
    a = ap.parse_args()
    tr = pd.read_csv(a.flags, parse_dates=["fill_ts_et", "setup_dt"])
    tr = tr.sort_values("fill_ts_et").reset_index(drop=True)

    for flag in ("ZN_ne5", "ZN_ne3", "ZN_ne5_lag", "ZN_ne3_lag"):
        for boost in (2.0, 1.5):
            eval_variant(tr, flag, boost)

    # quarterly stability of the matched-risk delta for the headline variant
    print("=== quarterly matched-risk dR (ZN_ne5, x2) ===")
    tr["q"] = tr.fill_ts_et.dt.to_period("Q").astype(str)
    for q, d in tr.groupby("q"):
        f = d["ZN_ne5"].fillna(0).values
        w_raw = np.where(f == 1, 2.0, 1.0)
        w_mat = w_raw * (len(d) / w_raw.sum())
        dR = (d.rr * w_mat).sum() - d.rr.sum()
        print(f"  {q}: dR {dR:+6.1f}R over {len(d):>4} trades ({int(f.sum()):>3} flagged)")


if __name__ == "__main__":
    main()
