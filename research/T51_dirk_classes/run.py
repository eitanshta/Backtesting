"""T51 — Dirk's class methods as complete strategies (wave 1). Rules: PREREG.md (same folder).

  python research/T51_dirk_classes/run.py [--start 2025-10-01 --end 2026-10-01]

Standalone research harness: it does NOT touch src/ (no execution-code change, so no version bump);
it reuses the project's data stitching (scripts/bar_window.load_window), friction (src/perf via
bar_window.stats) and session buckets (src/sessions.coarse_of).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, time as dtime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES   # noqa: E402
from src.sessions import coarse_of                            # noqa: E402
from src.version import code_version                          # noqa: E402

TICK = 0.25
SLIP = TICK              # adverse entry slippage (market after touch)
R_MIN, R_MAX = 4.0, 30.0
SPLICE_PCT = None    # None: NQ fixed 150-pt roll detector; else jump > SPLICE_PCT * price
THRU = 0.0          # --thru: price must trade this far THROUGH a resting entry/target to fill (reviewer D3)
OUT = Path(__file__).resolve().parent / "results"


def white(b): return b.c > b.o
def black(b): return b.c < b.o
def in_macro(dt): return dt.minute >= 50 or dt.minute <= 10


# ----------------------------------------------------------------------------- engine
class Engine:
    """One position at a time. Resting orders (strategy.pending()) fill on the bar that touches them;
    market entries (returned by strategy.on_close) fill at that bar's close and are live from the next bar."""

    def __init__(self, bars, factory, bound):
        self.b, self.factory, self.bound = bars, factory, bound   # bound: 'pess' | 'opt'
        self.s = factory(bars)
        self.pos, self.trades = None, []
        self.skips = defaultdict(int)
        # contract-roll splices (series is spliced, not back-adjusted): a >150pt open-vs-prior-close
        # jump one minute apart. Everything is flattened and every level is rebuilt across them.
        def _thr(i):
            if SPLICE_PCT is not None:
                return SPLICE_PCT * bars[i - 1].c
            d = bars[i].dt
            return 60 if (d.month in (3, 6, 9, 12) and 7 <= d.day <= 21 and d.hour in (18, 19, 20)) else 150
        self.splice = {i for i in range(1, len(bars))
                       if abs(bars[i].o - bars[i - 1].c) > _thr(i) and bars[i].dt - bars[i - 1].dt <= timedelta(minutes=2)}

    def _open(self, i, side, px, stop, tgt, tag, time_exit=None, entry_bar_live=False, rmax=None, slip=None, be=0.0):
        sl = SLIP if slip is None else slip
        entry = px - sl if side < 0 else px + sl
        r = (stop - entry) if side < 0 else (entry - stop)
        if not (R_MIN <= r <= (rmax or R_MAX)):
            self.skips["risk<4" if r < R_MIN else "risk>30"] += 1
            return False
        if tgt is None:
            tgt = entry - r * self.s.rr if side < 0 else entry + r * self.s.rr
        if (entry - tgt) * side >= 0:          # target on the wrong side
            self.skips["target_behind_entry"] += 1
            return False
        self.skips["opened"] += 1
        self.pos = dict(side=side, entry=entry, stop=stop, tgt=tgt, r=r, i=i, tag=tag,
                        fill_dt=self.b[i].dt, time_exit=time_exit, be=be, be_done=False)
        if entry_bar_live:                     # resting fill: the rest of THIS bar can hit stop/target
            bar = self.b[i]
            hit_s = bar.h >= stop if side < 0 else bar.l <= stop
            hit_t = bar.l <= tgt - THRU if side < 0 else bar.h >= tgt + THRU
            if self.bound == "pess":
                if hit_s:
                    self._close(i, stop, "loss", "stop_entry_bar")
            else:
                if hit_t:
                    self._close(i, tgt, "win", "tp_entry_bar")
                elif hit_s:
                    self._close(i, stop, "loss", "stop_entry_bar")
        return True

    def _close(self, i, px, outcome, kind):
        p = self.pos
        rr = (p["entry"] - px) / p["r"] if p["side"] < 0 else (px - p["entry"]) / p["r"]
        if outcome == "flatten":
            outcome = "flatten"
        self.trades.append(dict(side="short" if p["side"] < 0 else "long", entry=round(p["entry"], 2),
                                stop=p["stop"], tp=round(p["tgt"], 2), r=round(p["r"], 2),
                                exit_px=round(px, 2), outcome=outcome, exit_kind=kind, rr=round(rr, 4),
                                fill_dt=p["fill_dt"].isoformat(sep=" "), exit_dt=self.b[i].dt.isoformat(sep=" "),
                                tag=p["tag"], market=coarse_of(p["fill_dt"])))
        self.pos = None
        self.s.on_exit()

    def _walk(self, i):
        p, bar = self.pos, self.b[i]
        sd, st, tg = p["side"], p["stop"], p["tgt"]
        if (sd < 0 and bar.o >= st) or (sd > 0 and bar.o <= st):
            return self._close(i, bar.o, "loss", "stop_gap")
        if (sd < 0 and bar.o <= tg) or (sd > 0 and bar.o >= tg):
            return self._close(i, tg, "win", "tp_gap")
        hit_s = bar.h >= st if sd < 0 else bar.l <= st
        hit_t = bar.l <= tg - THRU if sd < 0 else bar.h >= tg + THRU
        if hit_s and hit_t:
            return self._close(i, st, "loss", "stop_samebar") if self.bound == "pess" else \
                self._close(i, tg, "win", "tp_samebar")
        if hit_s:
            return self._close(i, st, "loss", "stop" if not p["be_done"] else "stop_be")
        if hit_t:
            return self._close(i, tg, "win", "tp")
        if p["be"] and not p["be_done"]:       # arm break-even from the NEXT bar
            fav = (p["entry"] - bar.l) if sd < 0 else (bar.h - p["entry"])
            if fav >= p["be"] * p["r"]:
                p["stop"], p["be_done"] = p["entry"], True

    def day_end(self, i):
        bar = self.b[i]
        if bar.dt.time() >= dtime(16, 59) and bar.dt.time() < dtime(18, 0):
            return True
        return i + 1 < len(self.b) and (self.b[i + 1].dt - bar.dt > timedelta(minutes=30) or (i + 1) in self.splice)

    def run(self):
        for i, bar in enumerate(self.b):
            closed_now = False
            if self.pos and self.pos["i"] < i:
                self._walk(i)
                closed_now = self.pos is None
            # resting orders
            n_trades_before = len(self.trades)
            for o in list(self.s.pending()):
                if o not in self.s.pending():
                    continue
                if len(self.trades) > n_trades_before or (self.pos and self.pos["i"] == i):
                    closed_now = True          # one fill per bar: OCO / no refill after an entry-bar exit
                if o["i0"] >= i:
                    continue
                if o.get("until") and bar.dt >= o["until"]:
                    self.s.cancel(o); continue
                if i > o["exp"]:
                    self.s.cancel(o); continue
                sd = o["side"]
                if not o.get("stop_entry") and ((sd < 0 and bar.o >= o["stop"]) or (sd > 0 and bar.o <= o["stop"])):
                    self.s.cancel(o); continue
                if o.get("stop_entry"):        # stop order: buy above / sell below price
                    touched = bar.h >= o["px"] if sd > 0 else bar.l <= o["px"]
                else:
                    touched = bar.h >= o["px"] + THRU if sd < 0 else bar.l <= o["px"] - THRU
                if not touched:
                    continue
                if o.get("macro") and not in_macro(bar.dt):
                    continue
                if self.pos or closed_now:
                    self.s.cancel(o); continue
                if o.get("stop_entry"):
                    px = max(o["px"], bar.o) if sd > 0 else min(o["px"], bar.o)
                else:
                    px = max(o["px"], bar.o) if sd < 0 else min(o["px"], bar.o)
                self.s.cancel(o)
                self._open(i, sd, px, o["stop"], o.get("tgt"), o["tag"], o.get("time_exit"), entry_bar_live=True,
                           rmax=o.get("rmax"), slip=o.get("slip"), be=o.get("be", 0.0))
            # strategy decisions at the close
            m = self.s.on_close(i, flat=self.pos is None and not closed_now)
            if m and self.pos is None and not closed_now:
                self._open(i, m["side"], self.b[i].c, m["stop"], m.get("tgt"), m["tag"], m.get("time_exit"),
                           be=m.get("be", 0.0))
            # time exit / day end at the close
            if self.pos and self.pos["i"] <= i:
                te = self.pos["time_exit"]
                due = te and bar.dt + timedelta(minutes=1) >= te
                if due or self.day_end(i):
                    self._close(i, bar.c, "flatten", "time" if due else "day_end")
            if self.day_end(i):
                self.s.day_end(i)
            if (i + 1) in self.splice:
                for k, v in getattr(self.s, "skips", {}).items():
                    self.skips["s_" + k] += v
                self.s = self.factory(self.b)      # rebuild all state on the new contract
        if self.pos:
            self._close(len(self.b) - 1, self.b[-1].c, "flatten", "data_end")
        for k, v in getattr(self.s, "skips", {}).items():
            self.skips["s_" + k] += v
        return self.trades


