"""Test 6-month rolling windows for the current best config + scaled position size.

Goal target: 15% profit (= $15,000 on $100k) in 6 months, on 3 distinct date windows.
"""
from __future__ import annotations

import csv
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"
INITIAL_CASH = 100_000


def deep_merge(base: dict, overrides: dict) -> dict:
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def run_config(overrides: dict, label: str) -> Path:
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    return run(tmp_path, DATA)


def rolling_6mo_analysis(run_dir: Path, label: str) -> None:
    # Group trades by exit date
    monthly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0})
    with (run_dir / "trades.csv").open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row["exit_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["exit_time"])
            key = ts.strftime("%Y-%m")
            monthly[key]["pnl"] += float(row["pnl_dollars"] or 0)
            monthly[key]["n"] += 1
            if float(row["pnl_dollars"] or 0) > 0:
                monthly[key]["wins"] += 1

    keys = sorted(monthly.keys())
    print(f"\n  --- 6-month rolling window P&L (need ≥${INITIAL_CASH*0.15:,.0f} per window for goal) ---")
    print(f"  {'window':>16} | {'trades':>6} | {'totalP&L':>10} | {'%return':>8} | {'hit 15%?':>9}")
    print("  " + "-" * 65)
    hits = 0
    for i in range(len(keys) - 5):
        window = keys[i:i+6]
        total = sum(monthly[k]["pnl"] for k in window)
        n = sum(monthly[k]["n"] for k in window)
        pct = total / INITIAL_CASH * 100
        hit = "YES ✓" if pct >= 15 else "no"
        if pct >= 15:
            hits += 1
        print(f"  {window[0]} → {window[-1]} | {n:>6} | ${total:>9.0f} | {pct:>7.2f}% | {hit:>9}")
    print(f"\n  → {hits} of {len(keys)-5} windows hit 15% target")


def main() -> None:
    # Test 1: best filter from previous exploration, scaled up
    for trade_size in [10000, 50000, 90000]:
        run_dir = run_config(
            {
                "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
                "risk_management": {
                    "max_stoploss_pct": 100.0,
                    "risk_reward_ratio": 1.0,
                    "trade_size_dollars": trade_size,
                },
                "order_management": {"cancel_after_bars": 0},
                "costs": {"stop_loss_slippage_ticks": 2},
                "experimental": {
                    "allowed_sides": "long_only",
                    "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
                },
                "logging": {"level": "quiet"},
            },
            label=f"LONG-only + 11:30/15:00 windows, trade_size=${trade_size:,}",
        )
        rolling_6mo_analysis(run_dir, f"trade_size=${trade_size:,}")


if __name__ == "__main__":
    main()
