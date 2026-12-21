"""T51 wave 2 — Dirk's core reversal model (K), 15m-sweep model (B), CPI straddle (D), 4h-open wick (L).
Rules: PREREG_W2.md.   .venv/bin/python research/T51_dirk_classes/run2.py [--only K B ...]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, time as dtime, date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as W1                                                     # noqa: E402
from run import Engine, Base, white, black, in_macro, TICK, SLIP, table, by_month, OUT  # noqa: E402

KZ = {"asia": (dtime(20, 0), dtime(23, 59)), "london": (dtime(2, 0), dtime(4, 59)), "ny": (dtime(9, 30), dtime(11, 9))}
HUNT = {"asia": ["ny"], "london": ["asia", "ny"], "ny": ["lon", "asia", "ny"]}


def kz_of(t):
    for k, (a, b) in KZ.items():
        if a <= t <= b:
            return k
    return None


def kz_end(dt, kz):
    if kz == "asia":
        return datetime.combine(dt.date(), dtime(23, 59))
    return datetime.combine(dt.date(), {"london": dtime(5, 0), "ny": dtime(11, 10)}[kz])


class Levels:
    """Latest completed prior-NY / Asia / London H-L with 'taken' flags."""
    WIN = {"ny": (dtime(9, 30), dtime(16, 0)), "asia": (dtime(20, 0), dtime(0, 0)), "lon": (dtime(2, 0), dtime(5, 0))}

    def __init__(self):
        self.build, self.done = {}, {}

    def _in(self, name, t):
        a, b = self.WIN[name]
        return (a <= t) if b == dtime(0, 0) else (a <= t < b)

    def update(self, bar):
        t = bar.dt.time()
        for name in self.WIN:
            if self._in(name, t):
                cur = self.build.get(name)
                if cur is None or cur["closed"]:
                    cur = self.build[name] = dict(h=bar.h, l=bar.l, closed=False)
                cur["h"], cur["l"] = max(cur["h"], bar.h), min(cur["l"], bar.l)
            else:
                cur = self.build.get(name)
                if cur and not cur["closed"]:
                    cur["closed"] = True
                    self.done[name] = [dict(name=name, side=+1, px=cur["h"], taken=False),
                                       dict(name=name, side=-1, px=cur["l"], taken=False)]
        for lv in self.all():
            if (lv["side"] > 0 and bar.h > lv["px"]) or (lv["side"] < 0 and bar.l < lv["px"]):
                lv["taken"] = True

    def all(self):
        return [lv for v in self.done.values() for lv in v]


class Core(Base):
    """K: sweep of an untaken session level in a killzone -> Dirk OB -> close beyond -> retest entry."""

    def __init__(self, bars, ifvg=False, macro=False, be=0.0, name="K", fixed_rr=0.0, sd=0.0, fvg1h=False, es=None):
        super().__init__(bars)
        self.fixed_rr, self.sd, self.fvg1h, self.es = fixed_rr, sd, fvg1h, es   # wave-3 options, default off
        self.h1, self.h1cur, self.fvgs, self.lv_es = [], None, [], Levels()
        self.lv, self.ifvg, self.macro, self.be, self.name = Levels(), ifvg, macro, be, name
        self.st = {+1: None, -1: None}

    def day_end(self, i):
        self.orders, self.st = [], {+1: None, -1: None}

    def cancel(self, o):
        super().cancel(o)
        for sd, s in self.st.items():
            if s and s.get("order") is o:
                self.st[sd] = None

    def _h1_update(self, bar):
        k = bar.dt.replace(minute=0, second=0)
        c = self.h1cur
        if c is None or c["k"] != k:
            if c:
                self.h1.append(c); self.h1 = self.h1[-3:]
                if len(self.h1) == 3:
                    a, _, z = self.h1
                    if z["l"] > a["h"]:
                        self.fvgs.append(dict(side=+1, lo=a["h"], hi=z["l"], born=z["k"], touched=False))
                    if z["h"] < a["l"]:
                        self.fvgs.append(dict(side=-1, lo=z["h"], hi=a["l"], born=z["k"], touched=False))
            self.h1cur = dict(k=k, h=bar.h, l=bar.l)
        else:
            c["h"], c["l"] = max(c["h"], bar.h), min(c["l"], bar.l)
        self.fvgs = [f for f in self.fvgs if bar.dt - f["born"] <= timedelta(hours=72)]

    def _j_ok(self, sd, ext):
        return any(f["side"] == sd and not f["touched"] and f["lo"] <= ext <= f["hi"] for f in self.fvgs)

    def _mark_fvgs(self, bar):
        for f in self.fvgs:
            if (f["side"] > 0 and bar.l <= f["hi"]) or (f["side"] < 0 and bar.h >= f["lo"]):
                f["touched"] = True

    def _smt_ok(self, sd, names, dt):
        eb = self.es.get(dt)
        if eb is None:
            return False
        for lv in self.lv_es.all():
            if lv["name"] in names and lv["side"] == -sd and not lv["taken"]:
                held = (eb.l >= lv["px"]) if sd > 0 else (eb.h <= lv["px"])
                if held:
                    return True
        return False

    def _ob_line(self, sd, ext_i):
        b = self.b
        k = ext_i if (black(b[ext_i]) if sd > 0 else white(b[ext_i])) else ext_i - 1
        run = []
        while k >= 0 and (black(b[k]) if sd > 0 else white(b[k])) and len(run) < 10:
            run.append(b[k]); k -= 1
        if not run:
            return None
        return max(x.o for x in run) if sd > 0 else min(x.o for x in run)

    def _has_ifvg(self, sd, ext_i, close):
        b = self.b
        for k in range(max(2, ext_i - 30), ext_i + 1):
            if sd > 0 and b[k].h < b[k - 2].l and close > b[k - 2].l:
                return True
            if sd < 0 and b[k].l > b[k - 2].h and close < b[k - 2].h:
                return True
        return False

    def _target(self, sd, entry, r):
        if self.fixed_rr:                      # post-hoc variant: Dirk's "start at 2R"
            return entry + sd * self.fixed_rr * r
        c = [lv["px"] for lv in self.lv.all() if not lv["taken"] and lv["side"] == sd and (lv["px"] - entry) * sd >= 2 * r]
        if not c:
            return None
        return min(c) if sd > 0 else max(c)

    def _post(self, bar):
        self.lv.update(bar)
        if self.fvg1h:
            self._mark_fvgs(bar)
        if self.es is not None and bar.dt in self.es:
            self.lv_es.update(self.es[bar.dt])

    def on_close(self, i, flat):
        bar = self.b[i]
        if self.fvg1h:
            self._h1_update(bar)
        kz = kz_of(bar.dt.time())
        if kz is None:
            self.st = {+1: None, -1: None}
            self.orders = []
            self._post(bar)
            return None
        for sd in (+1, -1):
            s = self.st[sd]
            ext_new = (bar.l < s["ext"]) if (s and sd > 0) else (bar.h > s["ext"]) if s else False
            if s and ext_new:
                if s.get("order") in self.orders:
                    self.orders.remove(s["order"])
                s.update(ext=bar.l if sd > 0 else bar.h, ext_i=i, order=None, phase="swept")
            if s is None:
                hunted = [lv for lv in self.lv.all() if lv["name"] in HUNT[kz] and not lv["taken"] and lv["side"] == -sd]
                swept = [lv for lv in hunted if ((bar.l < lv["px"]) if sd > 0 else (bar.h > lv["px"]))]
                ext0 = bar.l if sd > 0 else bar.h
                ok = bool(swept)
                if ok and self.fvg1h and not self._j_ok(sd, ext0):
                    ok = False
                if ok and self.es is not None and not self._smt_ok(sd, {lv["name"] for lv in swept}, bar.dt):
                    ok = False
                if ok:
                    s = self.st[sd] = dict(phase="swept", ext=ext0, ext_i=i, order=None)
            if s and s["phase"] == "swept":
                if i - s["ext_i"] > 30:
                    self.st[sd] = None; continue
                line = self._ob_line(sd, s["ext_i"])
                if line is None:
                    continue
                if (bar.c > line) if sd > 0 else (bar.c < line):
                    if self.ifvg and not self._has_ifvg(sd, s["ext_i"], bar.c):
                        continue
                    stop = s["ext"] - TICK if sd > 0 else s["ext"] + TICK
                    entry = line + SLIP if sd > 0 else line - SLIP
                    r = abs(entry - stop)
                    if self.sd:
                        # manipulation leg = from the LATEST 3-bar swing before the extreme (Dirk: "the latest leg")
                        b_, e_ = self.b, s["ext_i"]
                        top = None
                        for k in range(e_ - 1, max(1, e_ - 30), -1):
                            if sd > 0 and b_[k].h > b_[k - 1].h and b_[k].h > b_[k + 1].h:
                                top = b_[k].h; break
                            if sd < 0 and b_[k].l < b_[k - 1].l and b_[k].l < b_[k + 1].l:
                                top = b_[k].l; break
                        if top is None:
                            win = b_[max(0, e_ - 30):e_]
                            top = (max(x.h for x in win) if sd > 0 else min(x.l for x in win)) if win else s["ext"]
                        leg = abs(top - s["ext"])
                        tgt = top + sd * self.sd * leg
                        if (tgt - entry) * sd < r:          # need at least 1R of room
                            tgt = None
                    else:
                        tgt = self._target(sd, entry, r)
                    if tgt is None:
                        self.st[sd] = None; continue
                    o = dict(side=sd, px=line, stop=stop, tgt=tgt, i0=i, exp=i + 30, tag=self.name,
                             macro=self.macro, be=self.be, time_exit=kz_end(bar.dt, kz),
                             until=kz_end(bar.dt, kz))
                    s.update(phase="armed", order=o)
                    self.orders.append(o)
        self._post(bar)
        return None


class Sweep15(Base):
    """B: 15m swing pierced -> first bearish completed 5m candle -> first 1m FVG back below the level."""

    def __init__(self, bars, rr=1.0, name="B1"):
        super().__init__(bars)
        self.rr, self.name = rr, name
        self.c15, self.cur15, self.cur5 = [], None, None
        self.levels = []          # dict(px, side, born)
        self.setups = []

    def day_end(self, i):
        self.orders, self.setups = [], []

    def _agg(self, cur, bar, key):
        if cur is None or cur["k"] != key:
            return dict(k=key, o=bar.o, h=bar.h, l=bar.l, c=bar.c)
        cur["h"], cur["l"], cur["c"] = max(cur["h"], bar.h), min(cur["l"], bar.l), bar.c
        return cur

    def on_close(self, i, flat):
        bar = self.b[i]
        k15 = bar.dt.replace(minute=bar.dt.minute - bar.dt.minute % 15, second=0)
        k5 = bar.dt.replace(minute=bar.dt.minute - bar.dt.minute % 5, second=0)
        self.cur15 = self._agg(self.cur15, bar, k15)
        self.cur5 = self._agg(self.cur5, bar, k5)
        # pierce of an untaken 15m swing
        for sd in (+1, -1):        # +1: swing LOW pierced -> long setup ; -1: swing HIGH pierced -> short setup
            hit = [lv for lv in self.levels if lv["side"] == -sd and ((bar.l < lv["px"]) if sd > 0 else (bar.h > lv["px"]))]
            if hit:
                lvl = min(h["px"] for h in hit) if sd > 0 else max(h["px"] for h in hit)
                self.levels = [lv for lv in self.levels if lv not in hit]
                self.setups = [s for s in self.setups if s["side"] != sd]
                self.setups.append(dict(side=sd, lvl=lvl, ext=bar.l if sd > 0 else bar.h, t0=i, pk=k5, phase="wait5"))
        out = None
        for s in list(self.setups):
            sd = s["side"]
            if i - s["t0"] > 60:
                self.setups.remove(s); continue
            if (sd > 0 and bar.l < s["ext"]) or (sd < 0 and bar.h > s["ext"]):
                s.update(ext=bar.l if sd > 0 else bar.h, phase="wait5", pk=k5)
            if s["phase"] == "wait5" and bar.dt.minute % 5 == 4 and self.cur5["k"] >= s["pk"]:
                c5 = self.cur5
                if (c5["c"] > c5["o"]) if sd > 0 else (c5["c"] < c5["o"]):
                    s["phase"] = "wait1"
                continue
            if s["phase"] == "wait1" and i >= 2 and flat and out is None:
                b2 = self.b[i - 2]
                fvg = (bar.l > b2.h) if sd > 0 else (bar.h < b2.l)
                back = (bar.c > s["lvl"]) if sd > 0 else (bar.c < s["lvl"])
                if fvg and back:
                    self.setups.remove(s)
                    out = dict(side=sd, stop=s["ext"] - TICK if sd > 0 else s["ext"] + TICK, tag=self.name)
        # 15m completion -> new fractal swings (middle of the last three completed candles)
        if bar.dt.minute % 15 == 14:
            self.c15.append(dict(self.cur15)); self.c15 = self.c15[-18:]
            if len(self.c15) >= 3:
                a, m, z = self.c15[-3:]
                if m["h"] > a["h"] and m["h"] > z["h"] and z["h"] < m["h"] and bar.h <= m["h"]:
                    self.levels.append(dict(px=m["h"], side=+1, born=m["k"]))
                if m["l"] < a["l"] and m["l"] < z["l"] and bar.l >= m["l"]:
                    self.levels.append(dict(px=m["l"], side=-1, born=m["k"]))
            self.levels = [lv for lv in self.levels if bar.dt - lv["born"] <= timedelta(hours=4)]
        return out


CPI_DATES = {date(2025, 10, 24), date(2025, 12, 18), date(2026, 1, 13), date(2026, 2, 13), date(2026, 3, 11),
             date(2026, 4, 10), date(2026, 5, 12), date(2026, 6, 10), date(2026, 7, 14), date(2026, 8, 12),
             date(2026, 9, 11)}


class CPI(Base):
    def on_exit(self):
        self.orders = []

    def on_close(self, i, flat):
        bar = self.b[i]
        if bar.dt.date() in CPI_DATES and bar.dt.time() == dtime(8, 29):
            P = bar.c
            te = datetime.combine(bar.dt.date(), dtime(8, 45))
            common = dict(i0=i, exp=i + 15, tag="D", time_exit=te, rmax=35.0, slip=0.5, stop_entry=True, stop=P)
            self.orders = [dict(side=+1, px=P + 30, tgt=P + 80, **common),
                           dict(side=-1, px=P - 30, tgt=P - 80, **common)]
        return None


class FourH(Base):
    rr = 2.0
    STARTS = [2, 6, 10, 14, 18, 22]

    def __init__(self, bars, opens=(6,), name="L6"):
        super().__init__(bars)
        self.opens, self.name = set(opens), name
        self.prev, self.cur, self.sig = None, None, None

    def _key(self, dt):
        h = dt.hour
        s = max([x for x in self.STARTS if x <= h], default=None)
        if s is None:
            return datetime.combine(dt.date() - timedelta(days=1), dtime(22, 0))
        return datetime.combine(dt.date(), dtime(s, 0))

    def on_close(self, i, flat):
        bar = self.b[i]
        k = self._key(bar.dt)
        if self.cur is None or self.cur["k"] != k:
            if self.cur:
                self.prev = self.cur
            self.cur = dict(k=k, o=bar.o, h=bar.h, l=bar.l, c=bar.c, below=False, above=False, done=False)
            p = self.prev
            self.sig = None
            if p and k.hour in self.opens and k - p["k"] == timedelta(hours=4) and p["c"] != p["o"]:
                self.sig = +1 if p["c"] > p["o"] else -1
        else:
            c = self.cur
            c["h"], c["l"], c["c"] = max(c["h"], bar.h), min(c["l"], bar.l), bar.c
        c = self.cur
        if bar.l < c["o"]: c["below"] = True
        if bar.h > c["o"]: c["above"] = True
        if not self.sig or c["done"] or bar.dt - k >= timedelta(minutes=30) or not flat:
            return None
        te = k + timedelta(hours=4) - timedelta(minutes=1)
        if self.sig > 0 and c["below"] and bar.c > c["o"]:
            c["done"] = True
            return dict(side=+1, stop=c["l"] - TICK, tag=self.name, time_exit=te)
        if self.sig < 0 and c["above"] and bar.c < c["o"]:
            c["done"] = True
            return dict(side=-1, stop=c["h"] + TICK, tag=self.name, time_exit=te)
        return None


STRATS = {
    "K":   lambda b: Core(b, name="K"),
    "K2":  lambda b: Core(b, ifvg=True, name="K2"),
    "KM":  lambda b: Core(b, macro=True, name="KM"),
    "KMB": lambda b: Core(b, macro=True, be=1.0, name="KMB"),
    "B1":  lambda b: Sweep15(b, 1.0, "B1"),
    "B2":  lambda b: Sweep15(b, 2.0, "B2"),
    "D":   CPI,
    "L6":  lambda b: FourH(b, (6,), "L6"),
    "LA":  lambda b: FourH(b, (22, 2, 6, 10), "LA"),
    # post-hoc variants after the first wave-2 look (labelled as such in the report)
    "K_2R":  lambda b: Core(b, name="K_2R", fixed_rr=2.0),
    "K2_2R": lambda b: Core(b, ifvg=True, name="K2_2R", fixed_rr=2.0),
    "KM_2R": lambda b: Core(b, macro=True, name="KM_2R", fixed_rr=2.0),
    "L2":  lambda b: FourH(b, (2,), "L2"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-10-01")
    ap.add_argument("--end", default="2026-10-01")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tag", default="_w2")
    a = ap.parse_args()
    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    bars, per_file = W1.load_window(lo - timedelta(days=3), hi, W1.SOURCES)
    summary = dict(code=W1.code_version(), window=[a.start, a.end], runs={})
    for name, mk in STRATS.items():
        if a.only and name not in a.only:
            continue
        for bound in ("pess", "opt"):
            eng = Engine(bars, mk, bound)
            tr = [t for t in eng.run() if t["fill_dt"] >= a.start]
            if bound == "pess":
                with open(OUT / f"{name}{a.tag}_trades.csv", "w", newline="") as f:
                    if tr:
                        w = csv.DictWriter(f, fieldnames=list(tr[0].keys())); w.writeheader(); w.writerows(tr)
            summary["runs"][f"{name}_{bound}"] = dict(table=table(tr), months=by_month(tr), skips=dict(eng.skips))
            T = summary["runs"][f"{name}_{bound}"]["table"]
            print(f"{name:4} {bound:4} " + "  ".join(f"{k}: n={v['n']} wr={v['wr']} net={v['net']} per={v['per']}"
                                                    for k, v in T.items()), flush=True)
    json.dump(summary, open(OUT / f"results{a.tag}.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
