"""Sweep ONE strategy config key over a list of values on tick-resolved execution.

  python scripts/sweep_param.py --bars ... --ticks ... --start ... --end ... \
      --config config/trader_basics.yaml --param swing_stop_ticks --values 0,1,4,12 \
      --output reports/param_sweep/swing_stop_ticks_mar2026.json
Loads bars + ticks once; every other setting comes from --config (see sweep_swing_count.py).
"""
from __future__ import annotations

import argparse
import copy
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


def parse_val(v: str):
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--ticks", required=True, type=Path)
    ap.add_argument("--config", default="config/trader_basics.yaml")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--param", required=True)
    ap.add_argument("--values", required=True)
    ap.add_argument("--output", required=True, type=Path)
    a = ap.parse_args()
    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    base = yaml.safe_load(Path(a.config).read_text())
    bars, ticks = load_bars(a.bars), TradeTickStore(a.ticks)
    cells = []
    for raw in a.values.split(","):
        val = parse_val(raw)
        cfg = copy.deepcopy(base); cfg["strategy"][a.param] = val
        trades, counts, _ = replay_cell(bars, ticks, cfg, start, end)
        s = summarize(trades)
        med_r = float(pd.Series([t["r"] for t in trades]).median()) if trades else None
        cells.append({"param": a.param, "value": val, **s, "median_r_pts": med_r,
                      "setups": counts.get("setup", 0), "no_swing": counts.get("rejected", 0)})
        print(f"{a.param}={val!s:<6} trades={s['trades']:>5}  WR={s['win_rate']:5.1f}  gross={s['gross_R']:+7.1f}  "
              f"net={s['net_full_R']:+7.1f}  dd={s['net_dd_R']:6.1f}  medR={med_r}", flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps({"config": a.config, "window_et": [str(start), str(end)],
                                    "code_version": code_version(), "cells": cells}, indent=2) + "\n")


if __name__ == "__main__":
    main()
