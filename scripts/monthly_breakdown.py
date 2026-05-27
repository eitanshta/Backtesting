"""Monthly P&L breakdown of the trade ledger from the best config so far."""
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

    # Aggregate trades.csv by month
    monthly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0, "losses": 0})
    with (run_dir / "trades.csv").open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row["exit_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            try:
                ts = datetime.fromisoformat(row["exit_time"])
            except ValueError:
                continue
            key = ts.strftime("%Y-%m")
            pnl = float(row["pnl_dollars"] or 0)
            monthly[key]["pnl"] += pnl
            monthly[key]["n"] += 1
            if pnl > 0:
                monthly[key]["wins"] += 1
            elif pnl < 0:
                monthly[key]["losses"] += 1

    print(f"\n{'Month':>8} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10} | {'avg':>7}")
    print("-" * 55)
    keys = sorted(monthly.keys())
    cum = 0.0
    for k in keys:
        m = monthly[k]
        win_rate = m["wins"] / m["n"] * 100 if m["n"] else 0
        avg = m["pnl"] / m["n"] if m["n"] else 0
        cum += m["pnl"]
        marker = " <" if m["pnl"] > 0 else ""
        print(
            f"{k:>8} | {m['n']:>6} | {win_rate:>5.1f}% | "
            f"{m['pnl']:>10.0f} | {avg:>7.2f}{marker}"
        )
    print("-" * 55)
    print(f"{'TOTAL':>8} | {sum(m['n'] for m in monthly.values()):>6} | "
          f"{'':>6} | {cum:>10.0f}")

    # Find best contiguous N-month windows
    print(f"\n--- Best contiguous 5-month windows ---")
    best = []
    for i in range(len(keys) - 4):
        window = keys[i:i+5]
        total = sum(monthly[k]["pnl"] for k in window)
        best.append((total, window[0], window[-1]))
    best.sort(reverse=True)
    for total, start, end in best[:5]:
        print(f"  {start} → {end}: ${total:.0f}")


if __name__ == "__main__":
    main()
