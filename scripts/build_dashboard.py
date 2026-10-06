"""Build the data files behind the strategy-versions dashboard (dashboard/index.html).

Re-runs every strategy version in scripts/version_report.py VERSIONS on the same yardstick
(bars 2020-01-01 -> 2026-10-01, `same_bar_tp: defer`, NQ $20/pt, $2.86 RT, 1 tick slippage on
non-TP exits, IS < 2023-06-01 <= HO, three markets) and writes:

  dashboard/data/versions.json        stats per version (ALL/IS/HO, 3 markets, per year, equity curve)
                                      + the plain-language content from dashboard/content.yaml
  dashboard/data/trades_<id>.json     one compact row per trade (see TRADE_FIELDS)
  dashboard/data/daily.json           daily session candles + prior-close VIX9D/VIX (pattern explorer)
  dashboard/data/tf/60m.txt, 15m.txt, 5m_<YYYY>.txt   full-coverage candles for the zoomable explorer
  dashboard/data/bars/<YYYY-MM>.txt   the 1m bars any trade chart needs: BAR_FORMAT records,
                                      zlib-compressed, base64 (artifacts do not serve .bin)

Bars from the fresh reserve (2026-10-02 on) are never loaded.

  .venv/bin/python scripts/build_dashboard.py [--only S6 S6c]
"""
from __future__ import annotations

import argparse
import base64
import copy
import json
import struct
import sys
import zlib
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES, FR   # noqa: E402
from scripts.backtest_sim import run                              # noqa: E402
from scripts.version_report import VERSIONS, table, SPLIT, RESERVE   # noqa: E402
from src.sessions import coarse_of                                # noqa: E402
from src.version import code_version                              # noqa: E402

OUT = ROOT / "dashboard" / "data"
EPOCH = datetime(2020, 1, 1)
PAD_MIN = 15            # context candles before the first marker / after the exit
MAX_SPAN_MIN = 720      # longest chart window; the start is trimmed past this
MARKETS = ["ASIA", "LONDON", "NEWYORK"]
EXIT_KINDS = ["TP", "SL", "session_end", "session_gap", "max_hold", "trail", "breakeven", "data_end", "other"]
OUTCOMES = ["win", "loss", "flatten"]
# one trade row = a list in this order (prices in ticks = price * 4; times in minutes since EPOCH)
TRADE_FIELDS = ["fill", "setup", "trig", "exit", "swing", "fvg", "w0", "w1", "side", "entry",
                "stop", "tp", "exit_px", "fvg_lo", "fvg_hi", "fvg_kind", "prot", "rr", "net",
                "outcome", "exit_kind", "market", "c2", "r_pts"]
# bar record: <I minute> <i open ticks> <h high-open> <h low-open> <h close-open>, little-endian
BAR_FORMAT = "<Iihhh"


