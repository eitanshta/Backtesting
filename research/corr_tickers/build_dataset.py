"""Build the leakage-free cross-ticker session dataset for the correlation study.

Design (see research/IDEAS.md — cross-asset lead-lag is the one door H1's closure
left open):
  * Every ticker's 1m bars are bucketed into "mark days": 24h windows ending
    16:00 ET, labeled by the END date. Implemented as (dt + 8h).date() so a bar
    stamped 15:59 D lands in day D and a bar stamped 16:00 D lands in D+1.
  * The strategy's overnight session runs 16:00 D -> 09:30 D+1. It joins the
    features of mark-day D (completed at session start) — ZERO look-ahead.
    Weekend sessions forward-fill from the last completed mark day (Friday).
  * Outcomes come from the baseline run's trades.csv (fill_ts_et in ET);
    session_date = (fill_dt - 16h).date().

Outputs (to --out dir):
  daily_<TICKER>.csv   per-ticker mark-day frame (debug / reuse)
  sessions.csv         one row per session: features + net_R, n_trades, wins
  trades_tagged.csv    one row per trade: rr, win, vol24 + session features

Usage:
  python research/corr_tickers/build_dataset.py \
      --trades reports/<run>/trades.csv --out <scratch>/corr_ds
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"

TICKERS = {          # file stem -> short name used in feature columns
    "NQ_1m_12mo": "NQ", "ES_1m_12mo": "ES", "YM_1m_12mo": "YM",
    "RTY_1m_12mo": "RTY", "ZN_1m_12mo": "ZN", "ZB_1m_12mo": "ZB",
    "6E_1m_12mo": "6E", "6J_1m_12mo": "6J", "GC_1m_12mo": "GC",
    "SI_1m_12mo": "SI", "HG_1m_12mo": "HG", "CL_1m_12mo": "CL",
    "NG_1m_12mo": "NG", "BTC_1m_9mo": "BTC",
}
MIN_BARS_PER_DAY = 200      # drops the Sat stub bucket (Fri 16:00-17:00 only)


def mark_day_frame(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path, parse_dates=["datetime"])
    df = df.sort_values("datetime")
    df["mday"] = (df["datetime"] + pd.Timedelta(hours=8)).dt.date

    g = df.groupby("mday")
    out = pd.DataFrame({
        "close": g["close"].last(),
        "high": g["high"].max(),
        "low": g["low"].min(),
        "volume": g["volume"].sum(),
        "nbars": g["close"].size(),
    })
    # last-4h momentum: 12:00->16:00 ET of the mark day's END date. Base = last
    # close <= 11:59 inside the bucket; numerator = bucket's final close.
    tod = df["datetime"].dt.time
    pre12 = df[tod <= pd.Timestamp("11:59").time()].groupby("mday")["close"].last()
    out["close_12"] = pre12
    out = out[out["nbars"] >= MIN_BARS_PER_DAY]

    out["ret_1d"] = out["close"].pct_change()
    out["ret_5d"] = out["close"].pct_change(5)
    out["ret_20d"] = out["close"].pct_change(20)
    out["vol20"] = out["ret_1d"].rolling(20).std()
    out["range_1d"] = (out["high"] - out["low"]) / out["close"]
    out["range_norm"] = out["range_1d"] / out["range_1d"].rolling(20).mean()
    out["rvol20"] = out["volume"] / out["volume"].rolling(20).mean()
    out["sma20_dist"] = out["close"] / out["close"].rolling(20).mean() - 1.0
    out["last4h_ret"] = out["close"] / out["close_12"] - 1.0
    out["abs_ret_1d"] = out["ret_1d"].abs()
    return out


def build_features(daily: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Assemble the pre-registered cross-ticker feature table, indexed by mark day."""
    idx = daily["NQ"].index
    f = pd.DataFrame(index=idx)

    per_ticker_cols = ["ret_1d", "ret_5d", "ret_20d", "vol20", "range_norm",
                       "rvol20", "sma20_dist", "last4h_ret", "abs_ret_1d"]
    for t, d in daily.items():
        for c in per_ticker_cols:
            f[f"{t}_{c}"] = d[c].reindex(idx)

    # --- relative strength / rotation ---
    f["NQ_ES_ret5_spread"] = f["NQ_ret_5d"] - f["ES_ret_5d"]
    f["RTY_ES_ret5_spread"] = f["RTY_ret_5d"] - f["ES_ret_5d"]
    f["NQ_ES_ret1_spread"] = f["NQ_ret_1d"] - f["ES_ret_1d"]
    f["NQ_ES_last4h_div"] = f["NQ_last4h_ret"] - f["ES_last4h_ret"]

    # --- breadth (equity indices) ---
    eq = ["NQ", "ES", "YM", "RTY"]
    f["eq_breadth_1d"] = sum((f[f"{t}_ret_1d"] > 0).astype(float) for t in eq) / len(eq)
    f["eq_breadth_sma20"] = sum((f[f"{t}_sma20_dist"] > 0).astype(float) for t in eq) / len(eq)

    # --- risk-on/off composite: equities up + yen down + bonds down = risk-on ---
    def z(s):  # expanding z to stay leakage-free (no full-sample stats)
        mu = s.expanding(30).mean()
        sd = s.expanding(30).std()
        return (s - mu) / sd
    f["risk_on_1d"] = z(f["ES_ret_1d"]) - z(f["6J_ret_1d"]) - z(f["ZN_ret_1d"])
    f["risk_on_5d"] = z(f["ES_ret_5d"]) - z(f["6J_ret_5d"]) - z(f["ZN_ret_5d"])

    # --- correlation regime (10d rolling, needs aligned daily rets) ---
    nq_r = daily["NQ"]["ret_1d"].reindex(idx)
    for t in ["ES", "ZN", "GC"]:
        f[f"corr10_NQ_{t}"] = nq_r.rolling(10).corr(daily[t]["ret_1d"].reindex(idx))

    return f