class Base:
    rr = 1.0

    def __init__(self, bars):
        self.b, self.orders = bars, []

    def pending(self): return self.orders
    def cancel(self, o):
        if o in self.orders:
            self.orders.remove(o)
    def on_exit(self): pass
    def day_end(self, i): self.orders = []
    def on_close(self, i, flat): return None


# ----------------------------------------------------------------------------- A1 / A2 / I
class OneCandle(Base):
    """Candidate = candle closing beyond the previous same-colour candle's wick; level = candidate low
    (short; Dirk: wick) or open (Moshe); break = opposite candle closes through the level; retest = entry."""
    rr = 1.0

    def __init__(self, bars, level="wick", macro=False, name="A1"):
        super().__init__(bars)
        self.level, self.macro, self.name = level, macro, name
        self.side = {-1: dict(prev=None, cand=None, broken=False, order=None),
                     +1: dict(prev=None, cand=None, broken=False, order=None)}

    def _drop(self, sd):
        s = self.side[sd]
        if s["order"] in self.orders:
            self.orders.remove(s["order"])
        s.update(cand=None, broken=False, order=None)

    def cancel(self, o):
        super().cancel(o)
        for s in self.side.values():
            if s["order"] is o:
                s.update(cand=None, broken=False, order=None)

    def day_end(self, i):
        self.orders = []
        for sd in self.side:
            self.side[sd].update(prev=None, cand=None, broken=False, order=None)

    def on_close(self, i, flat):
        bar = self.b[i]
        for sd in (-1, +1):          # -1: short side tracks white candles; +1: long side tracks black
            s = self.side[sd]
            same = white(bar) if sd < 0 else black(bar)
            opp = black(bar) if sd < 0 else white(bar)
            c = s["cand"]
            # invalidation: price traded beyond the candidate extreme (the stop) after the candidate
            if c and c["i"] < i and ((sd < 0 and bar.h >= c["h"]) or (sd > 0 and bar.l <= c["l"])):
                self._drop(sd); c = None
            if same:
                if s["prev"] is not None and ((sd < 0 and bar.c > s["prev"]) or (sd > 0 and bar.c < s["prev"])):
                    self._drop(sd)
                    lvl = (bar.l if sd < 0 else bar.h) if self.level == "wick" else bar.o
                    s["cand"] = dict(i=i, h=bar.h, l=bar.l, lvl=lvl)
                s["prev"] = bar.h if sd < 0 else bar.l
            c = s["cand"]
            if c and not s["broken"] and c["i"] < i and opp and \
                    ((sd < 0 and bar.c < c["lvl"]) or (sd > 0 and bar.c > c["lvl"])):
                s["broken"] = True
                stop = c["h"] + TICK if sd < 0 else c["l"] - TICK
                o = dict(side=sd, px=c["lvl"], stop=stop, tgt=None, i0=i, exp=i + 60,
                         tag=self.name, macro=self.macro)
                s["order"] = o
                self.orders.append(o)
        return None


