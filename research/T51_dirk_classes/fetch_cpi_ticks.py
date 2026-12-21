"""Fetch MNQ TRADE ticks 08:29:00-08:46:00 ET on every CPI morning from 2024-11-20 (IBKR history limit) to
2026-10-01 (the fresh reserve after 2026-10-02 is never fetched). Read-only IBKR use: reqHistoricalTicks only.

  .venv/bin/python research/T51_dirk_classes/fetch_cpi_ticks.py [--port 7497]

Output: research/T51_dirk_classes/ticks/MNQ_<contract>_<YYYYMMDD>.csv  (time,price,size,trunc)
IBKR timestamps are whole seconds and one request returns <= ~1000 ticks; if a single second holds 1000+
trades the rest of that second cannot be paged, so those rows carry trunc=1 (only the first ~1000 trades of the
second are kept — the start of the burst, which is what decides the straddle's first trigger).
In roll months (Mar/Jun/Sep/Dec) both the expiring and the next contract are fetched; the one with more ticks
in 08:30 is the traded one.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import datetime, timedelta, date
from pathlib import Path
from zoneinfo import ZoneInfo

from ib_async import IB, Future

ET = ZoneInfo("America/New_York")
HERE = Path(__file__).resolve().parent
OUTD = HERE / "ticks"
QMONTHS = [3, 6, 9, 12]


def contracts_for(d: date):
    """Quarterly contract months to try for a date (front; plus the next one in a roll month)."""
    y, m = d.year, d.month
    nxt = next((q for q in QMONTHS if q >= m), None)
    front = (y, nxt) if nxt else (y + 1, 3)
    out = [front]
    if m in QMONTHS and d.day >= 8:
        i = QMONTHS.index(m)
        out.append((y, QMONTHS[i + 1]) if i < 3 else (y + 1, 3))
    return [f"{a}{b:02d}" for a, b in out]


def fetch(ib, c, d: date):
    """Page forward by start time. A page that ends mid-second is cut back to the last COMPLETE second and the
    next request restarts at that second; a page that is 1000 ticks of ONE second is kept as truncated."""
    cur = datetime(d.year, d.month, d.day, 8, 29, 0, tzinfo=ET)
    end = cur + timedelta(minutes=17)
    rows, reqs = [], 0
    while cur < end and reqs < 600:
        ticks = ib.reqHistoricalTicks(c, cur, "", 1000, "TRADES", useRth=False)
        reqs += 1
        if not ticks:
            cur += timedelta(seconds=1)
            continue
        tt = [t.time.astimezone(ET) for t in ticks]
        if len(ticks) >= 1000 and tt[0] == tt[-1]:
            rows += [(x, t.price, t.size, 1) for x, t in zip(tt, ticks)]
            cur = tt[-1] + timedelta(seconds=1)
            continue
        if len(ticks) >= 1000:
            rows += [(x, t.price, t.size, 0) for x, t in zip(tt, ticks) if x < tt[-1]]
            cur = tt[-1]
            continue
        rows += [(x, t.price, t.size, 0) for x, t in zip(tt, ticks)]
        cur = tt[-1] + timedelta(seconds=1)
    return [(x.strftime("%H:%M:%S"), p, sz, tr) for x, p, sz, tr in rows if x < end], reqs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7497)
    ap.add_argument("--client-id", type=int, default=32)
    ap.add_argument("--symbol", default="MNQ")
    a = ap.parse_args()
    dates = [date.fromisoformat(x) for x in json.load(open(HERE / "news_dates.json"))["CPI"]]
    dates = [d for d in dates if date(2024, 11, 20) <= d <= date(2026, 10, 1)]
    OUTD.mkdir(exist_ok=True)
    ib = IB()
    ib.connect(a.host, a.port, clientId=a.client_id, timeout=15)
    log = {}
    for d in dates:
        best = None
        for ym in contracts_for(d):
            fut = Future(a.symbol, ym, "CME", includeExpired=True)
            try:
                ib.qualifyContracts(fut)
            except Exception as e:  # noqa: BLE001
                print(d, ym, "not resolvable", e); continue
            f = OUTD / f"{a.symbol}_{fut.localSymbol}_{d:%Y%m%d}.csv"
            if f.exists():
                rows = [tuple(r) for r in csv.reader(open(f))][1:]
                reqs = 0
            else:
                t0 = time.time()
                rows, reqs = fetch(ib, fut, d)
                with open(f, "w", newline="") as fh:
                    w = csv.writer(fh); w.writerow(["time", "price", "size", "trunc"]); w.writerows(rows)
                print(f"{d} {fut.localSymbol}: {len(rows)} ticks, {reqs} requests, {time.time()-t0:.0f}s, "
                      f"truncated seconds {len({r[0] for r in rows if int(r[3])})}", flush=True)
            n830 = sum(1 for r in rows if str(r[0]).startswith("08:30"))
            if best is None or n830 > best[1]:
                best = (f.name, n830)
        log[d.isoformat()] = best[0] if best else None
    json.dump(log, open(OUTD / ("chosen.json" if a.symbol == "MNQ" else f"chosen_{a.symbol}.json"), "w"), indent=1)
    ib.disconnect()


if __name__ == "__main__":
    main()
