"""Run 5m backtest with SL disabled — count wins/losses by exit reason."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_5m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"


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
    cfg = deep_merge(base, {"experimental": {"disable_sl": True}, "logging": {"level": "quiet"}})
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA)

    with (run_dir / "summary.json").open() as f:
        s = json.load(f)

    by_reason = defaultdict(lambda: {"n": 0, "wins": 0, "losses": 0, "pnl": 0.0})
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        for row in r:
            reason = row.get("exit_reason") or "(none)"
            pnl = float(row["pnl_dollars"]) if row["pnl_dollars"] else 0.0
            b = by_reason[reason]
            b["n"] += 1
            b["pnl"] += pnl
            if pnl > 0:
                b["wins"] += 1
            elif pnl < 0:
                b["losses"] += 1

    p = s["performance"]
    print(f"\n=== SL DISABLED — full year QQQ 5m ===")
    print(f"  trades:    {p['total_trades']}")
    print(f"  win rate:  {p['win_rate']*100:.1f}%")
    print(f"  expect:    ${p['expectancy_per_trade']:.2f}/trade")
    print(f"  total P&L: ${p['total_trades']*p['expectancy_per_trade']:.0f}")
    print(f"  max DD:    ${p['max_drawdown_dollars']:.0f}")
    print(f"  avg win:   ${p['avg_win_dollars']:.2f}")
    print(f"  avg loss:  ${p['avg_loss_dollars']:.2f}")
    print(f"  longest losing streak: {p['largest_losing_streak']}")
    print(f"\n--- By exit reason ---")
    print(f"{'reason':>18} | {'count':>6} | {'wins':>5} | {'losses':>6} | {'totalP&L':>10}")
    print("-" * 60)
    for reason in sorted(by_reason.keys()):
        b = by_reason[reason]
        print(f"{reason:>18} | {b['n']:>6} | {b['wins']:>5} | {b['losses']:>6} | ${b['pnl']:>9.0f}")


if __name__ == "__main__":
    main()
