"""T27 work order #2, part 1 — re-score the B0 trade stream under four exit variants.

Post-hoc and bar-based: reads the per-trade CSV written by scripts/t27_labels.py and walks
the stitched 1m bars after each fill. No engine change. Variants (short side; long mirrors):

  replay  identity walk (stop, 1R TP) — must reproduce the recorded outcomes; its mismatch
          rate is the sanity check for every other variant
  E1a     flat 2R target
  E1b     structural target: TP at the nearest pool level (room_r * R), room_2r == yes only
  E4      exit at the close of the first bar that closes beyond the protected swing
  E5      exit at the close of the 3rd completed bar after the fill if it is not in the
          trade's favour vs the entry (and the trade had not resolved by then)

Walk (E1a / E1b / E4 / replay): start at the bar AFTER the fill bar; a trade that resolved
ON its fill bar keeps its recorded outcome. Per bar: high >= stop -> loss (-1R); else the
variant's exit test; else low <= TP -> win. A bar reaching both the stop and the TP is a LOSS
(adverse bound) and is counted as "ambiguous". Leaving the 16:00-09:30 window (a bar stamped
09:30-16:00 ET) flattens at that bar's open; a >90-min gap (weekend/holiday) flattens at
the prior bar's close; a 480-bar hold (MAX_HOLD_BARS, fill bar = #1) at that bar's close —
all exactly as src/sim_engine.py _walk_one. Friction = commission on every trade + 1 tick
slippage on every exit that is not a take-profit (src/perf.py, NQ economics).

  python scripts/t27_rescore.py --trades reports/grid_sweep/T27_L_base_trades.csv \\
      --output reports/grid_sweep/T27_E_rescore.json
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES, FR   # noqa: E402
from src.version import code_version                     # noqa: E402

SPLIT = datetime(2023, 6, 1)
MAX_HOLD = 480
SESSION_GAP_MIN = 90                           # src/sim_engine.py


def fric(r, tp_exit):
    usd = r * FR["point_value"]
    slip = 0.0 if tp_exit else FR["slippage_ticks"] * FR["tick"] * FR["point_value"]
    return (FR["commission_rt"] + slip) / usd


IN_WINDOW = None                               # set from --config (src.sessions.flatten_pred)


def in_window(dt):
    if IN_WINDOW is not None:
        return IN_WINDOW(dt)
    m = dt.hour * 60 + dt.minute
    return not (9 * 60 + 30 <= m < 16 * 60)


def walk(t, bars, dts, tp, exit_test=None):
    """Returns (rr, exit_dt, kind, ambiguous)."""
    sh = t["side"] == "short"
    e, st, r = t["entry"], t["stop"], t["r"]
    i = bisect.bisect_left(dts, t["fill_bar"]) + 1
    span = 1                                   # the fill bar is bar #1, as in the engine
    while i < len(bars):
        b = bars[i]
        span += 1
        if (b.dt - bars[i - 1].dt).total_seconds() > SESSION_GAP_MIN * 60:
            px = bars[i - 1].c                 # session gap -> flatten at the PRIOR bar's close
            return ((e - px) if sh else (px - e)) / r, bars[i - 1].dt, "flatten", False
        if not in_window(b.dt):
            rr = ((e - b.o) if sh else (b.o - e)) / r
            return rr, b.dt, "flatten", False
        sl = (b.h >= st) if sh else (b.l <= st)
        hit = (b.l <= tp) if sh else (b.h >= tp)
        if sl:
            return -1.0, b.dt, "SL", hit
        if exit_test is not None:
            px = exit_test(b, span)
            if px is not None:
                return ((e - px) if sh else (px - e)) / r, b.dt, "exit", False
        if hit:
            return abs(tp - e) / r, b.dt, "TP", False
        if span >= MAX_HOLD:
            return ((e - b.c) if sh else (b.c - e)) / r, b.dt, "flatten", False
        i += 1
    return 0.0, None, "eod", False


def load_trades(path):
    out = []
    for row in csv.DictReader(open(path)):
        t = {k: row[k] for k in row}
        for k in ("entry", "stop", "tp", "r", "rr", "net_r"):
            t[k] = float(row[k])
        for k in ("prot_swing", "room_r"):
            t[k] = float(row[k]) if row[k] not in ("", "None") else None
        t["fill_dt"] = datetime.fromisoformat(row["fill_dt"])
        t["fill_bar"] = t["fill_dt"].replace(second=0, microsecond=0)
        t["exit_dt"] = datetime.fromisoformat(row["exit_dt"]) if row["exit_dt"] not in ("", "None") else None
        t["year"] = int(row["year"])
        t["setup_dt"] = datetime.fromisoformat(row["setup_dt"]) if row.get("setup_dt") not in (None, "", "None") else None
        out.append(t)
    return out


def summarize(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    win = sum(1 for x in rows if x["new_rr"] > 0)
    g = sum(x["new_rr"] for x in rows)
    net = sum(x["new_net"] for x in rows)
    act = sum(x["net_r"] for x in rows)
    ch = sum(1 for x in rows if x["changed"])
    return {"n": n, "wr": round(100 * win / n, 1), "gross": round(g, 1), "net": round(net, 1),
            "actual_net": round(act, 1), "delta": round(net - act, 1), "changed_share": round(ch / n, 3)}


def cuts(rows):
    out = {"ALL": summarize(rows)}
    for k in ("IS", "HO"):
        out[k] = summarize([x for x in rows if x["split"] == k])
    for m in ("ASIA", "LONDON"):
        out[m] = summarize([x for x in rows if x["market"] == m])
    for y in sorted({x["year"] for x in rows}):
        out[str(y)] = summarize([x for x in rows if x["year"] == y])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trades", required=True, type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--config", type=Path, help="flatten at THIS config's window closes (default 16:00-09:30)")
    a = ap.parse_args()
    global IN_WINDOW
    if a.config:
        import yaml
        from src.sessions import flatten_pred
        IN_WINDOW = flatten_pred(yaml.safe_load(open(a.config)))
    trades = load_trades(a.trades)
    lo = min(t["fill_dt"] for t in trades).replace(hour=0, minute=0)
    bars, _ = load_window(lo, datetime(2026, 10, 2), SOURCES)
    dts = [b.dt for b in bars]
    print(f"{len(trades)} trades, {len(bars)} bars")

    res = {"code_version": code_version(), "trades_csv": str(a.trades), "trades": len(trades)}
    print(f"[{res['code_version']}]")
    variants = {}

    def finish(name, t, rr, kind, amb):
        tp_exit = kind == "TP"
        new_net = rr - fric(t["r"], tp_exit)
        changed = abs(rr - t["rr"]) > 1e-9
        variants.setdefault(name, []).append({**t, "new_rr": rr, "new_net": new_net, "kind": kind,
                                              "amb": amb, "changed": changed})

    res["variant_names"] = ["replay", "E1a", "E1b", "E4", "E5", "K6", "K6c"]
    # K6 (T31): hourly / daily structure for the HTF targets
    hours, days = {}, {}
    for b in bars:
        hk = b.dt.replace(minute=0, second=0, microsecond=0)
        h = hours.setdefault(hk, [b.h, b.l]); h[0], h[1] = max(h[0], b.h), min(h[1], b.l)
        a18 = b.dt.replace(hour=18, minute=0, second=0, microsecond=0)
        dk = a18 if a18 <= b.dt else a18 - timedelta(days=1)
        d = days.setdefault(dk, [b.h, b.l]); d[0], d[1] = max(d[0], b.h), min(d[1], b.l)
    hkeys, dkeys = sorted(hours), sorted(days)

    def prev_of(keys, table, k):
        j = bisect.bisect_left(keys, k) - 1
        return None if j < 0 else table[keys[j]]
    for t in trades:
        sh = t["side"] == "short"
        same_bar = t["exit_dt"] is not None and t["exit_dt"].replace(second=0, microsecond=0) == t["fill_bar"]
        tp1 = t["tp"]
        # replay
        if same_bar:
            finish("replay", t, t["rr"], "recorded", False)
        else:
            rr, _, kind, amb = walk(t, bars, dts, tp1)
            finish("replay", t, rr, kind, amb)
        # E1a
        tp2 = t["entry"] - 2 * t["r"] if sh else t["entry"] + 2 * t["r"]
        if same_bar:
            finish("E1a", t, t["rr"], "recorded", False)
        else:
            rr, _, kind, amb = walk(t, bars, dts, tp2)
            finish("E1a", t, rr, kind, amb)
        # E1b
        if t["room_2r"] == "yes" and t["room_r"] is not None:
            tpb = t["entry"] - t["room_r"] * t["r"] if sh else t["entry"] + t["room_r"] * t["r"]
            if same_bar:
                finish("E1b", t, t["rr"], "recorded", False)
            else:
                rr, _, kind, amb = walk(t, bars, dts, tpb)
                finish("E1b", t, rr, kind, amb)
        # E4
        ps = t["prot_swing"]
        if same_bar or ps is None:
            finish("E4", t, t["rr"], "recorded", False)
        else:
            test = (lambda b, span, ps=ps: b.c if b.c > ps else None) if sh else \
                   (lambda b, span, ps=ps: b.c if b.c < ps else None)
            rr, _, kind, amb = walk(t, bars, dts, tp1, test)
            finish("E4", t, rr, kind, amb)
        # K6: TP at the previous hour's opposite extreme (short: its low) if >= 1R, else 1R;
        # K6c: the same with the previous trading day's low/high
        if t["setup_dt"] is not None:
            hk = t["setup_dt"].replace(minute=0, second=0, microsecond=0)
            a18 = t["setup_dt"].replace(hour=18, minute=0, second=0, microsecond=0)
            dk = a18 if a18 <= t["setup_dt"] else a18 - timedelta(days=1)
            for name, ref in (("K6", prev_of(hkeys, hours, hk)), ("K6c", prev_of(dkeys, days, dk))):
                tpx = tp1
                if ref is not None:
                    lvl = ref[1] if sh else ref[0]
                    dist = (t["entry"] - lvl) if sh else (lvl - t["entry"])
                    if dist >= t["r"]:
                        tpx = lvl
                if same_bar:
                    finish(name, t, t["rr"], "recorded", False)
                else:
                    rr, _, kind, amb = walk(t, bars, dts, tpx)
                    finish(name, t, rr, kind, amb)
        # E5
        i_f = bisect.bisect_left(dts, t["fill_bar"])
        if i_f + 3 < len(bars) and t["exit_dt"] is not None and t["exit_dt"] > bars[i_f + 3].dt \
                and in_window(bars[i_f + 3].dt):
            b3 = bars[i_f + 3]
            bad = (b3.c >= t["entry"]) if sh else (b3.c <= t["entry"])
            if bad:
                rr = ((t["entry"] - b3.c) if sh else (b3.c - t["entry"])) / t["r"]
                finish("E5", t, rr, "exit", False)
                continue
        finish("E5", t, t["rr"], "recorded", False)

    for name, rows in variants.items():
        out = cuts(rows)
        out["ambiguous"] = {"n": sum(1 for x in rows if x["amb"])}
        res[name] = out
        print(f"\n== {name}")
        for k, v in out.items():
            if k == "ambiguous" or not v.get("n"):
                continue
            print(f"  {k:<7} n {v['n']:>6}  WR {v['wr']:5.1f}  gross {v['gross']:>+8.1f}  net {v['net']:>+8.1f}"
                  f"  actual {v['actual_net']:>+8.1f}  delta {v['delta']:>+7.1f}  changed {v['changed_share']:.3f}")

    # replay sanity
    rep = variants["replay"]
    mism = [x for x in rep if abs(x["new_rr"] - x["rr"]) > 1e-6]
    res["replay_mismatch"] = {"n": len(mism), "share": round(len(mism) / len(rep), 4),
                              "examples": [{k: str(x[k]) for k in ("fill_dt", "exit_dt", "side", "outcome", "rr")}
                                           | {"new_rr": x["new_rr"], "kind": x["kind"]} for x in mism[:8]]}
    print(f"\nREPLAY mismatch: {len(mism)} / {len(rep)}")

    # E1a ambiguous upper bound (each ambiguous bar resolved as +2 instead of -1)
    for name in ("E1a", "E1b"):
        rows = variants.get(name, [])
        amb = [x for x in rows if x["amb"]]
        gain = sum(x["new_net"] - x["net_r"] for x in rows)
        swing = 0.0
        for x in amb:
            tpR = 2.0 if name == "E1a" else x["room_r"]
            swing += tpR + 1.0
        res[name]["ambiguous"] = {"n": len(amb), "R_swing_if_resolved_as_wins": round(swing, 1),
                                  "total_delta": round(gain, 1)}
        print(f"{name} ambiguous bars: {len(amb)}  swing if wins {swing:+.1f}R  vs total delta {gain:+.1f}R")

    # E1a splits
    e1a = variants["E1a"]
    res["E1a"]["by_wick_small"] = {v: summarize([x for x in e1a if x["wick_small"] == v]) for v in ("yes", "no")}
    res["E1a"]["by_R"] = {nm: summarize([x for x in e1a if lo_ <= x["r"] < hi_])
                          for nm, lo_, hi_ in (("<8", 0, 8), ("8-12", 8, 12), ("12-16", 12, 16), (">=16", 16, 1e9))}
    # E4 mechanism
    e4 = variants["E4"]
    saved = [x for x in e4 if x["outcome"] == "loss" and x["new_rr"] > x["rr"] + 1e-9]
    killed = [x for x in e4 if x["outcome"] == "win" and x["new_rr"] < x["rr"] - 1e-9]
    res["E4"]["mechanism"] = {"saved_losers": len(saved), "saved_R": round(sum(x["new_net"] - x["net_r"] for x in saved), 1),
                              "killed_winners": len(killed), "killed_R": round(sum(x["new_net"] - x["net_r"] for x in killed), 1)}
    print(f"E4 mechanism: {res['E4']['mechanism']}")
    e5 = variants["E5"]
    s5 = [x for x in e5 if x["outcome"] == "loss" and x["new_rr"] > x["rr"] + 1e-9]
    k5 = [x for x in e5 if x["outcome"] == "win" and x["new_rr"] < x["rr"] - 1e-9]
    res["E5"]["mechanism"] = {"saved_losers": len(s5), "saved_R": round(sum(x["new_net"] - x["net_r"] for x in s5), 1),
                              "killed_winners": len(k5), "killed_R": round(sum(x["new_net"] - x["net_r"] for x in k5), 1)}
    print(f"E5 mechanism: {res['E5']['mechanism']}")

    if a.output:
        a.output.write_text(json.dumps(res, indent=2, default=str) + "\n")
        print(f"wrote {a.output}")


if __name__ == "__main__":
    main()
