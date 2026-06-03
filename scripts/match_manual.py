"""Match manual entries against scanner signals to measure detection coverage.

For each manual entry, find the best SAME-SIDE signal and report which signal
price level (trigger / setup close / setup high / setup low / fill / breakout)
the user's entry price corresponds to, plus the time offset. Classifies:
  HIT        - same-side signal within time+price tolerance
  WRONG_SIDE - a signal exists nearby but only opposite side
  NO_SIGNAL  - no signal of either side within the time window
"""
from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars, scan, Signal
from scripts.manual_trades import load_manual_entries, ManualEntry


def price_candidates(sig: Signal) -> dict[str, float]:
    cands = {
        "trigger": sig.trigger,
        "setup_c": sig.setup_c,
        "setup_h": sig.setup_h,
        "setup_l": sig.setup_l,
    }
    if sig.breakout_price is not None:
        cands["breakout"] = sig.breakout_price
    if sig.fill_price is not None:
        cands["fill"] = sig.fill_price
    return cands


def time_candidates(sig: Signal) -> dict[str, object]:
    t = {"setup": sig.setup_dt}
    if sig.breakout_dt:
        t["breakout"] = sig.breakout_dt
    if sig.fill_dt:
        t["fill"] = sig.fill_dt
    return t


def best_match(entry: ManualEntry, signals: list[Signal],
               time_win_min: int, price_tol: float):
    """Return (status, detail). Searches same-side signals first."""
    same_side = [s for s in signals if s.side == entry.side]
    opp_side = [s for s in signals if s.side != entry.side]

    def search(pool):
        best = None
        for s in pool:
            # nearest time candidate
            tcs = time_candidates(s)
            tmin = min(tcs.items(), key=lambda kv: abs((kv[1] - entry.dt).total_seconds()))
            dt_off = (tmin[1] - entry.dt).total_seconds() / 60.0
            if abs(dt_off) > time_win_min:
                continue
            # nearest price candidate
            pcs = price_candidates(s)
            pmin = min(pcs.items(), key=lambda kv: abs(kv[1] - entry.price))
            dp = pmin[1] - entry.price
            score = abs(dt_off) * 1.0 + abs(dp) * 2.0   # weight price a bit
            if best is None or score < best["score"]:
                best = {"sig": s, "dt_off": dt_off, "t_kind": tmin[0],
                        "dp": dp, "p_kind": pmin[0], "p_val": pmin[1], "score": score}
        return best

    bm = search(same_side)
    if bm is not None and abs(bm["dp"]) <= price_tol:
        return "HIT", bm
    # same-side exists in time window but price off
    if bm is not None:
        return "SAME_SIDE_PRICE_OFF", bm
    bo = search(opp_side)
    if bo is not None and abs(bo["dp"]) <= price_tol:
        return "WRONG_SIDE", bo
    return "NO_SIGNAL", None


def run(data: str, batch: str, n: int, breakout: str, max_age: int,
        close_pen: bool, direction: str, time_win: int, price_tol: float,
        verbose: bool = True):
    bars = load_bars(data)
    signals = scan(bars, n=n, breakout_source=breakout, max_age_bars=max_age,
                   close_penetration=close_pen, direction=direction)
    entries = [e for e in load_manual_entries() if e.batch == batch]

    counts = {"HIT": 0, "SAME_SIDE_PRICE_OFF": 0, "WRONG_SIDE": 0, "NO_SIGNAL": 0}
    rows = []
    for e in entries:
        status, bm = best_match(e, signals, time_win, price_tol)
        counts[status] += 1
        rows.append((e, status, bm))

    if verbose:
        print(f"\nconfig: n={n} breakout={breakout} max_age={max_age} "
              f"close_pen={close_pen} dir={direction} | "
              f"time_win=±{time_win}m price_tol=±{price_tol}")
        print(f"{'entry time':>17} {'side':>5} {'price':>10} | {'status':>18} | detail")
        print("-" * 100)
        for e, status, bm in rows:
            if bm:
                d = (f"{bm['sig'].side} setup@{bm['sig'].setup_dt.strftime('%H:%M')} "
                     f"{bm['t_kind']}Δ{bm['dt_off']:+.0f}m  "
                     f"{bm['p_kind']}={bm['p_val']:.2f}(Δ{bm['dp']:+.2f})")
            else:
                d = "—"
            print(f"{e.dt.strftime('%m-%d %H:%M'):>17} {e.side:>5} {e.price:>10.2f} | "
                  f"{status:>18} | {d}")
        tot = len(entries)
        hit = counts["HIT"]
        print(f"\n  HIT {hit}/{tot} ({hit/tot*100:.0f}%) | "
              f"same-side-price-off {counts['SAME_SIDE_PRICE_OFF']} | "
              f"wrong-side {counts['WRONG_SIDE']} | no-signal {counts['NO_SIGNAL']}")
    return counts, rows, len(entries)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--batch", default="may")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--breakout", default="BOTH")
    ap.add_argument("--max-age", type=int, default=10)
    ap.add_argument("--no-close-pen", action="store_true")
    ap.add_argument("--direction", default="momentum")
    ap.add_argument("--time-win", type=int, default=10)
    ap.add_argument("--price-tol", type=float, default=15.0)
    args = ap.parse_args()
    run(args.data, args.batch, args.n, args.breakout, args.max_age,
        not args.no_close_pen, args.direction, args.time_win, args.price_tol)


if __name__ == "__main__":
    main()
