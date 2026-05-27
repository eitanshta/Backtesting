"""Deep exploration of 5m + various filter combos with low R:R."""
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
    run_dir = run(tmp_path, DATA, output_base="runs/deep")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    base = {"logging": {"level": "quiet"}}

    trials = []

    # Sweep R:R very low (TP closer to entry) with volume filter
    for rr in [0.5, 0.4, 0.3, 0.2, 0.15, 0.1]:
        trials.append((
            f"VOL 1.5× + R:R={rr}",
            deep_merge(base, {
                "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                "risk_management": {"risk_reward_ratio": rr},
            })
        ))

    # Sweep volume multiplier at R:R=0.5
    for vm in [1.0, 1.25, 1.5, 1.75, 2.0]:
        trials.append((
            f"VOL {vm}× + R:R=0.5",
            deep_merge(base, {
                "indicators": {"volume_filter_enabled": True, "volume_multiplier": vm},
                "risk_management": {"risk_reward_ratio": 0.5},
            })
        ))

    # VOL + RSI at very low R:R
    for rr in [0.5, 0.3, 0.1]:
        trials.append((
            f"VOL 1.5× + RSI<45/>55 + R:R={rr}",
            deep_merge(base, {
                "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                "rsi_filter_enabled": True, "rsi_long_max": 45.0, "rsi_short_min": 55.0},
                "risk_management": {"risk_reward_ratio": rr},
            })
        ))

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
    print("-" * 100)
    best = None
    for label, s, total in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        marker = ""
        if ret_pct >= 1.0:
            marker = " ★"
        print(f"{label:<42} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{marker} | {pf:>5.2f}")
        if best is None or total > best[1]:
            best = (label, total, s)
    if best:
        print(f"\n=== BEST: {best[0]}, total=${best[1]:.0f} ({best[1]/1000:.2f}%) ===")


if __name__ == "__main__":
    main()
