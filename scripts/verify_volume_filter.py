"""Verify the 1.5x volume filter result: monthly + rolling 6-month windows."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_5m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"

OVERRIDES = {
    "indicators": {
        "volume_filter_enabled": True,
        "volume_lookback_bars": 20,
        "volume_multiplier": 1.5,
    },
    "logging": {"level": "quiet"},
}


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def main() -> None:
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, OVERRIDES)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA)

    with (run_dir / "summary.json").open() as f:
        summary = json.load(f)
    print(f"\nFunnel:")
    for k, v in summary["funnel"].items():
        print(f"  {k}: {v}")

    monthly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0})
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        for row in r:
            if not row["exit_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["exit_time"])
            key = ts.strftime("%Y-%m")
            pnl = float(row["pnl_dollars"] or 0)
            monthly[key]["pnl"] += pnl
            monthly[key]["n"] += 1
            if pnl > 0:
                monthly[key]["wins"] += 1

    print(f"\n--- Monthly P&L (vol filter ≥1.5×) ---")
    print(f"{'Month':>8} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10}")
    print("-" * 45)
    profitable_months = 0
    keys = sorted(monthly.keys())
    for k in keys:
        m = monthly[k]
        wr = m["wins"] / m["n"] * 100 if m["n"] else 0
        marker = " <" if m["pnl"] > 0 else ""
        if m["pnl"] > 0:
            profitable_months += 1
        print(f"{k:>8} | {m['n']:>6} | {wr:>5.1f}% | {m['pnl']:>10.0f}{marker}")
    print(f"\n  Profitable months: {profitable_months}/{len(monthly)}")

    print(f"\n--- 6-month rolling windows ---")
    profitable_windows = 0
    for i in range(len(keys) - 5):
        win = keys[i:i+6]
        total = sum(monthly[k]["pnl"] for k in win)
        n = sum(monthly[k]["n"] for k in win)
        if total > 0:
            profitable_windows += 1
        marker = " ✓" if total > 0 else " ✗"
        print(f"  {win[0]} → {win[-1]} | n={n:>4} | total=${total:>7.0f}{marker}")
    print(f"\n  Profitable 6-month windows: {profitable_windows}/{len(keys)-5}")


if __name__ == "__main__":
    main()
