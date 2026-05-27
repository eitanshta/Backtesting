"""Fetch 1-minute QQQ bars from Alpaca free tier (IEX feed) and write to CSV.

Usage:
    python scripts/fetch_qqq_data.py \
        --ticker QQQ \
        --start 2025-05-26 --end 2026-05-26 \
        --output data/QQQ_1m_2025-05-26_2026-05-26.csv

Reads APCA_API_KEY_ID and APCA_API_SECRET_KEY from .env at project root.
Filters to RTH (09:30:00 - 15:59:00 ET, last bar of session = 15:59).
Output CSV per spec §7: datetime,open,high,low,close,volume — pre-sorted ascending,
timezone America/New_York, no forward-fill of missing minutes.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch QQQ intraday bars from Alpaca")
    parser.add_argument("--ticker", default="QQQ")
    parser.add_argument("--start", required=True, help="YYYY-MM-DD (inclusive)")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD (inclusive)")
    parser.add_argument(
        "--timeframe",
        default="1m",
        help="Bar size, e.g. 1m, 5m, 15m (default: 1m)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output CSV path (default: data/<ticker>_<tf>_<start>_<end>.csv)",
    )
    return parser.parse_args()


def get_client():
    """Construct Alpaca client. Raises if credentials are missing."""
    from alpaca.data.historical import StockHistoricalDataClient

    key = os.getenv("APCA_API_KEY_ID")
    secret = os.getenv("APCA_API_SECRET_KEY")
    if not key or not secret:
        sys.exit(
            "ERROR: APCA_API_KEY_ID and APCA_API_SECRET_KEY must be set in .env. "
            "See .env.example for the format."
        )
    return StockHistoricalDataClient(key, secret)


def fetch_bars(
    client, ticker: str, start: datetime, end: datetime, minutes: int
) -> pd.DataFrame:
    """Pull bars at the given minute resolution. IEX feed (free tier)."""
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    from alpaca.data.enums import DataFeed

    tf = TimeFrame(amount=minutes, unit=TimeFrameUnit.Minute)
    req = StockBarsRequest(
        symbol_or_symbols=ticker,
        timeframe=tf,
        start=start,
        end=end,
        feed=DataFeed.IEX,
    )
    bars = client.get_stock_bars(req)
    df = bars.df
    if df.empty:
        sys.exit(f"ERROR: no bars returned for {ticker} {start} → {end}")
    df = df.reset_index()
    if "symbol" in df.columns:
        df = df.drop(columns=["symbol"])
    return df


def to_rth_csv(df: pd.DataFrame, output_path: Path, minutes: int) -> int:
    """Convert UTC → America/New_York, filter RTH, write CSV.

    RTH = 09:30:00 to (16:00 - bar_minutes) ET inclusive.
    E.g. for 1m bars the last bar is 15:59; for 5m bars it's 15:55.
    """
    df = df.rename(columns={"timestamp": "datetime"})
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True).dt.tz_convert(
        "America/New_York"
    )
    rth_open = time(9, 30)
    # Last bar starts (16:00 - bar size). For 5m bars, last bar = 15:55.
    last_bar_minute = 60 - minutes if minutes < 60 else 0
    last_hour = 15
    if minutes >= 60:
        last_bar_minute = 0
        last_hour = 15
    rth_close_last_bar = time(last_hour, last_bar_minute)
    mask = (df["datetime"].dt.time >= rth_open) & (
        df["datetime"].dt.time <= rth_close_last_bar
    )
    df = df.loc[mask].copy()
    df = df.sort_values("datetime").reset_index(drop=True)
    df["datetime"] = df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df = df[["datetime", "open", "high", "low", "close", "volume"]]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return len(df)


def main() -> None:
    args = parse_args()
    tf = args.timeframe.lower().strip()
    if not tf.endswith("m"):
        sys.exit(f"ERROR: --timeframe must end with 'm' (got {tf!r})")
    minutes = int(tf[:-1])
    start = datetime.strptime(args.start, "%Y-%m-%d")
    end = datetime.strptime(args.end, "%Y-%m-%d")
    output = Path(
        args.output
        or PROJECT_ROOT / "data" / f"{args.ticker}_{tf}_{args.start}_{args.end}.csv"
    )

    print(f"Fetching {args.ticker} {tf} bars {args.start} → {args.end} from Alpaca IEX...")
    client = get_client()
    df = fetch_bars(client, args.ticker, start, end, minutes)
    n_rth = to_rth_csv(df, output, minutes)
    print(f"Wrote {n_rth:,} RTH bars to {output}")


if __name__ == "__main__":
    main()
