"""Sweep the fair-value-gap setup gate on tick-resolved execution (trader basics).

Cells: gates OFF (baseline; its trades are written to <output>.baseline_trades.csv
with the FVG features for post-hoc bucketing), fvg_filter alone, then fvg_filter
with each fvg_max_eaten / fvg_min_size_pts / fvg_reject_wick_break value.
Loads bars + ticks once (see scripts/sweep_swing_count.py).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.backtest_hybrid import TradeTickStore, summarize  # noqa: E402
from scripts.signal_scanner import load_bars  # noqa: E402
from scripts.sweep_swing_count import replay_cell  # noqa: E402
from src.version import code_version  # noqa: E402

FEATS = ["fvg_in", "fvg_kind", "fvg_lo", "fvg_hi", "fvg_size", "fvg_eaten", "fvg_wick_broke", "fvg_age_min"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--ticks", required=True, type=Path)
    ap.add_argument("--config", default="config/trader_basics.yaml")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--eaten", default="0.25,0.5,0.75")
    ap.add_argument("--sizes", default="2,4,8")
    ap.add_argument("--output", required=True, type=Path)
    a = ap.parse_args()

    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    base = yaml.safe_load(Path(a.config).read_text())
    bars = load_bars(a.bars)
    ticks = TradeTickStore(a.ticks)

    grid = [("baseline", {})]
    grid.append(("in_fvg", {"fvg_filter": True}))
    grid += [(f"in_fvg eaten<={e}", {"fvg_filter": True, "fvg_max_eaten": float(e)}) for e in a.eaten.split(",")]
    grid += [(f"in_fvg size>={s}", {"fvg_filter": True, "fvg_min_size_pts": float(s)}) for s in a.sizes.split(",")]
    grid.append(("in_fvg no_wick_break", {"fvg_filter": True, "fvg_reject_wick_break": True}))

    cells = []
    a.output.parent.mkdir(parents=True, exist_ok=True)
    for label, over in grid:
        cfg = copy.deepcopy(base)
        cfg["strategy"].update(over)
        trades, counts, _ = replay_cell(bars, ticks, cfg, start, end)
        s = summarize(trades)
        cell = {"label": label, "overrides": over, **s,
                "setups": counts.get("setup", 0), "setups_filtered": counts.get("setup_filtered", 0)}
        cells.append(cell)
        print(f"{label:<24} trades={s['trades']:>5}  WR={s['win_rate']:5.1f}  gross={s['gross_R']:+7.1f}  "
              f"net={s['net_full_R']:+7.1f}  dd={s['net_dd_R']:6.1f}  setups={cell['setups']} "
              f"filtered={cell['setups_filtered']}", flush=True)
        if label == "baseline":
            cols = ["fill_dt", "side", "entry", "stop", "tp", "r", "outcome", "rr", "swing_count"] + FEATS
            with open(str(a.output) + ".baseline_trades.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
                w.writeheader(); w.writerows(trades)
    a.output.write_text(json.dumps({"config": a.config, "window_et": [str(start), str(end)],
                                    "code_version": code_version(), "cells": cells}, indent=2) + "\n")


if __name__ == "__main__":
    main()
