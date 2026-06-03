"""Reverse-engineer the most faithful parameter config: which (N, breakout,
max_age, close_pen) maximizes TIGHT-tolerance coverage of the user's manual
entries? Tight tolerance = ±2.0 price, ±5 min (where real-vs-placebo gap peaks).
"""
from __future__ import annotations

import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars, scan
from scripts.manual_trades import load_manual_entries
from scripts.match_manual import best_match

DATA = "data/NQ_1m_may.csv"
BATCH = "may"
PRICE_TOL = 2.0
TIME_WIN = 5


def main() -> None:
    bars = load_bars(DATA)
    entries = [e for e in load_manual_entries() if e.batch == BATCH]
    results = []
    for n, breakout, max_age, close_pen, direction in product(
        [1, 2, 3, 4, 5],
        ["BOTH", "CLOSE", "OPEN"],
        [10, 20, 0],
        [True, False],
        ["momentum", "reversion"],
    ):
        sigs = scan(bars, n=n, breakout_source=breakout, max_age_bars=max_age,
                    close_penetration=close_pen, direction=direction)
        hits = sum(1 for e in entries if best_match(e, sigs, TIME_WIN, PRICE_TOL)[0] == "HIT")
        results.append((hits, len(sigs), n, breakout, max_age, close_pen, direction))

    # Rank by hits (desc), then by FEWER signals (more selective = better fit)
    results.sort(key=lambda r: (-r[0], r[1]))
    print(f"=== Config sweep, May batch, tol ±{PRICE_TOL}/±{TIME_WIN}m "
          f"({len(entries)} entries) — top 25 by coverage ===")
    print(f"{'HIT':>4} {'/24':>4} {'#sig':>5} | {'N':>2} {'breakout':>8} "
          f"{'max_age':>7} {'close_pen':>9} {'dir':>9}")
    print("-" * 70)
    for hits, nsig, n, bo, ma, cp, d in results[:25]:
        print(f"{hits:>4} {'':>4} {nsig:>5} | {n:>2} {bo:>8} "
              f"{ma:>7} {str(cp):>9} {d:>9}")

    # momentum vs reversion head-to-head at N=1, BOTH, max_age=10, close_pen on
    print("\n=== momentum vs reversion (N=1 BOTH age10 closePen) ===")
    for d in ("momentum", "reversion"):
        sigs = scan(bars, n=1, breakout_source="BOTH", max_age_bars=10,
                    close_penetration=True, direction=d)
        hits = sum(1 for e in entries if best_match(e, sigs, TIME_WIN, PRICE_TOL)[0] == "HIT")
        print(f"  {d:>9}: {hits}/{len(entries)} HIT, {len(sigs)} signals")


if __name__ == "__main__":
    main()
