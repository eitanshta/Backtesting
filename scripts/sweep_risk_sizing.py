"""Compare sizing modes on QQQ 5m, 12 months."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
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


def trial(label, overrides):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/sizing")
    with open(run_dir / "summary.json") as f:
        s = json.load(f)
    # Also compute total final equity
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    base = {"logging": {"level": "quiet"}}

    trials = [
        (
            "fixed_dollars=$10k (baseline)",
            deep_merge(base, {"risk_management": {"sizing_mode": "fixed_dollars",
                                                   "trade_size_dollars": 10000}}),
        ),
        (
            "risk_dollars=$5/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_dollars",
                                                   "risk_per_trade_dollars": 5}}),
        ),
        (
            "risk_dollars=$10/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_dollars",
                                                   "risk_per_trade_dollars": 10}}),
        ),
        (
            "risk_dollars=$20/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_dollars",
                                                   "risk_per_trade_dollars": 20}}),
        ),
        (
            "risk_dollars=$50/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_dollars",
                                                   "risk_per_trade_dollars": 50}}),
        ),
        (
            "risk_pct=0.01%/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_pct",
                                                   "risk_per_trade_pct": 0.01}}),
        ),
        (
            "risk_pct=0.05%/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_pct",
                                                   "risk_per_trade_pct": 0.05}}),
        ),
        (
            "risk_pct=0.1%/trade",
            deep_merge(base, {"risk_management": {"sizing_mode": "risk_pct",
                                                   "risk_per_trade_pct": 0.1}}),
        ),
    ]

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 95}")
    print(f"{'Config':<38} | {'trades':>6} | {'win%':>6} | {'avgW':>7} | {'avgL':>7} | {'totalP&L':>9}")
    print("-" * 95)
    for label, s, total in results:
        p = s["performance"]
        ret_pct = total / 100000 * 100
        print(
            f"{label:<38} | {p['total_trades']:>6} | {p['win_rate']*100:>5.1f}% | "
            f"{p['avg_win_dollars']:>7.2f} | {p['avg_loss_dollars']:>7.2f} | "
            f"${total:>8.0f}  ({ret_pct:+.2f}%)"
        )
    print("=" * 95)


if __name__ == "__main__":
    main()
