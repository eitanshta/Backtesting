"""Tick-level check of the CPI 8:30 straddle on MNQ trade ticks (fetch_cpi_ticks.py output).

P = last trade before 08:30:00. Buy stop P+off / sell stop P-off: filled at the FIRST trade print through the
level (real slippage from the prints). Target = level + tgt, credited only when a print trades 1 tick THROUGH it.
Stop = the opposite order level, exited at the first print at/through it (that print's price). Time exit at the
last print before 08:45. Commission 0.143 pt (NQ $2.86 RT expressed in points). Truncated seconds (1000+ prints
in one second) are flagged; a decision made inside one is reported separately.
Compared release by release with the 1-minute-bar classification (news_straddle.one).

  .venv/bin/python research/T51_dirk_classes/cpi_ticks_eval.py
"""
import csv
import json
import sys
import importlib.util
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
TD = HERE / "ticks"
COMM = 2.86 / 20


def load(fname):
    rows = []
    for r in csv.DictReader(open(TD / fname)):
        rows.append((r["time"], float(r["price"]), int(r["trunc"])))
    return rows


PCUT = "08:29:50"   # Dirk: set the box at 8:29 with ~10 s left; the burst starts ~08:29:50-59 on several dates


def clean(rows, d, idx):
    """Drop prints outside their minute's 1m bar range (bad prints, e.g. 2025-01-15 08:29:1x at +40 pts)."""
    from datetime import datetime as _dt
    out = []
    for t, px, tr in rows:
        b = idx.get(_dt.fromisoformat(f"{d} {t[:5]}:00"))
        if b is None or (b.l - 0.25 <= px <= b.h + 0.25):
            out.append((t, px, tr))
    return out


def sim(rows, off, tgt, pcut=None):
    pcut = pcut or PCUT
    pre = [r for r in rows if r[0] < pcut]
    if not pre:
        return None
    P = pre[-1][1]
    side = fill = None
    trunc_hit = False
    post = [r for r in rows if pcut <= r[0] < "08:45:00"]
    for t, px, tr in post:
        if side is None:
            if px >= P + off or px <= P - off:
                side = 1 if px >= P + off else -1
                fill, lvl = px, P + off * side
                slip = (px - lvl) * side
                trunc_hit |= bool(tr)
                T, S = lvl + tgt * side, P - off * side
            continue
        if (px - (T + 0.25 * side)) * side >= 0:
            return dict(kind="win", pts=(T - fill) * side - COMM, slip=slip, trunc=trunc_hit or bool(tr), P=P)
        if (px - S) * side <= 0:
            return dict(kind="loss", pts=(px - fill) * side - COMM, slip=slip, trunc=trunc_hit or bool(tr), P=P)
    if side is None:
        return dict(kind="nofill", pts=0.0, slip=0.0, trunc=False, P=P)
    last = post[-1][1]
    return dict(kind="time", pts=(last - fill) * side - COMM, slip=slip, trunc=trunc_hit, P=P)


def main():
    chosen = json.load(open(TD / "chosen.json"))
    sys.path.insert(0, str(HERE.parents[1]))
    from scripts.bar_window import load_window, SOURCES
    from datetime import datetime as _dt
    bars, _ = load_window(_dt(2024, 11, 1), _dt(2026, 10, 2), SOURCES)
    idx = {b.dt: b for b in bars}
    global load
    _raw = load
    load = lambda f: clean(_raw(f), f.split("_")[-1][:4] + "-" + f.split("_")[-1][4:6] + "-" + f.split("_")[-1][6:8], idx)
    print("dropped bad prints:", {d: len(_raw(f)) - len(load(f)) for d, f in chosen.items() if f and len(_raw(f)) != len(load(f))})
    spec = importlib.util.spec_from_file_location("ns", HERE / "news_straddle.py")
    ns = importlib.util.module_from_spec(spec); sys.argv = ["x"]; spec.loader.exec_module(ns)
    print("date        | ticks  P        | tick result (30/50)            | 1m-bar verdict | fill slippage")
    per = {}
    for ds, fname in sorted(chosen.items()):
        if not fname:
            continue
        rows = load(fname)
        r = sim(rows, 30, 50)
        b = ns.one(date.fromisoformat(ds), 30, 50, "pts")
        per[ds] = (r, b)
        print(f"{ds} | {len(rows):6d} {r['P']:9.2f} | {r['kind']:6} {r['pts']:+8.2f} pts {'TRUNC' if r['trunc'] else '':5} "
              f"| {b[0] if b else '-':9} {b[1] if b else 0:+7.1f} | {r['slip']:.2f}")
    print("\n== grid on ticks (net points per contract, all releases) vs 1m bars (ambiguous = loss)")
    out = {}
    for off in (20, 30, 40):
        for tgt in (30, 50, 80):
            tk = [sim(load(f), off, tgt) for f in chosen.values() if f]
            tk = [x for x in tk if x and x["kind"] != "nofill"]
            bb = [ns.one(date.fromisoformat(d), off, tgt, "pts") for d, f in chosen.items() if f]
            bb = [x for x in bb if x and x[0] != "nofill"]
            fr = 0.5 + 0.25 + COMM
            bar_pts = sum(x[1] - fr for x in bb)
            tick_pts = sum(x["pts"] for x in tk)
            wins = sum(x["kind"] == "win" for x in tk)
            out[f"{off}_{tgt}"] = dict(tick_pts=round(tick_pts, 1), bar_pts=round(bar_pts, 1), fills=len(tk), wins=wins,
                                       mean_slip=round(sum(x["slip"] for x in tk) / max(len(tk), 1), 2),
                                       max_slip=round(max((x["slip"] for x in tk), default=0), 2))
            print(f"off {off} tgt {tgt}: ticks {tick_pts:+8.1f} pts ({wins}/{len(tk)} wins, mean slip "
                  f"{out[f'{off}_{tgt}']['mean_slip']}, max {out[f'{off}_{tgt}']['max_slip']})   1m bars {bar_pts:+8.1f}")
    print("\n== P cut-off sensitivity (30/50 and 20/80, ticks)")
    for pc in ("08:29:30", "08:29:50", "08:29:58"):
        for off, tgt in ((30, 50), (20, 80)):
            tk = [sim(load(f), off, tgt, pc) for f in chosen.values() if f]
            tk = [x for x in tk if x and x["kind"] != "nofill"]
            print(f"P at {pc} off {off} tgt {tgt}: {sum(x['pts'] for x in tk):+8.1f} pts, "
                  f"{sum(x['kind']=='win' for x in tk)}/{len(tk)} wins, mean slip {sum(x['slip'] for x in tk)/max(len(tk),1):.2f}")
    json.dump(dict(per_release={k: (v[0], list(v[1]) if v[1] else None) for k, v in per.items()}, grid=out),
              open(HERE / "results" / "cpi_ticks.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
