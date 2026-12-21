"""T51 wave 3 — SD targets, 1h-FVG filter, ES SMT, full Dirk stack, L2X, gold 1m vs 3m. Rules: PREREG_W3.md.
  .venv/bin/python research/T51_dirk_classes/run3.py [--start .. --end ..] [--only ...] [--tag ..]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, time as dtime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as W1      # noqa: E402
import run2 as W2     # noqa: E402
from run import Engine, table, by_month, OUT      # noqa: E402
from src import perf  # noqa: E402  (ROOT on path via run.py)
from src.sessions import coarse_of  # noqa: E402
from scripts.signal_scanner import Bar  # noqa: E402

ROOT = HERE.parents[1]


def load_es(lo, hi):
    es = {}
    for row in csv.DictReader(open(ROOT / "data/ES_1m_2020_2026-10.csv")):
        dt = datetime.fromisoformat(row["datetime"])
        if lo <= dt < hi:
            es[dt] = Bar(dt=dt, o=float(row["open"]), h=float(row["high"]), l=float(row["low"]),
                         c=float(row["close"]), v=float(row["volume"]))
    return es


class FourHX(W2.FourH):
    """L2X: the dip below the 02:00 open must also take the Asia low (long; short mirrors)."""

    def __init__(self, bars, opens=(2,), name="L2X"):
        super().__init__(bars, opens, name)
        self.asia, self.asia_build = None, None

    def on_close(self, i, flat):
        bar = self.b[i]
        t = bar.dt.time()
        if dtime(20, 0) <= t <= dtime(23, 59):
            a = self.asia_build if self.asia_build and self.asia_build["d"] == bar.dt.date() else None
            self.asia_build = dict(d=bar.dt.date(), h=max(a["h"], bar.h) if a else bar.h,
                                   l=min(a["l"], bar.l) if a else bar.l)
        elif t == dtime(0, 0) and self.asia_build:
            self.asia = self.asia_build
        sig_before = self.sig
        out = super().on_close(i, flat)
        if out and self.asia:
            c = self.cur
            if (out["side"] > 0 and c["l"] >= self.asia["l"]) or (out["side"] < 0 and c["h"] <= self.asia["h"]):
                c["done"] = False          # the reclaim did not follow an Asia sweep: keep waiting (first 30 min)
                return None
        elif out and not self.asia:
            return None
        return out


def strats(es):
    return {
        "K_SD":    lambda b: W2.Core(b, name="K_SD", sd=2.0),
        "K2_SD":   lambda b: W2.Core(b, ifvg=True, name="K2_SD", sd=2.0),
        "K_SD_J":  lambda b: W2.Core(b, name="K_SD_J", sd=2.0, fvg1h=True),
        "K_SD_S":  lambda b: W2.Core(b, name="K_SD_S", sd=2.0, es=es),
        "K_FULL":  lambda b: W2.Core(b, ifvg=True, name="K_FULL", sd=2.0, fvg1h=True, es=es, be=1.0),
        "K_FULLM": lambda b: W2.Core(b, ifvg=True, macro=True, name="K_FULLM", sd=2.0, fvg1h=True, es=es, be=1.0),
        "L2X":     lambda b: FourHX(b, (2,), "L2X"),
    }


# ----------------------------------------------------------------------------- gold
GOLD_FR = dict(point_value=100.0, tick=0.1, commission_rt=2.86, slippage_ticks=1.0, risk_pct=0.5)


def gold_stats(ts):
    s = perf.summarize(ts, **GOLD_FR)
    if s is None:
        return dict(n=0)
    return dict(n=s["trades"], wr=round(s["win_rate"], 1), gross=round(s["gross_R"], 1), net=round(s["net_full_R"], 1),
                per=round(s["net_full_R"] / s["trades"], 4))


def to_3m(bars):
    out, cur = [], None
    for b in bars:
        k = b.dt.replace(minute=b.dt.minute - b.dt.minute % 3, second=0)
        if cur is None or cur.dt != k:
            if cur:
                out.append(cur)
            cur = Bar(dt=k, o=b.o, h=b.h, l=b.l, c=b.c, v=b.v)
        else:
            cur = Bar(dt=k, o=cur.o, h=max(cur.h, b.h), l=min(cur.l, b.l), c=b.c, v=cur.v + b.v)
    if cur:
        out.append(cur)
    return out


def run_gold():
    bars = []
    for row in csv.DictReader(open(ROOT / "data/GC_1m_12mo.csv")):
        bars.append(Bar(dt=datetime.fromisoformat(row["datetime"]), o=float(row["open"]), h=float(row["high"]),
                        l=float(row["low"]), c=float(row["close"]), v=float(row["volume"])))
    # gold economics: tick 0.1, risk bounds scaled to price, roll splice 0.5% (patched module-level constants)
    for m in (W1, W2):
        m.TICK, m.SLIP = 0.1, 0.1
    W1.R_MIN, W1.R_MAX = 0.6, 5.0
    W1.SPLICE_PCT = 0.005
    res = {}
    for tf, bb in (("1m", bars), ("3m", to_3m(bars))):
        for name, mk in (("A1", lambda b: W1.OneCandle(b, "wick", False, "A1")), ("B1", lambda b: W2.Sweep15(b, 1.0, "B1"))):
            for bound in ("pess", "opt"):
                tr = Engine(bb, mk, bound).run()
                rows = {mk_: gold_stats([t for t in tr if t["market"] == mk_]) for mk_ in ("ASIA", "LONDON", "NEWYORK")}
                rows["TOTAL"] = gold_stats(tr)
                res[f"GC_{name}_{tf}_{bound}"] = rows
                print(f"GC {name} {tf} {bound}: " + "  ".join(f"{k}: {v}" for k, v in rows.items()), flush=True)
    for m in (W1, W2):
        m.TICK, m.SLIP = 0.25, 0.25
    W1.R_MIN, W1.R_MAX, W1.SPLICE_PCT = 4.0, 30.0, None
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-10-01")
    ap.add_argument("--end", default="2026-10-01")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tag", default="_w3")
    ap.add_argument("--gold", action="store_true")
    a = ap.parse_args()
    if a.gold:
        json.dump(run_gold(), open(OUT / "results_gold.json", "w"), indent=1)
        return
    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    bars, _ = W1.load_window(lo - timedelta(days=3), hi, W1.SOURCES)
    es = load_es(lo - timedelta(days=3), hi)
    summary = dict(code=W1.code_version(), window=[a.start, a.end], runs={})
    for name, mk in strats(es).items():
        if a.only and name not in a.only:
            continue
        for bound in ("pess", "opt"):
            eng = Engine(bars, mk, bound)
            tr = [t for t in eng.run() if t["fill_dt"] >= a.start]
            if bound == "pess":
                with open(OUT / f"{name}{a.tag}_trades.csv", "w", newline="") as f:
                    if tr:
                        w = csv.DictWriter(f, fieldnames=list(tr[0].keys())); w.writeheader(); w.writerows(tr)
            yr = defaultdict(float)
            for t in tr:
                yr[t["fill_dt"][:4]] += t["rr"]
            summary["runs"][f"{name}_{bound}"] = dict(table=table(tr), months=by_month(tr),
                                                      years_gross={k: round(v, 1) for k, v in sorted(yr.items())})
            T = summary["runs"][f"{name}_{bound}"]["table"]
            print(f"{name:7} {bound:4} " + "  ".join(f"{k}: n={v['n']} wr={v['wr']} net={v['net']} per={v['per']}"
                                                       for k, v in T.items()), flush=True)
    json.dump(summary, open(OUT / f"results{a.tag}.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
