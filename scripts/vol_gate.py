"""Volatility regime gate: calibrate on known windows, then test frozen on holdout.

Gate metric (strictly causal): vol24 = mean true range of the PRIOR 1440 one-minute
bars (~one trading day) at the fill bar. A fill is allowed only if vol24 >= T.

Usage:
  calibrate:  python scripts/vol_gate.py calibrate
              (pools Mar-May + Dec-Feb, prints adj-R by vol24 bucket -> choose T)
  test:       python scripts/vol_gate.py test <threshold> <data.csv> [more.csv...]
              (applies frozen config M=1 + 8pt floor + gate T to each file)
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import gen_fills, walk, compute_atr

COMM_PT = 0.20
SLIP_STOP_PT = 0.25
SLIP_FLAT_PT = 0.25
VOL_WIN = 1440          # ~24h of 1m bars
MIN_WARM = 300

FLOOR_PTS = 8.0         # frozen per-trade config: M=1, 8pt R floor


def compute_vol24(bars) -> list[float]:
    """Rolling mean TR over the prior VOL_WIN bars (causal: excludes current bar)."""
    n = len(bars)
    tr = [0.0] * n
    for i in range(1, n):
        b, p = bars[i], bars[i - 1]
        tr[i] = max(b.h - b.l, abs(b.h - p.c), abs(b.l - p.c))
    vol = [0.0] * n
    s = 0.0
    for i in range(1, n):
        s += tr[i]
        if i > VOL_WIN:
            s -= tr[i - VOL_WIN]
            vol[i] = s / VOL_WIN
        elif i >= MIN_WARM:
            vol[i] = s / i
        # else 0 -> treated as no-data (gate blocks)
    return vol


def trades_with_vol(path):
    bars = load_bars(path)
    vol = compute_vol24(bars)
    fills = gen_fills(bars, min_successive=1, min_r_pts=FLOOR_PTS)
    out = []
    busy = -1
    for f in fills:
        if f["fill_idx"] <= busy:
            continue
        res = walk(bars, f)
        busy = res["exit_idx"]
        fr = COMM_PT + (SLIP_STOP_PT if res["outcome"] == "loss"
                        else (SLIP_FLAT_PT if res["outcome"] == "flatten" else 0.0))
        out.append({"dt": f["dt"], "vol24": vol[f["fill_idx"]],
                    "adj": res["rr"] - fr / f["r"],
                    "win": res["outcome"] == "win", "loss": res["outcome"] == "loss"})
    return out


def calibrate():
    pool = []
    for path in ("data/NQ_1m_3mo.csv", "data/NQ_1m_dec_feb.csv"):
        t = trades_with_vol(path)
        print(f"{path}: {len(t)} trades, "
              f"vol24 range {min(x['vol24'] for x in t):.2f}-{max(x['vol24'] for x in t):.2f}pt")
        pool += t
    pool = [t for t in pool if t["vol24"] > 0]
    pool.sort(key=lambda t: t["vol24"])
    print(f"\npooled: {len(pool)} trades (both known windows, M=1 + 8pt floor)")

    print(f"\n--- adj R/trade by vol24 decile ---")
    print(f"{'decile':>7} | {'vol24 range':>15} | {'n':>5} | {'win%':>6} | {'adj/tr':>8} | {'netR':>7}")
    k = len(pool) // 10
    for d in range(10):
        seg = pool[d * k:(d + 1) * k if d < 9 else len(pool)]
        w = sum(t["win"] for t in seg); l = sum(t["loss"] for t in seg)
        net = sum(t["adj"] for t in seg)
        print(f"{d:>7} | {seg[0]['vol24']:>6.2f}-{seg[-1]['vol24']:>6.2f}pt | {len(seg):>5} | "
              f"{w/(w+l)*100 if w+l else 0:>5.1f}% | {net/len(seg):>+8.4f} | {net:>+7.1f}")

    print(f"\n--- cumulative-from-above (trade only if vol24 >= T) ---")
    print(f"{'T (pt)':>7} | {'n kept':>6} | {'win%':>6} | {'adj/tr':>8} | {'netR':>7}")
    for T in (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0):
        seg = [t for t in pool if t["vol24"] >= T]
        if not seg:
            continue
        w = sum(t["win"] for t in seg); l = sum(t["loss"] for t in seg)
        net = sum(t["adj"] for t in seg)
        print(f"{T:>7.1f} | {len(seg):>6} | {w/(w+l)*100 if w+l else 0:>5.1f}% | "
              f"{net/len(seg):>+8.4f} | {net:>+7.1f}")


def test(threshold: float, paths: list[str]):
    print(f"FROZEN CONFIG: M=1, R-floor {FLOOR_PTS}pt, vol-gate vol24 >= {threshold}pt\n")
    for path in paths:
        t = trades_with_vol(path)
        kept = [x for x in t if x["vol24"] >= threshold]
        cut = [x for x in t if x["vol24"] < threshold]
        by_m = defaultdict(lambda: [0, 0.0])
        for x in kept:
            d = by_m[x["dt"].strftime("%Y-%m")]
            d[0] += 1; d[1] += x["adj"]
        def stats(seg):
            if not seg:
                return "0 trades"
            w = sum(x["win"] for x in seg); l = sum(x["loss"] for x in seg)
            net = sum(x["adj"] for x in seg)
            return (f"{len(seg)} trades, {w/(w+l)*100 if w+l else 0:.1f}% WR, "
                    f"net {net:+.1f}R ({net/len(seg):+.4f}/tr)")
        print(f"=== {path} ===")
        print(f"  UNGATED: {stats(t)}")
        print(f"  GATED  : {stats(kept)}   | cut: {stats(cut)}")
        for m in sorted(by_m):
            cnt, adj = by_m[m]
            print(f"    {m}: n={cnt:>4}  adj {adj:+7.1f}R")
        print()


if __name__ == "__main__":
    if sys.argv[1] == "calibrate":
        calibrate()
    else:
        test(float(sys.argv[2]), sys.argv[3:])
