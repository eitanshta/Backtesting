"""Sweep the swing-count setup gate on tick-resolved execution.

Loads one month's bars + Databento ticks ONCE and replays the HybridTickEngine for
every (swing_count_window_min, swing_count_min) cell, so a 3x5 grid costs seconds
rather than fifteen full backtest_hybrid runs. Same engine, same config, same
warm-up as scripts/backtest_hybrid.py — only the two gate knobs vary.

Usage:
  python scripts/sweep_swing_count.py --bars data/NQ_1m_12mo.csv \
      --ticks data/orderflow/NQ_trades_2026-03.dbn.zst \
      --start "2026-02-28 19:00:00" --end "2026-03-31 20:00:00" \
      --config config/trader_basics.yaml --windows 10,30,45 --mins 0,1,2,3,4 \
      --output reports/swing_count_sweep/mar2026.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.backtest_hybrid import TradeTickStore, build_engine, summarize, utc_ns_from_et  # noqa: E402
from scripts.signal_scanner import load_bars  # noqa: E402
from src.version import code_version  # noqa: E402


def replay_cell(bars, ticks, cfg, start, end):
    engine = build_engine(cfg)
    counts = Counter()
    setup_counts = Counter()

    def on_event(kind, data):
        counts[kind] += 1
        if kind == "setup_filtered":
            setup_counts[data.get("swing_count")] += 1

    engine.on_event = on_event
    last_px = last_dt = None
    for bar in bars:
        stamp = pd.Timestamp(bar.dt)
        if stamp < start:
            engine.warmup_bar(bar)
            continue
        if stamp >= end:
            break
        t0 = utc_ns_from_et(bar.dt)
        lo = int(np.searchsorted(ticks.ts, t0, side="left"))
        hi = int(np.searchsorted(ticks.ts, t0 + 60_000_000_000, side="left"))
        prices = ticks.price[lo:hi]
        if len(prices):
            last_px = float(prices[-1])
            last_dt = bar.dt + pd.Timedelta(nanoseconds=int(ticks.ts[hi - 1] - t0)).to_pytimedelta()
        engine.on_bar(bar, ticks.ts[lo:hi] - t0, prices)
    engine.finalize(last_px, last_dt)
    for t in engine.trades:
        setup_counts[t.get("swing_count")] += 0     # keep keys stable
    trade_counts = Counter(t.get("swing_count") for t in engine.trades)
    return engine.trades, counts, trade_counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--ticks", required=True, type=Path)
    ap.add_argument("--config", default="config/trader_basics.yaml")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--windows", default="10,30,45")
    ap.add_argument("--mins", default="0,1,2,3,4")
    ap.add_argument("--output", required=True, type=Path)
    a = ap.parse_args()

    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    base = yaml.safe_load(Path(a.config).read_text())
    bars = load_bars(a.bars)
    ticks = TradeTickStore(a.ticks)
    windows = [int(x) for x in a.windows.split(",")]
    mins = [int(x) for x in a.mins.split(",")]

    cells = []
    for w in windows:
        for m in mins:
            cfg = copy.deepcopy(base)
            cfg["strategy"]["swing_count_window_min"] = w
            cfg["strategy"]["swing_count_min"] = m
            trades, counts, trade_counts = replay_cell(bars, ticks, cfg, start, end)
            s = summarize(trades)
            cell = {"window_min": w, "min_count": m, **s,
                    "setups": counts.get("setup", 0), "setups_filtered": counts.get("setup_filtered", 0),
                    "trade_swing_count_hist": {str(k): v for k, v in sorted(trade_counts.items(), key=lambda kv: (kv[0] is None, kv[0]))}}
            cells.append(cell)
            print(f"W={w:>3} X>={m}  trades={s['trades']:>5}  WR={s['win_rate']:5.1f}  "
                  f"gross={s['gross_R']:+7.1f}  net={s['net_full_R']:+7.1f}  dd={s['net_dd_R']:6.1f}  "
                  f"setups={cell['setups']} filtered={cell['setups_filtered']}", flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps({"config": a.config, "window_et": [str(start), str(end)],
                                    "code_version": code_version(), "cells": cells}, indent=2) + "\n")


if __name__ == "__main__":
    main()
