"""T47 Wave F.4 (VP-F) WO#21 — run one vp_balance cell (copy of e2_run.py writing to runs/F4, results/F4) and write COUNTS ONLY (no net R is computed or printed).

  .venv/bin/python research/T47_volume_profile/battery/e2_run.py --cell P [--set k=v ...] [--window HH:MM-HH:MM]
        [--start 2020-01-01 --end 2026-10-02] [--month-print FILE]

Config config/t47_vp13_asia.yaml (v0.51.0), backtest_sim.run with same_bar_tp defer (as t27_c1). The trade list is
written to runs/E2/<cell>.csv in t27_c1's --trades-out format (+ the vpb_* columns) for WO#12 — this script never
reads its outcome columns. Counts -> results/E2/counts_<cell>.json:
  per ALL / IS / HO / year: nights with >= 1 order, orders (placements = level changes) per night, fills per night,
  trades n, long / short, share of evaluated window bars with shape D, floor hits per side, both-sides-touched bars,
  R p10/p50/p90, target distance in R p10/p50/p90, gap fills, exit kinds ONLY as {flatten, max_hold, other}.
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
from src.state_machine import VPB_COLS, vp_vals               # noqa: E402
from src.version import code_version                           # noqa: E402
from src.volume_profile import globex_day_start               # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
CUTS = [datetime(y, 1, 1) for y in range(2021, 2027)] + [SPLIT]


def ek(kind):
    """PREREG_E §E.2 disclosure ruling 2: exit kinds only as {flatten, max_hold, other} (TP and SL merged)."""
    return "max_hold" if kind == "max_hold" else ("flatten" if kind in ("session_end", "session_gap", "data_end")
                                                 else "other")


def q(xs, ps=(.1, .5, .9)):
    return {f"p{int(p * 100)}": round(float(np.quantile(xs, p)), 3) for p in ps} if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True)
    ap.add_argument("--config", default="config/t47_vp13_asia.yaml")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--window", action="append", default=[])
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-10-02")
    ap.add_argument("--month-print")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(ROOT / a.config))
    if a.window:
        cfg["session"] = {"mode": "windows", "windows": [w.split("-") for w in a.window],
                          "start_et": "00:00", "end_et": "23:59", "flatten": "window"}
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k.strip()] = parse_val(v.strip())
    cfg["strategy"].update(over)
    assert cfg["strategy"]["strategy_mode"] == "vp_balance"
    bars, _ = load_window(datetime.fromisoformat(a.start), datetime.fromisoformat(a.end), SOURCES)
    assert bars[-1].dt < RESERVE, f"reserve breached: last bar {bars[-1].dt}"
    snaps, box = {}, {}

    def hook(eng):
        box["eng"] = eng
        orig = eng.on_bar
        pend = sorted(CUTS)

        def ob(b, warmup=False):
            while pend and b.dt >= pend[0]:
                snaps[pend.pop(0)] = Counter(eng.sm.vpb_stats)
            orig(b, warmup)
        eng.on_bar = ob

    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", _on_engine=hook)
    sm = box["eng"].sm
    final = Counter(sm.vpb_stats)
    stamp = code_version()
    out_csv = HERE / "runs" / "F4" / f"{a.cell}.csv"
    with out_csv.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind",
                    "bars_held", "vol24", "setup_dt", "net_rr"] + list(VPB_COLS))
        for t in trades:
            w.writerow([t["fill_dt"], t.get("exit_dt"), t["side"], coarse_of(t["fill_dt"]), t["entry"], t["stop"],
                        t["tp"], t["r"], round(t["rr"], 4), t["outcome"], t["exit_kind"], t.get("bars_held"),
                        t.get("vol24"), t.get("setup_dt"), round(net_rr(t), 4)] + vp_vals(t, VPB_COLS))

    def stat_between(lo, hi):
        a_ = snaps.get(lo, Counter()) if lo is not None else Counter()
        b_ = snaps.get(hi, final) if hi is not None else final
        return {k: b_.get(k, 0) - a_.get(k, 0) for k in set(a_) | set(b_)}

    nights = sm.vpb_nights

    def block(lo, hi):
        T = [t for t in trades if (lo is None or t["fill_dt"] >= lo) and (hi is None or t["fill_dt"] < hi)]
        N = {k: v for k, v in nights.items() if (lo is None or k >= lo) and (hi is None or k < hi)
             and v["bars_eval"] > 0}
        st = stat_between(lo, hi)
        fills_by_night = Counter(globex_day_start(t["fill_dt"]) for t in T)
        withord = [k for k, v in N.items() if v["placements"] > 0]
        opn = [N[k]["placements"] for k in withord]
        fpn = Counter(min(fills_by_night.get(k, 0), 3) for k in withord)
        ev = st.get("bars_eval", 0)
        return dict(
            nights_evaluated=len(N), nights_with_order=len(withord),
            orders_per_night=dict(mean=round(float(np.mean(opn)), 2) if opn else None, **(q(opn, (.5, .9)) or {}),
                                  max=max(opn) if opn else None),
            fills_per_night_dist={str(k) if k < 3 else "3+": v for k, v in sorted(fpn.items())},
            trades=len(T), long=sum(t["side"] == "long" for t in T), short=sum(t["side"] == "short" for t in T),
            bars_evaluated=ev, bars_D=st.get("bars_D", 0), share_D=round(st.get("bars_D", 0) / ev, 4) if ev else None,
            why=dict(sorted((k[4:], v) for k, v in st.items() if k.startswith("why_"))),
            floor_short=st.get("floor_short", 0), floor_long=st.get("floor_long", 0),
            no_target_short=st.get("no_target_short", 0), no_target_long=st.get("no_target_long", 0),
            both_touch_bars=st.get("both_touch", 0), placements=st.get("placements", 0),
            R=q([t["r"] for t in T]), target_R=q([abs(t["tp"] - t["entry"]) / t["r"] for t in T]),
            outside_short=st.get("outside_short", 0), outside_long=st.get("outside_long", 0),
            reject_floor_gap=st.get("reject_floor_gap", 0),
            gap_fills=sum(1 for t in T if t.get("vpb_gap_fill") == 1),
            gap_fill_share=round(sum(1 for t in T if t.get("vpb_gap_fill") == 1) / len(T), 4) if T else None,
            gap_pts=q([t["vpb_gap_pts"] for t in T if t.get("vpb_gap_fill") == 1], (.5, .9)),
            exit_kinds=dict(Counter(ek(t["exit_kind"]) for t in T)))

    res = {"cell": a.cell, "code_version": stamp, "config": a.config, "override": over, "session": cfg["session"],
           "last_bar": str(bars[-1].dt), "bars": len(bars), "trades_csv": str(out_csv.relative_to(ROOT)),
           "ALL": block(None, None), "IS": block(None, SPLIT), "HO": block(SPLIT, None),
           "years": {str(y): block(datetime(y, 1, 1), datetime(y + 1, 1, 1) if y < 2026 else None)
                     for y in range(2020, 2027)},
           "event_counts": dict(Counter(e["kind"] for e in events if e["kind"] not in ("TRADE",)))}
    (HERE / "results" / "F4" / f"counts_{a.cell}.json").write_text(json.dumps(res, indent=1, default=str))
    A = res["ALL"]
    print(f"[{stamp}] {a.cell} {over} {cfg['session'].get('windows')}: trades {A['trades']} (IS {res['IS']['trades']} "
          f"HO {res['HO']['trades']}) nights w/ order {A['nights_with_order']} share_D {A['share_D']} "
          f"both_touch {A['both_touch_bars']} floor S/L {A['floor_short']}/{A['floor_long']}", flush=True)
    if a.month_print:
        keep = ("vpb_place", "vpb_cancel", "vpb_both_touch", "vpb_reject_floor_gap", "open", "skipped")
        gapinfo = {t["fill_dt"]: (t.get("vpb_gap_fill"), t.get("vpb_gap_pts")) for t in trades}
        with open(a.month_print, "w") as f:
            f.write(f"# {stamp} vp_balance {a.start} -> {a.end}: every order placement / cancel / both-touch / fill "
                    f"(open) event; exits and outcomes are not printed\n")
            for e in events:
                if e["kind"] in keep:
                    if e["kind"] == "open" and e.get("fill_dt") in gapinfo:
                        e = {**e, "vpb_gap_fill": gapinfo[e["fill_dt"]][0], "vpb_gap_pts": gapinfo[e["fill_dt"]][1]}
                    f.write(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in e.items()
                                        if k not in ("bar",)}, default=str) + "\n")


if __name__ == "__main__":
    main()
