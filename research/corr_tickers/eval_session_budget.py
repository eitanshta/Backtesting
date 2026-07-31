"""X4 — session risk-budgeting on the ACTIVITY channel (the F1 sequel).

The one validated cross-ticker fact from Phase 0: prior-day cross-asset state
predicts session TRADE COUNT (activity), not quality. Flat 1u/trade means a
30-trade trending night stacks 30 risk units. Sizing is substitution-free and
in-engine-exact (single-position stream unchanged), so post-hoc reweighting of
trades.csv is the honest screen (F1 precedent). Judged on max-DD at MATCHED
total risk, plus net-R neutrality.

Ladder of nulls (each must be beaten by the next to credit the next):
  L0  baseline flat 1u
  L1  deterministic taper  w = 1/sqrt(1+k) by trade index k within session
      (no forecast, no data — pure anti-concentration mechanics)
  L2  forecast budget, NQ-self only: n_hat from EWMA of realized session
      counts + NQ prior-day range_norm (walk-forward, expanding)
  L3  L2 + cross-ticker activity features (ES/YM/SI range_norm, RTY_ret_5d,
      6J_ret_20d) — the actual cross-ticker claim
Budget rule for L2/L3: w_i = 1 / max(n_hat_s, floor) * scale (per-session
budget split by expected count). All variants rescaled to the SAME total risk
units as L0 within the evaluation window, so DD/net-R are directly comparable.

Runs on discovery year (split 2026-02-01) AND prior year (split 2024-11-27).

Usage:
  python research/corr_tickers/eval_session_budget.py \
    --trades <disc_run>/trades.csv --trades-prior <prior_run>/trades.csv \
    --ds <scratch>/corr_ds
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"


def maxdd(x):
    c = np.concatenate([[0.0], np.cumsum(x)])
    return float(np.max(np.maximum.accumulate(c) - c))


def load_trades(p):
    tr = pd.read_csv(p, parse_dates=["fill_ts_et"])
    tr["sess"] = (tr.fill_ts_et - pd.Timedelta(hours=16)).dt.date
    tr = tr.sort_values("fill_ts_et").reset_index(drop=True)
    tr["k_in_sess"] = tr.groupby("sess").cumcount()
    return tr


def daily_range_norm(stem):
    df = pd.read_csv(DATA / f"{stem}.csv", parse_dates=["datetime"])
    df["mday"] = (df["datetime"] + pd.Timedelta(hours=8)).dt.date
    g = df.groupby("mday")
    d = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "n": g["close"].size()})
    d = d[d.n >= 200]
    rng = (d.high - d.low) / d.close
    out = pd.DataFrame(index=d.index)
    out[f"{stem.split('_')[0]}_range_norm"] = rng / rng.rolling(20).mean()
    return out


def ret_nd(stem, n):
    df = pd.read_csv(DATA / f"{stem}.csv", parse_dates=["datetime"])
    df["mday"] = (df["datetime"] + pd.Timedelta(hours=8)).dt.date
    g = df.groupby("mday")
    d = pd.DataFrame({"close": g["close"].last(), "n": g["close"].size()})
    d = d[d.n >= 200]
    return d.close.pct_change(n).rename(f"{stem.split('_')[0]}_ret{n}d")


def forecast_counts(tr, feat_df, use_cross):
    """Walk-forward n_hat per session: EWMA of past realized counts (incl. the
    zero-trade gap structure via calendar reindex) + linear adj on features."""
    counts = tr.groupby("sess").size()
    all_days = pd.date_range(min(counts.index), max(counts.index), freq="D").date
    c = counts.reindex(all_days).fillna(0.0)          # calendar incl. 0-trade days
    ewma = c.shift(1).ewm(halflife=10).mean()          # yesterday-known baseline

    X = feat_df.reindex(all_days).ffill(limit=3) if feat_df is not None else None
    n_hat = ewma.copy()
    if use_cross and X is not None:
        # expanding OLS on log1p(count) ~ features, refit each 21 days
        y = np.log1p(c)
        Xf = X.copy()
        Xf["ewma"] = np.log1p(ewma)
        Xf = Xf.fillna(0.0)
        idx = np.arange(len(y))
        pred = np.full(len(y), np.nan)
        for start in range(63, len(y), 21):
            lo = slice(0, start)
            hi = slice(start, min(start + 21, len(y)))
            A = np.c_[np.ones(start), Xf.iloc[lo].values]
            coef, *_ = np.linalg.lstsq(A, y.iloc[lo].values, rcond=None)
            B = np.c_[np.ones(hi.stop - hi.start), Xf.iloc[hi].values]
            pred[hi] = B @ coef
        n_hat = pd.Series(np.expm1(pred), index=c.index).clip(lower=0.0)
        n_hat = n_hat.fillna(ewma)
    return n_hat


def weights(tr, scheme, n_hat=None, floor=3.0):
    if scheme == "flat":
        w = np.ones(len(tr))
    elif scheme == "taper":
        w = 1.0 / np.sqrt(1.0 + tr.k_in_sess.values)
    elif scheme == "budget":
        nh = tr.sess.map(n_hat)
        w = 1.0 / np.maximum(nh.values, floor)
        w = np.where(np.isnan(w), 1.0, w)
    else:
        raise ValueError(scheme)
    return w


def evaluate(tr, split, variants):
    print(f"  {'variant':<22} {'half':<6} {'netR':>8} {'maxDD':>7}   (matched total risk)")
    res = {}
    for name, w in variants.items():
        res[name] = {}
        for half, m in (("H1", tr.fill_ts_et < split), ("H2", tr.fill_ts_et >= split)):
            d, wd = tr[m], w[m.values]
            wm = wd * (m.sum() / wd.sum())            # matched risk per half
            r = (d.rr.values * wm)
            res[name][half] = (r.sum(), maxdd(r))
            print(f"  {name:<22} {half:<6} {r.sum():>+8.1f} {maxdd(r):>7.1f}")
    # gates vs flat
    for name in variants:
        if name == "flat":
            continue
        dd_better = all(res[name][h][1] < res["flat"][h][1] - 1e-9 for h in ("H1", "H2"))
        netr_ok = all(res[name][h][0] >= res["flat"][h][0] - 5.0 for h in ("H1", "H2"))
        print(f"  -> {name}: DD lower both halves: {dd_better} | netR within tol: {netr_ok}")
    print()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--trades-prior", required=True)
    a = ap.parse_args()

    for year, tp, split, stems in (
        ("DISCOVERY 2025-26", a.trades, pd.Timestamp("2026-02-01"),
         ["NQ_1m_12mo", "ES_1m_12mo", "YM_1m_12mo", "SI_1m_12mo"]),
        ("PRIOR 2024-25", a.trades_prior, pd.Timestamp("2024-11-27"),
         ["NQ_1m_prior12mo", "ES_1m_prior12mo", "RTY_1m_prior12mo"]),
    ):
        print(f"=== {year} ===")
        tr = load_trades(tp)
        nq_stem = stems[0]
        nq_feat = daily_range_norm(nq_stem)
        cross_feat = nq_feat.copy()
        for s in stems[1:]:
            cross_feat = cross_feat.join(daily_range_norm(s), how="left")

        nh_self = forecast_counts(tr, nq_feat, use_cross=True)
        nh_cross = forecast_counts(tr, cross_feat, use_cross=True)
        nh_ewma = forecast_counts(tr, None, use_cross=False)

        # forecast quality: corr(n_hat, realized) on sessions with trades
        real = tr.groupby("sess").size()
        for nm, nh in (("ewma", nh_ewma), ("self", nh_self), ("cross", nh_cross)):
            common = real.index.intersection(nh.index)
            cc = np.corrcoef(nh.loc[common].fillna(0), real.loc[common])[0, 1]
            print(f"  n_hat[{nm}] corr with realized count: {cc:+.3f}")

        variants = {
            "flat": weights(tr, "flat"),
            "taper_sqrt": weights(tr, "taper"),
            "budget_ewma": weights(tr, "budget", nh_ewma),
            "budget_self": weights(tr, "budget", nh_self),
            "budget_cross": weights(tr, "budget", nh_cross),
        }
        evaluate(tr, split, variants)


if __name__ == "__main__":
    main()
