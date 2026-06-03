"""Overnight-only backtest of the reverse-engineered momentum rule, "as is".

Rules (exactly what we reverse-engineered from the 77 manual trades):
  - Signal: N=1 sweep. Candle CLOSES below previous candle's low -> SHORT;
    closes above previous high -> LONG (fixed momentum rule).
  - Session: signal candle must close OUTSIDE NY RTH, i.e. in [16:00, 09:30).
  - Entry: limit at the sweep candle's CLOSE (retest entry), wait up to
    RETEST_BARS bars; no retest -> no trade.
  - Bracket: SL = sweep extreme +/- 1 tick; TP = 1R. Pessimistic same-bar (SL first).
  - Force-flat at the 09:30 ET bar open, and at session breaks (gap > 90 min).

Two execution models:
  A) per-signal independent (statistical edge; overlaps allowed)
  B) single-position (deployable bot; skip signals while a trade is open/pending)
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars

PAD = 0.25
RETEST_BARS = 10
RTH_START = time(9, 30)
RTH_END = time(16, 0)
SESSION_GAP_MIN = 90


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


def gen_signals(bars):
    """All momentum N=1 signals with sweep candle closing outside RTH."""
    out = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        # skip across session gaps (no cross-gap sweep comparison)
        if (cur.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN):
            continue
        if not outside_rth(cur.dt):
            continue
        if cur.c < prev.l:
            side = "short"
        elif cur.c > prev.h:
            side = "long"
        else:
            continue
        entry = cur.c
        sl = cur.h + PAD if side == "short" else cur.l - PAD
        r = abs(sl - entry)
        if r <= 0:
            continue
        tp = entry - r if side == "short" else entry + r
        out.append({"i": i, "dt": cur.dt, "side": side, "entry": entry,
                    "sl": sl, "tp": tp, "r": r})
    return out


def walk_trade(bars, sig):
    """Simulate one signal: retest fill, then bracket. Returns dict or None (no fill).
    R-result: +1 win, -1 loss, else marked-to-flatten price in R units."""
    i, side, entry, sl, tp, r = sig["i"], sig["side"], sig["entry"], sig["sl"], sig["tp"], sig["r"]
    # 1) wait for retest fill
    fill_idx = None
    for k in range(i + 1, min(i + 1 + RETEST_BARS, len(bars))):
        b = bars[k]
        if (b.dt - bars[k - 1].dt) > timedelta(minutes=SESSION_GAP_MIN):
            return None  # session ended before fill
        if not outside_rth(b.dt):
            return None  # NY opened before fill
        touched = (b.h >= entry) if side == "short" else (b.l <= entry)
        if touched:
            fill_idx = k
            break
    if fill_idx is None:
        return None

    # 2) bracket walk (incl. fill bar itself, pessimistic SL-first)
    for k in range(fill_idx, len(bars)):
        b = bars[k]
        if k > fill_idx and (b.dt - bars[k - 1].dt) > timedelta(minutes=SESSION_GAP_MIN):
            # session break: exit at previous close
            px = bars[k - 1].c
            rr = ((entry - px) if side == "short" else (px - entry)) / r
            return {"sig": sig, "fill_idx": fill_idx, "exit_idx": k - 1,
                    "outcome": "flatten", "rr": rr}
        if not outside_rth(b.dt):
            # NY open: exit at this bar's open
            px = b.o
            rr = ((entry - px) if side == "short" else (px - entry)) / r
            return {"sig": sig, "fill_idx": fill_idx, "exit_idx": k,
                    "outcome": "flatten", "rr": rr}
        sl_hit = (b.h >= sl) if side == "short" else (b.l <= sl)
        tp_hit = (b.l <= tp) if side == "short" else (b.h >= tp)
        if sl_hit:
            return {"sig": sig, "fill_idx": fill_idx, "exit_idx": k,
                    "outcome": "loss", "rr": -1.0}
        if tp_hit:
            return {"sig": sig, "fill_idx": fill_idx, "exit_idx": k,
                    "outcome": "win", "rr": +1.0}
    # data end
    px = bars[-1].c
    rr = ((entry - px) if side == "short" else (px - entry)) / r
    return {"sig": sig, "fill_idx": fill_idx, "exit_idx": len(bars) - 1,
            "outcome": "flatten", "rr": rr}


def report(trades, label):
    if not trades:
        print(f"\n=== {label}: no trades ===")
        return
    w = sum(1 for t in trades if t["outcome"] == "win")
    l = sum(1 for t in trades if t["outcome"] == "loss")
    f = sum(1 for t in trades if t["outcome"] == "flatten")
    net = sum(t["rr"] for t in trades)
    wr = w / (w + l) * 100 if (w + l) else 0
    rs = sorted(t["sig"]["r"] for t in trades)
    med_r = rs[len(rs) // 2]
    print(f"\n=== {label} ===")
    print(f"  trades {len(trades)}  |  {w}W / {l}L / {f}flat  |  "
          f"win-rate {wr:.1f}%  |  net {net:+.1f}R  |  avg {net/len(trades):+.3f}R/trade  "
          f"|  median R {med_r:.2f}pt")
    # by month
    by_m = defaultdict(list)
    for t in trades:
        by_m[t["sig"]["dt"].strftime("%Y-%m")].append(t["rr"])
    print(f"  {'month':>9} | {'n':>5} | {'netR':>8} | {'avg':>7}")
    for m in sorted(by_m):
        v = by_m[m]
        print(f"  {m:>9} | {len(v):>5} | {sum(v):>+8.1f} | {sum(v)/len(v):>+7.3f}")
    # by session bucket
    by_s = defaultdict(list)
    for t in trades:
        by_s[session_bucket(t["sig"]["dt"])].append(t["rr"])
    print(f"  {'session':>15} | {'n':>5} | {'netR':>8} | {'avg':>7}")
    for s in ["16-20 postNY", "20-00 Asia", "00-02 late", "02-08 London", "08-09:30 preNY"]:
        if s in by_s:
            v = by_s[s]
            print(f"  {s:>15} | {len(v):>5} | {sum(v):>+8.1f} | {sum(v)/len(v):>+7.3f}")
    # by side
    by_d = defaultdict(list)
    for t in trades:
        by_d[t["sig"]["side"]].append(t["rr"])
    for d, v in by_d.items():
        print(f"  side {d:>5}: n={len(v)}, net {sum(v):+.1f}R, avg {sum(v)/len(v):+.3f}R")


def main() -> None:
    data = sys.argv[1] if len(sys.argv) > 1 else "data/NQ_1m_3mo.csv"
    bars = load_bars(data)
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}")
    signals = gen_signals(bars)
    print(f"{len(signals)} overnight momentum signals")

    # A) per-signal independent
    trades_a = [t for t in (walk_trade(bars, s) for s in signals) if t]
    report(trades_a, "A) PER-SIGNAL INDEPENDENT (statistical edge)")

    # B) single-position
    trades_b = []
    busy_until = -1
    for s in signals:
        if s["i"] <= busy_until:
            continue
        t = walk_trade(bars, s)
        if t:
            trades_b.append(t)
            busy_until = t["exit_idx"]
        else:
            busy_until = max(busy_until, s["i"] + RETEST_BARS)  # pending window blocks
    report(trades_b, "B) SINGLE-POSITION (deployable bot)")


if __name__ == "__main__":
    main()
