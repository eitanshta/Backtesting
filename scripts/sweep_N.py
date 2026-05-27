"""Parameter sweep over min_consecutive_candles (N).

One-off exploration script — not part of v1 deliverables (spec §12 defers
parameter sweep to v2). Reuses src.runner.run() by writing temp configs.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import yaml

# Allow `python scripts/sweep_N.py` from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"
N_VALUES = [1, 2, 3, 5, 8, 10, 15]
# Disable max_stoploss_pct cap for this sweep (set to large no-op value)
MAX_SL_PCT = 100.0


def main() -> None:
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)

    results = []
    for n in N_VALUES:
        cfg = dict(base)
        cfg["setup_parameters"] = dict(base["setup_parameters"])
        cfg["setup_parameters"]["min_consecutive_candles"] = n
        cfg["risk_management"] = dict(base["risk_management"])
        cfg["risk_management"]["max_stoploss_pct"] = MAX_SL_PCT
        cfg["logging"] = dict(base["logging"])
        cfg["logging"]["level"] = "quiet"

        with tempfile.NamedTemporaryFile(
            "w", suffix=".yaml", delete=False, dir="runs"
        ) as tf:
            yaml.safe_dump(cfg, tf)
            tmp_path = tf.name

        print(f"\n{'=' * 50}\nN = {n}\n{'=' * 50}")
        run_dir = run(tmp_path, DATA, output_base="runs/sweep_N")

        with open(run_dir / "summary.json") as f:
            summary = json.load(f)
        results.append((n, summary))

    # Comparison table
    print(f"\n{'=' * 80}")
    print(f"{'N':>3} | {'trades':>7} | {'win%':>6} | {'expect':>8} | "
          f"{'PF':>6} | {'maxDD$':>9} | {'streak L':>9}")
    print("-" * 80)
    for n, s in results:
        p = s["performance"]
        f = s["funnel"]
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        print(
            f"{n:>3} | {p['total_trades']:>7} | {p['win_rate'] * 100:>5.1f}% | "
            f"{p['expectancy_per_trade']:>8.2f} | {pf:>6.3f} | "
            f"{p['max_drawdown_dollars']:>9.0f} | {p['largest_losing_streak']:>9}"
        )
    print("=" * 80)


if __name__ == "__main__":
    main()
