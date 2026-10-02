"""test_idea.py — the optimize-research harness. Screen ONE idea against the
clean proven NQ baseline, IN-ENGINE, across train / test / full, and print the
promote-or-scrap verdict.

Why in-engine: this strategy is single-position, so a filter that "removes bad
trades" in a spreadsheet usually does nothing live — the freed slot just takes
the next setup (substitution). The overext filter died exactly that way. So an
idea is ALWAYS judged by re-running the real engine (scripts.backtest_sim.run)
with the idea's config override ON vs OFF, never by post-hoc trade filtering.

Window (CLAUDE.md RULE 4, 2026-10-02): bars from 2020-01-01 on, stitched from
data/NQ_1m_10yr.csv + data/NQ_1m_oos.csv; train = 2020-01-01 -> 2023-06-01, test =
2023-06-01 -> latest. Base config = the trader's rule set (config/trader_ict_reject.yaml),
same_bar_tp=defer (the honest bound for these stops, T18/T20).
Every half is also split by market (RULE 3) and a market that regresses beyond
--tol-r in either half SCRAPS the idea.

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
from scripts.bar_window import load_window, SOURCES
from src.sessions import coarse_of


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


def _summ(trades, fr):
    s = perf.summarize(trades, **fr)
    if s is None:
        return dict(trades=0, netR=0.0, dd=0.0, wr=0.0)
    return dict(trades=s["trades"], netR=s["net_full_R"], dd=s["net_dd_R"], wr=s["win_rate"])


def score(bars, cfg, override, fr, same_bar_tp):
    trades, _events, _st = run(bars, cfg, same_bar_tp=same_bar_tp, **override)
    out = _summ(trades, fr)
    out["by_market"] = {m: _summ([t for t in trades if coarse_of(t["fill_dt"]) == m], fr)
                        for m in ("ASIA", "LONDON")}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=None,
                    help="one CSV instead of the RULE 4 stitched 2020+ window (legacy)")
    ap.add_argument("--start", default="2020-01-01", help="RULE 4: never earlier than 2020-01-01")
    ap.add_argument("--end", default="2099-01-01", help="default: latest bar available")
    ap.add_argument("--config", default="config/trader_ict_reject.yaml")
    ap.add_argument("--train-end", default="2023-06-01",
                    help="train = dt < this; test = dt >= this (RULE 4 split)")
    ap.add_argument("--same-bar-tp", default="defer", choices=["defer", "allow", "guard", "frac"])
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
    if args.data:
        bars = load_bars(args.data)
    else:
        bars, _ = load_window(datetime.fromisoformat(args.start), datetime.fromisoformat(args.end), SOURCES)
    if bars[0].dt < datetime(2020, 1, 1):
        print("WARNING: window starts before 2020-01-01 — violates CLAUDE.md RULE 4")
    split = datetime.fromisoformat(args.train_end)
    fr = dict(point_value=args.point_value, tick=cfg["strategy"]["tick"],
              commission_rt=args.commission, slippage_ticks=args.slippage_ticks,
              risk_pct=args.risk_pct)

    slices = {"train": slice_bars(bars, hi=split), "test": slice_bars(bars, lo=split)}
    print(f"=== test_idea: {args.label}  [{version}] ===")
    print(f"data {args.data or 'RULE 4 stitched window'}  ({bars[0].dt} -> {bars[-1].dt})  "
          f"split @ {args.train_end}  same_bar_tp={args.same_bar_tp}")
    print(f"override: {override}")
    print(f"friction: ${args.commission}/RT, {args.slippage_ticks} tick slip, ${args.point_value}/pt\n")

    res = {}
    for name, bs in slices.items():
        base = score(bs, cfg, {}, fr, args.same_bar_tp)
        var = score(bs, cfg, override, fr, args.same_bar_tp)
        res[name] = dict(base=base, var=var)
        print(f"  {name:<5}  baseline: {base['netR']:+8.1f}R  dd {base['dd']:5.1f}R  "
              f"{base['trades']:>5}t  wr {base['wr']:4.1f}%")
        print(f"  {name:<5}  idea    : {var['netR']:+8.1f}R  dd {var['dd']:5.1f}R  "
              f"{var['trades']:>5}t  wr {var['wr']:4.1f}%")
        print(f"  {name:<5}  delta   : {var['netR']-base['netR']:+8.1f}R  "
              f"dd {var['dd']-base['dd']:+5.1f}R")
        for m in ("ASIA", "LONDON"):
            b, v = base["by_market"][m], var["by_market"][m]
            print(f"  {name:<5}  {m:<7}: base {b['netR']:+8.1f}R {b['trades']:>5}t wr {b['wr']:4.1f}%"
                  f"  | idea {v['netR']:+8.1f}R {v['trades']:>5}t wr {v['wr']:4.1f}%"
                  f"  | delta {v['netR']-b['netR']:+7.1f}R")
        print()

    dR = {h: res[h]["var"]["netR"] - res[h]["base"]["netR"] for h in ("train", "test")}
    dDD = {h: res[h]["var"]["dd"] - res[h]["base"]["dd"] for h in ("train", "test")}
    dM = {(h, m): res[h]["var"]["by_market"][m]["netR"] - res[h]["base"]["by_market"][m]["netR"]
          for h in ("train", "test") for m in ("ASIA", "LONDON")}
    worse_mkt = [f"{h}/{m}" for (h, m), d in dM.items() if d < -args.tol_r]
    worse = any(dR[h] < -args.tol_r for h in ("train", "test")) or bool(worse_mkt)
    better_R = any(dR[h] > args.tol_r for h in ("train", "test"))
    dd_better_both = all(dDD[h] < -args.tol_dd for h in ("train", "test"))

    if worse:
        verdict, why = "SCRAP", ("regresses net-R in a half or a market (worse than -tol): "
                                 + (", ".join(worse_mkt) or "pooled half"))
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
        "market_dR": {f"{h}/{m}": round(d, 1) for (h, m), d in dM.items()},
        "window": [str(bars[0].dt), str(bars[-1].dt)], "config": args.config,
        "same_bar_tp": args.same_bar_tp,
        "train": res["train"], "test": res["test"]}, default=str))


if __name__ == "__main__":
    main()
