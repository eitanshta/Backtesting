"""T31.X1 — the NO-TARGET hold, re-scored on one market's trade stream (pre-registered P2-X).

Variants (stop unchanged in all):
  base        the recorded trades (1R TP, flattened at the window close)
  X1a         no target, flattened at the trading-day end (09:30 ET; a NY 09:30-16:00 stream ends
              at its own window close), 480-bar hold cap (the engine default)
  X1a_nocap   X1a without the 480-bar cap (descriptive: what the cap truncates)
  X1b         no target, flattened at the window close
  X1c / X1d   TP 3R / 5R, day-end flatten, 480-bar cap
Walk, adverse bound and fill-bar handling = scripts/t27_rescore.py (identity replay checked there).
Friction = $2.86 commission + 1 tick on every non-TP exit; the slippage-stress rows use 4 ticks on
every flatten and 2 ticks on every stop. Every metric P2-X needs is reported per variant.

  python scripts/t31_x1.py --trades reports/grid_sweep/T31_lab_asia_trades.csv \\
      --config config/t31_asia.yaml --output reports/grid_sweep/T31_x1_asia.json
"""
from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scripts.t27_rescore as rs                       # noqa: E402
from scripts.bar_window import load_window, SOURCES, FR  # noqa: E402
from src.sessions import flatten_pred, day_pred        # noqa: E402
from src.version import code_version                   # noqa: E402

SPLIT = datetime(2023, 6, 1)


def cost(t, kind, flat_ticks=1.0, stop_ticks=1.0):
    usd = t["r"] * FR["point_value"]
    if kind == "TP":
        slip = 0.0
    elif kind == "SL":
        slip = stop_ticks * FR["tick"] * FR["point_value"]
    else:
        slip = flat_ticks * FR["tick"] * FR["point_value"]
    return (FR["commission_rt"] + slip) / usd


def maxdd(xs):
    peak = cur = dd = 0.0
    for x in xs:
        cur += x
        peak = max(peak, cur)
        dd = max(dd, peak - cur)
    return round(dd, 1)


def max_consec_losses(rows):
    best = cur = 0
    for r in rows:
        cur = cur + 1 if r["rr"] < 0 else 0
        best = max(best, cur)
    return best


def pct(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(f * (len(xs) - 1)))] if xs else None


