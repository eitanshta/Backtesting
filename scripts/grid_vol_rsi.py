"""2D grid: volume_multiplier × RSI thresholds — find true optimum."""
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

VOL_MULTS = [1.0, 1.25, 1.5, 1.75, 2.0, 2.5]
RSI_THRESHOLDS = [(30, 70), (35, 65), (40, 60), (45, 55), (50, 50)]


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(vol_mult, rsi_long, rsi_short):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, {
        "indicators": {
            "volume_filter_enabled": True, "volume_multiplier": vol_mult,
            "rsi_filter_enabled": True, "rsi_long_max": rsi_long, "rsi_short_min": rsi_short,
        },
        "logging": {"level": "quiet"},
    })
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA, output_base="runs/grid")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return s, total_pnl


def main() -> None:
    print(f"\n{'vol':>5} | {'RSI':>9} | {'trades':>6} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>9} | {'PF':>5}")
    print("-" * 70)
    best = (None, -1e9)
    for vol in VOL_MULTS:
        for rsi_long, rsi_short in RSI_THRESHOLDS:
            print(f"  running vol={vol} rsi={rsi_long}/{rsi_short} ...", end="", flush=True)
            s, total = trial(vol, rsi_long, rsi_short)
            p = s["performance"]
            pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
            label = f"{vol:>5.2f} | {rsi_long:>3}/{rsi_short:>3} | {p['total_trades']:>6} | " \
                    f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | " \
                    f"${total:>8.0f} | {pf:>5.2f}"
            print(f"\r{label}")
            if total > best[1]:
                best = ((vol, rsi_long, rsi_short, p), total)
    if best[0]:
        vol, rl, rs, p = best[0]
        print(f"\n=== BEST: vol={vol}, RSI<{rl}/>{rs}, total=${best[1]:.0f}, "
              f"win%={p['win_rate']*100:.1f}, expect=${p['expectancy_per_trade']:.2f} ===")


if __name__ == "__main__":
    main()
