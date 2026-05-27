"""Cerebro orchestration for the MTLS backtester.

Usage:
    python -m src.runner \
        --config config/mtls_v1.yaml \
        --data data/QQQ_1m_2025-05-26_2026-05-26.csv

Loads YAML, configures broker per spec §10 (set_coc(False), set_coo(False),
tick-based slippage approximation), attaches analyzers, runs cerebro, writes
all outputs to runs/<timestamp>/ per spec §8.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import backtrader as bt
import yaml

from .analyzers import EquityCurveAnalyzer
from .data_feed import load_csv_feed
from .reporting import (
    compute_summary,
    make_run_dir,
    write_config_snapshot,
    write_equity_csv,
    write_summary_json,
    write_trades_csv,
)
from .strategy import MTLSStrategy


def load_config(path: str | Path) -> dict:
    with Path(path).open() as f:
        return yaml.safe_load(f)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config/mtls_v1.yaml")
    p.add_argument("--data", required=True, help="Path to CSV per spec §7")
    p.add_argument("--output-base", default="runs", help="Output directory base")
    return p.parse_args()


def _tick_slippage_perc(tick_size: float, slippage_ticks: int, ref_price: float) -> float:
    """Convert tick-based slippage to a percentage approximation (spec §10).

    For SL slippage of `slippage_ticks` ticks at a price near `ref_price`,
    the percentage is approximately (slippage_ticks * tick_size / ref_price).
    backtrader's `slippage_perc` applies to all fills, so this is a coarse
    approximation — acceptable for v1.
    """
    if ref_price <= 0:
        return 0.0
    return (slippage_ticks * tick_size) / ref_price


def run(config_path: str, data_path: str, output_base: str = "runs") -> Path:
    config = load_config(config_path)
    run_dir = make_run_dir(output_base)

    # Output collectors — strategy emits trades to this list via callback
    closed_trades: list[dict] = []

    def record_trade(trade: dict) -> None:
        closed_trades.append(trade)

    # Cerebro
    cerebro = bt.Cerebro(stdstats=False)

    # Feed — derive bar-size minutes from "1m" / "5m" / "15m" string
    timeframe_str = str(config["market_data"]["timeframe"]).lower().strip()
    if not timeframe_str.endswith("m"):
        raise ValueError(f"market_data.timeframe must end with 'm' (got {timeframe_str!r})")
    compression = int(timeframe_str[:-1])
    # Session hours: default to RTH stocks; override via session.session_start/session_end strings
    session_start_str = config["session"].get("session_start", "09:30")
    session_end_str = config["session"].get("session_end_time", "16:00")
    ss_h, ss_m = map(int, session_start_str.split(":"))
    se_h, se_m = map(int, session_end_str.split(":"))
    feed = load_csv_feed(
        data_path, compression=compression,
        sessionstart=dt.time(ss_h, ss_m),
        sessionend=dt.time(se_h, se_m),
    )
    # Date filter
    start = dt.datetime.strptime(config["backtest"]["start_date"], "%Y-%m-%d")
    end = dt.datetime.strptime(config["backtest"]["end_date"], "%Y-%m-%d") + dt.timedelta(days=1)
    feed.p.fromdate = start
    feed.p.todate = end
    cerebro.adddata(feed)

    # Broker
    initial_cash = float(config["backtest"]["initial_cash"])
    cerebro.broker.setcash(initial_cash)
    cerebro.broker.set_coc(False)
    cerebro.broker.set_coo(False)
    # Slippage — approximate ticks → percent at a reference price (use initial QQQ-ish guess;
    # this is admittedly imprecise per spec §10 acceptance of approximation)
    tick_size = float(config["market_data"]["tick_size"])
    sl_slip_ticks = int(config["costs"]["stop_loss_slippage_ticks"])
    # Use a representative QQQ price as the slippage reference; refined per-trade
    # would require a custom broker, which is deferred to v2.
    ref_price = 400.0
    slip_pct = _tick_slippage_perc(tick_size, sl_slip_ticks, ref_price)
    cerebro.broker.set_slippage_perc(perc=slip_pct, slip_open=False, slip_match=True, slip_out=False)
    # Commissions
    comm_per_share = float(config["costs"]["commission_per_share"])
    if comm_per_share > 0:
        cerebro.broker.setcommission(commission=comm_per_share, commtype=bt.CommInfoBase.COMM_FIXED)

    # Strategy params from config
    cerebro.addstrategy(
        MTLSStrategy,
        tick_size=tick_size,
        min_consecutive_candles=int(config["setup_parameters"]["min_consecutive_candles"]),
        breakout_source=str(config["setup_parameters"]["breakout_source"]),
        max_age_bars=int(config["setup_invalidation"]["max_age_bars"]),
        close_penetration_enabled=bool(config["setup_invalidation"]["close_penetration_enabled"]),
        on_new_setup_with_pending_limit=str(config["concurrency"]["on_new_setup_with_pending_limit"]),
        on_opposite_direction_setup=str(config["concurrency"]["on_opposite_direction_setup"]),
        trade_size_dollars=float(config["risk_management"]["trade_size_dollars"]),
        risk_reward_ratio=float(config["risk_management"]["risk_reward_ratio"]),
        stop_loss_buffer_ticks=int(config["risk_management"]["stop_loss_buffer_ticks"]),
        max_stoploss_pct=float(config["risk_management"]["max_stoploss_pct"]),
        sizing_mode=str(config["risk_management"].get("sizing_mode", "fixed_dollars")),
        risk_per_trade_dollars=float(config["risk_management"].get("risk_per_trade_dollars", 100.0)),
        risk_per_trade_pct=float(config["risk_management"].get("risk_per_trade_pct", 0.2)),
        cancel_after_bars=int(config["order_management"]["cancel_after_bars"]),
        limit_fill_haircut_ticks=int(config["costs"]["limit_fill_haircut_ticks"]),
        stop_loss_slippage_ticks=sl_slip_ticks,
        flatten_before_close_minutes=int(config["session"]["flatten_before_close_minutes"]),
        cold_start_each_session=bool(config["session"].get("cold_start_each_session", True)),
        session_end=dt.time(se_h, se_m),
        log_level=str(config["logging"]["level"]),
        trade_recorder=record_trade,
        disable_sl=bool(config.get("experimental", {}).get("disable_sl", False)),
        volume_filter_enabled=bool(
            config.get("indicators", {}).get("volume_filter_enabled", False)
        ),
        volume_lookback_bars=int(
            config.get("indicators", {}).get("volume_lookback_bars", 20)
        ),
        volume_multiplier=float(
            config.get("indicators", {}).get("volume_multiplier", 1.5)
        ),
        trend_filter_enabled=bool(
            config.get("indicators", {}).get("trend_filter_enabled", False)
        ),
        trend_ema_period=int(
            config.get("indicators", {}).get("trend_ema_period", 50)
        ),
        trend_filter_mode=str(
            config.get("indicators", {}).get("trend_filter_mode", "with_trend")
        ),
        atr_filter_enabled=bool(
            config.get("indicators", {}).get("atr_filter_enabled", False)
        ),
        atr_period=int(
            config.get("indicators", {}).get("atr_period", 14)
        ),
        atr_min_pct=float(
            config.get("indicators", {}).get("atr_min_pct", 0.0)
        ),
        atr_max_pct=float(
            config.get("indicators", {}).get("atr_max_pct", 100.0)
        ),
        rsi_filter_enabled=bool(
            config.get("indicators", {}).get("rsi_filter_enabled", False)
        ),
        rsi_period=int(config.get("indicators", {}).get("rsi_period", 14)),
        rsi_long_max=float(config.get("indicators", {}).get("rsi_long_max", 30.0)),
        rsi_short_min=float(config.get("indicators", {}).get("rsi_short_min", 70.0)),
        prior_trend_filter_enabled=bool(
            config.get("indicators", {}).get("prior_trend_filter_enabled", False)
        ),
        prior_trend_lookback=int(
            config.get("indicators", {}).get("prior_trend_lookback", 20)
        ),
        prior_trend_min_pct=float(
            config.get("indicators", {}).get("prior_trend_min_pct", 0.0)
        ),
        reverse_signals=bool(
            config.get("experimental", {}).get("reverse_signals", False)
        ),
    )

    # Analyzers
    cerebro.addanalyzer(EquityCurveAnalyzer, _name="equity")

    # Run
    print(f"Running MTLS backtest with config {config_path} on {data_path}...")
    results = cerebro.run()
    strat = results[0]

    equity_rows = strat.analyzers.equity.get_analysis()
    funnel = strat.get_funnel()
    summary = compute_summary(closed_trades, equity_rows, funnel, initial_cash)

    # Outputs
    write_config_snapshot(run_dir, config)
    write_trades_csv(run_dir, closed_trades)
    write_equity_csv(run_dir, equity_rows)
    write_summary_json(run_dir, summary)
    print(f"\n=== Backtest complete ===")
    print(f"  Final equity: {cerebro.broker.getvalue():,.2f}")
    print(f"  Trades closed: {funnel['trades_closed']}")
    print(f"  Outputs: {run_dir}")
    return run_dir


def main() -> None:
    args = parse_args()
    if not Path(args.data).exists():
        sys.exit(f"ERROR: data file not found: {args.data}")
    run(args.config, args.data, args.output_base)


if __name__ == "__main__":
    main()
