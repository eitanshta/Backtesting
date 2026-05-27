"""Sweep risk_reward_ratio at N=15 with cap/cancel disabled."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"
RR_VALUES = [5.0, 10.0, 20.0, 50.0]  # high R:R = effectively "no TP, ride until SL or session end"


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
    results = []
    for rr in RR_VALUES:
        cfg = deep_merge(
            base,
            {
                "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
                "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": rr},
                "order_management": {"cancel_after_bars": 0},
                "logging": {"level": "quiet"},
            },
        )
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
            yaml.safe_dump(cfg, tf)
            tmp_path = tf.name
        print(f"\n=== R:R = {rr} ===")
        run_dir = run(tmp_path, DATA, output_base="runs/sweep_rr")
        with open(run_dir / "summary.json") as f:
            summary = json.load(f)
        results.append((rr, summary))

    print(f"\n{'=' * 95}")
    print(f"{'R:R':>5} | {'trades':>7} | {'win%':>6} | {'expect':>8} | "
          f"{'PF':>6} | {'totalP&L':>10} | {'maxDD$':>9} | {'streak L':>9}")
    print("-" * 95)
    for rr, s in results:
        p = s["performance"]
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        total_pl = p["total_trades"] * p["expectancy_per_trade"]
        print(
            f"{rr:>5.2f} | {p['total_trades']:>7} | {p['win_rate'] * 100:>5.1f}% | "
            f"{p['expectancy_per_trade']:>8.2f} | {pf:>6.3f} | "
            f"{total_pl:>10.0f} | {p['max_drawdown_dollars']:>9.0f} | {p['largest_losing_streak']:>9}"
        )
    print("=" * 95)


if __name__ == "__main__":
    main()
