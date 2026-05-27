"""Test the LONG-only + (11:30-12:00, 15:00-15:30) filter and show monthly breakdown."""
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

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"

OVERRIDES = {
    "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
    "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": 1.0},
    "order_management": {"cancel_after_bars": 0},
    "costs": {"stop_loss_slippage_ticks": 2},  # realistic friction
    "experimental": {
        "allowed_sides": "long_only",
        "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
    },
    "logging": {"level": "quiet"},
}


def deep_merge(base: dict, overrides: dict) -> dict:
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

    # Summary
    with (run_dir / "summary.json").open() as f:
        summary = json.load(f)
    p = summary["performance"]
    print(f"\n=== Overall ===")
    print(f"  trades:  {p['total_trades']}")
    print(f"  win %:   {p['win_rate']*100:.1f}%")
    print(f"  expect:  ${p['expectancy_per_trade']:.2f}/trade")
    print(f"  total:   ${p['total_trades']*p['expectancy_per_trade']:.0f}")
    print(f"  PF:      {p['profit_factor']}")
    print(f"  maxDD:   ${p['max_drawdown_dollars']:.0f}")

    # Monthly breakdown
    monthly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0})
    with (run_dir / "trades.csv").open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row["exit_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["exit_time"])
            key = ts.strftime("%Y-%m")
            pnl = float(row["pnl_dollars"] or 0)
            monthly[key]["pnl"] += pnl
            monthly[key]["n"] += 1
            if pnl > 0:
                monthly[key]["wins"] += 1

    print(f"\n=== Monthly P&L ===")
    print(f"{'Month':>8} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10}")
    print("-" * 45)
    profitable_months = 0
    for k in sorted(monthly.keys()):
        m = monthly[k]
        wr = m["wins"] / m["n"] * 100 if m["n"] else 0
        marker = " <" if m["pnl"] > 0 else ""
        if m["pnl"] > 0:
            profitable_months += 1
        print(f"{k:>8} | {m['n']:>6} | {wr:>5.1f}% | {m['pnl']:>10.0f}{marker}")
    print(f"\n  Profitable months: {profitable_months} / {len(monthly)}")


if __name__ == "__main__":
    main()
