"""Train classifier on baseline (no-filter) trades — larger dataset, more variance.

The idea: a good model trained on 1244 baseline trades could BECOME the filter,
replacing volume/RSI/etc. with a learned model that takes only high-prob trades.
"""
from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score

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


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    close = df["close"]
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi_14"] = 100 - (100 / (1 + rs))
    high_low = df["high"] - df["low"]
    high_pc = (df["high"] - df["close"].shift(1)).abs()
    low_pc = (df["low"] - df["close"].shift(1)).abs()
    tr = pd.concat([high_low, high_pc, low_pc], axis=1).max(axis=1)
    df["atr_14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    df["atr_14_pct"] = df["atr_14"] / close * 100
    df["ema_20"] = close.ewm(span=20, adjust=False).mean()
    df["ema_50"] = close.ewm(span=50, adjust=False).mean()
    df["ema20_distance_pct"] = (close - df["ema_20"]) / close * 100
    df["ema50_distance_pct"] = (close - df["ema_50"]) / close * 100
    df["volume_avg_20"] = df["volume"].rolling(20).mean()
    df["volume_relative"] = df["volume"] / df["volume_avg_20"]
    return df


def compute_trade_features(ohlcv: pd.DataFrame, trade: dict) -> dict | None:
    setup_time = pd.Timestamp(trade["setup_time"])
    if setup_time not in ohlcv.index:
        return None
    idx = ohlcv.index.get_loc(setup_time)
    if idx < 70:
        return None
    setup_bar = ohlcv.iloc[idx]
    prior = ohlcv.iloc[idx - 20 : idx]
    rng = setup_bar["high"] - setup_bar["low"]
    body = abs(setup_bar["close"] - setup_bar["open"])
    upper_wick = setup_bar["high"] - max(setup_bar["open"], setup_bar["close"])
    lower_wick = min(setup_bar["open"], setup_bar["close"]) - setup_bar["low"]
    prior_returns = prior["close"].pct_change().dropna()
    pnl = float(trade.get("pnl_dollars") or 0)
    session_open = setup_time.replace(hour=9, minute=30, second=0)
    bars_into_session = idx - ohlcv.index.searchsorted(session_open) if session_open <= setup_time else 0
    return {
        "trade_id": int(trade["trade_id"]),
        "side_long": 1 if trade["side"] == "long" else 0,
        "setup_time": setup_time,
        "pnl_dollars": pnl,
        "is_win": pnl > 0,
        "setup_range_pct": rng / setup_bar["close"] * 100,
        "setup_body_pct": body / rng if rng > 0 else 0,
        "setup_upper_wick_pct": upper_wick / rng if rng > 0 else 0,
        "setup_lower_wick_pct": lower_wick / rng if rng > 0 else 0,
        "setup_volume_relative": setup_bar.get("volume_relative", 0),
        "prior_volatility": prior_returns.std() * 100 if len(prior_returns) else 0,
        "prior_trend": prior_returns.sum() * 100 if len(prior_returns) else 0,
        "prior_range_avg": (prior["high"] - prior["low"]).mean() / setup_bar["close"] * 100,
        "dow": setup_time.weekday(),
        "hour": setup_time.hour,
        "bars_into_session": bars_into_session,
        "rsi_14": setup_bar.get("rsi_14", 50),
        "atr_14_pct": setup_bar.get("atr_14_pct", 0),
        "ema20_distance_pct": setup_bar.get("ema20_distance_pct", 0),
        "ema50_distance_pct": setup_bar.get("ema50_distance_pct", 0),
        "risk_distance_pct": float(trade.get("risk_distance") or 0) / setup_bar["close"] * 100,
    }


def main() -> None:
    # 1. Run BASELINE config (no filters) on 5m to get max trade count
    with open(BASE_CONFIG) as f:
        cfg = deep_merge(yaml.safe_load(f), {"logging": {"level": "quiet"},
                                              "risk_management": {"risk_reward_ratio": 0.5}})
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf); tmp_path = tf.name
    print("Running BASELINE @ R:R=0.5 (no filters) for max training data...")
    run_dir = run(tmp_path, DATA)

    ohlcv = pd.read_csv(DATA, parse_dates=["datetime"]).set_index("datetime")
    ohlcv = compute_indicators(ohlcv)

    trades = []
    with (run_dir / "trades.csv").open() as f:
        for row in csv.DictReader(f):
            if not row["setup_time"] or not row["exit_time"]:
                continue
            if row["exit_reason"] == "CANCELLED_LIMIT":
                continue
            trades.append(row)

    rows = []
    for t in trades:
        r = compute_trade_features(ohlcv, t)
        if r:
            rows.append(r)
    df = pd.DataFrame(rows).sort_values("setup_time").reset_index(drop=True)
    print(f"Dataset: {len(df)} trades, {df['is_win'].sum()} wins "
          f"({df['is_win'].mean()*100:.1f}% baseline WR)")

    feature_cols = [c for c in df.columns if c not in
                    ("trade_id", "side", "setup_time", "pnl_dollars", "is_win")]
    X = df[feature_cols].fillna(0).values
    y = df["is_win"].values.astype(int)
    pnl = df["pnl_dollars"].values

    # 70/30 time-series split
    split = int(len(df) * 0.7)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]
    pnl_te = pnl[split:]

    print(f"Train {len(X_tr)} ({y_tr.sum()} wins) | Test {len(X_te)} ({y_te.sum()} wins, "
          f"baseline P&L=${pnl_te.sum():.0f})")

    # Try multiple models
    for name, model in [
        ("LogReg", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
        ("RandomForest", RandomForestClassifier(n_estimators=200, max_depth=5, class_weight="balanced", random_state=42)),
        ("GradientBoost", GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, random_state=42)),
    ]:
        if name == "LogReg":
            scaler = StandardScaler().fit(X_tr)
            model.fit(scaler.transform(X_tr), y_tr)
            proba = model.predict_proba(scaler.transform(X_te))[:, 1]
        else:
            model.fit(X_tr, y_tr)
            proba = model.predict_proba(X_te)[:, 1]
        auc = roc_auc_score(y_te, proba) if len(set(y_te)) > 1 else float("nan")
        print(f"\n{name} test AUC: {auc:.3f}")
        # Simulate filter
        print(f"  {'threshold':>10} | {'kept':>5} | {'wins':>5} | {'win%':>6} | "
              f"{'P&L':>8} | {'kept%':>6}")
        for thr in [0.40, 0.45, 0.50, 0.55, 0.60]:
            keep = proba >= thr
            n_keep = keep.sum()
            if n_keep < 10:
                continue
            kept_pnl = pnl_te[keep].sum()
            kept_wins = y_te[keep].sum()
            print(f"  {thr:>10.2f} | {n_keep:>5} | {kept_wins:>5} | "
                  f"{kept_wins/n_keep*100:>5.1f}% | ${kept_pnl:>7.0f} | "
                  f"{n_keep/len(y_te)*100:>5.1f}%")


if __name__ == "__main__":
    main()
