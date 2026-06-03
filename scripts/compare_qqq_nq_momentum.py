"""Compare momentum strategy across QQQ and NQ at 1m and 5m timeframes."""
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

BASE_CONFIG = "config/mtls_v1.yaml"

# Same momentum config for all 4 — the only differences are data + market params
DATASETS = [
    # (label, csv, timeframe, tick_size, sessions_24h, trade_size)
    ("QQQ 1m", "data/QQQ_1m_2026-05-20_2026-05-27.csv",   "1m", 0.01, False, 10_000),
    ("QQQ 5m", "data/QQQ_5m_2026-04-27_2026-05-27.csv",   "5m", 0.01, False, 10_000),
    ("NQ  1m", "data/NQ_1m_2026-05-20_2026-05-27.csv",    "1m", 0.25, True,  50_000),
    ("NQ  5m", "data/NQ_5m_2026-04-27_2026-05-27.csv",    "5m", 0.25, True,  50_000),
]


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(label, data, timeframe, tick_size, sessions_24h, trade_size):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    overrides = {
        "market_data": {"ticker": label.split()[0], "timeframe": timeframe, "tick_size": tick_size},
        "risk_management": {
            "trade_size_dollars": trade_size,
            "max_stoploss_pct": 100.0,    # disabled so NQ trades aren't all rejected
        },
        "experimental": {"reverse_signals": True},  # MOMENTUM mode
        "logging": {"level": "quiet"},
    }
    if sessions_24h:
        overrides["session"] = {
            "flatten_before_close_minutes": 0,
            "cold_start_each_session": False,
            "session_start": "00:00",
            "session_end_time": "23:59",
            "trading_hours": "24H",
            "timezone": "America/New_York",
        }
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf); tmp = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp, data, output_base="runs/compare")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in csv.DictReader(f))
    return label, s, total_pnl, trade_size


def main() -> None:
    results = [trial(*d) for d in DATASETS]

    print(f"\n{'=' * 110}")
    print(f"{'Dataset':<10} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'avgW':>8} | {'avgL':>8} | {'totalP&L':>10} | {'return%':>8} | "
          f"{'PF':>5} | {'maxDD':>9}")
    print("-" * 110)
    for label, s, total, size in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        # Return is on $100k account (not on position size)
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        marker = " ✓" if ret_pct > 0 else ""
        print(f"{label:<10} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['avg_win_dollars']:>8.2f} | "
              f"{p['avg_loss_dollars']:>8.2f} | ${total:>9.0f} | "
              f"{ret_pct:>7.2f}%{marker} | {pf:>5.2f} | "
              f"${p['max_drawdown_dollars']:>8.0f}")
    print("=" * 110)

    print(f"\n--- Funnel comparison (setups → trades) ---")
    print(f"{'Dataset':<10} | {'setups':>6} | {'breakouts':>9} | {'filled':>6} | {'closed':>6}")
    print("-" * 50)
    for label, s, _, _ in results:
        f = s["funnel"]
        print(f"{label:<10} | {f['setups_formed']:>6} | {f['breakouts']:>9} | "
              f"{f['limits_filled']:>6} | {f['trades_closed']:>6}")


if __name__ == "__main__":
    main()