def summarize(rows, base_rows=None):
    n = len(rows)
    out = {"n": n, "wr": round(100 * sum(r["rr"] > 0 for r in rows) / n, 1) if n else 0,
           "gross": round(sum(r["rr"] for r in rows), 1), "net": round(sum(r["net"] for r in rows), 1),
           "dd": maxdd([r["net"] for r in rows])}
    for k in ("IS", "HO"):
        sub = [r for r in rows if r["split"] == k]
        out[k] = {"n": len(sub), "net": round(sum(r["net"] for r in sub), 1), "dd": maxdd([r["net"] for r in sub])}
    out["years"] = {y: round(sum(r["net"] for r in rows if r["year"] == y), 1) for y in sorted({r["year"] for r in rows})}
    best_y = max(out["years"], key=out["years"].get)
    out["net_ex_best_year"] = round(out["net"] - out["years"][best_y], 1)
    out["best_year"] = best_y
    out["by_exit_kind"] = {}
    for kd in sorted({r["kind"] for r in rows}):
        sub = [r for r in rows if r["kind"] == kd]
        out["by_exit_kind"][kd] = {"n": len(sub), "net": round(sum(r["net"] for r in sub), 1)}
    flats = [r["rr"] for r in rows if r["kind"] == "flatten"]
    out["flatten_rr_quartiles"] = None if not flats else {"p25": pct(flats, .25), "median": pct(flats, .5), "p75": pct(flats, .75)}
    out["max_consec_losses"] = max_consec_losses(rows)
    months = {}
    for r in rows:
        months[r["month"]] = months.get(r["month"], 0.0) + r["net"]
    out["worst_3_months"] = sorted(((m, round(v, 1)) for m, v in months.items()), key=lambda kv: kv[1])[:3]
    bars = [r["bars"] for r in rows]
    out["hold_bars"] = {"median": statistics.median(bars) if bars else None, "p90": pct(bars, .9)}
    for sd in ("long", "short"):
        out[sd] = round(sum(r["net"] for r in rows if r["side"] == sd), 1)
    out["ambiguous"] = sum(1 for r in rows if r["amb"])
    out["net_slip_stress"] = round(sum(r["net_stress"] for r in rows), 1)
    for k in ("IS", "HO"):
        out[k]["net_slip_stress"] = round(sum(r["net_stress"] for r in rows if r["split"] == k), 1)
    if base_rows is not None:
        gain = out["net"] - sum(b["net"] for b in base_rows)
        order = sorted(range(n), key=lambda i: rows[i]["rr"], reverse=True)[:max(1, n // 20)]
        top_gain = sum(rows[i]["net"] - base_rows[i]["net"] for i in order)
        out["gain_vs_base"] = round(gain, 1)
        out["top5pct_share_of_gain"] = round(top_gain / gain, 3) if gain else None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trades", required=True, type=Path)
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--output", type=Path)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    wins = cfg["session"].get("windows") or []
    ny_stream = any(str(w[0]) == "09:30" for w in wins)
    trades = rs.load_trades(a.trades)
    lo = min(t["fill_dt"] for t in trades).replace(hour=0, minute=0) - timedelta(days=5)
    bars, _ = load_window(lo, datetime(2026, 10, 2), SOURCES)
    dts = [b.dt for b in bars]
    win_p, day_p = flatten_pred(cfg), (flatten_pred(cfg) if ny_stream else day_pred(cfg))
    V = [("base", 1.0, win_p, 480), ("X1a", 0.0, day_p, 480), ("X1a_nocap", 0.0, day_p, 10 ** 9),
         ("X1b", 0.0, win_p, 480), ("X1c_3R", 3.0, day_p, 480), ("X1d_5R", 5.0, day_p, 480)]
    out = {"code_version": code_version(), "trades_csv": str(a.trades), "config": str(a.config),
           "ny_stream": ny_stream, "variants": {}}
    base_rows = None
    for name, k, pred, cap in V:
        rs.IN_WINDOW, rs.MAX_HOLD = pred, cap
        rows = []
        for t in trades:
            sh = t["side"] == "short"
            same_bar = t["exit_dt"] is not None and t["exit_dt"].replace(second=0, microsecond=0) == t["fill_bar"]
            if same_bar:
                rr, ex, kind, amb = t["rr"], t["exit_dt"], ("SL" if t["outcome"] == "loss" else t["outcome"]), False
            else:
                tp = (float("-inf") if sh else float("inf")) if k == 0 else (t["entry"] - k * t["r"] if sh else t["entry"] + k * t["r"])
                rr, ex, kind, amb = rs.walk(t, bars, dts, tp)
            i0 = bisect.bisect_left(dts, t["fill_bar"])
            i1 = bisect.bisect_left(dts, ex.replace(second=0, microsecond=0)) if ex else i0
            rows.append({"rr": rr, "net": rr - cost(t, kind), "net_stress": rr - cost(t, kind, 4.0, 2.0),
                         "kind": kind, "amb": amb, "bars": i1 - i0, "year": t["year"], "side": t["side"],
                         "month": t["fill_dt"].strftime("%Y-%m"), "split": "IS" if t["fill_dt"] < SPLIT else "HO"})
        if name == "base":
            base_rows = rows
            mism = sum(1 for r, t in zip(rows, trades) if abs(r["rr"] - t["rr"]) > 1e-6)
            out["base_replay_mismatch"] = mism
        res = summarize(rows, None if name == "base" else base_rows)
        out["variants"][name] = res
        print(f"{name:<10} n {res['n']} WR {res['wr']} net {res['net']:+.1f} (IS {res['IS']['net']:+.1f} dd {res['IS']['dd']} | "
              f"HO {res['HO']['net']:+.1f} dd {res['HO']['dd']}) dd {res['dd']} gain {res.get('gain_vs_base')} top5% "
              f"{res.get('top5pct_share_of_gain')} exBest {res['net_ex_best_year']} ({res['best_year']}) streak "
              f"{res['max_consec_losses']} stress {res['net_slip_stress']:+.1f} L {res['long']:+.1f} S {res['short']:+.1f}")
        print(f"           years {res['years']}  exits {res['by_exit_kind']}  worst3 {res['worst_3_months']}  hold {res['hold_bars']}")
    print("base replay mismatch:", out["base_replay_mismatch"])
    if a.output:
        a.output.write_text(json.dumps(out, indent=2, default=str) + "\n")
        print(f"wrote {a.output}")


if __name__ == "__main__":
    main()
