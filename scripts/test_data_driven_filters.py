"""Test data-driven filters discovered via feature analysis."""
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
    run_dir = run(tmp_path, DATA, output_base="runs/data_driven")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    # Base: best config so far (VOL 1.5× + R:R=0.5)
    base_best = {
        "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
        "risk_management": {"risk_reward_ratio": 0.5},
        "logging": {"level": "quiet"},
    }

    trials = [
        ("BASELINE: VOL 1.5× + R:R=0.5", base_best),
    ]

    # Prior trend filter sweep — lookback × min_pct
    for lookback in [10, 20, 30]:
        for min_pct in [0.0, 0.05, 0.1, 0.2]:
            label = f"+ prior_trend N={lookback}, min={min_pct}%"
            trials.append((label, deep_merge(base_best, {
                "indicators": {
                    "volume_filter_enabled": True, "volume_multiplier": 1.5,
                    "prior_trend_filter_enabled": True,
                    "prior_trend_lookback": lookback,
                    "prior_trend_min_pct": min_pct,
                },
            })))

    # EMA trend filter at various periods
    for period in [10, 20, 50]:
        label = f"+ EMA trend N={period} (with_trend)"
        trials.append((label, deep_merge(base_best, {
            "indicators": {
                "volume_filter_enabled": True, "volume_multiplier": 1.5,
                "trend_filter_enabled": True,
                "trend_ema_period": period,
                "trend_filter_mode": "with_trend",
            },
        })))

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
    print("-" * 100)
    best_baseline = None
    best_overall = None
    for label, s, total in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        if "BASELINE" in label:
            best_baseline = total
        marker = ""
        if best_baseline is not None and total > best_baseline:
            marker = " ↑"
        print(f"{label:<42} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{marker} | {pf:>5.2f}")
        if best_overall is None or total > best_overall[1]:
            best_overall = (label, total, s)
    if best_overall:
        print(f"\n=== BEST: {best_overall[0]}, total=${best_overall[1]:.0f} ===")


if __name__ == "__main__":
    main()
