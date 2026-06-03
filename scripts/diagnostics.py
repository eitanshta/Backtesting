"""Adversarial diagnostics for the manual-entry coverage claim.

1. tolerance grid  - HIT% as price_tol & time_win tighten (real entries)
2. placebo         - HIT% for RANDOM same-side pseudo-entries (false-positive baseline)
3. mechanic        - for each SINGLE price level, what % of entries match within tight tol
                     (reveals the consistent entry mechanic, if any)
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars, scan, Signal
from scripts.manual_trades import load_manual_entries
from scripts.match_manual import best_match, price_candidates, time_candidates


def get_signals(data, n=1, breakout="BOTH", max_age=10, close_pen=True, direction="momentum"):
    return scan(load_bars(data), n=n, breakout_source=breakout, max_age_bars=max_age,
                close_penetration=close_pen, direction=direction)


def tolerance_grid(data, batch):
    sigs = get_signals(data)
    entries = [e for e in load_manual_entries() if e.batch == batch]
    print("=== 1. TOLERANCE GRID (real entries, momentum N=1) — HIT% ===")
    hdr = "price_tol / time_win"
    print(f"{hdr:>20} | " + " ".join(f"{t:>4}m" for t in (1,2,3,5,10)))
    print("-" * 60)
    for ptol in (1.0, 2.0, 3.0, 5.0, 10.0, 15.0):
        cells = []
        for twin in (1,2,3,5,10):
            hits = sum(1 for e in entries if best_match(e, sigs, twin, ptol)[0] == "HIT")
            cells.append(f"{hits/len(entries)*100:>4.0f}%")
        print(f"{'±'+str(ptol):>20} | " + " ".join(f"{c:>5}" for c in cells))


def placebo_grid(data, batch, trials=400):
    """Random same-side pseudo-entries across the SAME tolerance grid, so we can
    compute the real-minus-placebo GAP cell by cell. A real edge shows a large
    positive gap, especially at tight tolerance."""
    sigs = get_signals(data)
    entries = [e for e in load_manual_entries() if e.batch == batch]
    bars = load_bars(data)
    t0, t1 = min(e.dt for e in entries), max(e.dt for e in entries)
    win_bars = [b for b in bars if t0 <= b.dt <= t1]
    from scripts.manual_trades import ManualEntry

    def lcg(seed):
        return (1103515245 * seed + 12345) % 2147483648

    # build placebo entries once (price drawn near bar close ±$8, the realistic
    # scale a discretionary entry would sit at — not the whole bar range)
    fakes = []
    seed = 7
    for _ in range(trials):
        seed = lcg(seed); b = win_bars[seed % len(win_bars)]
        seed = lcg(seed); side = "long" if seed % 2 == 0 else "short"
        seed = lcg(seed); price = b.c + (((seed % 1600) / 100.0) - 8.0)  # close ±$8
        fakes.append(ManualEntry(batch, "", b.dt, price, side, 1.0, "", ""))

    print(f"\n=== 2. PLACEBO GRID (random entries, {trials} trials) — HIT% and GAP vs real ===")
    print(f"{'price_tol/time':>16} | " + " ".join(f"{t:>10}m" for t in (1,2,3,5,10)))
    print("-" * 80)
    for ptol in (1.0, 2.0, 3.0, 5.0, 10.0, 15.0):
        cells = []
        for twin in (1,2,3,5,10):
            real = sum(1 for e in entries if best_match(e, sigs, twin, ptol)[0]=="HIT")/len(entries)*100
            plac = sum(1 for e in fakes if best_match(e, sigs, twin, ptol)[0]=="HIT")/len(fakes)*100
            cells.append(f"{real:>3.0f}/{plac:>3.0f}({real-plac:+.0f})")
        print(f"{'±'+str(ptol):>16} | " + " ".join(f"{c:>11}" for c in cells))
    print("  (cell = real% / placebo% (gap))")


def mechanic(data, batch, ptol=2.0, twin=8):
    """For each single price level, % of entries with a same-side signal whose
    THAT level is within ±ptol and time within ±twin. Reveals consistent mechanic."""
    sigs = get_signals(data)
    entries = [e for e in load_manual_entries() if e.batch == batch]
    print(f"\n=== 3. ENTRY MECHANIC (which single price level explains entries, "
          f"±{ptol} ±{twin}m) ===")
    levels = ["trigger", "setup_c", "setup_h", "setup_l", "breakout", "fill"]
    for lvl in levels:
        cnt = 0
        for e in entries:
            ok = False
            for s in sigs:
                if s.side != e.side:
                    continue
                pcs = price_candidates(s)
                if lvl not in pcs:
                    continue
                tcs = time_candidates(s)
                tmin = min(abs((tv - e.dt).total_seconds())/60 for tv in tcs.values())
                if tmin <= twin and abs(pcs[lvl] - e.price) <= ptol:
                    ok = True
                    break
            cnt += ok
        print(f"  {lvl:>10}: {cnt}/{len(entries)} ({cnt/len(entries)*100:>3.0f}%) entries match this level")


if __name__ == "__main__":
    data, batch = "data/NQ_1m_may.csv", "may"
    tolerance_grid(data, batch)
    placebo_grid(data, batch)
    mechanic(data, batch)
