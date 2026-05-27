"""Analyze win rate by day-of-week + hour from the best base config."""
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
    "costs": {"stop_loss_slippage_ticks": 2},
    "experimental": {"allowed_sides": "both"},  # both directions for full DoW × side analysis
    "logging": {"level": "quiet"},
}

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]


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

    by_dow = defaultdict(lambda: {"n": 0, "wins": 0, "pnl": 0.0})
    by_dow_hour = defaultdict(lambda: defaultdict(lambda: {"n": 0, "wins": 0, "pnl": 0.0}))
    by_dow_hour_side = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: {"n": 0, "wins": 0, "pnl": 0.0})))
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        for row in r:
            if not row["entry_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            ts = datetime.fromisoformat(row["entry_time"])
            pnl = float(row["pnl_dollars"] or 0)
            dow = DAYS[ts.weekday()] if ts.weekday() < 5 else "Wkend"
            hr = f"{ts.hour:02d}:{(ts.minute // 30) * 30:02d}"
            by_dow[dow]["n"] += 1
            by_dow[dow]["pnl"] += pnl
            if pnl > 0:
                by_dow[dow]["wins"] += 1
            by_dow_hour[dow][hr]["n"] += 1
            by_dow_hour[dow][hr]["pnl"] += pnl
            if pnl > 0:
                by_dow_hour[dow][hr]["wins"] += 1
            side = row["side"]
            b = by_dow_hour_side[dow][hr][side]
            b["n"] += 1
            b["pnl"] += pnl
            if pnl > 0:
                b["wins"] += 1

    print(f"\n--- Win rate by day of week (LONG-only, R:R=1.0, all hours) ---")
    print(f"{'DoW':>5} | {'trades':>6} | {'win%':>6} | {'totalP&L':>9}")
    print("-" * 40)
    for d in DAYS:
        e = by_dow[d]
        wr = e["wins"] / e["n"] * 100 if e["n"] else 0
        print(f"{d:>5} | {e['n']:>6} | {wr:>5.1f}% | {e['pnl']:>9.0f}")

    print(f"\n--- Win-rate buckets ≥ 60% (DoW × hour × side, n ≥ 25) ---")
    print(f"{'DoW':>5} | {'time':>5} | {'side':>5} | {'n':>4} | {'win%':>6} | {'avgPnL':>7}")
    print("-" * 55)
    all_buckets = []
    for d in DAYS:
        for hr in sorted(by_dow_hour_side[d].keys()):
            for side in ("long", "short"):
                e = by_dow_hour_side[d][hr][side]
                if e["n"] < 25:
                    continue
                wr = e["wins"] / e["n"] * 100 if e["n"] else 0
                avg = e["pnl"] / e["n"] if e["n"] else 0
                all_buckets.append((wr, d, hr, side, e["n"], avg))
    # Sort by win rate desc
    all_buckets.sort(reverse=True)
    for wr, d, hr, side, n, avg in all_buckets[:30]:
        marker = " ★70%+" if wr >= 70 else (" *60%+" if wr >= 60 else "")
        print(f"{d:>5} | {hr:>5} | {side:>5} | {n:>4} | {wr:>5.1f}% | {avg:>7.2f}{marker}")


if __name__ == "__main__":
    main()
