"""Decisively resolve momentum vs reversion — direction-AGNOSTIC-free test.

Entry-price proximity cannot distinguish momentum from reversion (the sweep
candle's price levels are the same regardless of which way you trade). The clean
test: for each entry (with the user's KNOWN side), find the sweep candle the user
actually traded, classify its TYPE (down-sweep vs up-sweep), and check the user's
side against it:

    down-sweep + user SHORT -> MOMENTUM   (trade continuation down)
    down-sweep + user LONG  -> REVERSION  (fade the sweep, bounce up)
    up-sweep   + user LONG  -> MOMENTUM   (continuation up)
    up-sweep   + user SHORT -> REVERSION  (fade the up-move)

We anchor each entry to the nearest PRECEDING sweep candle whose CLOSE is closest
to the entry price (the sweep close was the best single proxy, 79%). Also try a
forward-P&L confirmation: after entry, does price continue past the sweep extreme
(momentum) or revert (reversion)?
"""
from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars, Bar
from scripts.manual_trades import load_manual_entries
from src.logic import Candle, detect_setup

_ap = argparse.ArgumentParser()
_ap.add_argument("--data", default="data/NQ_1m_may.csv")
_ap.add_argument("--batch", default="may")
_args = _ap.parse_args()
DATA = _args.data
BATCH = _args.batch
N = 1


def find_sweeps(bars: list[Bar]):
    """All N=1 sweep candles with type + levels + bar index."""
    out = []
    for i in range(N, len(bars)):
        cur = Candle(bars[i].o, bars[i].h, bars[i].l, bars[i].c)
        lb = [Candle(b.o, b.h, b.l, b.c) for b in bars[i - N:i]]
        side, _ = detect_setup(cur, lb)
        if side is None:
            continue
        sweep_type = "down" if side == "long" else "up"   # detect 'long' == down-sweep
        out.append({"i": i, "dt": bars[i].dt, "type": sweep_type,
                    "o": bars[i].o, "h": bars[i].h, "l": bars[i].l, "c": bars[i].c})
    return out


def classify(sweep_type: str, user_side: str) -> str:
    if sweep_type == "down":
        return "momentum" if user_side == "short" else "reversion"
    else:  # up-sweep
        return "momentum" if user_side == "long" else "reversion"


def main() -> None:
    bars = load_bars(DATA)
    sweeps = find_sweeps(bars)
    entries = [e for e in load_manual_entries() if e.batch == BATCH]
    # index bars by dt for forward-pnl lookups
    by_idx = bars

    print(f"{len(sweeps)} sweep candles found. Resolving direction for {len(entries)} entries.\n")
    print(f"{'entry':>15} {'side':>5} {'price':>9} | {'anchor sweep':>22} {'type':>5} "
          f"{'|cΔ|':>5} | {'verdict':>10} | {'fwd 15m':>9}")
    print("-" * 100)
    tally = {"momentum": 0, "reversion": 0, "ambiguous": 0}
    pnl_tally = {"continued": 0, "reverted": 0, "flat": 0}
    for e in entries:
        # nearest preceding sweep (setup dt <= entry + 2min) minimising |sweep.close - entry.price|
        cands = [s for s in sweeps if s["dt"] <= e.dt + timedelta(minutes=2)
                 and s["dt"] >= e.dt - timedelta(minutes=12)]
        if not cands:
            tally["ambiguous"] += 1
            print(f"{e.dt.strftime('%m-%d %H:%M'):>15} {e.side:>5} {e.price:>9.2f} | "
                  f"{'(no sweep nearby)':>22}")
            continue
        anchor = min(cands, key=lambda s: abs(s["c"] - e.price))
        cdelta = abs(anchor["c"] - e.price)
        verdict = classify(anchor["type"], e.side)
        tally[verdict] += 1

        # forward P&L: from the anchor sweep close, where is price 15 bars later
        fi = anchor["i"]
        fwd = ""
        if fi + 15 < len(by_idx):
            future = by_idx[fi + 15].c
            move = future - anchor["c"]
            # did price continue in the sweep direction?
            if anchor["type"] == "down":
                cont = move < 0
            else:
                cont = move > 0
            fwd = f"{move:+.1f}{'↓cont' if (anchor['type']=='down' and cont) else ('↑cont' if cont else 'revert')}"
            if abs(move) < 3:
                pnl_tally["flat"] += 1
            elif cont:
                pnl_tally["continued"] += 1
            else:
                pnl_tally["reverted"] += 1

        print(f"{e.dt.strftime('%m-%d %H:%M'):>15} {e.side:>5} {e.price:>9.2f} | "
              f"{anchor['dt'].strftime('%m-%d %H:%M'):>22} {anchor['type']:>5} "
              f"{cdelta:>5.2f} | {verdict:>10} | {fwd:>9}")

    print(f"\n=== DIRECTION VERDICT (sweep-type vs user side) ===")
    print(f"  momentum-consistent : {tally['momentum']}/{len(entries)}")
    print(f"  reversion-consistent: {tally['reversion']}/{len(entries)}")
    print(f"  ambiguous           : {tally['ambiguous']}/{len(entries)}")
    print(f"\n=== FORWARD P&L from anchor sweep close (15 bars / ~15min) ===")
    print(f"  price CONTINUED in sweep direction: {pnl_tally['continued']}")
    print(f"  price REVERTED against sweep       : {pnl_tally['reverted']}")
    print(f"  ~flat (<3pt)                       : {pnl_tally['flat']}")
    print(f"  (continuation supports MOMENTUM edge; reversion supports REVERSION edge)")


if __name__ == "__main__":
    main()
