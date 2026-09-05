"""Grid-sweep several strategy config keys at once on tick-resolved execution.

  python scripts/sweep_grid.py --bars ... --ticks ... --start ... --end ... \
      --config config/trader_basics.yaml \
      --set fvg_filter=true swing_count_window_min=10 \
      --grid swing_count_min=0,1,2,3 trend_ema_len=0,50,200,600 \
      --output reports/grid_sweep/trend_x_swing_mar2026.json
--set fixes keys for every cell; --grid takes the cartesian product. Loads data once.
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.backtest_hybrid import TradeTickStore, summarize  # noqa: E402
from scripts.signal_scanner import load_bars  # noqa: E402
from scripts.sweep_param import parse_val  # noqa: E402
from scripts.sweep_swing_count import replay_cell  # noqa: E402
from src.version import code_version  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--ticks", required=True, type=Path)
    ap.add_argument("--config", default="config/trader_basics.yaml")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--set", nargs="*", default=[], help="key=value fixed for every cell")
    ap.add_argument("--grid", nargs="+", required=True, help="key=v1,v2,... swept (cartesian product)")
    ap.add_argument("--output", required=True, type=Path)
    a = ap.parse_args()
    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    base = yaml.safe_load(Path(a.config).read_text())
    for kv in a.set:
        k, v = kv.split("=", 1); base["strategy"][k] = parse_val(v)
    keys, values = [], []
    for kv in a.grid:
        k, v = kv.split("=", 1); keys.append(k); values.append([parse_val(x) for x in v.split(",")])
    bars, ticks = load_bars(a.bars), TradeTickStore(a.ticks)
    cells = []
    for combo in itertools.product(*values):
        cfg = copy.deepcopy(base)
        for k, v in zip(keys, combo):
            cfg["strategy"][k] = v
        trades, counts, _ = replay_cell(bars, ticks, cfg, start, end)
        s = summarize(trades)
        by_side = {sd: summarize([t for t in trades if t["side"] == sd]) for sd in ("long", "short")}
        cell = {**dict(zip(keys, combo)), **s, "setups": counts.get("setup", 0),
                "setups_filtered": counts.get("setup_filtered", 0),
                "long": by_side["long"], "short": by_side["short"]}
        cells.append(cell)
        tag = " ".join(f"{k}={v}" for k, v in zip(keys, combo))
        L, Sh = by_side["long"], by_side["short"]
        print(f"{tag:<40} trades={s['trades']:>5}  WR={s['win_rate']:5.1f}  gross={s['gross_R']:+7.1f}  "
              f"net={s['net_full_R']:+7.1f}  dd={s['net_dd_R']:6.1f}  | long {L['trades']:>4} {L['win_rate']:4.1f}% {L['net_full_R']:+6.1f}"
              f"  | short {Sh['trades']:>4} {Sh['win_rate']:4.1f}% {Sh['net_full_R']:+6.1f}", flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps({"config": a.config, "fixed": a.set, "window_et": [str(start), str(end)],
                                    "code_version": code_version(), "cells": cells}, indent=2) + "\n")


if __name__ == "__main__":
    main()
