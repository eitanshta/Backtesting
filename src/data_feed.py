"""GenericCSVData wiring for the MTLS backtester.

CSV contract (spec §7):
    datetime,open,high,low,close,volume
    2024-01-02 09:30:00,408.32,408.45,408.30,408.41,12453
    ...
- timestamps are America/New_York
- pre-sorted ascending
- RTH only
- no forward-fill of missing minutes
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import backtrader as bt


def load_csv_feed(
    path: str | Path,
    compression: int = 1,
    sessionstart: dt.time = dt.time(9, 30),
    sessionend: dt.time = dt.time(16, 0),
) -> bt.feeds.GenericCSVData:
    """Construct a configured GenericCSVData feed for a spec-compliant CSV.

    `compression` = number of minutes per bar (1 for 1m, 5 for 5m, 15 for 15m).
    `sessionstart`/`sessionend` default to RTH for stocks. For 24h futures, set
    sessionstart=time(0,0), sessionend=time(23,59).
    """
    # NOTE: we intentionally do NOT set tzinput here. backtrader's tzinput converts
    # input timestamps to internal UTC, which makes .datetime(0) return UTC values —
    # breaking session boundary checks and log readability. Since the CSV is already
    # in NY-local time and all comparisons stay within this single feed, naive
    # NY-local datetimes are simpler and equivalent.
    return bt.feeds.GenericCSVData(
        dataname=str(path),
        dtformat="%Y-%m-%d %H:%M:%S",
        timeframe=bt.TimeFrame.Minutes,
        compression=compression,
        datetime=0,
        open=1,
        high=2,
        low=3,
        close=4,
        volume=5,
        openinterest=-1,
        headers=True,
        sessionstart=sessionstart,
        sessionend=sessionend,
    )
