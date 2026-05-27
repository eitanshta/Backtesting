"""Break down trade P&L by hour-of-day from the best config so far."""
from __future__ import annotations

import csv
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

    # Group by hour of entry_time
    hourly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0})
    with (run_dir / "trades.csv").open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row["entry_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["entry_time"])
            key = f"{ts.hour:02d}:{(ts.minute // 30) * 30:02d}"  # half-hour buckets
            pnl = float(row["pnl_dollars"] or 0)
            hourly[key]["pnl"] += pnl
            hourly[key]["n"] += 1
            if pnl > 0:
                hourly[key]["wins"] += 1

    print(f"\n{'TimeBucket':>10} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10} | {'avg':>7}")
    print("-" * 58)
    for k in sorted(hourly.keys()):
        h = hourly[k]
        wr = h["wins"] / h["n"] * 100 if h["n"] else 0
        avg = h["pnl"] / h["n"] if h["n"] else 0
        marker = " <" if h["pnl"] > 0 else ""
        print(
            f"{k:>10} | {h['n']:>6} | {wr:>5.1f}% | "
            f"{h['pnl']:>10.0f} | {avg:>7.2f}{marker}"
        )


if __name__ == "__main__":
    main()
