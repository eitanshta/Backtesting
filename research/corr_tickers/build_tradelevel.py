"""Trade-level cross-asset lead-lag features, computed AT SETUP TIME.

For every baseline trade, look up what each cross ticker was doing as of the
trade's completed SETUP bar (decision time — everything is knowable live):

  X_ret15 / X_ret60 / X_ret240   momentum over the last 15m / 1h / 4h
  X_div15 / X_div60 / X_div240   X return minus NQ return (divergence)
  X_ret_sess                     X move since 16:00 ET session start
  X_conf                         sweep confirmation: distance (bps) of X from
                                 its OWN running session extreme in the sweep
                                 direction (long trade = NQ swept a low -> how
                                 far is X above its session low; 0 = X at its
                                 extreme too = macro-confirmed sweep)
  X_newext5                      X printed a new session extreme (sweep dir)
                                 within the last 5 minutes (0/1)

All series are 1m closes forward-filled onto the NQ minute index (never
backward), so a stale/halted feed can only look flat, not leak the future.

Usage:
  python research/corr_tickers/build_tradelevel.py --trades <run>/trades.csv --out <dir>
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"
CROSS = {"ES": "ES_1m_12mo", "YM": "YM_1m_12mo", "RTY": "RTY_1m_12mo",
         "ZN": "ZN_1m_12mo", "ZB": "ZB_1m_12mo", "6J": "6J_1m_12mo",
         "6E": "6E_1m_12mo", "GC": "GC_1m_12mo", "CL": "CL_1m_12mo",
         "BTC": "BTC_1m_9mo"}
# prior-year (2024-25) validation set — only the tickers with fetched data
CROSS_PRIOR = {"ES": "ES_1m_prior12mo", "RTY": "RTY_1m_prior12mo",
               "ZN": "ZN_1m_prior12mo", "ZB": "ZB_1m_prior12mo",
               "6J": "6J_1m_prior12mo", "CL": "CL_1m_prior12mo",
               "BTC": "BTC_1m_prior12mo"}
NQ_STEMS = {"12mo": "NQ_1m_12mo", "prior": "NQ_1m_prior12mo"}
WINDOWS = {"15": 15, "60": 60, "240": 240}


def load_close(stem: str) -> pd.Series:
    df = pd.read_csv(DATA / f"{stem}.csv", usecols=["datetime", "close"],
                     parse_dates=["datetime"])
    s = df.set_index("datetime")["close"].sort_index()
    return s[~s.index.duplicated(keep="last")]


def session_id(idx: pd.DatetimeIndex) -> np.ndarray:
    return (idx - pd.Timedelta(hours=16)).date


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--year", choices=("12mo", "prior"), default="12mo",
                    help="12mo = 2025-26 discovery year; prior = 2024-25 validation year")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    global CROSS
    if args.year == "prior":
        CROSS = CROSS_PRIOR
    nq = load_close(NQ_STEMS[args.year])
    idx = nq.index
    sid = pd.Series(session_id(idx), index=idx)

    frame = pd.DataFrame(index=idx)
    frame["sid"] = sid

    def add_ticker(name: str, s: pd.Series):
        c = s.reindex(idx).ffill()
        g = c.groupby(sid)
        cmin, cmax = g.cummin(), g.cummax()
        sess_open = g.transform("first")
        for lbl, w in WINDOWS.items():
            frame[f"{name}_ret{lbl}"] = c / c.shift(w) - 1.0
        frame[f"{name}_ret_sess"] = c / sess_open - 1.0
        # distance from running session extreme, in bps of price
        frame[f"{name}_off_low"] = (c - cmin) / c * 1e4
        frame[f"{name}_off_high"] = (cmax - c) / c * 1e4
        # new extreme printed within the last 5 minutes
        frame[f"{name}_newlow5"] = (cmin < cmin.shift(5)).astype(float)
        frame[f"{name}_newhigh5"] = (cmax > cmax.shift(5)).astype(float)

    add_ticker("NQ", nq)
    present = {}
    for name, stem in CROSS.items():
        if not (DATA / f"{stem}.csv").exists():
            print(f"  !! {name}: {stem}.csv missing, skipped")
            continue
        add_ticker(name, load_close(stem))
        present[name] = stem
        print(f"  {name} aligned")

    tr = pd.read_csv(args.trades, parse_dates=["fill_ts_et", "setup_dt"])
    tr["win"] = (tr["rr"] > 0).astype(int)
    tr["session_date"] = (tr["fill_ts_et"] - pd.Timedelta(hours=16)).dt.date

    merged = tr.merge(frame, left_on="setup_dt", right_index=True, how="left")
    matched = merged["NQ_ret15"].notna().mean()
    print(f"\ntrades {len(merged)}  setup_dt matched to a bar: {matched:.1%}")

    is_long = merged["side"] == "long"
    for name in list(CROSS) + ["NQ"]:
        for lbl in WINDOWS:
            merged[f"{name}_div{lbl}"] = merged[f"{name}_ret{lbl}"] - merged[f"NQ_ret{lbl}"]
        merged[f"{name}_div_sess"] = merged[f"{name}_ret_sess"] - merged["NQ_ret_sess"]
        # confirmation: distance from X's own extreme in the NQ sweep direction
        merged[f"{name}_conf"] = np.where(is_long, merged[f"{name}_off_low"],
                                          merged[f"{name}_off_high"])
        merged[f"{name}_newext5"] = np.where(is_long, merged[f"{name}_newlow5"],
                                             merged[f"{name}_newhigh5"])
        # signed momentum: + = moving WITH the expected reversion direction
        for lbl in WINDOWS:
            merged[f"{name}_mom{lbl}_signed"] = np.where(
                is_long, merged[f"{name}_ret{lbl}"], -merged[f"{name}_ret{lbl}"])

    merged.to_csv(out / "trades_leadlag.csv", index=False)
    print(f"-> {out}/trades_leadlag.csv  ({merged.shape[1]} cols)")


if __name__ == "__main__":
    main()