def session_outcomes(trades_csv: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    tr = pd.read_csv(trades_csv, parse_dates=["fill_ts_et"])
    tr["session_date"] = (tr["fill_ts_et"] - pd.Timedelta(hours=16)).dt.date
    tr["win"] = (tr["rr"] > 0).astype(int)
    ses = tr.groupby("session_date").agg(
        net_R=("rr", "sum"), n_trades=("rr", "size"), wins=("win", "sum"),
        mean_rr=("rr", "mean"), mean_vol24=("vol24", "mean"),
    )
    ses["wr"] = ses["wins"] / ses["n_trades"]
    return ses, tr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    daily = {}
    for stem, name in TICKERS.items():
        p = DATA / f"{stem}.csv"
        if not p.exists():
            print(f"  !! missing {p}, skipping {name}")
            continue
        d = mark_day_frame(p)
        daily[name] = d
        d.to_csv(out / f"daily_{name}.csv")
        print(f"  {name:<4} {len(d)} mark days  {d.index.min()} -> {d.index.max()}")

    feats = build_features(daily)
    ses, tr = session_outcomes(Path(args.trades))

    # join: session D <- features of mark day D, forward-filled over weekends
    all_days = pd.date_range(feats.index.min(), feats.index.max(), freq="D").date
    feats_ff = feats.reindex(all_days).ffill(limit=3)
    sessions = ses.join(feats_ff, how="left")
    sessions.index.name = "session_date"
    sessions.to_csv(out / "sessions.csv")

    tr = tr.merge(feats_ff, left_on="session_date", right_index=True, how="left")
    tr.to_csv(out / "trades_tagged.csv", index=False)

    n_feat = feats.shape[1]
    miss = sessions.filter(like="_ret_1d").isna().mean().mean()
    print(f"\nsessions: {len(sessions)}  trades: {len(tr)}  features: {n_feat}  "
          f"(mean NaN share on ret_1d cols: {miss:.1%})")
    print(f"-> {out}/sessions.csv, trades_tagged.csv")


if __name__ == "__main__":
    main()
