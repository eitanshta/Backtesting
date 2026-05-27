"""Wider SL buffer + risk-based sizing: same $ risk, more breathing room for trades.

Hypothesis: wider SL lets trades absorb noise without stopping out, but constant
dollar risk via risk_dollars sizing prevents position-size blowups. Net should
improve win rate (fewer SL hits) without amplifying losses.
"""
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
    run_dir = run(tmp_path, DATA, output_base="runs/wider_sl_risk")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    # Constant risk of $10/trade across all variants
    base = {
        "risk_management": {
            "sizing_mode": "risk_dollars",
            "risk_per_trade_dollars": 10,
            "max_stoploss_pct": 100.0,    # disabled to allow wider SLs
        },
        "logging": {"level": "quiet"},
    }

    # Fine sweep around 200-700 + frictionless variants
    trials = [
        ("risk=$10, buffer=350, slip=2",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 350}})),
        ("risk=$10, buffer=400, slip=2",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 400}})),
        ("risk=$10, buffer=500, slip=2",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 500}})),
        ("risk=$10, buffer=700, slip=2",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 700}})),
        ("risk=$10, buffer=200, slip=0 (frictionless)",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 200},
                            "costs": {"stop_loss_slippage_ticks": 0}})),
        ("risk=$10, buffer=300, slip=0",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 300},
                            "costs": {"stop_loss_slippage_ticks": 0}})),
        ("risk=$10, buffer=500, slip=0",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 500},
                            "costs": {"stop_loss_slippage_ticks": 0}})),
        ("risk=$50, buffer=200, slip=2 (bigger risk)",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 200,
                                                 "risk_per_trade_dollars": 50}})),
        ("risk=$50, buffer=500, slip=2",
         deep_merge(base, {"risk_management": {"stop_loss_buffer_ticks": 500,
                                                 "risk_per_trade_dollars": 50}})),
    ]

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'win%':>6} | {'avgW':>7} | {'avgL':>7} | "
          f"{'totalP&L':>10} | {'maxDD':>9}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        ret_pct = total / 100000 * 100
        print(
            f"{label:<42} | {p['total_trades']:>6} | {p['win_rate']*100:>5.1f}% | "
            f"{p['avg_win_dollars']:>7.2f} | {p['avg_loss_dollars']:>7.2f} | "
            f"${total:>9.0f}  ({ret_pct:+.2f}%) | ${p['max_drawdown_dollars']:>8.0f}"
        )
    print("=" * 100)


if __name__ == "__main__":
    main()
