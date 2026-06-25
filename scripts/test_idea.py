"""test_idea.py — the optimize-research harness. Screen ONE idea against the
clean proven NQ baseline, IN-ENGINE, across train / test / full, and print the
promote-or-scrap verdict.

Why in-engine: this strategy is single-position, so a filter that "removes bad
trades" in a spreadsheet usually does nothing live — the freed slot just takes
the next setup (substitution). The overext filter died exactly that way. So an
idea is ALWAYS judged by re-running the real engine (scripts.backtest_sim.run)
with the idea's config override ON vs OFF, never by post-hoc trade filtering.

The gate (chosen 2026-06-25): BOTH-HALVES, R-OR-DRAWDOWN.
  PASS  if net-of-cost R is >= baseline in BOTH train AND test (within --tol-r)
        AND (strictly better net-R in >=1 half) OR (neutral net-R in both halves
        AND strictly lower drawdown in BOTH, within --tol-dd) — the latter is how
        vol-cap 2.0 earned promotion.
  SCRAP otherwise (regresses net-R in a half, or no improvement anywhere).
Deltas are always printed raw so the verdict is auditable, not a black box.

An idea is expressed as one or more --set strategy overrides (the engine must
already read the key — for a brand-new lever the sub-agent adds it to the engine
AND scripts.backtest_sim's PaperSimEngine(...) first, default OFF, per RULE 2).

Usage:
  python scripts/test_idea.py --set stop_mode=swing                      # sanity: known SCRAP
  python scripts/test_idea.py --label A1_trend_tiebreak --set trend_tiebreak=true
  python scripts/test_idea.py --set be_r=0.5 --set partial_r=1.0          # a bundle = one idea
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.sim_engine import PaperSimEngine  # noqa: F401  (ensures engine importable early)
from src import perf
from src.version import code_version
from scripts.backtest_sim import run
from scripts.signal_scanner import load_bars


def coerce(v: str):
    """Turn a CLI --set string into a typed value (bool/int/float/str)."""
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def slice_bars(bars, lo=None, hi=None):
    lo = datetime.min if lo is None else lo
    hi = datetime.max if hi is None else hi
    return [b for b in bars if lo <= b.dt < hi]


def score(bars, cfg, override, fr):
    trades, _events, _st = run(bars, cfg, **override)
    s = perf.summarize(trades, **fr)
    if s is None:
        return dict(trades=0, netR=0.0, dd=0.0, wr=0.0)
    return dict(trades=s["trades"], netR=s["net_full_R"], dd=s["net_dd_R"], wr=s["win_rate"])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data/NQ_1m_12mo.csv")
    ap.add_argument("--config", default="config/paper_sim_nq.yaml")
    ap.add_argument("--train-end", default="2026-02-01",
                    help="train = dt < this; test = dt >= this (the established OOS split)")
    ap.add_argument("--set", dest="sets", action="append", default=[],
                    metavar="KEY=VAL", help="strategy override(s) that express the idea")
    ap.add_argument("--label", default="idea")
    # NQ friction by default (we are NQ-only); perf.DEFAULTS are MNQ.
    ap.add_argument("--point-value", type=float, default=20.0)
    ap.add_argument("--commission", type=float, default=2.86)
    ap.add_argument("--slippage-ticks", type=float, default=1.0)
    ap.add_argument("--risk-pct", type=float, default=0.5)
    ap.add_argument("--tol-r", type=float, default=5.0,
                    help="net-R delta (R) within +/- this counts as neutral (noise)")
    ap.add_argument("--tol-dd", type=float, default=5.0,
                    help="drawdown delta (R) must beat this to count as a DD improvement")
    args = ap.parse_args()

    override = {}
    for kv in args.sets:
        if "=" not in kv:
            ap.error(f"--set expects KEY=VAL, got {kv!r}")
        k, v = kv.split("=", 1)
        override[k.strip()] = coerce(v)
    if not override:
        ap.error("no idea to test: pass at least one --set KEY=VAL")

    version = code_version()
    cfg = yaml.safe_load(open(args.config))
    bars = load_bars(args.data)
    split = datetime.fromisoformat(args.train_end)
    fr = dict(point_value=args.point_value, tick=cfg["strategy"]["tick"],
              commission_rt=args.commission, slippage_ticks=args.slippage_ticks,
              risk_pct=args.risk_pct)

    slices = {"full": bars, "train": slice_bars(bars, hi=split),
              "test": slice_bars(bars, lo=split)}
    print(f"=== test_idea: {args.label}  [{version}] ===")
    print(f"data {args.data}  ({bars[0].dt} -> {bars[-1].dt})  split @ {args.train_end}")
    print(f"override: {override}")
    print(f"friction: ${args.commission}/RT, {args.slippage_ticks} tick slip, ${args.point_value}/pt\n")

    res = {}
    for name, bs in slices.items():
        base = score(bs, cfg, {}, fr)
        var = score(bs, cfg, override, fr)
        res[name] = dict(base=base, var=var)
        print(f"  {name:<5}  baseline: {base['netR']:+8.1f}R  dd {base['dd']:5.1f}R  "
              f"{base['trades']:>5}t  wr {base['wr']:4.1f}%")
        print(f"  {name:<5}  idea    : {var['netR']:+8.1f}R  dd {var['dd']:5.1f}R  "
              f"{var['trades']:>5}t  wr {var['wr']:4.1f}%")
        print(f"  {name:<5}  delta   : {var['netR']-base['netR']:+8.1f}R  "
              f"dd {var['dd']-base['dd']:+5.1f}R\n")

    dR = {h: res[h]["var"]["netR"] - res[h]["base"]["netR"] for h in ("train", "test")}
    dDD = {h: res[h]["var"]["dd"] - res[h]["base"]["dd"] for h in ("train", "test")}
    worse = any(dR[h] < -args.tol_r for h in ("train", "test"))
    better_R = any(dR[h] > args.tol_r for h in ("train", "test"))
    dd_better_both = all(dDD[h] < -args.tol_dd for h in ("train", "test"))

    if worse:
        verdict, why = "SCRAP", "regresses net-R in a half (worse than -tol in train or test)"
    elif better_R:
        verdict, why = "PROMOTE", "improves net-R in >=1 half, neutral-or-better in the other"
    elif dd_better_both:
        verdict, why = "PROMOTE", "neutral net-R but strictly lower drawdown in BOTH halves"
    else:
        verdict, why = "SCRAP", "no improvement (neutral net-R and not a clear drawdown win)"

    print(f"  GATE: train dR {dR['train']:+.1f}R / test dR {dR['test']:+.1f}R  "
          f"(tol +/-{args.tol_r}R) | train dDD {dDD['train']:+.1f}R / test dDD {dDD['test']:+.1f}R")
    print(f"  >>> {verdict}: {why}\n")
    print("VERDICT_JSON: " + json.dumps({
        "label": args.label, "version": version, "verdict": verdict, "why": why,
        "override": override, "train_dR": round(dR["train"], 1), "test_dR": round(dR["test"], 1),
        "train_dDD": round(dDD["train"], 1), "test_dDD": round(dDD["test"], 1),
        "full": res["full"], "train": res["train"], "test": res["test"]}, default=str))


if __name__ == "__main__":
    main()
