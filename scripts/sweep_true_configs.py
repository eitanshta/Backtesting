"""Config sweep on the trader-confirmed rules (single-position model).

Grid:
  min_successive_sweeps in {1, 2, 3}   - consecutive same-direction sweep candles
                                         required before a setup is installed
  min-R floor:  none | absolute points {4, 6, 8, 12} | ATR(14) multiples {0.5, 1, 1.5, 2}
                - reject trades whose stop distance R is too small ("risky" =
                  friction-dominated, noise-stopped positions)

Decision metric: FRICTION-ADJUSTED net R (commission 0.20pt round-trip; stop
exits market +0.25pt slippage; NY-open flatten +0.25pt). Raw R shown alongside.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import gen_fills, walk, compute_atr

COMM_PT = 0.20
SLIP_STOP_PT = 0.25
SLIP_FLAT_PT = 0.25

DATA = sys.argv[1] if len(sys.argv) > 1 else "data/NQ_1m_3mo.csv"


def run_cell(bars, atr, min_successive, min_r_pts, min_r_atr):
    fills = gen_fills(bars, min_successive=min_successive,
                      min_r_pts=min_r_pts, min_r_atr=min_r_atr, atr=atr)
    # single-position
    n = w = l = 0
    net_raw = net_adj = 0.0
    monthly_adj = {}
    busy = -1
    for f in fills:
        if f["fill_idx"] <= busy:
            continue
        res = walk(bars, f)
        busy = res["exit_idx"]
        n += 1
        rr = res["rr"]
        net_raw += rr
        fr = COMM_PT + (SLIP_STOP_PT if res["outcome"] == "loss"
                        else (SLIP_FLAT_PT if res["outcome"] == "flatten" else 0.0))
        adj = rr - fr / f["r"]
        net_adj += adj
        m = f["dt"].strftime("%Y-%m")
        monthly_adj[m] = monthly_adj.get(m, 0.0) + adj
        w += res["outcome"] == "win"
        l += res["outcome"] == "loss"
    wr = w / (w + l) * 100 if (w + l) else 0.0
    pos_months = sum(1 for v in monthly_adj.values() if v > 0)
    return {"n": n, "wr": wr, "net_raw": net_raw, "net_adj": net_adj,
            "avg_adj": net_adj / n if n else 0.0, "pos_months": pos_months,
            "n_months": len(monthly_adj)}


def main() -> None:
    bars = load_bars(DATA)
    atr = compute_atr(bars)
    print(f"{len(bars)} bars loaded; sweeping grid (single-position, friction-adjusted)...\n")

    floors = [("none", 0.0, 0.0)] + \
             [(f"{p}pt", float(p), 0.0) for p in (4, 6, 8, 12)] + \
             [(f"{m}xATR", 0.0, float(m)) for m in (0.5, 1.0, 1.5, 2.0)]

    print(f"{'M':>2} {'R-floor':>8} | {'trades':>6} | {'win%':>6} | "
          f"{'rawR':>8} | {'adjR':>8} | {'adj/tr':>8} | {'mo+':>4}")
    print("-" * 70)
    results = []
    for m in (1, 2, 3):
        for fname, fpts, fatr in floors:
            c = run_cell(bars, atr, m, fpts, fatr)
            results.append((m, fname, c))
            print(f"{m:>2} {fname:>8} | {c['n']:>6} | {c['wr']:>5.1f}% | "
                  f"{c['net_raw']:>+8.1f} | {c['net_adj']:>+8.1f} | "
                  f"{c['avg_adj']:>+8.4f} | {c['pos_months']}/{c['n_months']}")
        print("-" * 70)

    best = max(results, key=lambda x: x[2]["net_adj"])
    m, fname, c = best
    print(f"\nBEST by friction-adjusted net: M={m}, floor={fname} -> "
          f"{c['n']} trades, {c['wr']:.1f}% WR, adj {c['net_adj']:+.1f}R "
          f"({c['avg_adj']:+.4f}R/trade), {c['pos_months']}/{c['n_months']} months positive")


if __name__ == "__main__":
    main()
