"""Build the setup-review data: N winning + N losing S6 trades, each with its candles and events.

Runs S6 (config/current.yaml) through the same engine as every backtest, picks a seeded sample of
wins and losses (half Asia, half London), and writes setups.json for dashboard/setup_review/index.html.

Events per setup: the swept candle, the setup candle, the fair-value gap it closed in (recomputed
from bars: the most recent unbroken 3-candle gap containing the setup close), the line, the trigger
close, the swing the stop sits behind, the fill, and the exit. London also gets the hourly sweep (C2).

    .venv/bin/python dashboard/setup_review/build_setups.py --n 15
"""
from __future__ import annotations

import argparse
import bisect
import copy
import csv
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES   # noqa: E402
from scripts.backtest_sim import run                    # noqa: E402
from src.sessions import session_of, coarse_of          # noqa: E402
from src.version import code_version                    # noqa: E402

RESERVE = datetime(2026, 10, 2)
PAD_BEFORE, PAD_AFTER, MAX_BARS = 12, 12, 900


def dt(s):
    return s if isinstance(s, datetime) else datetime.fromisoformat(str(s))


def find_fvg(bars, i_setup, close):
    """Most recent 3-candle gap (either direction) whose zone holds `close`, not broken by a close
    beyond its far edge before the setup candle. Returns (i1, i3, lo, hi, direction) or None."""
    for i3 in range(i_setup, max(2, i_setup - 240), -1):
        b1, b3 = bars[i3 - 2], bars[i3]
        if b1.h < b3.l:
            lo, hi, d = b1.h, b3.l, "bullish"
        elif b1.l > b3.h:
            lo, hi, d = b3.h, b1.l, "bearish"
        else:
            continue
        if not (lo <= close <= hi):
            continue
        broken = any((bars[k].c < lo if d == "bullish" else bars[k].c > hi)
                     for k in range(i3 + 1, i_setup))
        if not broken:
            return i3 - 2, i3, lo, hi, d
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/current.yaml")
    ap.add_argument("--start", default="2024-10-01")
    ap.add_argument("--pick-from", default="2025-01-01")
    ap.add_argument("--end", default="2026-10-01")
    ap.add_argument("--n", type=int, default=15)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--all-from", help="take EVERY trade filled on/after this date (no sampling)")
    ap.add_argument("--base-csv", nargs="*", default=["research/T45_range_used/runs/OFF_asia.csv",
                                                      "research/T45_range_used/runs/OFF_london.csv"])
    ap.add_argument("--out", default="dashboard/setup_review/setups.json")
    a = ap.parse_args()
    assert dt(a.end) <= RESERVE, "never load the fresh reserve"

    cfg = yaml.safe_load(open(ROOT / a.config))
    bars, _ = load_window(dt(a.start), dt(a.end), SOURCES)
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
    idx = {b.dt: i for i, b in enumerate(bars)}
    dts = [b.dt for b in bars]

    # net R (after costs) from the base trade lists, joined on setup_dt + fill_dt
    net = {}
    for p in a.base_csv:
        for r in csv.DictReader(open(ROOT / p)):
            net[(r["setup_dt"], r["fill_dt"])] = float(r["net_rr"])

    pool = [t for t in trades if dt(t["fill_dt"]) >= dt(a.pick_from) and t["outcome"] in ("win", "loss")]
    rng = random.Random(a.seed)
    picked = []
    if a.all_from:
        picked = [t for t in trades if dt(t["fill_dt"]) >= dt(a.all_from)]
    for outcome in (() if a.all_from else ("win", "loss")):
        for mkt in ("ASIA", "LONDON"):
            cand = [t for t in pool if t["outcome"] == outcome and coarse_of(dt(t["fill_dt"])) == mkt]
            k = (a.n + 1) // 2 if mkt == "ASIA" else a.n // 2
            picked += rng.sample(cand, min(k, len(cand)))
    picked.sort(key=lambda t: dt(t["fill_dt"]))

    out, missing = [], 0
    for t in picked:
        s_dt, b_dt, w_dt, f_dt, x_dt = (dt(t[k]) for k in ("setup_dt", "breakout_dt", "stop_dt",
                                                          "fill_dt", "exit_dt"))
        i_s, i_b, i_w, i_f, i_x = (idx[d] if d in idx else max(0, bisect.bisect_right(dts, d) - 1)
                                   for d in (s_dt, b_dt, w_dt, f_dt, x_dt))   # an exit at a data gap → last bar before it
        side, short = t["side"], t["side"] == "short"
        sb, prev = bars[i_s], bars[i_s - 1]
        fvg = find_fvg(bars, i_s, sb.c)
        lo_i = min(i_s - 1, i_w, fvg[0] if fvg else i_s) - PAD_BEFORE
        hi_i = i_x + PAD_AFTER
        lo_i = max(lo_i, hi_i - MAX_BARS)   # keep the exit; trim far-back context if the window is huge
        win = bars[lo_i:hi_i + 1]
        key = (str(s_dt), str(f_dt))
        if key not in net:
            missing += 1
        ev = [
            {"k": "swept", "t": str(prev.dt), "px": prev.h if short else prev.l,
             "label": "Swept candle",
             "text": f"The candle whose {'high' if short else 'low'} gets taken."},
            {"k": "setup", "t": str(s_dt), "px": sb.h if short else sb.l,
             "label": "Setup candle",
             "text": (f"{'High' if short else 'Low'} pokes {'above' if short else 'below'} the previous "
                      f"candle's {'high' if short else 'low'} and closes back inside.")},
        ]
        if fvg:
            ev.append({"k": "fvg", "t": str(bars[fvg[0]].dt), "t2": str(bars[fvg[1]].dt),
                       "lo": fvg[2], "hi": fvg[3], "label": "Fair-value gap",
                       "text": f"{fvg[4].capitalize()} gap {fvg[2]:.2f}–{fvg[3]:.2f}; the setup closed inside it."})
        ev += [
            {"k": "line", "t": str(s_dt), "px": t["entry"], "label": "Line",
             "text": f"The setup candle's {'low' if short else 'high'}: {t['entry']:.2f}."},
            {"k": "trigger", "t": str(b_dt), "px": bars[i_b].c, "label": "Trigger close",
             "text": f"A candle closes {'below' if short else 'above'} the line. The limit order rests at the line."},
            {"k": "swing", "t": str(w_dt), "px": bars[i_w].h if short else bars[i_w].l,
             "label": "Stop swing",
             "text": f"Nearest swing {'high' if short else 'low'} left of entry; stop 3 pt beyond it at {t['stop']:.2f}."},
            {"k": "fill", "t": str(f_dt), "px": t["entry"], "label": "Fill",
             "text": f"Price returns to the line and fills {side} at {t['entry']:.2f}. Risk {t['r']:.2f} pt."},
            {"k": "exit", "t": str(bars[i_x].dt), "px": t["exit_px"], "label": "Exit",
             "text": {"TP": "Target hit at 1R.", "SL": "Stop hit.", "session_end": "Flattened at the window close.", "session_gap": "Flattened at a data gap."}.get(t["exit_kind"], f"Closed ({t['exit_kind']}).")
             + f" {t['bars_held']} min in the trade."},
        ]
        if coarse_of(f_dt) == "LONDON":
            h0 = s_dt.replace(minute=0)
            ph = [b for b in bars[idx.get(h0 - timedelta(hours=1), i_s) : idx.get(h0, i_s)]]
            if ph:
                lvl = max(b.h for b in ph) if short else min(b.l for b in ph)
                ev.insert(0, {"k": "c2", "t": str(h0 - timedelta(hours=1)), "t2": str(h0 - timedelta(minutes=1)),
                              "px": lvl, "label": "Hourly sweep (C2)",
                              "text": f"The previous hour's {'high' if short else 'low'} {lvl:.2f}, which the "
                                      f"forming hour must sweep before a London setup counts."})
        out.append({
            "id": f"{f_dt:%Y%m%d-%H%M}-{side[0]}",
            "side": side, "market": coarse_of(f_dt), "session": session_of(f_dt),
            "outcome": t["outcome"], "exit_kind": t["exit_kind"], "rr": t["rr"],
            "net_r": net.get(key), "entry": t["entry"], "stop": t["stop"], "tp": t["tp"], "r": t["r"],
            "exit_px": t["exit_px"], "fill_dt": str(f_dt), "exit_dt": str(bars[i_x].dt), "bars_held": t["bars_held"],
            "candles": [[str(b.dt), b.o, b.h, b.l, b.c] for b in win],
            "events": ev,
        })

    meta = {"config": a.config, "code_version": code_version(), "built": datetime.now().isoformat(timespec="seconds"),
            "window": [a.start, a.end], "pick_from": a.all_from or a.pick_from, "seed": a.seed, "n_per_outcome": a.n,
            "mode": "all" if a.all_from else "sample",
            "not_in_base_list": missing}
    payload = json.dumps({"meta": meta, "setups": out}, separators=(",", ":"))
    (ROOT / a.out).write_text(payload)
    tpl = Path(__file__).with_name("template.html")
    if tpl.exists():   # the published page = template + inlined data
        Path(__file__).with_name("index.html").write_text(
            tpl.read_text().replace("/*__DATA__*/{}", payload.replace("</", "<\\/")))
    print(f"{len(out)} setups ({sum(s['outcome'] == 'win' for s in out)} wins) → {a.out}; "
          f"not matched in base list: {missing}; code {meta['code_version']}")


if __name__ == "__main__":
    main()