def mins(dt):
    return None if dt is None else int((dt - EPOCH).total_seconds() // 60)


def ticks(px):
    return None if px is None else int(round(px * 4))


def net_r(t):
    r_usd = t["r"] * FR["point_value"]
    slip = FR["slippage_ticks"] * FR["tick"] * FR["point_value"] if t["outcome"] in ("loss", "flatten") else 0.0
    return t["rr"] - (FR["commission_rt"] + slip) / r_usd if r_usd else t["rr"]


def c2_applies(st, dt):
    """True when this version's hourly-sweep filter governed a setup at `dt`."""
    if not (st.get("htf_c2_filter") and st.get("htf_c2_tf_min")):
        return False
    wins = st.get("htf_c2_windows")
    if not wins:
        return True
    hm = dt.strftime("%H:%M")
    return any((a <= hm < b) if a < b else (hm >= a or hm < b) for a, b in wins)


def trade_row(t, st):
    side = 1 if t["side"] == "short" else -1
    fvg_dt = None
    if t.get("fvg_age_min") is not None and t.get("setup_dt") is not None:
        fvg_dt = t["setup_dt"] - timedelta(minutes=t["fvg_age_min"])
    c2 = c2_applies(st, t["setup_dt"]) if t.get("setup_dt") else False
    marks = [d for d in (t.get("setup_dt"), t.get("stop_dt"), fvg_dt, t.get("breakout_dt"), t["fill_dt"]) if d]
    w0 = min(marks)
    if c2:   # show the previous clock hour the setup's hour swept
        w0 = min(w0, t["setup_dt"].replace(minute=0) - timedelta(minutes=st["htf_c2_tf_min"]))
    w0 -= timedelta(minutes=PAD_MIN)
    w1 = t["exit_dt"] + timedelta(minutes=PAD_MIN)
    w0 = max(w0, w1 - timedelta(minutes=MAX_SPAN_MIN))
    ek = t.get("exit_kind") or "other"
    return [mins(t["fill_dt"]), mins(t.get("setup_dt")), mins(t.get("breakout_dt")), mins(t["exit_dt"]),
            mins(t.get("stop_dt")), mins(fvg_dt), mins(w0), mins(w1), side, ticks(t["entry"]),
            ticks(t["stop"]), ticks(t["tp"]), ticks(t["exit_px"]), ticks(t.get("fvg_lo")),
            ticks(t.get("fvg_hi")), t.get("fvg_kind"), ticks(t.get("prot_swing")), round(t["rr"], 3),
            round(net_r(t), 3), OUTCOMES.index(t["outcome"]),
            EXIT_KINDS.index(ek) if ek in EXIT_KINDS else EXIT_KINDS.index("other"),
            MARKETS.index(coarse_of(t["fill_dt"])), int(c2), round(t["r"], 2)]


def equity(trades, max_pts=1500):
    """Cumulative net R by trade, total and per market, thinned to <= max_pts points."""
    cum = {"ALL": 0.0, **{m: 0.0 for m in MARKETS}}
    pts = []
    for t in trades:
        n = net_r(t)
        cum["ALL"] += n
        cum[coarse_of(t["fill_dt"])] += n
        pts.append([mins(t["fill_dt"]), *(round(cum[k], 2) for k in ("ALL", *MARKETS))])
    step = max(1, len(pts) // max_pts)
    thin = pts[::step]
    if pts and thin[-1] is not pts[-1]:
        thin.append(pts[-1])
    return thin


def breakdown(trades):
    out = {}
    for m in ["ALL", *MARKETS]:
        sub = trades if m == "ALL" else [t for t in trades if coarse_of(t["fill_dt"]) == m]
        out[m] = {"long": stats([t for t in sub if t["side"] == "long"]),
                  "short": stats([t for t in sub if t["side"] == "short"]),
                  "exits": {k: sum(1 for t in sub if (t.get("exit_kind") or "other") == k) for k in EXIT_KINDS}}
    return out


def write_bars(bars, need):
    by_month = defaultdict(bytearray)
    n = 0
    for b in bars:
        m = mins(b.dt)
        if not need[m]:
            continue
        o = ticks(b.o)
        by_month[b.dt.strftime("%Y-%m")] += struct.pack(BAR_FORMAT, m, o, ticks(b.h) - o, ticks(b.l) - o, ticks(b.c) - o)
        n += 1
    (OUT / "bars").mkdir(parents=True, exist_ok=True)
    for f in [*(OUT / "bars").glob("*.bin"), *(OUT / "bars").glob("*.txt")]:
        f.unlink()
    size = 0
    for k, buf in by_month.items():
        txt = base64.b64encode(zlib.compress(bytes(buf), 9))
        (OUT / "bars" / f"{k}.txt").write_bytes(txt)
        size += len(txt)
    return n, len(by_month), size


def write_daily(bars):
    """Daily (CME session) candles for the pattern explorer: a bar from 18:00 ET belongs to the next
    trading day. Adds the VIX9D/VIX ratio of the prior close when research/T37 has it (T37.B flag)."""
    days = {}
    for b in bars:
        d = (b.dt + timedelta(hours=6)).date()
        x = days.get(d)
        if x is None:
            days[d] = [b.o, b.h, b.l, b.c]
        else:
            x[1] = max(x[1], b.h); x[2] = min(x[2], b.l); x[3] = b.c
    vix = {}
    vp = ROOT / "research/T37/B_vix/flags/daily_vix.csv"
    if vp.exists():
        import csv
        for r in csv.DictReader(open(vp)):
            try:
                vix[r["day"][:10]] = float(r["r9"])
            except (KeyError, ValueError):
                pass
    rows = []
    for d in sorted(days):
        if d.weekday() >= 5 or d >= RESERVE.date():   # the 2026-10-01 18:00 session is partial / reserve-dated
            continue
        o, h, l, c = days[d]
        prev = str(d - timedelta(days=1))   # the close that flags this session ([D-1 18:00, D 18:00))
        rows.append([str(d), round(o, 2), round(h, 2), round(l, 2), round(c, 2), vix.get(prev)])
    (OUT / "daily.json").write_text(json.dumps({"fields": ["day", "o", "h", "l", "c", "vix9d_vix_prior"],
                                                "rows": rows}, separators=(",", ":")))
    return len(rows)


def write_timeframes(bars):
    """Full-coverage aggregated candles for the zoomable explorer: 1h and 15m (one file each) and 5m (one
    file per year), clock-aligned buckets, BAR_FORMAT records, zlib + base64 (same codec as bars/)."""
    out = {}
    for tf in (60, 15, 5):
        agg = {}
        for b in bars:
            m = mins(b.dt)
            k = m - m % tf
            x = agg.get(k)
            if x is None:
                agg[k] = [ticks(b.o), ticks(b.h), ticks(b.l), ticks(b.c), b.dt.year]
            else:
                x[1] = max(x[1], ticks(b.h)); x[2] = min(x[2], ticks(b.l)); x[3] = ticks(b.c)
        groups = defaultdict(bytearray)
        for k in sorted(agg):
            o, h, l, c, y = agg[k]
            groups[str(y) if tf == 5 else "all"] += struct.pack(BAR_FORMAT, k, o, h - o, l - o, c - o)
        (OUT / "tf").mkdir(parents=True, exist_ok=True)
        for g, buf in groups.items():
            name = f"{tf}m.txt" if g == "all" else f"{tf}m_{g}.txt"
            (OUT / "tf" / name).write_bytes(base64.b64encode(zlib.compress(bytes(buf), 9)))
        out[tf] = len(agg)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--daily-only", action="store_true", help="only rewrite dashboard/data/daily.json")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    bars, _ = load_window(EPOCH, RESERVE, SOURCES)
    assert bars[-1].dt < RESERVE, "reserve breached"
    print(f"daily: {write_daily(bars)} sessions; timeframes: {write_timeframes(bars)}", flush=True)
    if a.daily_only:
        return
    need = bytearray(mins(RESERVE) + 1)
    vp = OUT / "versions.json"
    prev = {v["id"]: v for v in json.loads(vp.read_text())["versions"]} if (a.only and vp.exists()) else {}
    res = {"code_version": code_version(), "built": datetime.now().isoformat(timespec="seconds"),
           "window": ["2020-01-01", str(bars[-1].dt)], "split": str(SPLIT.date()),
           "same_bar_tp": "defer", "economics": FR, "trade_fields": TRADE_FIELDS,
           "markets": MARKETS, "exit_kinds": EXIT_KINDS, "outcomes": OUTCOMES,
           "epoch": EPOCH.isoformat(), "bar_format": BAR_FORMAT,
           "versions": []}
    for vid, label, cfgp, over in VERSIONS:
        if a.only and vid not in a.only:
            if vid in prev:
                res["versions"].append(prev[vid])
            continue
        cfg = yaml.safe_load(open(ROOT / cfgp))
        cfg["strategy"].update(over)
        trades, _, st = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
        rows = [trade_row(t, st) for t in trades]
        for r in rows:
            need[r[6]:r[7] + 1] = b"\x01" * (r[7] + 1 - r[6])
        (OUT / f"trades_{vid}.json").write_text(json.dumps(rows, separators=(",", ":")))
        v = {"id": vid, "label": label, "config": cfgp, "override": over, "session": cfg["session"],
             "strategy": {k: v for k, v in cfg["strategy"].items()}, **table(trades),
             "equity": equity(trades), "breakdown": breakdown(trades)}
        res["versions"].append(v)
        print(f"{vid:<4} {len(trades):>6} trades  net {v['ALL']['net']:+8.1f}R", flush=True)
    if a.only:   # keep the bars the untouched versions need
        for vid in prev:
            if vid in a.only:
                continue
            for r in json.loads((OUT / f"trades_{vid}.json").read_text()):
                need[r[6]:r[7] + 1] = b"\x01" * (r[7] + 1 - r[6])
    # plain-language text, read last so it can be edited while the runs are in flight
    content = yaml.safe_load(open(ROOT / "dashboard" / "content.yaml"))
    res["glossary"] = content.get("glossary", [])
    for v in res["versions"]:
        v["content"] = content["versions"].get(v["id"], {})
    order = [v[0] for v in VERSIONS]
    res["versions"].sort(key=lambda v: -order.index(v["id"]))   # latest first
    vp.write_text(json.dumps(res, default=str, separators=(",", ":")))
    n, months, size = write_bars(bars, need)
    print(f"bars: {n} in {months} monthly files, {size / 1e6:.1f} MB  [{res['code_version']}]")


if __name__ == "__main__":
    main()
