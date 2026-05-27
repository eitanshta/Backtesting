"""Train classifiers on trade features to predict win/loss probability.

Goal: find combined-feature decision rules that reject losses while keeping wins.

Approach:
  1. Time-series split (no look-ahead): train on first 70% of trades, test on last 30%
  2. Models: logistic regression (linear baseline) + gradient boosting (non-linear)
  3. Output rules: extract feature importances + a decision threshold
  4. Simulate the filter: how would P&L change if we rejected trades the model
     predicts as losing?
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, classification_report

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Find latest trade_features.csv
runs = sorted(Path("runs").iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
features_csv = None
for r in runs:
    fp = r / "trade_features.csv"
    if fp.exists():
        features_csv = fp
        break
if features_csv is None:
    sys.exit("No trade_features.csv found. Run scripts/analyze_features.py first.")

print(f"Loading features from {features_csv}")
df = pd.read_csv(features_csv, parse_dates=["setup_time"])
df = df.sort_values("setup_time").reset_index(drop=True)
print(f"Loaded {len(df)} trades: {df['is_win'].sum()} wins, {(~df['is_win']).sum()} losses")

# Encode side as numeric (1 long, 0 short)
df["side_long"] = (df["side"] == "long").astype(int)

# Select feature columns (numeric only, exclude target/meta)
exclude = ["trade_id", "side", "setup_time", "pnl_dollars", "is_win", "exit_reason"]
feature_cols = [c for c in df.columns if c not in exclude and df[c].dtype.kind in "if"]
print(f"\nUsing {len(feature_cols)} features: {feature_cols}")

X = df[feature_cols].fillna(0).values
y = df["is_win"].values.astype(int)
pnl = df["pnl_dollars"].values

# Time-series split: 70% train, 30% test (no shuffle — we want OOS in time)
split = int(len(df) * 0.7)
X_train, X_test = X[:split], X[split:]
y_train, y_test = y[:split], y[split:]
pnl_train, pnl_test = pnl[:split], pnl[split:]
print(f"\nTrain: {len(X_train)} trades ({y_train.sum()} wins). "
      f"Test: {len(X_test)} trades ({y_test.sum()} wins).")

scaler = StandardScaler().fit(X_train)
X_train_s = scaler.transform(X_train)
X_test_s = scaler.transform(X_test)

# --- Logistic Regression
print("\n=== Logistic Regression ===")
lr = LogisticRegression(max_iter=1000, C=1.0, class_weight="balanced").fit(X_train_s, y_train)
lr_proba_test = lr.predict_proba(X_test_s)[:, 1]
lr_auc = roc_auc_score(y_test, lr_proba_test) if len(set(y_test)) > 1 else float("nan")
print(f"  Test AUC: {lr_auc:.3f}")
# Coefficients
coefs = sorted(zip(feature_cols, lr.coef_[0]), key=lambda x: abs(x[1]), reverse=True)
print(f"  Top features by |coefficient|:")
for f, c in coefs[:10]:
    print(f"    {f:<28} {c:+.3f}")

# --- Gradient Boosting (non-linear)
print("\n=== Gradient Boosting ===")
gb = GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.05).fit(X_train, y_train)
gb_proba_test = gb.predict_proba(X_test)[:, 1]
gb_auc = roc_auc_score(y_test, gb_proba_test) if len(set(y_test)) > 1 else float("nan")
print(f"  Test AUC: {gb_auc:.3f}")
importances = sorted(zip(feature_cols, gb.feature_importances_), key=lambda x: x[1], reverse=True)
print(f"  Top features by importance:")
for f, imp in importances[:10]:
    print(f"    {f:<28} {imp:.3f}")

# --- Simulate filter on test set: only take trades with predicted win prob > threshold
print(f"\n=== Test-set filter simulation (gradient boosting) ===")
print(f"{'threshold':>10} | {'kept':>5} | {'wins':>5} | {'win%':>6} | "
      f"{'P&L':>8} | {'kept%':>6}")
baseline_pnl = pnl_test.sum()
baseline_kept = len(y_test)
print(f"{'(none)':>10} | {baseline_kept:>5} | {y_test.sum():>5} | "
      f"{y_test.sum()/len(y_test)*100:>5.1f}% | ${baseline_pnl:>7.0f} | 100.0%")
for thr in [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]:
    keep = gb_proba_test >= thr
    n_keep = keep.sum()
    if n_keep == 0:
        continue
    kept_pnl = pnl_test[keep].sum()
    kept_wins = y_test[keep].sum()
    print(f"{thr:>10.2f} | {n_keep:>5} | {kept_wins:>5} | "
          f"{kept_wins/n_keep*100:>5.1f}% | ${kept_pnl:>7.0f} | "
          f"{n_keep/len(y_test)*100:>5.1f}%")

# Also save the model's per-trade predictions on test set for inspection
test_df = df.iloc[split:].copy()
test_df["lr_proba"] = lr_proba_test
test_df["gb_proba"] = gb_proba_test
out = features_csv.parent / "test_predictions.csv"
test_df[["trade_id", "setup_time", "side", "pnl_dollars", "is_win", "lr_proba", "gb_proba"]].to_csv(out, index=False)
print(f"\nTest predictions saved to {out}")
