"""Kill-attempt deep-dive on ZN_newext5 (fresh ZN session extreme in the NQ
sweep direction within N minutes of the setup bar -> higher WR).

Checks: hour-of-day confound, side, quarterly stability, window {3,5,10,15},
lag-1 (feed-latency honest), extreme on intrabar low/high vs close, ZB/6J
variants, rr-based effect, vol24 strata.

Usage: python research/corr_tickers/zn_deepdive.py --trades <run>/trades.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"
SPLIT = pd.Timestamp("2026-02-01")


def load(stem, cols=("close", "low", "high")):
    df = pd.read_csv(DATA / f"{stem}.csv",
                     usecols=["datetime", *cols], parse_dates=["datetime"])
    df = df.set_index("datetime").sort_index()
    return df[~df.index.duplicated(keep="last")]


def newext_flags(x: pd.DataFrame, idx: pd.DatetimeIndex, windows, use_intrabar: bool):
    """Return dict window -> (newlow, newhigh) boolean Series on idx."""
    lo_src = x["low"] if use_intrabar else x["close"]
    hi_src = x["high"] if use_intrabar else x["close"]
    lo = lo_src.reindex(idx).ffill()
    hi = hi_src.reindex(idx).ffill()
    sid = pd.Series((idx - pd.Timedelta(hours=16)).date, index=idx)
    cmin = lo.groupby(sid).cummin()
    cmax = hi.groupby(sid).cummax()
    out = {}
    for w in windows:
        out[w] = ((cmin < cmin.shift(w)), (cmax > cmax.shift(w)))
    return out


def wr(d):
    return d.win.mean() if len(d) else np.nan


def effect(tr, flag_col, label):
    for half, d in (("train", tr[tr.fill_ts_et < SPLIT]),
                    ("test ", tr[tr.fill_ts_et >= SPLIT])):
        hi, lo = d[d[flag_col] == 1], d[d[flag_col] == 0]
        print(f"    {label:<28} {half}: WR {wr(hi):.3f} (n={len(hi):>4}) vs "
              f"{wr(lo):.3f} (n={len(lo):>4})  d={wr(hi)-wr(lo):+.3f}  "
              f"rr_hi {hi.rr.mean():+.3f} rr_lo {lo.rr.mean():+.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    a = ap.parse_args()

    nq = load("NQ_1m_12mo", cols=("close",))
    idx = nq.index
    tr = pd.read_csv(a.trades, parse_dates=["fill_ts_et", "setup_dt"])
    tr["win"] = (tr.rr > 0).astype(int)
    tr["is_long"] = tr.side == "long"
    tr["hour"] = tr.setup_dt.dt.hour

    tickers = {"ZN": load("ZN_1m_12mo"), "ZB": load("ZB_1m_12mo"),
               "6J": load("6J_1m_12mo")}
    windows = [3, 5, 10, 15]

    for name, x in tickers.items():
        for intrabar in (False, True):
            flags = newext_flags(x, idx, windows, intrabar)
            for w, (nl, nh) in flags.items():
                col = f"{name}_ne{w}{'i' if intrabar else ''}"
                m = tr.setup_dt
                tr[col] = np.where(tr.is_long, nl.reindex(m).values,
                                   nh.reindex(m).values).astype(float)
                # lag-1 (state as of the PREVIOUS completed minute)
                tr[col + "_lag"] = np.where(
                    tr.is_long, nl.shift(1).reindex(m).values,
                    nh.shift(1).reindex(m).values).astype(float)

    print("=== window / source variants (close-based unless 'i') ===")
    for name in tickers:
        for w in windows:
            effect(tr, f"{name}_ne{w}", f"{name} win={w}m close")
        for w in windows:
            effect(tr, f"{name}_ne{w}i", f"{name} win={w}m intrabar")
        print()

    print("=== lag-1 honesty (ZN close-based) ===")
    for w in windows:
        effect(tr, f"ZN_ne{w}_lag", f"ZN win={w}m lag1")

    base = "ZN_ne5"
    print("\n=== ZN_ne5 by SIDE ===")
    for s in (True, False):
        d = tr[tr.is_long == s]
        print(f"  side={'long' if s else 'short'}")
        effect(d, base, "ZN ne5")

    print("\n=== ZN_ne5 by HOUR (setup hour, ET) — hi-n hours only ===")
    for h in sorted(tr.hour.unique()):
        d = tr[tr.hour == h]
        n_hi = int(d[base].sum())
        if n_hi < 15:
            continue
        hi, lo = d[d[base] == 1], d[d[base] == 0]
        print(f"  h={h:02d}  WR {wr(hi):.3f} (n={len(hi):>3}) vs {wr(lo):.3f} "
              f"(n={len(lo):>4})  d={wr(hi)-wr(lo):+.3f}")
    print("  newext5 trade share by hour:",
          tr[tr[base] == 1].hour.value_counts(normalize=True).sort_index()
            .round(2).to_dict())

    print("\n=== ZN_ne5 quarterly stability ===")
    tr["q"] = tr.fill_ts_et.dt.to_period("Q").astype(str)
    for q, d in tr.groupby("q"):
        hi, lo = d[d[base] == 1], d[d[base] == 0]
        print(f"  {q}: WR {wr(hi):.3f} (n={len(hi):>3}) vs {wr(lo):.3f} "
              f"(n={len(lo):>4})  d={wr(hi)-wr(lo):+.3f}")

    print("\n=== ZN_ne5 within vol24 terciles ===")
    tr["volb"] = pd.qcut(tr.vol24, 3, labels=["loV", "midV", "hiV"])
    for vb, d in tr.groupby("volb", observed=True):
        hi, lo = d[d[base] == 1], d[d[base] == 0]
        print(f"  {vb}: WR {wr(hi):.3f} (n={len(hi):>3}) vs {wr(lo):.3f} "
              f"(n={len(lo):>4})  d={wr(hi)-wr(lo):+.3f}")

    print("\n=== combos ===")
    tr["ZN_or_6J"] = ((tr["ZN_ne5"] == 1) | (tr["6J_ne5"] == 1)).astype(float)
    tr["ZN_and_6J"] = ((tr["ZN_ne5"] == 1) & (tr["6J_ne5"] == 1)).astype(float)
    effect(tr, "ZN_or_6J", "ZN|6J ne5")
    effect(tr, "ZN_and_6J", "ZN&6J ne5")

    out = Path(a.trades).parent / "zn_deepdive_flags.csv"
    tr.to_csv(out, index=False)
    print(f"\nflags -> {out}")


if __name__ == "__main__":
    main()
