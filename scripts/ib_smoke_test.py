"""IBKR paper-account connectivity smoke test.

Verifies the full pipe needed by the execution bot, step by step:
  1. socket connection to TWS/Gateway (paper)
  2. account summary (confirms paper account, buying power)
  3. contract resolution: front-month MNQ (Micro Nasdaq) via continuous future
  4. historical 1-min bars (the bot's signal input)
  5. live/delayed market data snapshot
  6. order round-trip: place a far-away limit order, confirm it's working,
     then cancel it (proves API is not read-only)

Usage:  python scripts/ib_smoke_test.py [port]
        port defaults to 7497 (TWS paper). IB Gateway paper = 4002.
"""
from __future__ import annotations

import sys

from ib_async import IB, ContFuture, LimitOrder, util

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7497
HOST = "127.0.0.1"
CLIENT_ID = 7


def step(n, msg):
    print(f"\n[{n}/6] {msg}")


def main() -> None:
    ib = IB()

    step(1, f"Connecting to {HOST}:{PORT} (clientId={CLIENT_ID})...")
    try:
        ib.connect(HOST, PORT, clientId=CLIENT_ID, timeout=10)
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        print("  Fixes: TWS running? Logged into PAPER? File→Global Configuration→API→Settings:")
        print("         'Enable ActiveX and Socket Clients' checked, port matches "
              f"({PORT}), 127.0.0.1 trusted.")
        sys.exit(1)
    print(f"  ✓ connected  (server version {ib.client.serverVersion()})")

    step(2, "Account summary...")
    acct = ib.managedAccounts()[0]
    summary = {r.tag: r.value for r in ib.accountSummary(acct)
               if r.tag in ("AccountType", "NetLiquidation", "BuyingPower",
                            "AvailableFunds", "Cushion")}
    is_paper = acct.startswith("D")
    print(f"  account: {acct}  {'(PAPER ✓)' if is_paper else '(⚠ NOT a paper account!)'}")
    for k, v in summary.items():
        print(f"    {k}: {v}")
    if not is_paper:
        print("  ✗ Aborting — this is not a paper account. Log TWS into Paper mode.")
        ib.disconnect()
        sys.exit(1)

    step(3, "Resolving front-month MNQ (Micro E-mini Nasdaq-100)...")
    cont = ContFuture("MNQ", exchange="CME")
    ib.qualifyContracts(cont)
    front = cont
    print(f"  ✓ {front.localSymbol}  conId={front.conId}  "
          f"expiry={front.lastTradeDateOrContractMonth}  exch={front.exchange}")

    step(4, "Pulling 30 minutes of 1-min bars (the bot's signal input)...")
    bars = ib.reqHistoricalData(
        front, endDateTime="", durationStr="1800 S",
        barSizeSetting="1 min", whatToShow="TRADES", useRTH=False,
    )
    if bars:
        b = bars[-1]
        print(f"  ✓ {len(bars)} bars; latest {b.date}  "
              f"O={b.open} H={b.high} L={b.low} C={b.close} V={b.volume}")
    else:
        print("  ⚠ no bars returned (often a market-data permission issue; see step 5)")

    step(5, "Market data snapshot (live if subscribed, else delayed)...")
    ib.reqMarketDataType(3)          # allow delayed fallback
    tkr = ib.reqMktData(front, "", False, False)
    ib.sleep(3)
    kind = {1: "LIVE", 2: "FROZEN", 3: "DELAYED", 4: "DELAYED-FROZEN"}.get(
        tkr.marketDataType, "?")
    last = tkr.last if tkr.last == tkr.last else tkr.close   # NaN-safe
    print(f"  ✓ type={kind}  last/close={last}  bid={tkr.bid}  ask={tkr.ask}")
    if kind != "LIVE":
        print("    note: bot needs the CME Real-Time (NP,L1) subscription before live use;")
        print("    delayed is fine for adapter development.")
    ref_price = last if last and last == last else None
    ib.cancelMktData(front)

    step(6, "Order round-trip: far-away limit BUY, then cancel (write-access check)...")
    if ref_price is None:
        bars and (ref_price := bars[-1].close)
    if ref_price is None:
        print("  ⚠ no reference price available — skipping order test")
    else:
        lmt_px = round((ref_price * 0.80) / 0.25) * 0.25     # 20% below market, tick-rounded
        order = LimitOrder("BUY", 1, lmt_px, tif="DAY",
                           orderRef="smoke-test")
        trade = ib.placeOrder(front, order)
        ib.sleep(2)
        status = trade.orderStatus.status
        print(f"  order placed: BUY 1 {front.localSymbol} LMT {lmt_px} -> status={status}")
        if status in ("Submitted", "PreSubmitted", "PendingSubmit"):
            print("  ✓ order accepted by paper broker — API has write access")
        elif status == "Inactive":
            print("  ⚠ order Inactive — check messages in TWS (possibly outside trading hours rules)")
        else:
            print(f"  ⚠ unexpected status: {status} — if rejected, check 'Read-Only API' is UNCHECKED")
        ib.cancelOrder(order)
        ib.sleep(1.5)
        print(f"  cancel sent -> final status={trade.orderStatus.status}")

    ib.disconnect()
    print("\n=== SMOKE TEST COMPLETE ===")


if __name__ == "__main__":
    main()
