"""X5 decisive test: BTC 4h aligned momentum vs the 10yr NQ trade pool, per year.

Feature (leakage-free, at the completed setup bar):
  raw   : BTC ret over last 240m, signed by trade side (+ = BTC moving toward
          the direction NQ is expected to revert to)
  z     : raw / (sqrt(240) * std of BTC 1m log-rets over the prior 24h) — a
          vol-normalized version whose threshold transfers across BTC regimes.

Reads (per year):
  per-year Spearman rho vs win; per-year Q5-vs-rest and Q5-Q1 WR spreads with
  quintiles fit WITHIN the year (scale-free ordering test); global-threshold
  variant z >= 1 vs z < 0 (deployable rule test); mean rr by bucket.
Bar: strong majority of active years same-sign, pooled spread >= ~2-3pt.

Usage: python research/corr_tickers/btc_10yr_test.py --trades <10yr_run>/trades.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

DATA = Path(__file__).resolve().parents[2] / "data"
BTC_FILES = ["BTC_1m_2018_2024.csv", "BTC_1m_prior12mo.csv",
             "BTC_1m_2025gap.csv", "BTC_1m_9mo.csv"]


def load_btc() -> pd.Series:
    parts = []
    for f in BTC_FILES:
        p = DATA / f
        if p.exists():
            parts.append(pd.read_csv(p, usecols=["datetime", "close"],
                                     parse_dates=["datetime"]))
        else:
            print(f"  !! missing {f}")
    s = (pd.concat(parts).sort_values("datetime")
         .drop_duplicates("datetime").set_index("datetime")["close"])
    print(f"BTC stitched: {len(s)} bars  {s.index.min()} -> {s.index.max()}")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--nq", default="NQ_1m_10yr")
    a = ap.parse_args()

    btc = load_btc()
    nq_idx = pd.DatetimeIndex(pd.read_csv(DATA / f"{a.nq}.csv", usecols=["datetime"],
                                          parse_dates=["datetime"])["datetime"])
    c = btc.reindex(nq_idx).ffill()
    ret240 = c / c.shift(240) - 1.0
    ret60 = c / c.shift(60) - 1.0
    lr = np.log(c).diff()
    sd24 = lr.rolling(1440).std()
    z240 = ret240 / (np.sqrt(240.0) * sd24)

    tr = pd.read_csv(a.trades, parse_dates=["fill_ts_et", "setup_dt"])
    tr["win"] = (tr.rr > 0).astype(int)
    sgn = np.where(tr.side == "long", 1.0, -1.0)
    m = tr.setup_dt
    tr["mom240"] = ret240.reindex(m).values * sgn
    tr["mom60"] = ret60.reindex(m).values * sgn
    tr["z240"] = z240.reindex(m).values * sgn
    tr["year"] = tr.fill_ts_et.dt.year

    ok = tr.mom240.notna() & (tr.mom240 != 0.0)
    print(f"trades {len(tr)}, with live BTC feature: {int(ok.sum())} "
          f"({ok.mean():.0%}); dropped (no/stale BTC): {int((~ok).sum())}")
    d = tr[ok].copy()

    print(f"\n{'year':>5} {'n':>5} {'WR':>6} {'rho':>7} {'Q5-rest':>8} {'Q5-Q1':>7} "
          f"{'rr(Q5)':>7} {'rr(rest)':>8} | {'z>=1 n':>6} {'dWR(z)':>7}")
    pooled = []
    for y, dy in d.groupby("year"):
        if len(dy) < 200:
            print(f"{y:>5} {len(dy):>5}  (too few)")
            continue
        rho = spearmanr(dy.mom240, dy.win).statistic
        q = dy.mom240.quantile([0.2, 0.8]).values
        q5 = dy[dy.mom240 > q[1]]
        q1 = dy[dy.mom240 <= q[0]]
        rest = dy[dy.mom240 <= q[1]]
        zhi = dy[dy.z240 >= 1.0]
        zlo = dy[dy.z240 < 0.0]
        dwr_z = zhi.win.mean() - zlo.win.mean() if len(zhi) > 30 else np.nan
        print(f"{y:>5} {len(dy):>5} {dy.win.mean():>6.3f} {rho:>+7.3f} "
              f"{q5.win.mean()-rest.win.mean():>+8.3f} {q5.win.mean()-q1.win.mean():>+7.3f} "
              f"{q5.rr.mean():>+7.3f} {rest.rr.mean():>+8.3f} | {len(zhi):>6} {dwr_z:>+7.3f}")
        pooled.append(dict(year=y, n=len(dy), rho=rho,
                           q5_rest=q5.win.mean() - rest.win.mean(),
                           q5_q1=q5.win.mean() - q1.win.mean(), dwr_z=dwr_z))
    P = pd.DataFrame(pooled)
    print(f"\nyears positive (Q5-rest): {(P.q5_rest > 0).sum()}/{len(P)}   "
          f"(rho): {(P.rho > 0).sum()}/{len(P)}   (z-rule): {(P.dwr_z > 0).sum()}/{P.dwr_z.notna().sum()}")
    print(f"n-weighted mean Q5-rest: {np.average(P.q5_rest, weights=P.n):+.3f}   "
          f"mean rho: {np.average(P.rho, weights=P.n):+.3f}")

    # mom60 quick per-year sign check (sibling)
    signs = []
    for y, dy in d.groupby("year"):
        if len(dy) < 200:
            continue
        q = dy.mom60.quantile([0.2, 0.8]).values
        s = dy.win[dy.mom60 > q[1]].mean() - dy.win[dy.mom60 <= q[1]].mean()
        signs.append(f"{y}:{s:+.3f}")
    print("mom60 Q5-rest by year:", " ".join(signs))


if __name__ == "__main__":
    main()
