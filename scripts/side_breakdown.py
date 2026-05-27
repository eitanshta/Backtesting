"""Split trade ledger by long vs short to see if one direction has edge."""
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
    "costs": {"stop_loss_slippage_ticks": 0},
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

    by_side = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0, "wins_pnl": 0.0, "losses_pnl": 0.0})
    by_side_hour = defaultdict(lambda: defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0}))
    with (run_dir / "trades.csv").open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row["entry_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["entry_time"])
            side = row["side"]
            pnl = float(row["pnl_dollars"] or 0)
            by_side[side]["pnl"] += pnl
            by_side[side]["n"] += 1
            if pnl > 0:
                by_side[side]["wins"] += 1
                by_side[side]["wins_pnl"] += pnl
            else:
                by_side[side]["losses_pnl"] += pnl
            hr = f"{ts.hour:02d}:{(ts.minute // 30) * 30:02d}"
            by_side_hour[side][hr]["pnl"] += pnl
            by_side_hour[side][hr]["n"] += 1
            if pnl > 0:
                by_side_hour[side][hr]["wins"] += 1

    print(f"\n{'Side':>6} | {'trades':>6} | {'win%':>6} | {'avgW':>6} | {'avgL':>6} | "
          f"{'expect':>8} | {'totalP&L':>10}")
    print("-" * 70)
    for side in ("long", "short"):
        s = by_side[side]
        wr = s["wins"] / s["n"] * 100 if s["n"] else 0
        avg_w = s["wins_pnl"] / s["wins"] if s["wins"] else 0
        avg_l = s["losses_pnl"] / (s["n"] - s["wins"]) if (s["n"] - s["wins"]) else 0
        exp = s["pnl"] / s["n"] if s["n"] else 0
        print(
            f"{side:>6} | {s['n']:>6} | {wr:>5.1f}% | "
            f"{avg_w:>6.2f} | {avg_l:>6.2f} | {exp:>8.2f} | {s['pnl']:>10.0f}"
        )

    print(f"\n--- By side AND half-hour bucket ---")
    for side in ("long", "short"):
        print(f"\n  {side.upper()}:")
        for hr in sorted(by_side_hour[side].keys()):
            h = by_side_hour[side][hr]
            wr = h["wins"] / h["n"] * 100 if h["n"] else 0
            avg = h["pnl"] / h["n"] if h["n"] else 0
            marker = " <" if h["pnl"] > 0 else ""
            print(f"    {hr} | n={h['n']:>4} | win%={wr:>5.1f}% | "
                  f"total=${h['pnl']:>7.0f} | avg=${avg:>6.2f}{marker}")


if __name__ == "__main__":
    main()
