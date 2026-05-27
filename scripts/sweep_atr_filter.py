"""Sweep ATR (volatility regime) filter — alone and on top of volume filter."""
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
    run_dir = run(tmp_path, DATA, output_base="runs/atr")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    base = {"logging": {"level": "quiet"}}
    vol = {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5}}

    trials = [
        ("baseline (no filters)", base),
        ("VOL 1.5× (reference)", deep_merge(base, vol)),
    ]

    # ATR alone, various regime windows
    # ATR % of price: typical QQQ 5m ATR ~$0.30, price ~$500-700, so 0.04-0.06%
    for lo, hi in [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.0, 0.10), (0.05, 1.0)]:
        trials.append((
            f"ATR only, atr% in [{lo:.2f}, {hi:.2f}]",
            deep_merge(base, {"indicators": {
                "atr_filter_enabled": True, "atr_period": 14,
                "atr_min_pct": lo, "atr_max_pct": hi,
            }})
        ))

    # ATR + volume combined
    for lo, hi in [(0.0, 0.05), (0.05, 0.10), (0.0, 0.10), (0.05, 1.0)]:
        trials.append((
            f"VOL 1.5× + ATR in [{lo:.2f}, {hi:.2f}]",
            deep_merge(base, {"indicators": {
                "volume_filter_enabled": True, "volume_multiplier": 1.5,
                "atr_filter_enabled": True, "atr_period": 14,
                "atr_min_pct": lo, "atr_max_pct": hi,
            }})
        ))

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>9} | {'PF':>5}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        print(
            f"{label:<42} | {p['total_trades']:>6} | {n_wins:>5} | "
            f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
            f"${total:>8.0f} ({ret_pct:+.2f}%) | {pf:>5.2f}"
        )
    print("=" * 100)


if __name__ == "__main__":
    main()
