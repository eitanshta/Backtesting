"""T51 wave 5 — Dirk-faithful core reversal model. Rules: PREREG_W5.md.
  .venv/bin/python research/T51_dirk_classes/run5.py --cell K0 [--start 2020-01-01 --end 2026-10-01]
One cell per process (cells run in parallel). Output: results/w5_<cell>.json + w5_<cell>_trades.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime, timedelta, time as dtime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as W1                                                     # noqa: E402
import run2 as W2                                                    # noqa: E402
from run import Engine, Base, white, black, TICK, SLIP, OUT          # noqa: E402
from run2 import Levels, KZ, HUNT, kz_of, kz_end                     # noqa: E402
from scripts.bar_window import stats                                 # noqa: E402

SPLIT = "2023-06-01"


def macro_buffered(dt):            # W5e: Dirk's :50-:10 plus "five minutes extra"
    return dt.minute >= 45 or dt.minute <= 15


# ----------------------------------------------------------------------------- volume profile
def add_bar(hist, bar):
    lo, hi = int(bar.l // 1), int(bar.h // 1)
    n = hi - lo + 1
    v = (bar.v or 0.0) / n
    for p in range(lo, hi + 1):
        hist[p] += v


def value_area(hist, pct=0.70):
    """(VAL, POC, VAH) from 1-pt rows; expand from the POC toward the larger neighbouring row."""
    if not hist:
        return None
    tot = sum(hist.values())
    if tot <= 0:
        return None
    poc = max(hist, key=lambda p: (hist[p], -p))
    lo = hi = poc
    acc = hist[poc]
    keys_lo, keys_hi = min(hist), max(hist)
    while acc < pct * tot and (lo > keys_lo or hi < keys_hi):
        up = hist.get(hi + 1, 0.0) if hi < keys_hi else -1
        dn = hist.get(lo - 1, 0.0) if lo > keys_lo else -1
        if up >= dn:
            hi += 1; acc += max(up, 0)
        else:
            lo -= 1; acc += max(dn, 0)
    return (float(lo), float(poc), float(hi + 1))     # rows are [p, p+1): VAH = top of the highest row


class DirkCore(Base):
    def __init__(self, bars, entry="ob", swings=False, trend=False, vp=False, macro=False, name="K0"):
        super().__init__(bars)
        self.entry, self.swings_on, self.trend_on, self.vp_on, self.macro, self.name = entry, swings, trend, vp, macro, name
        self.lv = Levels()
        self.st = {+1: None, -1: None}
        self.sw = []                       # 1m swing levels
        self.m15, self.m15cur, self.sh, self.sl_, self.trend = [], None, None, None, 0
        self.h_ny, self.h_cur, self.vp_ny, self.vp_cur = None, None, None, None
        self.skips = defaultdict(int)

    def day_end(self, i):
        self.orders, self.st = [], {+1: None, -1: None}

    def cancel(self, o):
        super().cancel(o)
        for sd, s in self.st.items():
            if s and s.get("order") is o:
                self.st[sd] = None

    # ---- context updates (all on completed bars, before the decision uses them)
    def _swings(self, i):
        b = self.b
        if i >= 4:
            m = b[i - 2]
            if m.h > max(b[i - 4].h, b[i - 3].h, b[i - 1].h, b[i].h):
                self.sw.append(dict(side=+1, px=m.h, born=i - 2, taken=False))
            if m.l < min(b[i - 4].l, b[i - 3].l, b[i - 1].l, b[i].l):
                self.sw.append(dict(side=-1, px=m.l, born=i - 2, taken=False))
        self.sw = [s for s in self.sw if i - s["born"] <= 120]

    def _mark_swings(self, bar):
        for s in self.sw:
            if (s["side"] > 0 and bar.h > s["px"]) or (s["side"] < 0 and bar.l < s["px"]):
                s["taken"] = True

    def _m15(self, bar):
        k = bar.dt.replace(minute=bar.dt.minute - bar.dt.minute % 15, second=0)
        c = self.m15cur
        if c is not None and c["k"] != k:
            self._m15_done(c)
            c = None
        if c is None:
            self.m15cur = dict(k=k, o=bar.o, h=bar.h, l=bar.l, c=bar.c)
        else:
            c["h"], c["l"], c["c"] = max(c["h"], bar.h), min(c["l"], bar.l), bar.c
        # a 15m candle is complete at its last minute's close
        if bar.dt.minute % 15 == 14:
            self._m15_done(self.m15cur)
            self.m15cur = None

    def _m15_done(self, c):
        # trend flips on a 15m CLOSE beyond the latest confirmed swing
        if self.sh is not None and c["c"] > self.sh:
            self.trend = +1
        if self.sl_ is not None and c["c"] < self.sl_:
            self.trend = -1
        self.m15.append(c); self.m15 = self.m15[-3:]
        if len(self.m15) == 3:
            a, m, z = self.m15
            if m["h"] > a["h"] and m["h"] > z["h"]:
                self.sh = m["h"]
            if m["l"] < a["l"] and m["l"] < z["l"]:
                self.sl_ = m["l"]

    def _vp(self, bar):
        t = bar.dt.time()
        if self.h_ny is not None and bar.dt.date() != self.h_ny_d:     # early close: finalize on a new day
            self.vp_ny, self.h_ny = value_area(self.h_ny), None
        if dtime(9, 30) <= t < dtime(16, 0):
            if self.h_ny is None:
                self.h_ny, self.h_ny_d = defaultdict(float), bar.dt.date()
            add_bar(self.h_ny, bar)
        elif self.h_ny is not None and t >= dtime(16, 0):
            self.vp_ny, self.h_ny = value_area(self.h_ny), None
        if t == dtime(18, 0) or self.h_cur is None and t >= dtime(18, 0):
            self.h_cur, self.vp_cur = defaultdict(float), None
        if self.h_cur is not None:
            add_bar(self.h_cur, bar)
            if bar.dt.minute == 44:            # profile ends 15 min before the :00 macro; updated once an hour
                self.vp_cur = value_area(self.h_cur)

    def _vp_ok(self, sd, ext):
        lv = [v for v in ((self.vp_ny,) if self.vp_on == "ny" else (self.vp_ny, self.vp_cur)) if v]
        if not lv:
            return False
        if sd > 0:
            return any(ext <= v[0] + 2.0 for v in lv)
        return any(ext >= v[2] - 2.0 for v in lv)

    # ---- order block / zones (as wave 2)
    def _ob_line(self, sd, ext_i):
        b = self.b
        k = ext_i if (black(b[ext_i]) if sd > 0 else white(b[ext_i])) else ext_i - 1
        run = []
        while k >= 0 and (black(b[k]) if sd > 0 else white(b[k])) and len(run) < 10:
            run.append(b[k]); k -= 1
        if not run:
            return None
        return max(x.o for x in run) if sd > 0 else min(x.o for x in run)

    def _zone_mid(self, sd, ext_i, i):
        b, c = self.b, self.b[i].c
        for k in range(i, ext_i + 1, -1):               # most recent FVG in trade direction since the extreme
            if k - 2 < ext_i:
                break
            if sd > 0 and b[k].l > b[k - 2].h:
                mid = (b[k].l + b[k - 2].h) / 2
                if mid < c:
                    return mid, "fvg"
            if sd < 0 and b[k].h < b[k - 2].l:
                mid = (b[k].h + b[k - 2].l) / 2
                if mid > c:
                    return mid, "fvg"
        for k in range(ext_i, max(2, ext_i - 30) - 1, -1):   # inverse FVG before the extreme, closed through
            if sd > 0 and b[k].h < b[k - 2].l and c > b[k - 2].l:
                mid = (b[k].h + b[k - 2].l) / 2
                if mid < c:
                    return mid, "ifvg"
            if sd < 0 and b[k].l > b[k - 2].h and c < b[k - 2].h:
                mid = (b[k].l + b[k - 2].h) / 2
                if mid > c:
                    return mid, "ifvg"
        return None, None

    def _target(self, sd, entry, r):
        c = [lv["px"] for lv in self.lv.all() if not lv["taken"] and lv["side"] == sd and (lv["px"] - entry) * sd >= 2 * r]
        if not c:
            return None
        return min(c) if sd > 0 else max(c)

    def _post(self, bar):
        self.lv.update(bar)
        self._mark_swings(bar)

    def on_close(self, i, flat):
        bar = self.b[i]
        if self.trend_on:
            self._m15(bar)
        if self.vp_on:
            self._vp(bar)
        if self.swings_on:
            self._swings(i)
        kz = kz_of(bar.dt.time())
        if kz is None:
            self.st = {+1: None, -1: None}
            self.orders = []
            self._post(bar)
            return None
        for sd in (+1, -1):
            s = self.st[sd]
            if s and ((bar.l < s["ext"]) if sd > 0 else (bar.h > s["ext"])):
                if s.get("order") in self.orders:
                    self.orders.remove(s["order"])
                s.update(ext=bar.l if sd > 0 else bar.h, ext_i=i, order=None, phase="swept")
            if s is None:
                hunted = [lv for lv in self.lv.all() if lv["name"] in HUNT[kz] and not lv["taken"] and lv["side"] == -sd]
                if self.swings_on:
                    hunted += [x for x in self.sw if not x["taken"] and x["side"] == -sd and i - x["born"] >= 5]
                swept = [lv for lv in hunted if ((bar.l < lv["px"]) if sd > 0 else (bar.h > lv["px"]))]
                if not swept:
                    continue
                ext0 = bar.l if sd > 0 else bar.h
                if self.trend_on and self.trend != sd:
                    self.skips["trend"] += 1; continue
                if self.vp_on and not self._vp_ok(sd, ext0):
                    self.skips["vp"] += 1; continue
                s = self.st[sd] = dict(phase="swept", ext=ext0, ext_i=i, order=None)
            if s["phase"] != "swept":
                continue
            if i - s["ext_i"] > 30:
                self.st[sd] = None; continue
            line = self._ob_line(sd, s["ext_i"])
            if line is None:
                continue
            if not ((bar.c > line) if sd > 0 else (bar.c < line)):
                continue
            stop = s["ext"] - TICK if sd > 0 else s["ext"] + TICK
            if self.entry == "zone":
                px, kind = self._zone_mid(sd, s["ext_i"], i)
                if px is None:
                    self.skips["no_zone"] += 1; self.st[sd] = None; continue
                px = round(px * 4) / 4
            else:
                px = line
            entry = px + SLIP if sd > 0 else px - SLIP
            r = abs(entry - stop)
            tgt = self._target(sd, entry, r)
            if tgt is None:
                self.skips["no_target"] += 1; self.st[sd] = None; continue
            o = dict(side=sd, px=px, stop=stop, tgt=tgt, i0=i, exp=i + 30, tag=self.name, macro=self.macro,
                     time_exit=kz_end(bar.dt, kz), until=kz_end(bar.dt, kz))
            s.update(phase="armed", order=o)
            self.orders.append(o)
        self._post(bar)
        return None


CELLS = {
    "K0":          dict(),
    "W5a":         dict(entry="zone"),
    "W5b":         dict(swings=True),
    "W5c":         dict(trend=True),
    "W5d":         dict(vp=True),
    "W5e":         dict(macro=True),
    "W5_FULL":     dict(entry="zone", swings=True, trend=True, vp=True, macro=True),
    "W5_FULL_noM": dict(entry="zone", swings=True, trend=True, vp=True),
    # post-hoc (after the first look: the current-session profile made W5d near-vacuous, 51 setups blocked)
    "W5d2":        dict(vp="ny"),
    "W5_FULL2":    dict(entry="zone", swings=True, trend=True, vp="ny", macro=True),
}


def net_r(t):
    usd = t["r"] * 20.0
    fr = 2.86 + (0.25 * 20.0 if t["outcome"] in ("loss", "flatten") else 0.0)
    return t["rr"] - fr / usd


def summary(tr):
    out = {}
    for mk in ("ASIA", "LONDON", "NEWYORK", "TOTAL"):
        ts = tr if mk == "TOTAL" else [t for t in tr if t["market"] == mk]
        out[mk] = dict(all=stats(ts), IS=stats([t for t in ts if t["fill_dt"] < SPLIT]),
                       HO=stats([t for t in ts if t["fill_dt"] >= SPLIT]))
    v = [net_r(t) for t in tr]
    if v:
        random.seed(11)
        bs = [st.mean(random.choices(v, k=len(v))) for _ in range(4000)]
        out["p_le0"] = round(sum(b <= 0 for b in bs) / len(bs), 4)
    yrs = defaultdict(list)
    for t in tr:
        yrs[t["fill_dt"][:4]].append(t)
    out["years"] = {y: stats(ts)["net"] for y, ts in sorted(yrs.items())}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True)
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-10-01")
    ap.add_argument("--tag", default="")
    ap.add_argument("--legacy", action="store_true", help="run wave-2 Core K instead (equivalence check)")
    a = ap.parse_args()
    if CELLS[a.cell].get("macro"):
        W1.in_macro = macro_buffered               # Engine reads run.in_macro for resting-order fills
    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    bars, _ = W1.load_window(lo - timedelta(days=3), hi, W1.SOURCES)
    mk = (lambda b: W2.Core(b, name="K")) if a.legacy else (lambda b: DirkCore(b, name=a.cell, **CELLS[a.cell]))
    res = dict(code=W1.code_version(), cell=a.cell, window=[a.start, a.end], runs={})
    for bound in ("pess", "opt"):
        eng = Engine(bars, mk, bound)
        tr = [t for t in eng.run() if t["fill_dt"] >= a.start]
        if bound == "pess":
            with open(OUT / f"w5_{a.cell}{a.tag}_trades.csv", "w", newline="") as f:
                if tr:
                    w = csv.DictWriter(f, fieldnames=list(tr[0].keys())); w.writeheader(); w.writerows(tr)
        res["runs"][bound] = dict(summary=summary(tr), skips=dict(eng.skips))
        S = res["runs"][bound]["summary"]
        print(f"{a.cell} {bound}: " + "  ".join(
            f"{m}: n={S[m]['all']['n']} net={S[m]['all']['net']} (IS {S[m]['IS']['net']} / HO {S[m]['HO']['net']})"
            for m in ("ASIA", "LONDON", "NEWYORK", "TOTAL")) + f"  p={S.get('p_le0')}  years={S['years']}", flush=True)
    json.dump(res, open(OUT / f"w5_{a.cell}{a.tag}.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