# ----------------------------------------------------------------------------- C
class FairPrice(Base):
    rr = 2.0
    LINE_TIMES = {dtime(16, 59), dtime(19, 59), dtime(2, 59), dtime(9, 29)}

    def __init__(self, bars):
        super().__init__(bars)
        self.lines, self.nid = [], 0

    def day_end(self, i):
        self.orders = []

    def _target(self, line, sd):
        if sd > 0:
            ups = [l["lo"] for l in self.lines if l["lo"] > line["hi"]]
            return min(ups) if ups else None
        dns = [l["hi"] for l in self.lines if l["hi"] < line["lo"]]
        return max(dns) if dns else None

    def on_close(self, i, flat):
        bar, prev = self.b[i], self.b[i - 1] if i else None
        t = bar.dt.time()
        if t == dtime(16, 59):
            self.lines = []                     # new Globex day starts with the 16:59 line
        if t in self.LINE_TIMES:
            lo, hi = min(bar.o, bar.c), max(bar.o, bar.c)
            mid = (lo + hi) / 2
            if all(abs(mid - (l["lo"] + l["hi"]) / 2) > 5 for l in self.lines):
                self.nid += 1
                self.lines.append(dict(id=self.nid, lo=lo, hi=hi, i=i))
            return None
        if prev is None or t == dtime(16, 59):
            return None
        for ln in self.lines:
            if ln["i"] >= i:
                continue
            for sd in (+1, -1):
                crossed = (prev.c <= ln["hi"] < bar.c) if sd > 0 else (prev.c >= ln["lo"] > bar.c)
                if not crossed:
                    continue
                px = ln["hi"] if sd > 0 else ln["lo"]
                stop = (min(bar.l, ln["lo"]) - TICK) if sd > 0 else (max(bar.h, ln["hi"]) + TICK)
                tgt = self._target(ln, sd)
                if tgt is None:
                    continue
                r = abs(px - stop) + SLIP
                if abs(tgt - px) - SLIP < 2 * r:
                    continue
                self.orders = [o for o in self.orders if not (o["line"] == ln["id"] and o["side"] == sd)]
                self.orders.append(dict(side=sd, px=px, stop=stop, tgt=tgt, i0=i, exp=i + 60,
                                        tag="C", line=ln["id"]))
        # cancel orders whose stop already traded
        self.orders = [o for o in self.orders if not ((o["side"] > 0 and bar.l <= o["stop"]) or
                                                      (o["side"] < 0 and bar.h >= o["stop"]))]
        return None


