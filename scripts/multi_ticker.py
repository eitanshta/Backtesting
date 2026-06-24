"""Cross-ticker generalization test: run the CORE strategy (extreme stop,
same_side_replace, NO scale-dependent filters — min_r/gate/cap off, so the
NQ-tuned point thresholds don't contaminate other instruments) on a basket of
liquid futures it was NEVER tuned on. The structural rules (close beyond the
prior candle -> sweep -> breakout -> touch -> revert) are scale-invariant, so a
positive win-rate + avg-R + month-consistency on a ticker = the edge generalizes.

Pulls 1m bars from Databento GLBX.MDP3 (continuous .v.0) into data/ if missing.
`--cost-only` prints the Databento cost for every symbol and pulls nothing.

Usage:
  python scripts/multi_ticker.py --cost-only
  python scripts/multi_ticker.py
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict
from datetime import time as dtime
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
from src.sim_engine import PaperSimEngine
from src import perf
from scripts.signal_scanner import load_bars

START, END = "2025-05-28T00:00:00Z", "2026-05-30T00:00:00Z"
OVERNIGHT = lambda dt: not (dtime(9, 30) <= dt.time() < dtime(16, 0))

# name, databento continuous symbol, tick, $/point, est. commission/RT, asset class
TICKERS = [
    ("ES",  "ES.v.0",  0.25,     50.0, 2.86, "equity-index"),
    ("RTY", "RTY.v.0", 0.10,     50.0, 2.86, "equity-index"),
    ("YM",  "YM.v.0",  1.0,       5.0, 2.86, "equity-index"),
    ("GC",  "GC.v.0",  0.10,    100.0, 2.86, "metal"),
    ("SI",  "SI.v.0",  0.005,  5000.0, 2.86, "metal"),
    ("HG",  "HG.v.0",  0.0005,25000.0, 2.86, "metal"),
    ("CL",  "CL.v.0",  0.01,   1000.0, 2.86, "energy"),
    ("NG",  "NG.v.0",  0.001, 10000.0, 2.86, "energy"),
    ("6E",  "6E.v.0",  0.00005,125000.0, 2.86, "fx"),
    ("6J",  "6J.v.0",  0.0000005, 12500000.0, 2.86, "fx"),
    ("ZN",  "ZN.v.0",  0.015625, 1000.0, 2.86, "rates"),
    ("ZB",  "ZB.v.0",  0.03125,  1000.0, 2.86, "rates"),
]


def csv_path(name):
    return ROOT / "data" / f"{name}_1m_12mo.csv"


def pull(db_symbol, out, client, cost_only=False):
    cost = client.metadata.get_cost(dataset="GLBX.MDP3", symbols=[db_symbol],
                                    stype_in="continuous", schema="ohlcv-1m",
                                    start=START, end=END)
    if cost_only:
        return cost, 0
    data = client.timeseries.get_range(dataset="GLBX.MDP3", symbols=[db_symbol],
                                        stype_in="continuous", schema="ohlcv-1m",
                                        start=START, end=END)
    df = data.to_df().reset_index()
    df["datetime"] = (pd.to_datetime(df["ts_event"], utc=True)
                      .dt.tz_convert("America/New_York").dt.tz_localize(None))
    out_df = df[["datetime", "open", "high", "low", "close", "volume"]].copy()
    out_df = out_df.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)
    out_df["datetime"] = out_df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")
    out_df.to_csv(out, index=False)
    return cost, len(out_df)


def run_core(bars, tick):
    eng = PaperSimEngine(in_session=OVERNIGHT, tick=tick, min_successive=1,
                         min_r_pts=0.0, max_r_vol_mult=0.0, vol_gate_pts=0.0,
                         stop_mode="extreme", same_side_replace=True)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng.trades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cost-only", action="store_true")
    args = ap.parse_args()

    import databento as db
    client = db.Historical(os.getenv("DATABENTO"))

    if args.cost_only:
        total = 0.0
        for name, sym, *_ in TICKERS:
            c, _ = pull(sym, None, client, cost_only=True)
            total += c
            print(f"  {name:4} ({sym:8}): ${c:.4f}")
        print(f"  TOTAL for {len(TICKERS)} tickers, full 12mo 1m: ${total:.2f}")
        return

    rows = []
    for name, sym, tick, pv, comm, klass in TICKERS:
        p = csv_path(name)
        if not p.exists():
            cost, n = pull(sym, p, client, cost_only=False)
            print(f"pulled {name}: {n} bars (${cost:.3f})", flush=True)
        bars = load_bars(str(p))
        t = run_core(bars, tick)
        if not t:
            print(f"{name}: no trades"); continue
        w = sum(1 for x in t if x["outcome"] == "win")
        l = sum(1 for x in t if x["outcome"] == "loss")
        wr = w / (w + l) * 100 if (w + l) else 0
        gross = sum(x["rr"] for x in t)
        bymon = defaultdict(float)
        for x in t:
            bymon[str(x["fill_dt"])[:7]] += x["rr"]
        pos_mo = sum(1 for v in bymon.values() if v > 0)
        nc = perf.summarize(t, point_value=pv, commission_rt=comm, slippage_ticks=1.0)
        rows.append((name, klass, len(t), wr, gross, gross / len(t), pos_mo, len(bymon), nc["net_full_R"]))

    rows.sort(key=lambda r: r[3], reverse=True)
    print(f"\n{'ticker':>6} {'class':>13} {'trades':>7} {'WR%':>6} {'grossR':>8} {'avgR':>7} {'+mo':>6} {'netcostR':>9}")
    print("-" * 80)
    for name, klass, n, wr, g, avg, pm, tm, nc in rows:
        print(f"{name:>6} {klass:>13} {n:>7} {wr:>5.1f}% {g:>+8.1f} {avg:>+7.3f} {pm:>3}/{tm:<2} {nc:>+8.1f}")


if __name__ == "__main__":
    main()
