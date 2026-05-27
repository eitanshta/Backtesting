"""Sweep volume confirmation multipliers on 5m QQQ.

Stand-alone: only the volume filter changes between trials. All other params
match the v1 baseline config.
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
    run_dir = run(tmp_path, DATA, output_base="runs/volume")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    base = {"logging": {"level": "quiet"}}

    trials = [
        ("baseline (no volume filter)", base),
    ]
    for mult in [1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0]:
        trials.append(
            (f"vol multiplier ≥ {mult:.2f}× avg",
             deep_merge(base, {"indicators": {
                 "volume_filter_enabled": True,
                 "volume_lookback_bars": 20,
                 "volume_multiplier": mult,
             }})),
        )

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<32} | {'trades':>6} | {'win%':>6} | {'avgW':>7} | {'avgL':>7} | "
          f"{'totalP&L':>10} | {'maxDD':>9} | {'PF':>5}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        print(
            f"{label:<32} | {p['total_trades']:>6} | {p['win_rate']*100:>5.1f}% | "
            f"{p['avg_win_dollars']:>7.2f} | {p['avg_loss_dollars']:>7.2f} | "
            f"${total:>9.0f}  ({ret_pct:+.2f}%) | ${p['max_drawdown_dollars']:>8.0f} | {pf:>5.2f}"
        )
    print("=" * 100)


if __name__ == "__main__":
    main()
