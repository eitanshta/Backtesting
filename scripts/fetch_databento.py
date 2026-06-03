"""Fetch CME futures 1-minute bars from Databento (GLBX.MDP3) into our CSV schema.

Usage:
    python scripts/fetch_databento.py \
        --start 2026-03-01T00:00:00Z --end 2026-03-04T00:00:00Z \
        --output data/NQ_1m_march.csv

Notes:
  - Uses continuous front-month symbology NQ.v.0 (volume-ranked), which resolves
    to the most-traded contract (NQH26 in early March 2026, pre-roll).
  - Databento timestamps are UTC; we convert to naive America/New_York to match
    the rest of the pipeline (data/NQ_1m_may.csv etc.).
  - API key read from .env var DATABENTO.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="NQ.v.0", help="continuous symbol (default NQ.v.0)")
    ap.add_argument("--start", required=True, help="UTC ISO, e.g. 2026-03-01T00:00:00Z")
    ap.add_argument("--end", required=True, help="UTC ISO")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    key = os.getenv("DATABENTO")
    if not key:
        sys.exit("ERROR: DATABENTO key not found in .env")

    import databento as db
    client = db.Historical(key)

    cost = client.metadata.get_cost(
        dataset="GLBX.MDP3", symbols=[args.symbol], stype_in="continuous",
        schema="ohlcv-1m", start=args.start, end=args.end,
    )
    print(f"Pull cost: ${cost:.4f}  ({args.symbol}, {args.start} → {args.end})")

    data = client.timeseries.get_range(
        dataset="GLBX.MDP3", symbols=[args.symbol], stype_in="continuous",
        schema="ohlcv-1m", start=args.start, end=args.end,
    )
    df = data.to_df()
    if df.empty:
        sys.exit("ERROR: no bars returned")

    # to_df indexes on ts_event (UTC); columns open/high/low/close/volume (prices already scaled)
    df = df.reset_index()
    df["datetime"] = (
        pd.to_datetime(df["ts_event"], utc=True)
        .dt.tz_convert("America/New_York")
        .dt.tz_localize(None)
    )
    out = df[["datetime", "open", "high", "low", "close", "volume"]].copy()
    out = out.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)
    out["datetime"] = out["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"Wrote {len(out)} bars to {args.output}")
    print(f"Range: {out.iloc[0]['datetime']} → {out.iloc[-1]['datetime']}")
    print(f"Price range: {out['low'].min():.2f} – {out['high'].max():.2f}")


if __name__ == "__main__":
    main()
