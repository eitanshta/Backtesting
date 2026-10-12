"""T41.2 — multi-timeframe indicator panel + raw return windows per trade (TA-Lib 0.8.1).

For every row of features/dataset_<tag>.parquet (decision bar d = the last completed bar before the
fill), on each timeframe {1m, 5m, 15m, 60m, 240m, daily session} we read the LAST COMPLETED candle
(clock-aligned bucket [b, b+k) with b+k <= close of bar d; daily = completed CME sessions only) and
the TA-Lib indicators computed on that timeframe's candle series up to that candle (TA-Lib is
causal: value j uses candles <= j).

Indicators per timeframe (11): RSI14, Stoch %K(14,3,3), MACD histogram (12,26,9)/ATR14, Bollinger
%B(20,2), ATR14/close, ADX14, distance to SMA20/50/200 in ATR14, ROC10 in ATR14, MFI14.
Direction-dependent ones are centred and signed into the trade's side (x side).
Raw windows: the last 60 one-minute returns and the last 24 completed five-minute returns, in units
of the 24h mean bar range, signed into the side.

Usage: .venv/bin/python research/T41_ml_side_model/build_mtf.py --tag real | synth1
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import talib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from scripts.bar_window import load_window, SOURCES          # noqa: E402
from scripts.version_report import RESERVE, SPLIT             # noqa: E402
from build_dataset import to_arrays, synthetic_bars, session_table, EPOCH   # noqa: E402

TFS = [1, 5, 15, 60, 240, "D"]
IND = ["rsi", "stoch", "macdh", "bbp", "atrp", "adx", "sma20", "sma50", "sma200", "roc10", "mfi"]
SIGNED = {"rsi", "stoch", "macdh", "bbp", "sma20", "sma50", "sma200", "roc10", "mfi"}


def tf_name(tf):
    return "D" if tf == "D" else f"{tf}m"


MTF_COLS = [f"{i}_{tf_name(tf)}" for tf in TFS for i in IND]
WIN_COLS = [f"r1m_{k}" for k in range(60)] + [f"r5m_{k}" for k in range(24)]


def candles(T, O, H, L, C, V, tf, sess):
    """Returns (end_time_minutes, o, h, l, c, v) arrays of the timeframe's candles."""
    if tf == "D":
        _, s0, s1 = sess
        o = O[s0]; c = C[s1]
        h = np.maximum.reduceat(H, s0); l = np.minimum.reduceat(L, s0); v = np.add.reduceat(V, s0)
        end = T[s1] + 1
        return end, o, h, l, c, v
    b = T // tf
    starts = np.concatenate([[0], np.flatnonzero(np.diff(b)) + 1])
    ends = np.concatenate([starts[1:] - 1, [len(T) - 1]])
    o = O[starts]; c = C[ends]
    h = np.maximum.reduceat(H, starts); l = np.minimum.reduceat(L, starts); v = np.add.reduceat(V, starts)
    end = (b[starts] + 1) * tf          # bucket end (exclusive), minutes since EPOCH
    return end, o, h, l, c, v


def indicators(o, h, l, c, v):
    atr = talib.ATR(h, l, c, 14)
    _, _, mh = talib.MACD(c, 12, 26, 9)
    up, mid, lo = talib.BBANDS(c, 20, 2, 2)
    k, _ = talib.STOCH(h, l, c, 14, 3, 0, 3, 0)
    out = {
        "rsi": talib.RSI(c, 14) - 50,
        "stoch": k - 50,
        "macdh": mh / atr,
        "bbp": (c - lo) / (up - lo) - 0.5,
        "atrp": atr / c * 1e4,
        "adx": talib.ADX(h, l, c, 14),
        "sma20": (c - talib.SMA(c, 20)) / atr,
        "sma50": (c - talib.SMA(c, 50)) / atr,
        "sma200": (c - talib.SMA(c, 200)) / atr,
        "roc10": (c - np.concatenate([np.full(10, np.nan), c[:-10]])) / atr,
        "mfi": talib.MFI(h, l, c, v.astype(float), 14) - 50,
    }
    return out


def build(arrays, sess, rows):
    """rows: DataFrame with dec_dt (decision bar open time), side (+1/-1). Returns feature frame."""
    T, O, H, L, C, V = arrays
    dec = ((pd.to_datetime(rows["dec_dt"]) - pd.Timestamp(EPOCH)).dt.total_seconds() // 60).astype(np.int64).values
    di = np.searchsorted(T, dec); assert (T[di] == dec).all(), "decision bar missing"
    close_t = dec + 1
    side = rows["side"].values.astype(float)
    feats = {}
    c5_ret = None
    for tf in TFS:
        end, o, h, l, c, v = candles(T, O, H, L, C, V, tf, sess)
        ind = indicators(o, h, l, c, v)
        if tf == "D":   # completed sessions = session day strictly before the decision bar's session day
            j = np.searchsorted(sess[0], (dec + 6 * 60) // 1440, side="left") - 1
        else:
            j = np.searchsorted(end, close_t, side="right") - 1    # last candle with end <= close of d
        ok = j >= 0
        for name, arr in ind.items():
            x = np.where(ok, arr[np.clip(j, 0, None)], np.nan)
            if name in SIGNED:
                x = x * side
            feats[f"{name}_{tf_name(tf)}"] = x
        if tf == 5:
            c5, j5 = c, j
    # raw windows (signed, in units of the 24h mean bar range)
    rng = H - L
    csum = np.concatenate([[0.0], np.cumsum(rng)])
    v24 = (csum[di + 1] - csum[np.maximum(0, di - 1439)]) / np.minimum(di + 1, 1440)
    r1 = np.diff(C, prepend=C[0])
    for k in range(60):
        feats[f"r1m_{k}"] = r1[np.maximum(0, di - k)] / v24 * side
    r5 = np.diff(c5, prepend=c5[0])
    for k in range(24):
        feats[f"r5m_{k}"] = np.where(j5 - k >= 0, r5[np.clip(j5 - k, 0, None)], np.nan) / v24 * side
    return pd.DataFrame(feats, index=rows.index)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="real")
    a = ap.parse_args()
    ds = pd.read_parquet(HERE / "features" / f"dataset_{a.tag}.parquet")
    hi = RESERVE if a.tag == "real" else SPLIT
    bars, _ = load_window(EPOCH, hi, SOURCES)
    assert bars[-1].dt < RESERVE
    if a.tag.startswith("synth"):
        bars = synthetic_bars(bars, int(a.tag[5:]))
    arrays = to_arrays(bars); sess = session_table(arrays[0])
    f = build(arrays, sess, ds)
    keys = ds[["cell", "fill_dt", "side_str"]]
    out = pd.concat([keys, f], axis=1)
    out.to_parquet(HERE / "features" / f"mtf_{a.tag}.parquet", index=False)
    nan = f.isna().mean()
    print(f"{a.tag}: {len(out)} rows x {f.shape[1]} features; max NaN share {nan.max():.3f} ({nan.idxmax()})")


if __name__ == "__main__":
    main()
