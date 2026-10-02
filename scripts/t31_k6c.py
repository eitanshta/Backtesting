"""T31.K6c stage 2 — the previous-trading-day target, re-scored on one market's trade stream.

Variants (short side; long mirrors). d = distance from the entry to the previous trading day's
low, in R:
  base   the recorded trades (1R)
  K6c    TP at the PD low if d >= 1, else 1R
  cap3   TP at min(d, 3) R if d >= 1, else 1R
  band   TP at the PD low only if 1 <= d <= 3, else 1R
  K6c_dayflat  K6c, but the trade is NOT flattened at the window close — only at the
               trading-day end (session.flatten "day"): how much the window close truncates
               the far target (descriptive)
Same walk, friction and adverse bound as scripts/t27_rescore.py (identity replay checked there).

  python scripts/t31_k6c.py --trades reports/grid_sweep/T31_lab_asia_trades.csv \\
      --config config/t31_asia.yaml --output reports/grid_sweep/T31_k6c_asia.json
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
from scripts.bar_window import load_window, SOURCES    # noqa: E402
from src.sessions import flatten_pred, day_pred        # noqa: E402
from src.version import code_version                   # noqa: E402

SPLIT = datetime(2023, 6, 1)


def q(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return {"p25": xs[int(.25 * (len(xs) - 1))], "median": statistics.median(xs), "p75": xs[int(.75 * (len(xs) - 1))]}


def summ(rows):
    if not rows:
        return {"n": 0}
    return {"n": len(rows), "wr": round(100 * sum(r["rr"] > 0 for r in rows) / len(rows), 1),
            "gross": round(sum(r["rr"] for r in rows), 1), "net": round(sum(r["net"] for r in rows), 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trades", required=True, type=Path)
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--output", type=Path)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    trades = rs.load_trades(a.trades)
    lo = min(t["fill_dt"] for t in trades).replace(hour=0, minute=0) - timedelta(days=5)
    bars, _ = load_window(lo, datetime(2026, 10, 2), SOURCES)
    dts = [b.dt for b in bars]
    days = {}
    for b in bars:
        a18 = b.dt.replace(hour=18, minute=0, second=0, microsecond=0)
        dk = a18 if a18 <= b.dt else a18 - timedelta(days=1)
        d = days.setdefault(dk, [b.h, b.l])
        d[0], d[1] = max(d[0], b.h), min(d[1], b.l)
    dkeys = sorted(days)

    def pd_dist(t):
        a18 = t["setup_dt"].replace(hour=18, minute=0, second=0, microsecond=0)
        dk = a18 if a18 <= t["setup_dt"] else a18 - timedelta(days=1)
        j = bisect.bisect_left(dkeys, dk) - 1
        if j < 0:
            return None, None
        h, l = days[dkeys[j]]
        lvl = l if t["side"] == "short" else h
        return lvl, ((t["entry"] - lvl) if t["side"] == "short" else (lvl - t["entry"])) / t["r"]

    out = {"code_version": code_version(), "trades_csv": str(a.trades), "config": str(a.config)}
    res = {}
    for name, rule, flat in (("base", None, "window"), ("K6c", "k6c", "window"), ("cap3", "cap3", "window"),
                             ("band", "band", "window"), ("K6c_dayflat", "k6c", "day")):
        rs.IN_WINDOW = flatten_pred(cfg) if flat == "window" else day_pred(cfg)
        rows = []
        for t in trades:
            sh = t["side"] == "short"
            lvl, d = pd_dist(t)
            same_bar = t["exit_dt"] is not None and t["exit_dt"].replace(second=0, microsecond=0) == t["fill_bar"]
            k = 1.0
            if rule and d is not None and d >= 1.0:
                if rule == "k6c":
                    k = d
                elif rule == "cap3":
                    k = min(d, 3.0)
                elif rule == "band" and d <= 3.0:
                    k = d
            tp = t["entry"] - k * t["r"] if sh else t["entry"] + k * t["r"]
            if rule is None or same_bar:
                rr, kind, amb, ex = t["rr"], ("recorded" if same_bar else t["outcome"]), False, t["exit_dt"]
                if rule is None and not same_bar:
                    rr, ex, kind, amb = rs.walk(t, bars, dts, tp)
            else:
                rr, ex, kind, amb = rs.walk(t, bars, dts, tp)
            i0 = bisect.bisect_left(dts, t["fill_bar"])
            i1 = bisect.bisect_left(dts, ex.replace(second=0, microsecond=0)) if ex else i0
            rows.append({"rr": rr, "net": rr - rs.fric(t["r"], kind == "TP"), "kind": kind, "amb": amb,
                         "target_r": k, "pd_dist_r": d, "bars": i1 - i0, "year": t["year"],
                         "split": "IS" if t["fill_dt"] < SPLIT else "HO", "side": t["side"], "actual_net": t["net_r"]})
        r = {"ALL": summ(rows)}
        for k_ in ("IS", "HO"):
            r[k_] = summ([x for x in rows if x["split"] == k_])
        for sd in ("long", "short"):
            r[sd] = summ([x for x in rows if x["side"] == sd])
        r["years"] = {y: summ([x for x in rows if x["year"] == y]) for y in sorted({x["year"] for x in rows})}
        r["by_exit_kind"] = {kd: summ([x for x in rows if x["kind"] == kd]) for kd in sorted({x["kind"] for x in rows})}
        r["target_r_quartiles"] = q([x["target_r"] for x in rows if x["target_r"] > 1.0])
        r["extended_targets"] = sum(1 for x in rows if x["target_r"] > 1.0)
        r["bars_to_exit_quartiles"] = q([x["bars"] for x in rows])
        amb = [x for x in rows if x["amb"]]
        r["ambiguous"] = {"n": len(amb), "R_swing_if_won": round(sum(x["target_r"] + 1 for x in amb), 1)}
        res[name] = r
        print(f"{name:<12} n {r['ALL']['n']} WR {r['ALL']['wr']} net {r['ALL']['net']:+.1f} IS {r['IS']['net']:+.1f} "
              f"HO {r['HO']['net']:+.1f} | long {r['long']['net']:+.1f} short {r['short']['net']:+.1f} | "
              f"extended {r['extended_targets']} target R {r['target_r_quartiles']} | ambiguous {r['ambiguous']}")
        print("   exits:", {k_: (v['n'], v['net']) for k_, v in r["by_exit_kind"].items()},
              "| years:", {y: v['net'] for y, v in r["years"].items()})
    out["variants"] = res
    pdq = q([pd_dist(t)[1] for t in trades])
    out["pd_distance_r_quartiles_all"] = pdq
    print("PD distance in R, all trades:", pdq)
    if a.output:
        a.output.write_text(json.dumps(out, indent=2, default=str) + "\n")
        print(f"wrote {a.output}")


if __name__ == "__main__":
    main()
