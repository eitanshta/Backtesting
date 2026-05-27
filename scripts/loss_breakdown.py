"""Break down losing trades by exit reason."""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

# Read latest run dir
runs = sorted(Path("runs").iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
run_dir = next(r for r in runs if (r / "trades.csv").exists())
print(f"Run: {run_dir}\n")

by_reason = defaultdict(lambda: {"n": 0, "wins": 0, "losses": 0, "pnl_total": 0.0,
                                  "win_pnl": 0.0, "loss_pnl": 0.0})

with (run_dir / "trades.csv").open() as f:
    r = csv.DictReader(f)
    for row in r:
        reason = row.get("exit_reason") or "(none)"
        pnl_raw = row.get("pnl_dollars", "")
        pnl = float(pnl_raw) if pnl_raw not in ("", None) else 0.0
        b = by_reason[reason]
        b["n"] += 1
        b["pnl_total"] += pnl
        if pnl > 0:
            b["wins"] += 1
            b["win_pnl"] += pnl
        elif pnl < 0:
            b["losses"] += 1
            b["loss_pnl"] += pnl

# Headline
total_trades = sum(b["n"] for r, b in by_reason.items() if r != "CANCELLED_LIMIT")
total_losses = sum(b["losses"] for b in by_reason.values())
total_wins = sum(b["wins"] for b in by_reason.values())
print(f"Closed trades (excl CANCELLED_LIMIT): {total_trades}")
print(f"  wins:   {total_wins}")
print(f"  losses: {total_losses}\n")

print(f"{'exit_reason':>18} | {'count':>6} | {'wins':>5} | {'losses':>6} | {'totalP&L':>9} | {'avgLoss':>8} | {'% of losses':>11}")
print("-" * 90)
for reason in sorted(by_reason.keys()):
    b = by_reason[reason]
    avg_loss = b["loss_pnl"] / b["losses"] if b["losses"] else 0
    pct_of_losses = b["losses"] / total_losses * 100 if total_losses else 0
    print(f"{reason:>18} | {b['n']:>6} | {b['wins']:>5} | {b['losses']:>6} | "
          f"{b['pnl_total']:>9.0f} | {avg_loss:>8.2f} | {pct_of_losses:>10.1f}%")
