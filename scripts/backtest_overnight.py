"""Overnight-only backtest of the TRADER-CONFIRMED rules (reversion, single-track).

The trader's rules (confirmed in conversation, 2026-06-03):
  1. Sweep: candle CLOSES below the previous candle's low -> LONG setup;
     closes above the previous high -> SHORT setup. Never the opposite.
  2. Setup line = the sweep candle's HIGH (long) / LOW (short).
  3. Breakout: ONLY a candle CLOSE through the line (long: close > line).
  4. After breakout, wait for price to TOUCH the line again -> enter at the line.
  5. A newer sweep before entry REPLACES the setup (incl. cancelling a pending entry).

Not specified by the trader (our spec defaults, flagged as assumptions):
  - Stop: structural extreme over [setup..breakout] (min low for long) - 1 tick.
  - Target: 1R (CSV title "1R Candle").
  - Session: overnight only (all 77 manual trades are 18:30-09:30 ET);
    state cleared and positions flattened at the 09:30 NY open & session gaps.

Two execution models:
  A) per-fill independent (statistical edge; overlapping positions allowed —
     matches how the trader actually fires rapid sequential entries)
  B) single-position (deployable single-contract bot)
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars

TICK = 0.25
RTH_START = time(9, 30)
RTH_END = time(16, 0)
SESSION_GAP_MIN = 90
MAX_HOLD_BARS = 480


def outside_rth(dt) -> bool:
    t = dt.time()
    return not (RTH_START <= t < RTH_END)


def session_bucket(dt) -> str:
    h = dt.hour
    if 16 <= h < 20:
        return "16-20 postNY"
    if h >= 20:
        return "20-00 Asia"
    if h < 2:
        return "00-02 late"
    if h < 8:
        return "02-08 London"
    return "08-09:30 preNY"


def sweep_of(prev, cur):
    """Trader rule 1+2: close below prev low -> LONG; close above prev high -> SHORT."""
    if cur.c < prev.l:
        return "long"
    if cur.c > prev.h:
        return "short"
    return None


def gen_fills(bars):
    """Single-track state machine -> list of fill events.

    state: None | ("SETUP", st) | ("PENDING", st)
    st = {side, line, ext (running structural extreme), setup_dt, breakout_dt}
    Eval order per bar (matches engine spec §2): touch-fill -> breakout -> new sweep.
    """
    fills = []
    state = None
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        # session boundaries reset everything
        if (cur.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN) or not outside_rth(cur.dt):
            state = None
            continue

        consumed = False  # bar used by a breakout (engine: breakout bar returns early)

        # 1) PENDING: check touch-fill
        if state and state[0] == "PENDING":
            st = state[1]
            touched = (cur.l <= st["line"]) if st["side"] == "long" else (cur.h >= st["line"])
            if touched:
                if st["side"] == "long":
                    stop = st["ext"] - TICK
                    r = st["line"] - stop
                    tp = st["line"] + r
                else:
                    stop = st["ext"] + TICK
                    r = stop - st["line"]
                    tp = st["line"] - r
                if r > 0:
                    fills.append({"fill_idx": i, "dt": cur.dt, "side": st["side"],
                                  "entry": st["line"], "stop": stop, "tp": tp, "r": r,
                                  "setup_dt": st["setup_dt"], "breakout_dt": st["breakout_dt"]})
                state = None  # consumed; same bar may still install a new setup below

        # 2) SETUP: check breakout (CLOSE through the line only)
        if state and state[0] == "SETUP":
            st = state[1]
            # track structural extreme across setup..current (incl. breakout bar)
            if st["side"] == "long":
                st["ext"] = min(st["ext"], cur.l)
            else:
                st["ext"] = max(st["ext"], cur.h)
            broke = (cur.c > st["line"]) if st["side"] == "long" else (cur.c < st["line"])
            if broke:
                st["breakout_dt"] = cur.dt
                state = ("PENDING", st)
                consumed = True   # engine: breakout bar is not re-used for new setups

        # 3) new sweep -> install/replace (rule 6: replaces SETUP or PENDING alike)
        if not consumed:
            side = sweep_of(prev, cur)
            if side is not None:
                st = {"side": side, "line": cur.h if side == "long" else cur.l,
                      "ext": cur.l if side == "long" else cur.h,
                      "setup_dt": cur.dt, "breakout_dt": None}
                state = ("SETUP", st)

    return fills


def walk(bars, f):
    """Walk a fill's bracket. Pessimistic same-bar (SL first). Flat at NY open,
    session gaps, or data end (marked-to-market in R)."""
    side, entry, stop, tp, r = f["side"], f["entry"], f["stop"], f["tp"], f["r"]
    for k in range(f["fill_idx"], min(f["fill_idx"] + MAX_HOLD_BARS, len(bars))):
        b = bars[k]
        if k > f["fill_idx"]:
            if (b.dt - bars[k - 1].dt) > timedelta(minutes=SESSION_GAP_MIN):
                px = bars[k - 1].c
                rr = ((px - entry) if side == "long" else (entry - px)) / r
                return {"outcome": "flatten", "rr": rr, "exit_idx": k - 1}
            if not outside_rth(b.dt):
                px = b.o
                rr = ((px - entry) if side == "long" else (entry - px)) / r
                return {"outcome": "flatten", "rr": rr, "exit_idx": k}
        sl_hit = (b.l <= stop) if side == "long" else (b.h >= stop)
        tp_hit = (b.h >= tp) if side == "long" else (b.l <= tp)
        if sl_hit:
            return {"outcome": "loss", "rr": -1.0, "exit_idx": k}
        if tp_hit:
            return {"outcome": "win", "rr": +1.0, "exit_idx": k}
    px = bars[min(f["fill_idx"] + MAX_HOLD_BARS, len(bars)) - 1].c
    rr = ((px - entry) if side == "long" else (entry - px)) / r
    return {"outcome": "flatten", "rr": rr, "exit_idx": min(f["fill_idx"] + MAX_HOLD_BARS, len(bars)) - 1}


def report(trades, label):
    if not trades:
        print(f"\n=== {label}: no trades ===")
        return
    w = sum(1 for t in trades if t["res"]["outcome"] == "win")
    l = sum(1 for t in trades if t["res"]["outcome"] == "loss")
    fl = sum(1 for t in trades if t["res"]["outcome"] == "flatten")
    net = sum(t["res"]["rr"] for t in trades)
    wr = w / (w + l) * 100 if (w + l) else 0
    rs = sorted(t["f"]["r"] for t in trades)
    print(f"\n=== {label} ===")
    print(f"  trades {len(trades)}  |  {w}W / {l}L / {fl}flat  |  win-rate {wr:.1f}%  |  "
          f"net {net:+.1f}R  |  avg {net/len(trades):+.3f}R/trade  |  median R {rs[len(rs)//2]:.2f}pt")
    by_m = defaultdict(list)
    for t in trades:
        by_m[t["f"]["dt"].strftime("%Y-%m")].append(t["res"]["rr"])
    print(f"  {'month':>9} | {'n':>5} | {'netR':>8} | {'avg':>7}")
    for m in sorted(by_m):
        v = by_m[m]
        print(f"  {m:>9} | {len(v):>5} | {sum(v):>+8.1f} | {sum(v)/len(v):>+7.3f}")
    by_s = defaultdict(list)
    for t in trades:
        by_s[session_bucket(t["f"]["dt"])].append(t["res"]["rr"])
    print(f"  {'session':>15} | {'n':>5} | {'netR':>8} | {'avg':>7}")
    for s in ["16-20 postNY", "20-00 Asia", "00-02 late", "02-08 London", "08-09:30 preNY"]:
        if s in by_s:
            v = by_s[s]
            print(f"  {s:>15} | {len(v):>5} | {sum(v):>+8.1f} | {sum(v)/len(v):>+7.3f}")
    by_d = defaultdict(list)
    for t in trades:
        by_d[t["f"]["side"]].append(t["res"]["rr"])
    for d, v in sorted(by_d.items()):
        print(f"  side {d:>5}: n={len(v)}, net {sum(v):+.1f}R, avg {sum(v)/len(v):+.3f}R")


def main() -> None:
    data = sys.argv[1] if len(sys.argv) > 1 else "data/NQ_1m_3mo.csv"
    bars = load_bars(data)
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}")
    fills = gen_fills(bars)
    print(f"{len(fills)} fills under trader-confirmed rules "
          f"(reversion, CLOSE breakout, touch entry, replace-on-new-sweep)")

    # A) per-fill independent
    trades_a = [{"f": f, "res": walk(bars, f)} for f in fills]
    report(trades_a, "A) PER-FILL INDEPENDENT (statistical edge)")

    # B) single-position
    trades_b = []
    busy_until = -1
    for f in fills:
        if f["fill_idx"] <= busy_until:
            continue
        res = walk(bars, f)
        trades_b.append({"f": f, "res": res})
        busy_until = res["exit_idx"]
    report(trades_b, "B) SINGLE-POSITION (deployable bot)")


if __name__ == "__main__":
    main()
