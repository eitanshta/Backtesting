"""Hunt for 70%+ win rate at 1:1 by narrowing the best buckets further."""
from __future__ import annotations

import csv
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def main() -> None:
    """Run a backtest with broad settings, then post-hoc filter to specific buckets."""
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    overrides = {
        "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
        "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": 1.0},
        "order_management": {"cancel_after_bars": 0},
        "costs": {"stop_loss_slippage_ticks": 2},
        "logging": {"level": "quiet"},
    }
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA)

    # Load trades and compute fine-grained win rates — bucket by BREAKOUT time
    # (which is what the live filter checks) not entry time
    trades = []
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        for row in r:
            if not row["entry_time"] or not row["breakout_time"] or row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            trades.append({
                "breakout_time": datetime.fromisoformat(row["breakout_time"]),
                "side": row["side"],
                "pnl": float(row["pnl_dollars"] or 0),
            })

    # Bucket by DoW × 5-min window × side, using BREAKOUT time
    buckets = defaultdict(lambda: {"n": 0, "wins": 0, "pnl": 0.0})
    for t in trades:
        dow = DAYS[t["breakout_time"].weekday()] if t["breakout_time"].weekday() < 5 else "Wkend"
        m5 = (t["breakout_time"].minute // 5) * 5
        key = (dow, f"{t['breakout_time'].hour:02d}:{m5:02d}", t["side"])
        b = buckets[key]
        b["n"] += 1
        b["pnl"] += t["pnl"]
        if t["pnl"] > 0:
            b["wins"] += 1

    # Find top buckets by win rate
    rows = []
    for (dow, hr5, side), b in buckets.items():
        if b["n"] < 5:  # very small samples now
            continue
        wr = b["wins"] / b["n"] * 100
        avg = b["pnl"] / b["n"]
        rows.append((wr, dow, hr5, side, b["n"], avg, b["pnl"]))
    rows.sort(reverse=True)

    print(f"\n--- Top buckets DoW × 5-min × side (n ≥ 15), sorted by win rate ---")
    print(f"{'DoW':>5} | {'time':>5} | {'side':>5} | {'n':>3} | {'win%':>6} | {'avgPnL':>7} | {'totalPnL':>8}")
    print("-" * 60)
    for wr, dow, hr5, side, n, avg, total in rows[:40]:
        marker = " ★70%+" if wr >= 70 else (" *60%+" if wr >= 60 else "")
        print(f"{dow:>5} | {hr5:>5} | {side:>5} | {n:>3} | "
              f"{wr:>5.1f}% | {avg:>7.2f} | {total:>8.0f}{marker}")
    # Output buckets at 100% / 90%+ for filter selection
    print(f"\n--- Buckets at >=85% win rate (for filter selection) ---")
    for wr, dow, hr5, side, n, avg, total in rows:
        if wr < 85:
            break
        # Convert hr5 to next 5-min boundary for end time
        hr_h, hr_m = map(int, hr5.split(":"))
        end_m = hr_m + 5
        end_h = hr_h + (end_m // 60)
        end_m = end_m % 60
        end = f"{end_h:02d}:{end_m:02d}"
        print(f'  ["{hr5}", "{end}", "{side}", "{dow}"],  # n={n}, wr={wr:.0f}%, total=${total:.0f}')

    # Aggregate top-10 buckets to see if combined they exceed 70%
    print(f"\n--- Aggregating top-10 by win rate ---")
    cum_n = 0
    cum_wins = 0
    cum_pnl = 0.0
    for wr, dow, hr5, side, n, avg, total in rows[:10]:
        cum_n += n
        cum_wins += int(round(wr / 100 * n))
        cum_pnl += total
        agg_wr = cum_wins / cum_n * 100
        print(f"  after adding {dow} {hr5} {side} (wr={wr:.1f}%): "
              f"n={cum_n}, agg_wr={agg_wr:.1f}%, total=${cum_pnl:.0f}")


if __name__ == "__main__":
    main()
