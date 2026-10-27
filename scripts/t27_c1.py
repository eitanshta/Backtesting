"""T27 work order #2, part 2 — C1 in-engine cells (v0.35.0).

One full-window run per cell (2020-01-01 -> latest, B0 config, defer), trades split by fill
date into IS (< 2023-06-01) / HO, per market and per year, plus setup_filtered counts by
gate and the setups that reached the install step.

  python scripts/t27_c1.py --cell B --set min_r_pts=12 --output reports/grid_sweep/T27_C1_B.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES   # noqa: E402
from scripts.backtest_sim import run, phantoms_of            # noqa: E402
from scripts.sweep_param import parse_val                    # noqa: E402
from src.sessions import coarse_of                           # noqa: E402
from src.version import code_version                         # noqa: E402

SPLIT = datetime(2023, 6, 1)


def net_rr(t):
    """Per-trade net R with the bar_window FR friction — the same formula as src/perf.py."""
    from scripts.bar_window import FR
    r_usd = t["r"] * FR["point_value"]
    sf = t.get("slip_frac")
    if sf is None:
        sf = 1.0 if t["outcome"] in ("loss", "flatten") else 0.0
    fr = FR["commission_rt"] + FR["slippage_ticks"] * FR["tick"] * FR["point_value"] * sf
    return t["rr"] - (fr / r_usd if r_usd else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True)
    ap.add_argument("--config", default="config/trader_ict_reject.yaml")
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-10-02")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--window", action="append", default=[], metavar="HH:MM-HH:MM",
                    help="trade only these window(s) (session.mode windows, flatten at the window close)")
    ap.add_argument("--trades-out", type=Path, help="also write the trade list (csv) here")
    ap.add_argument("--phantoms-out", type=Path,
                    help="T37: also write the phantom trades (filter_action=phantom) as csv here")
    ap.add_argument("--allow-reserve", action="store_true", help="only for an adoption check")
    ap.add_argument("--flatten", choices=["window", "day"], help="override session.flatten")
    ap.add_argument("--keep-session", action="store_true",
                    help="trade the config's own session (e.g. the Asia killzone) instead of 16:00-09:30")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    if a.window:
        cfg["session"] = {"mode": "windows", "windows": [w.split("-") for w in a.window],
                          "start_et": "00:00", "end_et": "23:59", "flatten": "window"}
    elif not a.keep_session:
        cfg["session"] = {"mode": "window", "start_et": "16:00", "end_et": "09:30"}
    if a.flatten:
        cfg["session"]["flatten"] = a.flatten
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k.strip()] = parse_val(v.strip())
    cfg["strategy"].update(over)
    bars, _ = load_window(datetime.fromisoformat(a.start), datetime.fromisoformat(a.end), SOURCES)
    RESERVE = datetime(2026, 10, 2)          # T31: bars from here on are the untouched reserve
    assert bars[-1].dt < RESERVE or a.allow_reserve, f"reserve breached: last bar {bars[-1].dt}"
    print(f"last bar loaded: {bars[-1].dt}", flush=True)
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
    gates = Counter(e.get("gate", e.get("why", "?")) for e in events if e["kind"] == "setup_filtered")
    installed = sum(1 for e in events if e["kind"] == "setup")
    out = {"last_bar": str(bars[-1].dt), "cell": a.cell, "code_version": code_version(), "config": a.config,
           "keep_session": a.keep_session, "session": cfg["session"], "override": over, "bars": len(bars),
           "setups_installed": installed, "setup_filtered_by_gate": dict(gates)}
    if "htf_c2" in gates:
        out["htf_c2_reject_rate"] = round(gates["htf_c2"] / (gates["htf_c2"] + installed), 4)
    out["ALL"] = stats(trades)
    for k in ("IS", "HO"):
        out[k] = stats([t for t in trades if (t["fill_dt"] < SPLIT) == (k == "IS")])
    for m in ("ASIA", "LONDON", "NEWYORK"):
        out[m] = stats([t for t in trades if coarse_of(t["fill_dt"]) == m])
        for k in ("IS", "HO"):
            out[f"{m}_{k}"] = stats([t for t in trades if coarse_of(t["fill_dt"]) == m
                                     and (t["fill_dt"] < SPLIT) == (k == "IS")])
    for sd in ("long", "short"):
        out[sd] = stats([t for t in trades if t["side"] == sd])
    # T33: side x market x half (long-only screens, side-gap checks)
    out["side_split"] = {f"{m}_{k}_{sd}": stats([t for t in trades if coarse_of(t["fill_dt"]) == m and t["side"] == sd
                                                 and (t["fill_dt"] < SPLIT) == (k == "IS")])
                         for m in ("ASIA", "LONDON", "NEWYORK") for k in ("IS", "HO") for sd in ("long", "short")}
    for y in sorted({t["fill_dt"].year for t in trades}):
        out[str(y)] = stats([t for t in trades if t["fill_dt"].year == y])
    kinds = Counter(e["kind"] for e in events)
    out["event_counts"] = dict(kinds)
    out["rejected_by_reason"] = dict(Counter(e.get("reason") for e in events if e["kind"] == "rejected"))
    out["skipped_by_reason"] = dict(Counter(e.get("reason") for e in events if e["kind"] == "skipped"))
    out["armed_not_filled"] = kinds.get("armed", 0) - kinds.get("open", 0)
    rs = sorted(t["r"] for t in trades)
    if rs:
        q = lambda f: rs[min(len(rs) - 1, int(f * len(rs)))]
        out["r_quartiles"] = {"p25": q(0.25), "median": q(0.5), "p75": q(0.75)}
    amb = [t for t in trades if t.get("entry_bar_ambiguous")]
    out["entry_bar_ambiguous"] = {"n": len(amb), "R_swing_if_won": 2.0 * len(amb)}
    out["fill_bar_wins"] = sum(1 for t in trades if t["outcome"] == "win" and t["exit_dt"] == t["fill_dt"])
    out["fill_bar_losses"] = sum(1 for t in trades if t["outcome"] == "loss" and t["exit_dt"] == t["fill_dt"])
    months = sorted({t["fill_dt"].strftime("%Y-%m") for t in trades})
    out["by_month"] = {m: stats([t for t in trades if t["fill_dt"].strftime("%Y-%m") == m]) for m in months}
    out["market_year"] = {f"{m}_{y}": stats([t for t in trades if coarse_of(t["fill_dt"]) == m and t["fill_dt"].year == y])
                          for m in ("ASIA", "LONDON", "NEWYORK") for y in sorted({t["fill_dt"].year for t in trades})}
    srt = sorted((t["rr"] for t in trades), reverse=True)
    k5 = max(1, len(srt) // 20) if srt else 0
    out["top5pct"] = {"n": k5, "sum_rr": round(sum(srt[:k5]), 2), "gross_rr": round(sum(srt), 2)}
    # T37: phantoms (filter_action=phantom) — the flagged trades that ran but were not booked.
    # gain of phantoming = -(their net R); the same per-market / per-half split as the trades.
    ph = [{**p, "fill_dt": p["fill_dt"]} for p in phantoms_of(events)]
    if ph or over.get("filter_action") == "phantom" or cfg["strategy"].get("filter_action") == "phantom":
        P = {"ALL": stats(ph)}
        for k in ("IS", "HO"):
            P[k] = stats([t for t in ph if (t["fill_dt"] < SPLIT) == (k == "IS")])
        for m in ("ASIA", "LONDON", "NEWYORK"):
            P[m] = stats([t for t in ph if coarse_of(t["fill_dt"]) == m])
            for k in ("IS", "HO"):
                P[f"{m}_{k}"] = stats([t for t in ph if coarse_of(t["fill_dt"]) == m
                                       and (t["fill_dt"] < SPLIT) == (k == "IS")])
        for sd in ("long", "short"):
            P[sd] = stats([t for t in ph if t["side"] == sd])
        P["by_reason"] = dict(Counter(str(t.get("phantom")) for t in ph))
        P["market_year"] = {f"{m}_{y}": stats([t for t in ph if coarse_of(t["fill_dt"]) == m
                                               and t["fill_dt"].year == y])
                            for m in ("ASIA", "LONDON", "NEWYORK") for y in sorted({t["fill_dt"].year for t in ph})}
        out["PHANTOM"] = P
    if a.phantoms_out:
        import csv as _csv
        with a.phantoms_out.open("w", newline="") as f:
            w = _csv.writer(f)
            w.writerow(["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr",
                        "outcome", "exit_kind", "bars_held", "vol24", "setup_dt", "phantom", "net_rr"])
            for t in ph:
                w.writerow([t["fill_dt"], t.get("exit_dt"), t["side"], coarse_of(t["fill_dt"]), t["entry"],
                            t["stop"], t["tp"], t["r"], round(t["rr"], 4), t["outcome"], t["exit_kind"],
                            t.get("bars_held"), t.get("vol24"), t.get("setup_dt"), t.get("phantom"),
                            round(net_rr(t), 4)])
    if a.trades_out:
        import csv as _csv
        from src.state_machine import VP_COLS, VPB_COLS, VPS_COLS, VPL_COLS, VPX_COLS, vp_vals
        # T47.VP10 (v0.50.0): the VP_COLS are appended only when vp_tp_mode is on, so an OFF
        # trade list keeps its pre-0.50 bytes (identity checks compare files with cmp).
        # T47.VP13 (v0.51.0): likewise VPB_COLS only under strategy_mode vp_balance.
        xcols = (list(VP_COLS) if cfg["strategy"].get("vp_tp_mode", "off") != "off" else []) \
            + (list(VPB_COLS) if cfg["strategy"].get("strategy_mode", "default") == "vp_balance" else []) \
            + (list(VPS_COLS) if cfg["strategy"].get("vp_stop_mode", "off") != "off" else []) \
            + (list(VPL_COLS) if cfg["strategy"].get("strategy_mode", "default") == "vp_level" else []) \
            + (list(VPX_COLS) if cfg["strategy"].get("vp_exit_mode", "off") != "off" else [])   # VP-X1
        vp_on = bool(xcols)
        with a.trades_out.open("w", newline="") as f:
            w = _csv.writer(f)
            w.writerow(["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr",
                        "outcome", "exit_kind", "bars_held", "vol24", "setup_dt", "net_rr"]
                       + xcols)
            for t in trades:
                w.writerow([t["fill_dt"], t.get("exit_dt"), t["side"], coarse_of(t["fill_dt"]), t["entry"],
                            t["stop"], t["tp"], t["r"], round(t["rr"], 4), t["outcome"], t["exit_kind"],
                            t.get("bars_held"), t.get("vol24"), t.get("setup_dt"), round(net_rr(t), 4)]
                           + (vp_vals(t, xcols) if vp_on else []))
    a.output.write_text(json.dumps(out, indent=2, default=str) + "\n")
    s = out["ALL"]
    print(f"[{out['code_version']}] cell {a.cell} {over}: {s['n']}t WR {s['wr']} net {s['net']:+.1f} "
          f"IS {out['IS']['net']:+.1f} HO {out['HO']['net']:+.1f} gates {dict(gates)}"
          + (f" | phantoms {out['PHANTOM']['ALL']['n']}t net {out['PHANTOM']['ALL']['net']:+.1f}"
             if "PHANTOM" in out else ""))


if __name__ == "__main__":
    main()
