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
from src import perf

TICK = 0.25
RTH_START = time(9, 30)
RTH_END = time(16, 0)
SESSION_GAP_MIN = 90
MAX_HOLD_BARS = 480


SESSION_MODE = "overnight"   # overnight | rth | all


def outside_rth(dt) -> bool:
    """Session membership predicate (name kept for backward compat).
    overnight: trade only outside 09:30-16:00 ET (original behavior)
    rth:       trade only inside  09:30-16:00 ET
    all:       trade the full 23h session"""
    t = dt.time()
    in_rth = RTH_START <= t < RTH_END
    if SESSION_MODE == "overnight":
        return not in_rth
    if SESSION_MODE == "rth":
        return in_rth
    return True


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


def compute_atr(bars, period: int = 14) -> list[float]:
    """Wilder-smoothed ATR per bar (uses prior close; index-aligned with bars)."""
    atr = [0.0] * len(bars)
    prev_close = bars[0].c
    smoothed = bars[0].h - bars[0].l
    for i in range(1, len(bars)):
        b = bars[i]
        tr = max(b.h - b.l, abs(b.h - prev_close), abs(b.l - prev_close))
        smoothed = (smoothed * (period - 1) + tr) / period
        atr[i] = smoothed
        prev_close = b.c
    return atr


def gen_fills(bars, *, min_successive: int = 1, min_r_pts: float = 0.0,
              max_r_pts: float = 0.0, min_r_atr: float = 0.0,
              atr: list[float] | None = None, tick: float = TICK,
              stop_mode: str = "extreme", same_side_replace: bool = False):
    """Single-track state machine -> list of fill events.

    Thin wrapper over the SHARED src.state_machine.SweepStateMachine (the same
    class the live paper bot drives), so backtest and live cannot drift.

    stop_mode: "extreme" (validated default) | "swing" (trader's swing-pivot stop).
    """
    from src.state_machine import SweepStateMachine

    if min_r_atr > 0 and atr is None:
        atr = compute_atr(bars)
    idx_cell = {"i": 0}
    extra = None
    if min_r_atr > 0:
        def extra(st, bar):
            return st["r"] >= min_r_atr * atr[idx_cell["i"]]
    sm = SweepStateMachine(tick=tick, min_successive=min_successive,
                           min_r_pts=min_r_pts, max_r_pts=max_r_pts,
                           extra_arm_filter=extra, stop_mode=stop_mode,
                           same_side_replace=same_side_replace)
    fills = []
    for i, bar in enumerate(bars):
        idx_cell["i"] = i
        for ev in sm.on_bar(bar, in_session=outside_rth(bar.dt)):
            if ev["type"] == "touch":
                fills.append({"fill_idx": i, "dt": bar.dt, "side": ev["side"],
                              "entry": ev["line"], "stop": ev["stop"],
                              "tp": ev["tp"], "r": ev["r"],
                              "setup_dt": ev["setup_dt"],
                              "breakout_dt": ev["breakout_dt"]})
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


def report(trades, label, fr=None):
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
    # profit % + friction (commission/slippage) adjustment — gross and net
    norm = [{"rr": t["res"]["rr"], "r": t["f"]["r"], "side": t["f"]["side"],
             "outcome": t["res"]["outcome"]} for t in trades]
    print(perf.format_summary(perf.summarize(norm, **(fr or {}))))


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", nargs="?", default="data/NQ_1m_3mo.csv")
    ap.add_argument("--stop-mode", choices=("extreme", "swing"), default="extreme",
                    help="extreme = move-extreme ±1tick (validated); "
                         "swing = trader's closest swing high/low ±1tick")
    ap.add_argument("--same-side-replace", action="store_true",
                    help="an opposite-side sweep does NOT replace a setup (trader rule)")
    ap.add_argument("--commission", type=float, default=perf.DEFAULTS["commission_rt"],
                    help="$ per round-trip (default MNQ ~1.04)")
    ap.add_argument("--slippage-ticks", type=float, default=perf.DEFAULTS["slippage_ticks"])
    ap.add_argument("--risk-pct", type=float, default=perf.DEFAULTS["risk_pct"],
                    help="%% of account risked per trade for profit-%% (default 0.5)")
    ap.add_argument("--point-value", type=float, default=perf.DEFAULTS["point_value"],
                    help="$/point: 2=MNQ (default), 20=NQ")
    args = ap.parse_args()
    fr = dict(point_value=args.point_value, commission_rt=args.commission,
              slippage_ticks=args.slippage_ticks, risk_pct=args.risk_pct)
    bars = load_bars(args.data)
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}  "
          f"[stop_mode={args.stop_mode} same_side_replace={args.same_side_replace}]")
    fills = gen_fills(bars, stop_mode=args.stop_mode,
                      same_side_replace=args.same_side_replace)
    print(f"{len(fills)} fills under trader-confirmed rules "
          f"(reversion, CLOSE breakout, touch entry, replace-on-new-sweep)")

    # A) per-fill independent
    trades_a = [{"f": f, "res": walk(bars, f)} for f in fills]
    report(trades_a, "A) PER-FILL INDEPENDENT (statistical edge)", fr)

    # B) single-position
    trades_b = []
    busy_until = -1
    for f in fills:
        if f["fill_idx"] <= busy_until:
            continue
        res = walk(bars, f)
        trades_b.append({"f": f, "res": res})
        busy_until = res["exit_idx"]
    report(trades_b, "B) SINGLE-POSITION (deployable bot)", fr)


if __name__ == "__main__":
    main()
