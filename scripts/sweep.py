"""Config sweep over the cartesian product of strategy params, ranked by
net-of-cost R. Loads bars ONCE; for each config runs the engine once, then scores
the same trades at BOTH MNQ ($2/pt, ~$1.04 comm) and NQ ($20/pt, ~$2.86 comm)
economics (1-tick stop slippage). Overnight session only.

Usage (each axis takes a space-separated list; cartesian product is swept):
  python scripts/sweep.py data/NQ_1m_12mo.csv --min-r-pts 8 12 16 20 25
  python scripts/sweep.py data/NQ_1m_12mo.csv --vol-gate 5 7.75 10 13 \
        --stop-mode extreme swing --same-side 0 1
"""
from __future__ import annotations

import argparse
import itertools
import sys
from datetime import datetime, time as dtime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.sim_engine import PaperSimEngine
from src import perf
from src.version import code_version
from scripts.signal_scanner import load_bars

OVERNIGHT = lambda dt: not (dtime(9, 30) <= dt.time() < dtime(16, 0))


def run_cfg(bars, stop_mode, same_side, min_r, vol_gate, vol_mult):
    eng = PaperSimEngine(in_session=OVERNIGHT, tick=0.25, min_successive=1,
                         min_r_pts=min_r, max_r_vol_mult=vol_mult, vol_gate_pts=vol_gate,
                         stop_mode=stop_mode, same_side_replace=same_side)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng.trades


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("--stop-mode", nargs="+", default=["swing"], choices=["extreme", "swing"])
    ap.add_argument("--same-side", nargs="+", type=int, default=[1], choices=[0, 1])
    ap.add_argument("--min-r-pts", nargs="+", type=float, default=[8.0])
    ap.add_argument("--vol-gate", nargs="+", type=float, default=[7.75])
    ap.add_argument("--max-r-vol-mult", nargs="+", type=float, default=[1.75])
    ap.add_argument("--slippage-ticks", type=float, default=1.0)
    ap.add_argument("--risk-pct", type=float, default=0.5)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--sort-by", choices=["nq", "mnq"], default="nq")
    ap.add_argument("--reports-dir", default="reports")
    ap.add_argument("--no-persist", action="store_true")
    args = ap.parse_args()

    version = code_version()
    bars = load_bars(args.data)
    print(f"=== sweep {version} ===")
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}   "
          f"(overnight only; 1-tick stop slip; risk {args.risk_pct}%/trade)\n")

    grid = list(itertools.product(args.stop_mode, args.same_side, args.min_r_pts,
                                  args.vol_gate, args.max_r_vol_mult))
    rows = []
    for sm, ss, mr, vg, vm in grid:
        trades = run_cfg(bars, sm, bool(ss), mr, vg, vm)
        if not trades:
            continue
        mnq = perf.summarize(trades, point_value=2, commission_rt=1.04,
                             slippage_ticks=args.slippage_ticks, risk_pct=args.risk_pct)
        nq = perf.summarize(trades, point_value=20, commission_rt=2.86,
                            slippage_ticks=args.slippage_ticks, risk_pct=args.risk_pct)
        rows.append(dict(sm=sm, ss=ss, mr=mr, vg=vg, vm=vm, n=mnq["trades"],
                         wr=mnq["win_rate"], gross=mnq["gross_R"],
                         mnq_net=mnq["net_full_R"], nq_net=nq["net_full_R"],
                         nq_pct=nq["net_pct"], nq_dd=nq["net_dd_R"]))
    key = "nq_net" if args.sort_by == "nq" else "mnq_net"
    rows.sort(key=lambda r: r[key], reverse=True)

    lines = [f"{'stop':>7} {'ss':>3} {'minR':>5} {'vgate':>6} {'vmult':>6} | {'trades':>6} {'win%':>5} "
             f"{'grossR':>7} | {'MNQ netR':>9} {'NQ netR':>8} {'NQ %':>6} {'NQ ddR':>7}", "-" * 100]
    for r in rows:
        lines.append(f"{r['sm']:>7} {r['ss']:>3} {r['mr']:>5.0f} {r['vg']:>6.2f} {r['vm']:>6.2f} | "
                     f"{r['n']:>6} {r['wr']:>4.1f}% {r['gross']:>+7.1f} | "
                     f"{r['mnq_net']:>+8.1f}R {r['nq_net']:>+7.1f}R {r['nq_pct']:>+5.0f}% {r['nq_dd']:>6.1f}R")
    print("\n".join(lines[:args.top + 2]))
    print(f"\nswept {len(grid)} configs; sorted by {args.sort_by.upper()} net-of-cost R")

    if not args.no_persist:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe = version.replace("+", "_").replace("-", "_")
        out = Path(args.reports_dir) / f"{ts}__{safe}__sweep"
        out.mkdir(parents=True, exist_ok=True)
        hdr = (f"config sweep  {version}\n  generated: {datetime.now():%Y-%m-%d %H:%M:%S}\n"
               f"  data: {args.data}  ({len(bars)} bars)\n"
               f"  swept {len(grid)} configs; sorted by {args.sort_by.upper()} net-of-cost R\n\n")
        (out / "sweep.txt").write_text(hdr + "\n".join(lines) + "\n")
        print(f"-> persisted full ranking ({len(rows)} rows): {out}/sweep.txt")


if __name__ == "__main__":
    main()
