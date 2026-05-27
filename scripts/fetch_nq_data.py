"""Fetch NQ futures 1m data via yfinance and write in our CSV format."""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import yfinance as yf


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2026-05-26")
    p.add_argument("--end", default="2026-05-28")
    p.add_argument("--interval", default="1m")
    p.add_argument("--ticker", default="NQ=F")
    p.add_argument("--output", default=None)
    args = p.parse_args()

    print(f"Fetching {args.ticker} {args.interval} {args.start} → {args.end} from Yahoo...")
    tk = yf.Ticker(args.ticker)
    df = tk.history(start=args.start, end=args.end, interval=args.interval, prepost=True)
    if df.empty:
        sys.exit("ERROR: no bars returned")

    # Yahoo data is in some timezone; convert to naive ET to match our format
    df = df.reset_index()
    df = df.rename(columns={
        "Datetime": "datetime", "Open": "open", "High": "high",
        "Low": "low", "Close": "close", "Volume": "volume",
    })
    # Yahoo NQ=F is in US/Eastern. Convert to naive datetime in ET.
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True).dt.tz_convert(
        "America/New_York"
    ).dt.tz_localize(None)
    df["datetime"] = df["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df = df[["datetime", "open", "high", "low", "close", "volume"]]
    df = df.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)

    output = Path(
        args.output or
        f"data/{args.ticker.replace('=F','')}_1m_{args.start}_{args.end}.csv"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output, index=False)
    print(f"Wrote {len(df)} bars to {output}")
    print(f"Range: {df.iloc[0]['datetime']} → {df.iloc[-1]['datetime']}")


if __name__ == "__main__":
    main()
