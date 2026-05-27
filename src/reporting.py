"""Output writers for the MTLS backtester.

Produces (spec §8):
    runs/<timestamp>/
        config.yaml           — snapshot of exact config used
        trades.csv            — per-closed-trade ledger (§8.1)
        equity.csv            — equity curve (§8.2)
        summary.json          — aggregate metrics + funnel (§8.3)
        log.txt               — event log (gated by logging.level)

Performance metric conventions (per pre-build summary §e):
- Sharpe: annualized from per-bar returns assuming 252 trading days × 390
  RTH minutes/day = 98,280 bars/year.
- Sortino: same annualization basis, downside std uses returns < 0.
- Drawdown duration: calendar days between equity peak and recovery
  (matches bt.analyzers.DrawDown semantics).
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime
from pathlib import Path

import yaml

TRADES_FIELDS = [
    "trade_id", "side", "setup_time", "setup_price", "setup_candle_low",
    "setup_candle_high", "trigger_line", "breakout_time", "breakout_source",
    "sl_price", "tp_price", "risk_distance", "entry_time", "entry_price",
    "shares", "exit_time", "exit_price", "exit_reason", "pnl_dollars",
    "pnl_pct", "bars_setup_to_breakout", "bars_breakout_to_entry",
    "bars_held", "mfe_dollars", "mae_dollars",
]

EQUITY_FIELDS = [
    "datetime", "equity", "cash", "position_value", "drawdown_pct", "position_open",
]

PERIODS_PER_YEAR = 252 * 390  # 252 trading days × 390 RTH minutes


def make_run_dir(base: str | Path = "runs") -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(base) / ts
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def write_config_snapshot(run_dir: Path, config: dict) -> None:
    with (run_dir / "config.yaml").open("w") as f:
        yaml.safe_dump(config, f, sort_keys=False)


def write_trades_csv(run_dir: Path, trades: list[dict]) -> None:
    path = run_dir / "trades.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TRADES_FIELDS)
        w.writeheader()
        for t in trades:
            row = {k: t.get(k, "") for k in TRADES_FIELDS}
            w.writerow(row)


def write_equity_csv(run_dir: Path, rows: list[dict]) -> None:
    path = run_dir / "equity.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=EQUITY_FIELDS)
        w.writeheader()
        for r in rows:
            row = {k: r.get(k, "") for k in EQUITY_FIELDS}
            w.writerow(row)


def _safe_mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    mean = _safe_mean(xs)
    var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
    return math.sqrt(var)


def _sharpe_annualized(per_bar_returns: list[float]) -> float:
    if not per_bar_returns:
        return 0.0
    mean = _safe_mean(per_bar_returns)
    sd = _std(per_bar_returns)
    if sd == 0:
        return 0.0
    return (mean / sd) * math.sqrt(PERIODS_PER_YEAR)


def _sortino_annualized(per_bar_returns: list[float]) -> float:
    if not per_bar_returns:
        return 0.0
    mean = _safe_mean(per_bar_returns)
    downside = [r for r in per_bar_returns if r < 0]
    if not downside:
        return 0.0
    # Downside deviation uses the full series length per Sortino convention
    dd_var = sum(r * r for r in downside) / len(per_bar_returns)
    dd_sd = math.sqrt(dd_var)
    if dd_sd == 0:
        return 0.0
    return (mean / dd_sd) * math.sqrt(PERIODS_PER_YEAR)


def _streaks(trades: list[dict]) -> tuple[int, int]:
    """Largest winning / losing streaks by chronological exit."""
    max_win = max_loss = 0
    cur_win = cur_loss = 0
    chronological = sorted(
        [t for t in trades if t.get("pnl_dollars") is not None],
        key=lambda t: t.get("exit_time") or datetime.min,
    )
    for t in chronological:
        pnl = t.get("pnl_dollars") or 0
        if pnl > 0:
            cur_win += 1
            cur_loss = 0
            max_win = max(max_win, cur_win)
        elif pnl < 0:
            cur_loss += 1
            cur_win = 0
            max_loss = max(max_loss, cur_loss)
        else:
            cur_win = 0
            cur_loss = 0
    return max_win, max_loss


def _drawdown_metrics(equity_rows: list[dict]) -> tuple[float, float, int]:
    """Return (max_drawdown_dollars, max_drawdown_pct, max_drawdown_duration_days)."""
    if not equity_rows:
        return 0.0, 0.0, 0
    peak = equity_rows[0]["equity"]
    peak_dt = equity_rows[0]["datetime"]
    max_dd_dollars = 0.0
    max_dd_pct = 0.0
    max_dd_duration = 0
    for r in equity_rows:
        eq = r["equity"]
        if eq >= peak:
            peak = eq
            peak_dt = r["datetime"]
            continue
        dd_dollars = eq - peak
        dd_pct = (eq / peak - 1) * 100 if peak > 0 else 0.0
        if dd_dollars < max_dd_dollars:
            max_dd_dollars = dd_dollars
        if dd_pct < max_dd_pct:
            max_dd_pct = dd_pct
        duration = (r["datetime"] - peak_dt).days
        if duration > max_dd_duration:
            max_dd_duration = duration
    return max_dd_dollars, max_dd_pct, max_dd_duration


def compute_summary(
    trades: list[dict],
    equity_rows: list[dict],
    funnel: dict,
    initial_cash: float,
) -> dict:
    """Build the §8.3 summary.json payload."""
    realised = [t for t in trades if t.get("exit_reason") not in (None, "CANCELLED_LIMIT", "INVALIDATED_PRE_FILL")]
    wins = [t for t in realised if (t.get("pnl_dollars") or 0) > 0]
    losses = [t for t in realised if (t.get("pnl_dollars") or 0) < 0]
    total_trades = len(realised)
    win_rate = len(wins) / total_trades if total_trades else 0.0
    gross_win = sum(t["pnl_dollars"] for t in wins)
    gross_loss = -sum(t["pnl_dollars"] for t in losses)  # positive magnitude
    profit_factor = gross_win / gross_loss if gross_loss > 0 else (math.inf if gross_win > 0 else 0.0)
    expectancy = _safe_mean([t["pnl_dollars"] for t in realised]) if realised else 0.0
    avg_win = _safe_mean([t["pnl_dollars"] for t in wins])
    avg_loss = _safe_mean([t["pnl_dollars"] for t in losses])
    avg_bars_held = _safe_mean([t.get("bars_held") or 0 for t in realised])
    max_w, max_l = _streaks(realised)

    # Per-bar returns from equity curve
    per_bar_returns = []
    for prev, cur in zip(equity_rows, equity_rows[1:]):
        if prev["equity"] > 0:
            per_bar_returns.append(cur["equity"] / prev["equity"] - 1)
    sharpe = _sharpe_annualized(per_bar_returns)
    sortino = _sortino_annualized(per_bar_returns)

    dd_dollars, dd_pct, dd_dur = _drawdown_metrics(equity_rows)

    # Exit reason breakdown — across realised trades only (cancellations not "trades")
    breakdown = {}
    if realised:
        from collections import Counter
        c = Counter(t.get("exit_reason") for t in realised)
        for reason, count in c.items():
            breakdown[reason] = round(count / len(realised), 4)

    return {
        "funnel": funnel,
        "performance": {
            "total_trades": total_trades,
            "win_rate": round(win_rate, 4),
            "expectancy_per_trade": round(expectancy, 2),
            "profit_factor": (
                round(profit_factor, 4) if profit_factor != math.inf else None
            ),
            "sharpe_intraday_adjusted": round(sharpe, 4),
            "sortino": round(sortino, 4),
            "max_drawdown_dollars": round(dd_dollars, 2),
            "max_drawdown_pct": round(dd_pct, 4),
            "max_drawdown_duration_days": dd_dur,
            "avg_win_dollars": round(avg_win, 2),
            "avg_loss_dollars": round(avg_loss, 2),
            "largest_winning_streak": max_w,
            "largest_losing_streak": max_l,
            "avg_bars_held": round(avg_bars_held, 2),
        },
        "exit_reason_breakdown": breakdown,
    }


def write_summary_json(run_dir: Path, summary: dict) -> None:
    with (run_dir / "summary.json").open("w") as f:
        json.dump(summary, f, indent=2, default=str)


def write_log(run_dir: Path, lines: list[str]) -> None:
    with (run_dir / "log.txt").open("w") as f:
        for ln in lines:
            f.write(ln + "\n")
