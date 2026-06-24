"""Walk the tree of MISSED opportunities.

For any 1m bars CSV (a historical file OR a saved live session — see
scripts/paper_sim.py's per-session bars CSV), replay the SHARED state machine
and, for every pending we did NOT actually take, simulate what it WOULD have
done. Reuses backtest_overnight.walk() so the counterfactual fills are scored
exactly like real backtest trades (pessimistic same-bar SL-first, 1R bracket).

Two classes of misses (single-position = model B, the deployable bot):

  REPLACED   a pending entry cancelled by a NEWER sweep before it was touched
             ("replace-until-filled", the trader's chosen rule). Counterfactual:
             keep it, ignore the newer sweep, wait up to MAX_HOLD_BARS for a
             touch (or session reset), then walk the bracket. Answers: "how many
             of the sweeps we replaced would have won if we'd stuck with them?"

  BUSY-SKIP  a pending that WAS touched (i.e. would have filled) while we were
             already holding a position, so single-position rules dropped it.
             Counterfactual: take it as an independent trade. Answers: "how much
             edge does the one-position-at-a-time constraint cost?"

Also: win-rate by R-bucket for the trades we DO take (informs a max-R cap), and
a max_r_pts cap sweep (rejecting wide-R arms — does it help net R?).

Usage:
  python scripts/analyze_missed.py [data/NQ_1m_9mo.csv] [min_r_pts] [max_r_pts]
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import (walk, gen_fills, outside_rth,
                                        SESSION_GAP_MIN, MAX_HOLD_BARS)
from src.state_machine import SweepStateMachine
from src.sim_engine import PaperSimEngine

R_BUCKETS = [(0, 12), (12, 16), (16, 24), (24, 32), (32, 48), (48, 1e9)]
CAP_GRID = [0, 48, 40, 32, 24, 20, 16, 12]      # absolute cap (pts); 0 = none
VOL_MULT_GRID = [0, 3.0, 2.5, 2.0, 1.75, 1.5, 1.25, 1.0]   # R > mult*vol24; 0 = none


def _find_touch(bars, start_idx, side, line):
    """From the bar AFTER breakout, scan forward for the first touch of `line`,
    honouring session boundary/gap, capped at MAX_HOLD_BARS. Returns idx or None.
    (Long entries sit below the post-breakout price, shorts above — so price must
    retrace to the line to fill, exactly as in live trading.)"""
    for j in range(start_idx, min(start_idx + MAX_HOLD_BARS, len(bars))):
        b = bars[j]
        if j > start_idx and (b.dt - bars[j - 1].dt) > timedelta(minutes=SESSION_GAP_MIN):
            return None
        if not outside_rth(b.dt):
            return None
        touched = (b.l <= line) if side == "long" else (b.h >= line)
        if touched:
            return j
    return None


def analyze(bars, *, min_r_pts=0.0, max_r_pts=0.0):
    """Single SM pass. Returns (taken, busy_skipped, replaced) trade lists.
    `taken` reproduces backtest_overnight model B exactly."""
    sm = SweepStateMachine(min_successive=1, min_r_pts=min_r_pts, max_r_pts=max_r_pts)
    taken, busy_skipped, replaced = [], [], []
    busy_until = -1
    pending = None
    for i, bar in enumerate(bars):
        for ev in sm.on_bar(bar, in_session=outside_rth(bar.dt)):
            t = ev["type"]
            if t == "armed":
                pending = {"side": ev["side"], "line": ev["line"], "stop": ev["stop"],
                           "tp": ev["tp"], "r": ev["r"], "breakout_idx": i}
            elif t == "touch":
                f = {"side": ev["side"], "entry": ev["line"], "stop": ev["stop"],
                     "tp": ev["tp"], "r": ev["r"], "fill_idx": i, "dt": bar.dt}
                res = walk(bars, f)
                if i > busy_until:                       # flat -> we take it (model B)
                    taken.append({"f": f, "res": res})
                    busy_until = res["exit_idx"]
                else:                                    # in a position -> dropped
                    busy_skipped.append({"f": f, "res": res})
                pending = None
            elif t == "pending_replaced":
                if pending is not None:                  # counterfactually keep it
                    j = _find_touch(bars, pending["breakout_idx"] + 1,
                                    pending["side"], pending["line"])
                    if j is None:
                        replaced.append({"f": pending, "res": {"outcome": "no_touch",
                                                               "rr": 0.0}, "touched": False})
                    else:
                        f = {"side": pending["side"], "entry": pending["line"],
                             "stop": pending["stop"], "tp": pending["tp"],
                             "r": pending["r"], "fill_idx": j, "dt": bars[j].dt}
                        replaced.append({"f": f, "res": walk(bars, f), "touched": True})
                pending = None
            elif t == "reset":
                pending = None
    return taken, busy_skipped, replaced


def _stats(trades):
    w = sum(1 for t in trades if t["res"]["outcome"] == "win")
    l = sum(1 for t in trades if t["res"]["outcome"] == "loss")
    fl = sum(1 for t in trades if t["res"]["outcome"] == "flatten")
    net = sum(t["res"]["rr"] for t in trades)
    wr = w / (w + l) * 100 if (w + l) else 0.0
    return len(trades), w, l, fl, wr, net


def _line(label, trades):
    n, w, l, fl, wr, net = _stats(trades)
    print(f"  {label:<26} n={n:>5} | {w}W/{l}L/{fl}flat | WR {wr:4.1f}% | net {net:+8.1f}R")


def r_buckets(trades, label):
    print(f"\n  R-bucket win-rate — {label}:")
    print(f"    {'R range':>10} | {'n':>5} | {'WR':>6} | {'netR':>8} | {'avg':>7}")
    by = defaultdict(list)
    for t in trades:
        r = t["f"]["r"]
        for lo, hi in R_BUCKETS:
            if lo <= r < hi:
                by[(lo, hi)].append(t)
                break
    for lo, hi in R_BUCKETS:
        ts = by.get((lo, hi), [])
        if not ts:
            continue
        n, w, l, fl, wr, net = _stats(ts)
        rng = f"{lo:.0f}-{hi:.0f}" if hi < 1e9 else f"{lo:.0f}+"
        print(f"    {rng:>10} | {n:>5} | {wr:5.1f}% | {net:>+8.1f} | {net/n:>+7.3f}")


def cap_sweep(bars, *, min_r_pts):
    """Run the full model-B backtest at several max_r_pts caps (reusing gen_fills,
    which now honours max_r_pts) and report. Shows whether capping wide-R arms
    helps net R / win-rate."""
    print(f"\n=== max_r_pts CAP SWEEP (model B, single-position, floor={min_r_pts}) ===")
    print(f"  {'cap':>6} | {'trades':>6} | {'WR':>6} | {'netR':>8} | {'avg':>7}")
    for cap in CAP_GRID:
        fills = gen_fills(bars, min_r_pts=min_r_pts, max_r_pts=cap)
        trades, busy = [], -1
        for f in fills:
            if f["fill_idx"] <= busy:
                continue
            res = walk(bars, f)
            trades.append({"f": f, "res": res})
            busy = res["exit_idx"]
        n, w, l, fl, wr, net = _stats(trades)
        tag = "none" if cap == 0 else f"{cap:.0f}"
        print(f"  {tag:>6} | {n:>6} | {wr:5.1f}% | {net:>+8.1f} | {net/n if n else 0:>+7.3f}")


def vol_cap_sweep(bars, *, min_r_pts):
    """Vol-RELATIVE cap sweep via the engine (which carries vol24 and reproduces
    model B). Rejects arms with R > mult * vol24 — adapts the ceiling to the
    regime, unlike the absolute cap above."""
    print(f"\n=== max_r_vol_mult VOL-RELATIVE CAP SWEEP (engine, single-position, "
          f"floor={min_r_pts}) ===")
    print(f"  reject arms with R > mult * vol24 (mean 1m TR, ~24h)")
    print(f"  {'mult':>6} | {'trades':>6} | {'WR':>6} | {'netR':>8} | {'avg':>7}")
    for mult in VOL_MULT_GRID:
        eng = PaperSimEngine(in_session=outside_rth, min_r_pts=min_r_pts,
                             max_r_vol_mult=mult)
        for b in bars:
            eng.on_bar(b)
        eng.finalize()
        n = len(eng.trades)
        wr = eng.n_win / (eng.n_win + eng.n_loss) * 100 if (eng.n_win + eng.n_loss) else 0
        tag = "none" if mult == 0 else f"{mult:.2f}"
        print(f"  {tag:>6} | {n:>6} | {wr:5.1f}% | {eng.realized_r:>+8.1f} | "
              f"{eng.realized_r/n if n else 0:>+7.3f}")


def main():
    data = sys.argv[1] if len(sys.argv) > 1 else "data/NQ_1m_9mo.csv"
    min_r = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
    max_r = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    session = sys.argv[4] if len(sys.argv) > 4 else "overnight"   # overnight|rth|all
    import scripts.backtest_overnight as _bo
    _bo.SESSION_MODE = session     # outside_rth reads this at call time
    bars = load_bars(data)
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}  "
          f"(floor={min_r}, cap={max_r or 'none'}, session={session})")

    taken, busy_skipped, replaced = analyze(bars, min_r_pts=min_r, max_r_pts=max_r)

    print("\n=== TAKEN vs MISSED (single-position) ===")
    _line("TAKEN (model B)", taken)
    _line("BUSY-SKIPPED (touched)", busy_skipped)
    touched = [t for t in replaced if t["touched"]]
    no_touch = [t for t in replaced if not t["touched"]]
    _line("REPLACED that touched", touched)
    print(f"  REPLACED never touched     n={len(no_touch):>5}  (would never have filled)")

    print("\n  --- the question: replaced sweeps, if we'd kept them ---")
    n_repl = len(replaced)
    n_t, w, l, fl, wr, net = _stats(touched)
    print(f"  of {n_repl} replaced pendings, {n_t} would have been touched "
          f"({n_repl - n_t} never came back);")
    print(f"  of those {n_t}: {w} win / {l} loss -> WR {wr:.1f}%, net {net:+.1f}R "
          f"left on the table ({net/n_t if n_t else 0:+.3f}R/trade).")
    nb, wb, lb, flb, wrb, netb = _stats(busy_skipped)
    print(f"  busy-skipped (1-position constraint): {nb} trades, WR {wrb:.1f}%, "
          f"net {netb:+.1f}R foregone.")

    r_buckets(taken, "TAKEN trades")
    cap_sweep(bars, min_r_pts=min_r)
    vol_cap_sweep(bars, min_r_pts=min_r)


if __name__ == "__main__":
    main()
