"""Sweep plausible filters on NQ data in momentum mode to find profitable config."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

BASE_CONFIG = "config/mtls_v1.yaml"

# Two NQ datasets — different lengths but both worth testing
DATASETS = [
    ("NQ 1m (7d)", "data/NQ_1m_2026-05-20_2026-05-27.csv",  "1m", 0.25, 50_000),
    ("NQ 5m (30d)", "data/NQ_5m_2026-04-27_2026-05-27.csv", "5m", 0.25, 50_000),
]


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(dataset_label, data, timeframe, tick_size, trade_size, filter_name, overrides):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    fixed = {
        "market_data": {"timeframe": timeframe, "tick_size": tick_size},
        "risk_management": {"trade_size_dollars": trade_size, "max_stoploss_pct": 100.0},
        "experimental": {"reverse_signals": True},  # MOMENTUM mode
        "session": {
            "flatten_before_close_minutes": 0,
            "cold_start_each_session": False,
            "session_start": "00:00", "session_end_time": "23:59",
            "trading_hours": "24H", "timezone": "America/New_York",
        },
        "logging": {"level": "quiet"},
    }
    cfg = deep_merge(deep_merge(base, fixed), overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf); tmp = tf.name
    run_dir = run(tmp, data, output_base="runs/nq_filters")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in csv.DictReader(f))
    return filter_name, s, total_pnl


def main() -> None:
    # All filter variants to test — name → overrides
    filters = [
        ("baseline (no filter)",   {}),
        ("VOL 1.5×",                {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5}}),
        ("VOL 2.0×",                {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 2.0}}),
        ("VOL 3.0×",                {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 3.0}}),
        ("R:R=0.5",                 {"risk_management": {"risk_reward_ratio": 0.5}}),
        ("R:R=1.5",                 {"risk_management": {"risk_reward_ratio": 1.5}}),
        ("R:R=2.0",                 {"risk_management": {"risk_reward_ratio": 2.0}}),
        ("R:R=3.0",                 {"risk_management": {"risk_reward_ratio": 3.0}}),
        ("VOL 1.5× + R:R=0.5",      {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                                     "risk_management": {"risk_reward_ratio": 0.5}}),
        ("VOL 1.5× + R:R=1.5",      {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                                     "risk_management": {"risk_reward_ratio": 1.5}}),
        ("VOL 1.5× + R:R=2.0",      {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                                     "risk_management": {"risk_reward_ratio": 2.0}}),
        ("VOL 1.5× + R:R=3.0",      {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                                     "risk_management": {"risk_reward_ratio": 3.0}}),
        ("VOL 2.0× + R:R=2.0",      {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 2.0},
                                     "risk_management": {"risk_reward_ratio": 2.0}}),
        ("VOL + RSI<45/>55",        {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                                     "rsi_filter_enabled": True,
                                                     "rsi_long_max": 45.0, "rsi_short_min": 55.0}}),
        ("VOL + RSI + R:R=2.0",     {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                                     "rsi_filter_enabled": True,
                                                     "rsi_long_max": 45.0, "rsi_short_min": 55.0},
                                     "risk_management": {"risk_reward_ratio": 2.0}}),
        # Momentum should align with trend → require prior 20-bar return matches direction
        ("VOL + prior_trend N=20",  {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                                     "prior_trend_filter_enabled": True,
                                                     "prior_trend_lookback": 20, "prior_trend_min_pct": 0.0}}),
        ("VOL + prior_trend + R:R=2", {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                                       "prior_trend_filter_enabled": True,
                                                       "prior_trend_lookback": 20, "prior_trend_min_pct": 0.0},
                                       "risk_management": {"risk_reward_ratio": 2.0}}),
        # ATR — high-vol regime should benefit momentum
        ("VOL + ATR>0.05 + R:R=2",  {"indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                                                     "atr_filter_enabled": True, "atr_period": 14,
                                                     "atr_min_pct": 0.05, "atr_max_pct": 100.0},
                                     "risk_management": {"risk_reward_ratio": 2.0}}),
    ]

    for ds_label, data, tf, tick, size in DATASETS:
        print(f"\n{'#' * 100}")
        print(f"# DATASET: {ds_label}")
        print(f"{'#' * 100}")
        results = [trial(ds_label, data, tf, tick, size, name, overrides)
                   for name, overrides in filters]

        print(f"\n{'Filter':<32} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
              f"{'avgW':>7} | {'avgL':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
        print("-" * 100)
        for name, s, total in results:
            p = s["performance"]
            n_wins = int(round(p["win_rate"] * p["total_trades"]))
            ret_pct = total / 100000 * 100
            pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
            marker = " ✓" if total > 0 else ""
            print(f"{name:<32} | {p['total_trades']:>6} | {n_wins:>5} | "
                  f"{p['win_rate']*100:>5.1f}% | {p['avg_win_dollars']:>7.2f} | "
                  f"{p['avg_loss_dollars']:>7.2f} | ${total:>9.0f} | "
                  f"{ret_pct:>6.2f}%{marker} | {pf:>5.2f}")


if __name__ == "__main__":
    main()