# ----------------------------------------------------------------------------- E / F
class NineThirty(Base):
    """E: bias toward the midnight open; F: toward the single untaken Asia/London level."""

    def __init__(self, bars, mode="E", stop_mode="extreme"):
        super().__init__(bars)
        self.skips = defaultdict(int)
        self.mode, self.stop_mode = mode, stop_mode
        self._reset()

    def _reset(self):
        self.M = self.P = None
        self.asia = None; self.lon = None
        self.post_asia = [None, None]; self.post_lon = [None, None]
        self.day = None

    def day_end(self, i):
        self.orders = []

    def on_close(self, i, flat):
        bar = self.b[i]
        t = bar.dt.time()
        if t == dtime(18, 0) or (self.day and bar.dt.date() != self.day["date"] and t >= dtime(18, 0)):
            self._reset()
        if dtime(20, 0) <= t <= dtime(23, 59):
            a = self.asia or [bar.h, bar.l]
            self.asia = [max(a[0], bar.h), min(a[1], bar.l)]
        if dtime(0, 0) <= t < dtime(9, 30):
            pa = self.post_asia
            self.post_asia = [bar.h if pa[0] is None else max(pa[0], bar.h), bar.l if pa[1] is None else min(pa[1], bar.l)]
        if dtime(2, 0) <= t < dtime(5, 0):
            a = self.lon or [bar.h, bar.l]
            self.lon = [max(a[0], bar.h), min(a[1], bar.l)]
        if dtime(5, 0) <= t < dtime(9, 30):
            pl = self.post_lon
            self.post_lon = [bar.h if pl[0] is None else max(pl[0], bar.h), bar.l if pl[1] is None else min(pl[1], bar.l)]
        if t < dtime(0, 5) and self.M is None and t >= dtime(0, 0):
            self.M = bar.o
        if dtime(8, 30) <= t < dtime(8, 35) and self.P is None:
            self.P = bar.o
        if t == dtime(9, 30):
            self.day = self._bias(bar)
            self.skips["days"] += 1
            self.skips["bias" if self.day else "no_bias"] += 1
            if self.day:
                self.day.update(date=bar.dt.date(), i0=i, hi=bar.h, lo=bar.l, done=False)
        d = self.day
        if not d or d.get("date") != bar.dt.date() or d["done"] or not (dtime(9, 30) <= t < dtime(10, 10)):
            return None
        if i > d["i0"]:
            d["hi"], d["lo"] = max(d["hi"], bar.h), min(d["lo"], bar.l)
        if i - 2 < d["i0"] or not flat:
            return None
        b2 = self.b[i - 2]
        sd = d["side"]
        fvg = (bar.h < b2.l) if sd < 0 else (bar.l > b2.h)
        if not fvg:
            return None
        d["done"] = True
        if self.stop_mode == "fvg":          # behind the 3-candle FVG formation (post-hoc variant)
            three = self.b[i - 2:i + 1]
            stop = max(x.h for x in three) + TICK if sd < 0 else min(x.l for x in three) - TICK
        else:
            stop = d["hi"] + TICK if sd < 0 else d["lo"] - TICK
        entry = bar.c - SLIP if sd < 0 else bar.c + SLIP
        r = abs(stop - entry)
        if (d["tgt"] - entry) * sd <= 0:
            self.skips["target_already_passed"] += 1; return None
        if abs(d["tgt"] - entry) < r:
            self.skips["reward<1R"] += 1; return None
        te = datetime.combine(bar.dt.date(), dtime(11, 10))
        return dict(side=sd, stop=stop, tgt=d["tgt"], tag=self.mode + ("2" if self.stop_mode == "fvg" else ""), time_exit=te)

    def _bias(self, bar):
        X = bar.o
        if self.mode == "E":
            if self.M is None:
                return None
            lv = [self.M] + ([self.P] if self.P is not None and abs(self.M - self.P) <= 30 else [])
            if X > max(lv):
                return dict(side=-1, tgt=self.M)
            if X < min(lv):
                return dict(side=+1, tgt=self.M)
            return None
        if not (self.asia and self.lon and self.post_asia[0] is not None and self.post_lon[0] is not None):
            return None
        untaken = []
        if self.post_asia[0] <= self.asia[0]: untaken.append((+1, self.asia[0]))
        if self.post_asia[1] >= self.asia[1]: untaken.append((-1, self.asia[1]))
        if self.post_lon[0] <= self.lon[0]: untaken.append((+1, self.lon[0]))
        if self.post_lon[1] >= self.lon[1]: untaken.append((-1, self.lon[1]))
        if len(untaken) != 1:
            return None
        sd, lvl = untaken[0]
        if (lvl - X) * sd <= 0:
            return None
        return dict(side=sd, tgt=lvl)


