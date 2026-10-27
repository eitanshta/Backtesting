"""T47 Wave E.4 (VP12-E) WO#16 — run one vp_level cell and write COUNTS ONLY (no net R is computed or printed).

  .venv/bin/python research/T47_volume_profile/battery/e4_run.py --market asia --cell P [--set k=v ...]
        [--start 2020-01-01 --end 2026-10-02] [--month-print FILE]

Config config/t47_vp12e_<market>.yaml (v0.53.0), backtest_sim.run with same_bar_tp defer (as t27_c1). The trade
list -> runs/E4/<cell>_<market>.csv (t27_c1 --trades-out format + vpl_* columns) for WO#17; its outcome columns are
never read here. Counts -> results/E4/counts_<cell>_<market>.json per ALL / IS / HO / year: days with >= 1 level,
levels per day (and already touched before the window opens), orders (placements), fills, n, side split, profile x
kind of the fills, gap fills, R p10/50/90, target distance R p10/50/90, exit kinds ONLY as {flatten, max_hold, other},
fills per day 0/1/2/3+ (days with >= 1 level), first-touch sanity (no (day, level) filled twice).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES           # noqa: E402
from scripts.backtest_sim import run                          # noqa: E402
from scripts.sweep_param import parse_val                      # noqa: E402
from scripts.t27_c1 import net_rr                              # noqa: E402
from src.sessions import coarse_of                             # noqa: E402
from src.state_machine import VPL_COLS, vp_vals               # noqa: E402
from src.version import code_version                           # noqa: E402
from src.volume_profile import globex_day_start               # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)


def ek(kind):
    """PREREG_E §E.2 disclosure ruling 2: exit kinds only as {flatten, max_hold, other} (TP and SL merged)."""
    return "max_hold" if kind == "max_hold" else ("flatten" if kind in ("session_end", "session_gap", "data_end")
                                                 else "other")


def q(xs, ps=(.1, .5, .9)):
    return {f"p{int(p * 100)}": round(float(np.quantile(xs, p)), 3) for p in ps} if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", required=True, choices=["asia", "london", "ny"])
    ap.add_argument("--cell", required=True)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-10-02")
    ap.add_argument("--month-print")
    ap.add_argument("--print-from", default=None, help="month print: events dated from here (the rest is warm-up)")
    a = ap.parse_args()
    conf = f"config/t47_vp12e_{a.market}.yaml"
    cfg = yaml.safe_load(open(ROOT / conf))
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k.strip()] = parse_val(v.strip()) if k.strip() != "vp_lvl_profiles" else v.strip()
    cfg["strategy"].update(over)
    assert cfg["strategy"]["strategy_mode"] == "vp_level"
    bars, _ = load_window(datetime.fromisoformat(a.start), datetime.fromisoformat(a.end), SOURCES)
    assert bars[-1].dt < RESERVE, f"reserve breached: last bar {bars[-1].dt}"
    box = {}
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", _on_engine=lambda e: box.update(eng=e))
    sm = box["eng"].sm
    stamp = code_version()
    name = f"{a.cell}_{a.market}"
    out_csv = HERE / "runs" / "E4" / f"{name}.csv"
    with out_csv.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind",
                    "bars_held", "vol24", "setup_dt", "net_rr"] + list(VPL_COLS))
        for t in trades:
            w.writerow([t["fill_dt"], t.get("exit_dt"), t["side"], coarse_of(t["fill_dt"]), t["entry"], t["stop"],
                        t["tp"], t["r"], round(t["rr"], 4), t["outcome"], t["exit_kind"], t.get("bars_held"),
                        t.get("vol24"), t.get("setup_dt"), round(net_rr(t), 4)] + vp_vals(t, VPL_COLS))
    days = sm.vpl_days
    place_ev = [e for e in events if e["kind"] == "vpl_place"]
    both_ev = [e for e in events if e["kind"] == "vpl_both_touch"]

    def block(lo, hi):
        inr = lambda d: (lo is None or d >= lo) and (hi is None or d < hi)
        T = [t for t in trades if inr(t["fill_dt"])]
        D = {k: v for k, v in days.items() if inr(k)}
        withlv = [k for k, v in D.items() if v["n_levels"] > 0]
        fills_by_day = Counter(globex_day_start(t["fill_dt"]) for t in T)
        fpd = Counter(min(fills_by_day.get(k, 0), 3) for k in withlv)
        dup = Counter((globex_day_start(t["fill_dt"]), t.get("vpl_profile"), t.get("vpl_kind")) for t in T)
        lv = [D[k]["n_levels"] for k in withlv]
        pre = [D[k]["touched_before_window"] for k in withlv]
        return dict(
            days_evaluated=len(D), days_with_levels=len(withlv),
            levels_per_day=dict(mean=round(float(np.mean(lv)), 3) if lv else None, dist=dict(Counter(lv))),
            touched_before_window=dict(mean=round(float(np.mean(pre)), 3) if pre else None,
                                       share_of_levels=round(sum(pre) / max(1, sum(lv)), 4), dist=dict(Counter(pre))),
            orders=sum(1 for e in place_ev if inr(e["dt"])),
            orders_per_day_mean=round(sum(1 for e in place_ev if inr(e["dt"])) / max(1, len(withlv)), 3),
            fills=len(T), trades=len(T), long=sum(t["side"] == "long" for t in T), short=sum(t["side"] == "short" for t in T),
            profile_kind=dict(Counter(f"{t.get('vpl_profile')}.{t.get('vpl_kind')}" for t in T)),
            gap_fills=sum(1 for t in T if t.get("vpl_gap_fill") == 1),
            gap_fill_share=round(sum(1 for t in T if t.get("vpl_gap_fill") == 1) / len(T), 4) if T else None,
            gap_pts=q([t["vpl_gap_pts"] for t in T if t.get("vpl_gap_fill") == 1], (.5, .9)),
            both_touch_bars=sum(1 for e in both_ev if inr(e["dt"])),
            R=q([t["r"] for t in T]), target_R=q([abs(t["tp"] - t["entry"]) / t["r"] for t in T]),
            va_width=q([t["vpl_va_width"] for t in T]),
            exit_kinds=dict(Counter(ek(t["exit_kind"]) for t in T)),
            fills_per_day_dist={str(k) if k < 3 else "3+": v for k, v in sorted(fpd.items())},
            first_touch_dup_fills=sum(1 for v in dup.values() if v > 1))

    res = {"cell": a.cell, "market": a.market, "code_version": stamp, "config": conf, "override": over,
           "session": cfg["session"], "last_bar": str(bars[-1].dt), "bars": len(bars),
           "trades_csv": str(out_csv.relative_to(ROOT)),
           "ALL": block(None, None), "IS": block(None, SPLIT), "HO": block(SPLIT, None),
           "years": {str(y): block(datetime(y, 1, 1), datetime(y + 1, 1, 1) if y < 2026 else None) for y in range(2020, 2027)},
           "machine_stats": dict(sm.vpl_stats),
           "event_counts": dict(Counter(e["kind"] for e in events if e["kind"] != "TRADE"))}
    (HERE / "results" / "E4" / f"counts_{name}.json").write_text(json.dumps(res, indent=1, default=str))
    A = res["ALL"]
    print(f"[{stamp}] {name} {over}: trades {A['trades']} (IS {res['IS']['trades']} HO {res['HO']['trades']}) "
          f"days w/ levels {A['days_with_levels']} orders {A['orders']} gap {A['gap_fills']} both {A['both_touch_bars']} "
          f"dup {A['first_touch_dup_fills']}", flush=True)
    if a.month_print:
        keep = ("vpl_levels", "vpl_place", "vpl_cancel", "vpl_both_touch", "open", "skipped")
        info = {t["fill_dt"]: {k: t.get(k) for k in ("vpl_profile", "vpl_kind", "vpl_level", "vpl_gap_fill", "vpl_gap_pts",
                                                       "vpl_fill_idx_day")} for t in trades}
        with open(a.month_print, "w") as f:
            f.write(f"# {stamp} vp_level {a.market} {a.start} -> {a.end}: levels / placements / cancels (reason) / "
                    f"both-touch / fills (open); exits and outcomes are not printed; printed from {a.print_from or a.start}\n")
            pf = datetime.fromisoformat(a.print_from) if a.print_from else None
            for e in events:
                if e["kind"] in keep and (pf is None or e["dt"] >= pf):
                    if e["kind"] == "open" and e.get("fill_dt") in info:
                        e = {**e, **info[e["fill_dt"]]}
                    f.write(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in e.items()},
                                       default=str) + "\n")


if __name__ == "__main__":
    main()
