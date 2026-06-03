"""Canonical parser for the user's manual trade list (BOT 1R Candle Examples).

Two batches with DIFFERENT date-labeling conventions (verified empirically
against NQ price data — see scripts/analyze_features notes):

  - MAY batch (label "May 27"): the overnight session is labeled by its END
    date. Evening entries (time >= 18:00) are calendar 2026-05-26; morning
    entries (time < 18:00) are calendar 2026-05-27.
      Verified: "May 27 20:07 -> 30,104.25" matches calendar 2026-05-26 20:0x
      (1m close 30,104.25). The 27th @ 20:07 was 29,985 — no match.

  - MARCH batch (labels "March 2"/"March 3"): each entry is labeled by its OWN
    calendar date. "March 2" -> 2026-03-02, "March 3" -> 2026-03-03.
      Verified: "March 2 22:30 -> 24,827.75" sits inside the calendar
      2026-03-02 22:00 1h bar (24,804-24,883). March 1's 22:00 bar topped 24,835.

Times are US/Eastern (CSV note: "Time zone UTC - 4").

IMPORTANT: 'Long'/'Short' in the CSV is the DIRECTION THE USER TRADED. The user
confirmed the strategy is MOMENTUM: a candle closing below prior-N lows -> SHORT
(continuation), closing above prior-N highs -> LONG.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

CSV_PATH = "/Users/eitanshtainkort/Downloads/BOT 1R Candle Examples - Wins only.csv"


@dataclass(frozen=True)
class ManualEntry:
    batch: str            # "may" | "march"
    session: str          # Asia | London | No Session
    dt: datetime          # calendar timestamp (ET, naive)
    price: float
    side: str             # "long" | "short" (as the user traded)
    rr: float
    raw_label: str        # original Date column
    raw_time: str


def _parse_price(s: str) -> float:
    return float(s.replace(",", "").replace('"', "").strip())


def _calendar_dt(date_label: str, time_str: str) -> tuple[str, datetime]:
    """Map (Date label, time) -> (batch, calendar datetime ET)."""
    h, m = map(int, time_str.split(":"))
    if date_label.strip().lower().startswith("may"):
        # Label "May 27"; evening (>=18:00) -> May 26, morning -> May 27
        base = datetime(2026, 5, 27, h, m)
        if h >= 18:
            base = base - timedelta(days=1)
        return "may", base
    # March: label = calendar date directly
    # "March 2" -> 2026-03-02 ; "March 3" -> 2026-03-03
    day = int(date_label.strip().split()[1])
    return "march", datetime(2026, 3, day, h, m)


def load_manual_entries(csv_path: str = CSV_PATH) -> list[ManualEntry]:
    entries: list[ManualEntry] = []
    with open(csv_path) as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            if not row or not row[0].strip():
                continue
            date_label, session, time_str, price_str, side, rr = row[:6]
            batch, dt = _calendar_dt(date_label, time_str)
            entries.append(ManualEntry(
                batch=batch,
                session=session.strip(),
                dt=dt,
                price=_parse_price(price_str),
                side=side.strip().lower(),
                rr=float(rr) if rr.strip() else float("nan"),
                raw_label=date_label.strip(),
                raw_time=time_str.strip(),
            ))
    return entries


if __name__ == "__main__":
    entries = load_manual_entries()
    by_batch: dict[str, list[ManualEntry]] = {}
    for e in entries:
        by_batch.setdefault(e.batch, []).append(e)
    print(f"Total manual entries: {len(entries)}")
    for batch, es in by_batch.items():
        longs = sum(1 for e in es if e.side == "long")
        shorts = sum(1 for e in es if e.side == "short")
        print(f"\n=== {batch.upper()} batch: {len(es)} entries "
              f"({longs} long, {shorts} short) ===")
        print(f"  span: {es[0].dt}  →  {es[-1].dt}")
        for e in es[:4]:
            print(f"    {e.dt}  {e.side:>5}  {e.price:>10.2f}  RR={e.rr}  ({e.session})")
        print("    ...")