# ----------------------------------------------------------------------------- H
class HourSweep(Base):
    rr = 2.0

    def __init__(self, bars):
        super().__init__(bars)
        self.hours, self.cur, self.sig = [], None, None

    def on_close(self, i, flat):
        bar = self.b[i]
        hk = bar.dt.replace(minute=0, second=0)
        if self.cur is None or self.cur["k"] != hk:
            if self.cur:
                self.hours.append(self.cur)
                self.hours = self.hours[-12:]
                self.sig = self._signal(hk)
            self.cur = dict(k=hk, o=bar.o, h=bar.h, l=bar.l, c=bar.c, below=False, above=False)
        else:
            c = self.cur
            c["h"], c["l"], c["c"] = max(c["h"], bar.h), min(c["l"], bar.l), bar.c
        c, s = self.cur, self.sig
        if bar.l < c["o"]: c["below"] = True
        if bar.h > c["o"]: c["above"] = True
        if not s or s["k"] != hk or s["done"] or bar.dt.minute >= 30 or not flat:
            return None
        sd = s["side"]
        if sd > 0 and c["below"] and bar.c > c["o"]:
            s["done"] = True
            return dict(side=+1, stop=c["l"] - TICK, tag="H", time_exit=hk + timedelta(minutes=59))
        if sd < 0 and c["above"] and bar.c < c["o"]:
            s["done"] = True
            return dict(side=-1, stop=c["h"] + TICK, tag="H", time_exit=hk + timedelta(minutes=59))
        return None

    def _signal(self, next_k):
        H = self.hours
        if len(H) < 4 or next_k.hour in (17, 16) or next_k - H[-1]["k"] != timedelta(hours=1):
            return None
        K = H[-1]
        sw_lo = sw_hi = None
        for j in range(len(H) - 2, max(0, len(H) - 8), -1):   # candidates K-1 .. K-6 with both neighbours
            if j + 1 > len(H) - 2 or j - 1 < 0:
                continue
            if sw_lo is None and H[j]["l"] < H[j - 1]["l"] and H[j]["l"] < H[j + 1]["l"]:
                sw_lo = H[j]["l"]
            if sw_hi is None and H[j]["h"] > H[j - 1]["h"] and H[j]["h"] > H[j + 1]["h"]:
                sw_hi = H[j]["h"]
        if sw_lo is not None and K["l"] < sw_lo < K["c"]:
            return dict(k=next_k, side=+1, done=False)
        if sw_hi is not None and K["h"] > sw_hi > K["c"]:
            return dict(k=next_k, side=-1, done=False)
        return None


