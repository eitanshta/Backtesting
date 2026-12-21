"""Probe how far back IBKR serves NQ historical ticks (reqHistoricalTicks), and how fast.

Read-only: no orders, no engine, nothing written under data/. Prints one row per probe.

    python scripts/probe_hist_ticks.py                 # TWS paper on 127.0.0.1:7497
    python scripts/probe_hist_ticks.py --port 4002     # IB Gateway paper

Probes, for the front contract and the previous (expired) quarterly:
  - TRADES and BID_ASK, 1000 ticks starting at 03:00 ET on days 1, 3, 7, 14, 30, 60, 90, 180, 365 back
  - a timed pull of one full hour (03:00-04:00 ET, 1 day back) to estimate the cost of one night
Dates on or after the fresh reserve (2026-10-02) are only counted, never saved or analysed.
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ib_async import IB, ContFuture, Future

ET = ZoneInfo("America/New_York")
DAYS_BACK = [1, 3, 7, 14, 30, 60, 90, 180, 365]


def probe(ib: IB, contract, day: datetime, what: str) -> str:
    start = day.replace(hour=3, minute=0, second=0, microsecond=0)
    try:
        ticks = ib.reqHistoricalTicks(contract, start, "", 1000, what, useRth=False)
    except Exception as e:  # noqa: BLE001 — a probe reports every failure
        return f"ERROR {e}"
    if not ticks:
        return "0 ticks"
    t0, t1 = ticks[0].time.astimezone(ET), ticks[-1].time.astimezone(ET)
    return f"{len(ticks):4d} ticks  {t0:%Y-%m-%d %H:%M:%S} -> {t1:%H:%M:%S} ET"


def timed_hour(ib: IB, contract, day: datetime, what: str) -> str:
    cur = day.replace(hour=3, minute=0, second=0, microsecond=0)
    end = cur + timedelta(hours=1)
    n, reqs, t = 0, 0, time.time()
    while cur < end and reqs < 200:
        ticks = ib.reqHistoricalTicks(contract, cur, "", 1000, what, useRth=False)
        reqs += 1
        if not ticks:
            break
        n += len(ticks)
        last = ticks[-1].time.astimezone(ET)
        # IBKR returns whole seconds: step past the last second to avoid an infinite loop
        cur = last + timedelta(seconds=1) if last >= cur else cur + timedelta(seconds=1)
    return f"{what}: {n} ticks in {reqs} requests, {time.time() - t:.0f}s for one hour"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7497)
    ap.add_argument("--client-id", type=int, default=31)
    args = ap.parse_args()

    ib = IB()
    ib.connect(args.host, args.port, clientId=args.client_id, timeout=15)
    front = ib.qualifyContracts(ContFuture("NQ", exchange="CME"))[0]
    fut = Future(conId=front.conId)
    ib.qualifyContracts(fut)
    exp = datetime.strptime(front.lastTradeDateOrContractMonth[:8], "%Y%m%d")
    prev_month = (exp.replace(day=1) - timedelta(days=80)).strftime("%Y%m")
    prev = Future("NQ", prev_month, "CME", includeExpired=True)
    contracts = [("front " + front.localSymbol, fut)]
    try:
        ib.qualifyContracts(prev)
        contracts.append(("expired " + prev.localSymbol, prev))
    except Exception as e:  # noqa: BLE001
        print(f"expired contract {prev_month}: not resolvable ({e})")

    now = datetime.now(ET)
    for label, c in contracts:
        print(f"\n== {label} ==")
        for d in DAYS_BACK:
            day = now - timedelta(days=d)
            if day.weekday() >= 5:  # land on a weekday
                day -= timedelta(days=day.weekday() - 4)
            for what in ("TRADES", "BID_ASK"):
                print(f"{d:4d}d back {day:%Y-%m-%d} {what:8s} {probe(ib, c, day, what)}")
                ib.sleep(1)

    day = now - timedelta(days=1)
    if day.weekday() >= 5:
        day -= timedelta(days=day.weekday() - 4)
    print("\n== speed, front contract ==")
    for what in ("TRADES", "BID_ASK"):
        print(timed_hour(ib, fut, day, what))
    ib.disconnect()


if __name__ == "__main__":
    main()
