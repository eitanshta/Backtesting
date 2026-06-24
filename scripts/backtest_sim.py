"""Full-config backtest via PaperSimEngine — the SAME engine the live paper-sim
runs, so the backtest reflects every live rule (swing stop, same-side-replace,
8pt floor, vol-gate, vol-cap, single-position, overnight window).

Reports win-rate AND profit % AND friction (commission + slippage) adjustment,
gross and net, via src.perf — the metrics every backtest should carry.

Usage:
  python scripts/backtest_sim.py data/NQ_1m_12mo.csv                 # live config
  python scripts/backtest_sim.py data/NQ_1m_12mo.csv --compare       # + baseline & attribution
  python scripts/backtest_sim.py data/... --commission 1.04 --slippage-ticks 1 --risk-pct 0.5
"""
from __future__ import annotations

import argparse
import sys
from datetime import time as dtime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.sim_engine import PaperSimEngine
from src import perf
from scripts.signal_scanner import load_bars


def window_pred(cfg):
    s = cfg["session"]
    start = dtime(*map(int, s["start_et"].split(":")))
    end = dtime(*map(int, s["end_et"].split(":")))
    return lambda dt: True if s["mode"] == "always" else (
        (start <= dt.time() < end) if start <= end else (dt.time() >= start or dt.time() < end))


def run(bars, cfg, **override):
    st = {**cfg["strategy"], **override}
    eng = PaperSimEngine(
        in_session=window_pred(cfg), tick=st["tick"],
        min_successive=st["min_successive_sweeps"], min_r_pts=st["min_r_pts"],
        max_r_pts=st.get("max_r_pts", 0.0), max_r_vol_mult=st.get("max_r_vol_mult", 0.0),
        vol_gate_pts=st["vol_gate_pts"], stop_mode=st.get("stop_mode", "extreme"),
        same_side_replace=st.get("same_side_replace", False))
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng.trades


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("--config", default="config/paper_sim.yaml")
    ap.add_argument("--compare", action="store_true",
                    help="also run baseline (extreme, no same-side) + per-change attribution")
    ap.add_argument("--commission", type=float, default=perf.DEFAULTS["commission_rt"],
                    help="$ commission per round-trip (default MNQ ~1.04)")
    ap.add_argument("--slippage-ticks", type=float, default=perf.DEFAULTS["slippage_ticks"],
                    help="ticks of slippage on stop/flatten exits (default 1)")
    ap.add_argument("--risk-pct", type=float, default=perf.DEFAULTS["risk_pct"],
                    help="%% of account risked per trade for the profit-%% conversion (default 0.5)")
    ap.add_argument("--point-value", type=float, default=perf.DEFAULTS["point_value"],
                    help="$/point: 2 = MNQ (default), 20 = NQ")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    bars = load_bars(args.data)
    fr = dict(point_value=args.point_value, tick=cfg["strategy"]["tick"],
              commission_rt=args.commission, slippage_ticks=args.slippage_ticks,
              risk_pct=args.risk_pct)
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}   "
          f"[{cfg['instrument']['symbol']}, stop_mode={cfg['strategy'].get('stop_mode')}, "
          f"same_side_replace={cfg['strategy'].get('same_side_replace')}]\n")

    variants = {f"DEPLOYED CONFIG ({args.config})": {}}
    if args.compare:
        variants = {
            "BASELINE (extreme, no same-side)": dict(stop_mode="extreme", same_side_replace=False),
            "swing only":                       dict(stop_mode="swing", same_side_replace=False),
            "same-side only":                   dict(stop_mode="extreme", same_side_replace=True),
            "THIS VERSION (swing + same-side)": dict(stop_mode="swing", same_side_replace=True),
        }
    for name, ov in variants.items():
        s = perf.summarize(run(bars, cfg, **ov), **fr)
        print(perf.format_summary(s, name) + "\n")


if __name__ == "__main__":
    main()
