"""Is this a one-ticker strategy? Same rules on NQ / ES / YM / RTY, 9 months.

Per instrument:
  1. GROSS edge (no floors, no gate, no friction) — the pure generalization test
  2. DEPLOYED config — R-floor and vol-gate scaled by price level (NQ: 8pt and
     7.75pt at avg price ~26,000), per-instrument friction (commission $4 RT
     converted to points + 1-tick slippage on stop/flatten exits)

All single-position, pessimistic fills, overnight-only — identical pipeline.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import gen_fills, walk
from scripts.vol_gate import compute_vol24

COMM_USD_RT = 4.0
NQ_FLOOR = 8.0
NQ_GATE = 7.75

INSTRUMENTS = [
    # name, file, tick, usd_per_pt
    ("NQ",  "data/NQ_1m_9mo.csv",  0.25, 20.0),
    ("ES",  "data/ES_1m_9mo.csv",  0.25, 50.0),
    ("YM",  "data/YM_1m_9mo.csv",  1.00,  5.0),
    ("RTY", "data/RTY_1m_9mo.csv", 0.10, 50.0),
]


def quarter(dt) -> str:
    m = dt.month
    if m in (9, 10, 11):
        return "Sep-Nov"
    if m in (12, 1, 2):
        return "Dec-Feb"
    return "Mar-May"


def run_instrument(name, path, tick, usd_pt, nq_avg_price):
    bars = load_bars(path)
    avg_price = sum(b.c for b in bars[::500]) / len(bars[::500])
    scale = avg_price / nq_avg_price
    floor = NQ_FLOOR * scale
    gate = NQ_GATE * scale
    comm_pts = COMM_USD_RT / usd_pt
    slip_pts = tick

    vol = compute_vol24(bars)

    def single_position(fills, gated):
        rows = []
        busy = -1
        for f in fills:
            if f["fill_idx"] <= busy:
                continue
            res = walk(bars, f)
            busy = res["exit_idx"]
            if gated and vol[f["fill_idx"]] < gate:
                continue
            fr = comm_pts + (slip_pts if res["outcome"] in ("loss", "flatten") else 0.0)
            rows.append({"dt": f["dt"], "r": f["r"], "rr": res["rr"],
                         "adj": res["rr"] - fr / f["r"],
                         "usd": (res["rr"] * f["r"] - fr) * usd_pt,
                         "win": res["outcome"] == "win",
                         "loss": res["outcome"] == "loss"})
        return rows

    # 1) gross: no floors, no gate, no friction
    gross = single_position(gen_fills(bars, tick=tick), gated=False)
    gw = sum(t["win"] for t in gross); gl = sum(t["loss"] for t in gross)
    gross_r = sum(t["rr"] for t in gross)

    # 2) deployed: scaled floor + gate + friction
    dep = single_position(gen_fills(bars, tick=tick, min_r_pts=floor), gated=True)
    dw = sum(t["win"] for t in dep); dl = sum(t["loss"] for t in dep)
    dep_adj = sum(t["adj"] for t in dep)
    dep_usd = sum(t["usd"] for t in dep)
    by_q = defaultdict(float)
    for t in dep:
        by_q[quarter(t["dt"])] += t["adj"]

    return {
        "name": name, "avg_price": avg_price, "floor": floor, "gate": gate,
        "g_n": len(gross), "g_wr": gw / (gw + gl) * 100 if gw + gl else 0,
        "g_r": gross_r, "g_avg": gross_r / len(gross) if gross else 0,
        "d_n": len(dep), "d_wr": dw / (dw + dl) * 100 if dw + dl else 0,
        "d_adj": dep_adj, "d_avg": dep_adj / len(dep) if dep else 0,
        "d_usd": dep_usd, "by_q": dict(by_q),
    }


def main() -> None:
    # NQ average price for scaling reference
    nq_bars = load_bars("data/NQ_1m_9mo.csv")
    nq_avg = sum(b.c for b in nq_bars[::500]) / len(nq_bars[::500])
    print(f"NQ avg price (scaling reference): {nq_avg:,.0f}\n")

    results = [run_instrument(n, p, t, u, nq_avg) for n, p, t, u in INSTRUMENTS]

    print("=== 1. GROSS EDGE (no floors, no gate, NO friction) — generalization test ===")
    print(f"{'sym':>4} | {'avg px':>8} | {'trades':>6} | {'win%':>6} | {'rawR':>8} | {'raw/tr':>8}")
    print("-" * 60)
    for r in results:
        print(f"{r['name']:>4} | {r['avg_price']:>8,.0f} | {r['g_n']:>6} | "
              f"{r['g_wr']:>5.1f}% | {r['g_r']:>+8.1f} | {r['g_avg']:>+8.4f}")

    print("\n=== 2. DEPLOYED CONFIG (price-scaled R-floor + vol-gate, friction-adj) ===")
    print(f"{'sym':>4} | {'floor':>6} | {'gate':>6} | {'trades':>6} | {'win%':>6} | "
          f"{'adjR':>8} | {'adj/tr':>8} | {'P&L $':>10} | {'Sep-Nov':>8} {'Dec-Feb':>8} {'Mar-May':>8}")
    print("-" * 110)
    for r in results:
        q = r["by_q"]
        print(f"{r['name']:>4} | {r['floor']:>6.2f} | {r['gate']:>6.2f} | {r['d_n']:>6} | "
              f"{r['d_wr']:>5.1f}% | {r['d_adj']:>+8.1f} | {r['d_avg']:>+8.4f} | "
              f"${r['d_usd']:>+9,.0f} | "
              f"{q.get('Sep-Nov', 0):>+8.1f} {q.get('Dec-Feb', 0):>+8.1f} {q.get('Mar-May', 0):>+8.1f}")


if __name__ == "__main__":
    main()
