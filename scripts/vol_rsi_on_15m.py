"""Apply volume + RSI filters on 15m bars."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_15m_2025-05-26_2026-05-26.csv"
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
    base["market_data"]["timeframe"] = "15m"
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/15m")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return run_dir, s, total_pnl, label


def main() -> None:
    base = {"logging": {"level": "quiet"}}
    trials = [
        ("15m baseline (no filters)", base),
        ("15m + VOL 1.5×", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.5,
        }})),
        ("15m + VOL 1.5× + RSI <50/>50", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.5,
            "rsi_filter_enabled": True, "rsi_period": 14,
            "rsi_long_max": 50.0, "rsi_short_min": 50.0,
        }})),
        ("15m + VOL 1.5× + RSI <45/>55", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.5,
            "rsi_filter_enabled": True, "rsi_period": 14,
            "rsi_long_max": 45.0, "rsi_short_min": 55.0,
        }})),
        ("15m + VOL 1.25×", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.25,
        }})),
        ("15m + VOL 1.25× + RSI <50/>50", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.25,
            "rsi_filter_enabled": True, "rsi_period": 14,
            "rsi_long_max": 50.0, "rsi_short_min": 50.0,
        }})),
        ("15m + VOL 2.0× + RSI <45/>55", deep_merge(base, {"indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 2.0,
            "rsi_filter_enabled": True, "rsi_period": 14,
            "rsi_long_max": 45.0, "rsi_short_min": 55.0,
        }})),
    ]

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
    print("-" * 100)
    best = None
    for run_dir, s, total, label in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        tag = " ✓15%" if ret_pct >= 15 else ""
        print(f"{label:<42} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{tag} | {pf:>5.2f}")
        if best is None or total > best[1]:
            best = (run_dir, total, label, s)

    if best:
        run_dir, total, label, s = best
        print(f"\n=== Best config monthly P&L: {label} ===")
        monthly = defaultdict(lambda: {"pnl": 0.0, "n": 0, "wins": 0})
        with (run_dir / "trades.csv").open() as f:
            for row in csv.DictReader(f):
                if not row["exit_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                    continue
                ts = datetime.fromisoformat(row["exit_time"])
                key = ts.strftime("%Y-%m")
                pnl = float(row["pnl_dollars"] or 0)
                monthly[key]["pnl"] += pnl
                monthly[key]["n"] += 1
                if pnl > 0:
                    monthly[key]["wins"] += 1
        print(f"{'Month':>8} | {'n':>4} | {'win%':>6} | {'P&L':>8}")
        prof = 0
        for k in sorted(monthly.keys()):
            m = monthly[k]
            wr = m["wins"] / m["n"] * 100 if m["n"] else 0
            mk = " <" if m["pnl"] > 0 else ""
            if m["pnl"] > 0:
                prof += 1
            print(f"{k:>8} | {m['n']:>4} | {wr:>5.1f}% | {m['pnl']:>8.0f}{mk}")
        print(f"\n  Profitable months: {prof}/{len(monthly)}")


if __name__ == "__main__":
    main()
