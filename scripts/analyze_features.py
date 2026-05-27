"""Deep feature analysis: what differentiates winning trades from losing trades?

For each trade in the best-config ledger, compute ~20 features describing:
  - Sweep candle characteristics
  - Pre-setup market context
  - Indicator values at setup time
  - Time-of-day / day-of-week
  - Trade dynamics from the ledger

Then statistically compare wins vs losses on each feature to find separators.
The features with the strongest separation are candidate filters.
"""
from __future__ import annotations

import csv
import json
import math
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_5m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"

# Run config — use the BEST config so we analyze trades the strategy actually takes
OVERRIDES = {
    "indicators": {
        "volume_filter_enabled": True,
        "volume_multiplier": 1.5,
    },
    "risk_management": {"risk_reward_ratio": 0.5},
    "logging": {"level": "quiet"},
}

LOOKBACK_BARS = 20  # for pre-setup context


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add RSI, ATR, EMA(20), EMA(50), volume rolling avg to OHLCV df."""
    close = df["close"]

    # RSI(14) — Wilder's smoothing approximation via EMA
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi_14"] = 100 - (100 / (1 + rs))

    # ATR(14)
    high_low = df["high"] - df["low"]
    high_pc = (df["high"] - df["close"].shift(1)).abs()
    low_pc = (df["low"] - df["close"].shift(1)).abs()
    tr = pd.concat([high_low, high_pc, low_pc], axis=1).max(axis=1)
    df["atr_14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    df["atr_14_pct"] = df["atr_14"] / df["close"] * 100

    # EMAs
    df["ema_20"] = close.ewm(span=20, adjust=False).mean()
    df["ema_50"] = close.ewm(span=50, adjust=False).mean()
    df["ema20_distance_pct"] = (close - df["ema_20"]) / close * 100
    df["ema50_distance_pct"] = (close - df["ema_50"]) / close * 100

    # Volume rolling avg
    df["volume_avg_20"] = df["volume"].rolling(20).mean()
    df["volume_relative"] = df["volume"] / df["volume_avg_20"]

    return df


def compute_trade_features(ohlcv: pd.DataFrame, trade: dict) -> dict | None:
    """For a single trade, compute all features. Returns None if data missing."""
    setup_time = pd.Timestamp(trade["setup_time"])
    if setup_time not in ohlcv.index:
        return None
    idx = ohlcv.index.get_loc(setup_time)
    if idx < LOOKBACK_BARS + 50:  # need enough history for indicators to warm up
        return None

    setup_bar = ohlcv.iloc[idx]
    prior = ohlcv.iloc[idx - LOOKBACK_BARS : idx]

    # Sweep candle features
    rng = setup_bar["high"] - setup_bar["low"]
    body = abs(setup_bar["close"] - setup_bar["open"])
    upper_wick = setup_bar["high"] - max(setup_bar["open"], setup_bar["close"])
    lower_wick = min(setup_bar["open"], setup_bar["close"]) - setup_bar["low"]

    # Pre-setup context
    prior_returns = prior["close"].pct_change().dropna()

    # Time
    dow = setup_time.weekday()
    hour = setup_time.hour
    minute = setup_time.minute

    # Bars since session open
    session_open = setup_time.replace(hour=9, minute=30, second=0)
    bars_into_session = idx - ohlcv.index.searchsorted(session_open) if session_open <= setup_time else 0

    # Trade outcome
    pnl = float(trade.get("pnl_dollars") or 0)
    is_win = pnl > 0

    return {
        "trade_id": int(trade["trade_id"]),
        "side": trade["side"],
        "setup_time": setup_time,
        "pnl_dollars": pnl,
        "is_win": is_win,
        "exit_reason": trade.get("exit_reason", ""),

        # Sweep candle
        "setup_range": rng,
        "setup_range_pct": rng / setup_bar["close"] * 100,
        "setup_body_pct": body / rng if rng > 0 else 0,
        "setup_upper_wick_pct": upper_wick / rng if rng > 0 else 0,
        "setup_lower_wick_pct": lower_wick / rng if rng > 0 else 0,
        "setup_volume": setup_bar["volume"],
        "setup_volume_relative": setup_bar.get("volume_relative", float("nan")),

        # Pre-setup context
        "prior_volatility": prior_returns.std() * 100 if len(prior_returns) else 0,
        "prior_trend": prior_returns.sum() * 100 if len(prior_returns) else 0,
        "prior_range_avg": (prior["high"] - prior["low"]).mean() / setup_bar["close"] * 100,

        # Time
        "dow": dow,
        "hour": hour,
        "minute": minute,
        "bars_into_session": bars_into_session,

        # Indicators at setup
        "rsi_14": setup_bar.get("rsi_14", float("nan")),
        "atr_14_pct": setup_bar.get("atr_14_pct", float("nan")),
        "ema20_distance_pct": setup_bar.get("ema20_distance_pct", float("nan")),
        "ema50_distance_pct": setup_bar.get("ema50_distance_pct", float("nan")),

        # Trade dynamics
        "risk_distance_pct": float(trade.get("risk_distance") or 0) / setup_bar["close"] * 100,
        "bars_setup_to_breakout": int(trade.get("bars_setup_to_breakout") or 0),
        "bars_breakout_to_entry": int(trade.get("bars_breakout_to_entry") or 0),
    }


def feature_separation(df: pd.DataFrame, feature: str) -> dict:
    """Compute statistical separation between wins and losses for a feature."""
    wins = df[df["is_win"]][feature].dropna()
    losses = df[~df["is_win"]][feature].dropna()
    if len(wins) < 5 or len(losses) < 5:
        return {"n_win": len(wins), "n_loss": len(losses), "auc": float("nan"),
                "mean_diff": float("nan"), "win_mean": float("nan"),
                "loss_mean": float("nan")}

    win_mean, loss_mean = wins.mean(), losses.mean()

    # ROC AUC computation: how well does this feature alone separate wins from losses?
    # Concatenate, rank, compute AUC = (sum of ranks of wins - n_win*(n_win+1)/2) / (n_win*n_loss)
    combined = pd.concat([wins, losses])
    ranks = combined.rank()
    win_rank_sum = ranks.iloc[: len(wins)].sum()
    auc = (win_rank_sum - len(wins) * (len(wins) + 1) / 2) / (len(wins) * len(losses))
    # Symmetric: closer to 0 or 1 means stronger separation; 0.5 = no signal
    auc_strength = abs(auc - 0.5) * 2

    return {
        "n_win": len(wins), "n_loss": len(losses),
        "win_mean": win_mean, "loss_mean": loss_mean,
        "mean_diff": win_mean - loss_mean,
        "auc": auc, "auc_strength": auc_strength,
    }


def main() -> None:
    # 1. Run strategy with best config
    with open(BASE_CONFIG) as f:
        cfg = deep_merge(yaml.safe_load(f), OVERRIDES)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print("Running best config to generate trade ledger...")
    run_dir = run(tmp_path, DATA)

    # 2. Load OHLCV
    print("\nLoading OHLCV data + computing indicators...")
    ohlcv = pd.read_csv(DATA, parse_dates=["datetime"]).set_index("datetime")
    ohlcv = compute_indicators(ohlcv)

    # 3. Load trade ledger
    trades = []
    with (run_dir / "trades.csv").open() as f:
        for row in csv.DictReader(f):
            if not row["setup_time"] or not row["exit_time"]:
                continue
            if row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            trades.append(row)

    print(f"Computing features for {len(trades)} trades...")
    feature_rows = []
    for t in trades:
        features = compute_trade_features(ohlcv, t)
        if features:
            feature_rows.append(features)

    df = pd.DataFrame(feature_rows)
    n_wins = df["is_win"].sum()
    n_losses = len(df) - n_wins
    print(f"\nDataset: {len(df)} trades — {n_wins} wins, {n_losses} losses "
          f"({n_wins/len(df)*100:.1f}% win rate)")

    # 4. Per-feature statistical analysis
    feature_cols = [c for c in df.columns if c not in
                    ("trade_id", "side", "setup_time", "pnl_dollars", "is_win", "exit_reason")]
    results = []
    for f in feature_cols:
        try:
            r = feature_separation(df, f)
            r["feature"] = f
            results.append(r)
        except (TypeError, ValueError):
            continue

    # Sort by AUC strength
    results.sort(key=lambda r: r.get("auc_strength", 0) or 0, reverse=True)

    print(f"\n{'feature':<28} | {'win mean':>10} | {'loss mean':>10} | "
          f"{'AUC':>6} | {'strength':>9} | direction")
    print("-" * 90)
    for r in results:
        if math.isnan(r.get("auc_strength") or float("nan")):
            continue
        direction = "wins>losses" if (r["win_mean"] or 0) > (r["loss_mean"] or 0) else "wins<losses"
        print(f"{r['feature']:<28} | {r['win_mean']:>10.3f} | {r['loss_mean']:>10.3f} | "
              f"{r['auc']:>6.3f} | {r['auc_strength']:>9.3f} | {direction}")

    # Save features dataset for further analysis
    out_csv = run_dir / "trade_features.csv"
    df.to_csv(out_csv, index=False)
    print(f"\nFeatures dataset saved to {out_csv}")


if __name__ == "__main__":
    main()