# ----------------------------------------------------------------------------- report
def table(trades):
    rows = {}
    for mk in ("ASIA", "LONDON", "NEWYORK", "TOTAL"):
        ts = trades if mk == "TOTAL" else [t for t in trades if t["market"] == mk]
        rows[mk] = stats(ts)
    return rows


def by_month(trades):
    m = defaultdict(list)
    for t in trades:
        m[t["fill_dt"][:7]].append(t)
    return {k: stats(v)["net"] for k, v in sorted(m.items())}


STRATS = {
    "A1": lambda b: OneCandle(b, "wick", False, "A1"),
    "A2": lambda b: OneCandle(b, "open", False, "A2"),
    "I":  lambda b: OneCandle(b, "wick", True, "I"),
    "C":  FairPrice,
    "E":  lambda b: NineThirty(b, "E"),
    "F":  lambda b: NineThirty(b, "F"),
    "E2": lambda b: NineThirty(b, "E", "fvg"),     # post-hoc variant: stop behind the FVG
    "F2": lambda b: NineThirty(b, "F", "fvg"),
    "H":  HourSweep,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-10-01")
    ap.add_argument("--end", default="2026-10-01")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--thru", type=float, default=0.0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    global THRU
    THRU = a.thru
    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    bars, per_file = load_window(lo - timedelta(days=3), hi, SOURCES)
    first = next(i for i, b in enumerate(bars) if b.dt >= lo)
    OUT.mkdir(exist_ok=True)
    splices = [bars[i].dt.isoformat(sep=" ") for i in sorted(Engine(bars, lambda b: Base(b), "pess").splice)]
    print("roll splices:", splices)
    summary = dict(code=code_version(), splices=splices, window=[a.start, a.end], bars=len(bars), per_file=per_file, runs={})
    for name, mk in STRATS.items():
        if a.only and name not in a.only:
            continue
        for bound in ("pess", "opt"):
            eng = Engine(bars, mk, bound)
            tr = eng.run()
            tr = [t for t in tr if t["fill_dt"] >= a.start]
            if bound == "pess":
                with open(OUT / f"{name}{a.tag}_trades.csv", "w", newline="") as f:
                    if tr:
                        w = csv.DictWriter(f, fieldnames=list(tr[0].keys()))
                        w.writeheader(); w.writerows(tr)
            summary["runs"][f"{name}_{bound}"] = dict(table=table(tr), months=by_month(tr) if bound == "pess" else None,
                                                      skips=dict(eng.skips))
            T = summary["runs"][f"{name}_{bound}"]["table"]
            print(f"{name:3} {bound:4} " + "  ".join(
                f"{k}: n={v['n']} wr={v['wr']} gross={v['gross']} net={v['net']} per={v['per']}" for k, v in T.items()))
    summary["thru"] = THRU
    json.dump(summary, open(OUT / f"results{a.tag}.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
