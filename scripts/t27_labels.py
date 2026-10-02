"""T27 Stage-L labelling pass — the ICT / IC-CISD battery as post-hoc FEATURES.

Work order #1 of `research/T27_ict_test_cases.md` (amendment 1). Runs ONE config unchanged
(the B0 stream), then labels every trade it took with each Stage-L candidate and reports,
for ALL / IS / HO, the yes / no / na halves, per market, per year, by stop-size bucket, and
a year-stratified random null (1,000 draws, seed 27). Raw numbers only — the battery's
manager validates them against Rule L.

Every label is CAUSAL and records the latest bar stamp it read, so the leak check is a
property of the code, not a promise:
  bound = setup stamp      for A1 A2 C2 D1 D2 D3 D4 E2 F1 F2
  bound = breakout stamp   for B1 B3 C3
  bound = fill stamp - 1m  for room_2r (levels standing BEFORE the fill bar)

Readings chosen where the work order left a choice (documented here, never run twice):
  * trading day = 18:00 -> 17:00 ET; a level from a session block (src/sessions.FINE) counts
    once the block has CLOSED on the same trading day. us_close occurs twice in one day
    (18:00-20:00 and 16:00-17:00); each occurrence is its own block. RTH ("outside") bars are
    not a block.
  * PDH/PDL = high/low of the latest trading day that ENDED before the setup's trading day
    began (weekends/holidays skip to the last day with bars).
  * 1h candles are whole clock hours (18:00-anchored 60m = the clock hour). "Previous
    completed" = the latest hour key in the data strictly before the setup's hour.
  * 5m FVG state is read BEFORE the 5m candle containing the setup bar completes (only
    completed 5m candles count), a strictly causal reading.
  * eqh: pivots with centre k in [setup-120, setup-2] (right neighbour closed before the
    setup); among qualifying pairs the smallest |P1-P2| is reported.
  * fvg_bos: c3 = setup - fvg_age_min; "pivot standing before c1" = centre <= c1-2; search
    back at most 3,000 bars; none -> na.
  * smt_es / smt_ym: ES bar at the setup stamp vs ES bar at the stamp of NQ's previous bar
    (aligns the two candles exactly); either missing -> na.
  * smt60_es: ES forming-1h extreme over ES bars from the hour start to the setup stamp
    INCLUSIVE, vs the extreme of the latest ES hour before it.
  * trig_early: elapsed = minutes from the breakout bar's hour start to its stamp, + 1.
  * room_2r: pool = closed-session lows (short) of the FILL bar's trading day, the running day
    low before the fill bar, PDL; nearest level strictly beyond the entry in the trade
    direction; none -> na.

  python scripts/t27_labels.py --config config/trader_ict_reject.yaml \\
      --start 2020-01-01 --end 2026-10-02 --full-window \\
      --output reports/grid_sweep/T27_L_base.json --trades-csv reports/grid_sweep/T27_L_base_trades.csv
"""
from __future__ import annotations

import argparse
import bisect
import copy
import csv
import json
import random
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES               # noqa: E402
from scripts.backtest_sim import run                                     # noqa: E402
from scripts.sweep_param import parse_val                                # noqa: E402
from scripts.location_features import (snapshot_features, label as t26_label,  # noqa: E402
                                       net_r, day_start, wr)
from src.sessions import coarse_of, session_of                           # noqa: E402
from src.version import code_version                                     # noqa: E402

SPLIT = datetime(2023, 6, 1)
ES_FILE = "data/ES_1m_2020_2026-10.csv"
YM_FILE = "data/YM_1m_12mo.csv"
M1 = timedelta(minutes=1)

LABELS = ["c2_wick_small_60", "c2_wick_small_60b", "wick_small_pts", "c3_60", "key_sweep", "cisd_at_trigger", "fvg5_in", "eqh", "fvg_bos", "mo_side",
          "trig_early", "fvg_disp", "trig_expansion", "wick_small", "room_2r", "smt_es",
          "smt60_es", "smt_ym"]
TEST_ID = {"c3_60": "C2", "key_sweep": "A1", "cisd_at_trigger": "B1", "fvg5_in": "D4",
           "eqh": "A2", "fvg_bos": "D1", "mo_side": "D3", "trig_early": "C3", "fvg_disp": "D2",
           "trig_expansion": "B3", "wick_small": "E2-1", "room_2r": "E1b", "smt_es": "F1",
           "smt60_es": "F2", "smt_ym": "F1-repl", "c2_60": "T26 ref",
           "c2_wick_small_60": "K8", "c2_wick_small_60b": "K8-cousin", "wick_small_pts": "K8-pts"}
BOUND = {k: "setup" for k in LABELS}
BOUND.update({"cisd_at_trigger": "breakout", "trig_expansion": "breakout",
              "trig_early": "breakout", "room_2r": "fill-1"})
DESC = ["key_level_name", "eqh_gap_pts", "cisd_run_len", "trig_body_ratio", "prev1h_closure",
        "setup_vs_1h_open", "trig_elapsed_min", "fvg_disp_mult", "mo_hours_since", "fvg5_size",
        "wick_ratio", "c2_wick_ratio_60", "room_r", "room_level_name", "prot_swing", "cisd_level"]


def hour_of(dt):
    return dt.replace(minute=0, second=0, microsecond=0)


# ----------------------------------------------------------------- one causal pre-pass
def prepass(bars, need_setup, need_fill):
    """Single walk over the NQ bars. Returns per-index snapshots for the needed bars plus
    daily and hourly OHLC tables (completed candles, with their last bar stamp)."""
    days, hours = {}, {}                       # key -> [o, h, l, c, last_dt]
    snaps = {}
    cur_day, day_hi, day_lo = None, None, None
    blocks, cur_blk = [], None                 # closed blocks of the day: (name, hi, lo, last_dt)
    cur_hour, hr_hi, hr_lo, hr_open = None, None, None, None
    mo = None                                  # (dt, open) of the latest 00:00 bar
    f5 = {"start": None, "o": None, "h": None, "l": None, "c": None, "last": None}
    f5_hist = []                               # completed 5m candles (h, l, last_dt)
    g5 = {"down": None, "up": None}            # active 5m gaps
    for i, b in enumerate(bars):
        ds = day_start(b.dt)
        if ds != cur_day:
            cur_day, day_hi, day_lo, blocks, cur_blk = ds, None, None, [], None
        hk = hour_of(b.dt)
        if hk != cur_hour:
            cur_hour, hr_hi, hr_lo, hr_open = hk, None, None, b.o
        name = session_of(b.dt)
        if cur_blk is not None and cur_blk[0] != name:
            if cur_blk[0] not in ("outside", "new_york"):
                blocks.append(tuple(cur_blk))
            cur_blk = None
        if b.dt.hour == 0 and b.dt.minute == 0:
            mo = (b.dt, b.o)
        # 5m: a new 5m start closes the previous 5m candle BEFORE this bar is seen
        s5 = b.dt - timedelta(minutes=b.dt.minute % 5)
        if f5["start"] is not None and f5["start"] != s5:
            f5_hist.append((f5["h"], f5["l"], f5["c"], f5["last"]))
            c5 = f5["c"]
            for k in ("down", "up"):
                g = g5[k]
                if g and not g["broken"] and ((k == "down" and c5 > g["hi"]) or (k == "up" and c5 < g["lo"])):
                    g["broken"] = True
            if len(f5_hist) >= 3:
                c1, c3 = f5_hist[-3], f5_hist[-1]
                if c3[0] < c1[1]:
                    g5["down"] = {"lo": c3[0], "hi": c1[1], "broken": False, "last": c3[3]}
                elif c3[1] > c1[0]:
                    g5["up"] = {"lo": c1[0], "hi": c3[1], "broken": False, "last": c3[3]}
            del f5_hist[:-3]
            f5["start"] = None
        if i in need_setup or i in need_fill:
            snaps[i] = {
                "day": ds, "day_hi": day_hi, "day_lo": day_lo,
                "blocks": list(blocks), "hour": hk, "hr_hi": hr_hi, "hr_lo": hr_lo,
                "hr_open": hr_open, "mo": mo,
                "g5": {k: (dict(v) if v else None) for k, v in g5.items()},
            }
        # fold this bar in
        day_hi = b.h if day_hi is None else max(day_hi, b.h)
        day_lo = b.l if day_lo is None else min(day_lo, b.l)
        hr_hi = b.h if hr_hi is None else max(hr_hi, b.h)
        hr_lo = b.l if hr_lo is None else min(hr_lo, b.l)
        if cur_blk is None:
            cur_blk = [name, b.h, b.l, b.dt]
        else:
            cur_blk[1], cur_blk[2], cur_blk[3] = max(cur_blk[1], b.h), min(cur_blk[2], b.l), b.dt
        d = days.setdefault(ds, [b.o, b.h, b.l, b.c, b.dt])
        d[1], d[2], d[3], d[4] = max(d[1], b.h), min(d[2], b.l), b.c, b.dt
        h = hours.setdefault(hk, [b.o, b.h, b.l, b.c, b.dt])
        h[1], h[2], h[3], h[4] = max(h[1], b.h), min(h[2], b.l), b.c, b.dt
        if f5["start"] is None:
            f5.update(start=s5, o=b.o, h=b.h, l=b.l, c=b.c, last=b.dt)
        else:
            f5.update(h=max(f5["h"], b.h), l=min(f5["l"], b.l), c=b.c, last=b.dt)
    return snaps, days, hours


# ----------------------------------------------------------------- other markets
class Other:
    """ES / YM 1m bars for exact-stamp lookups and the forming / previous 1h extremes."""

    def __init__(self, path, lo, hi):
        df = pd.read_csv(ROOT / path, parse_dates=["datetime"])
        df = df[(df.datetime >= lo - timedelta(days=2)) & (df.datetime < hi)].reset_index(drop=True)
        self.idx = {d.to_pydatetime(): i for i, d in enumerate(df.datetime)}
        self.h, self.l = df.high.to_numpy(), df.low.to_numpy()
        hr = df.datetime.dt.floor("h")
        self.form_hi = df.groupby(hr).high.cummax().to_numpy()
        self.form_lo = df.groupby(hr).low.cummin().to_numpy()
        hh = df.groupby(hr).agg(h=("high", "max"), l=("low", "min"))
        self.hkeys = [k.to_pydatetime() for k in hh.index]
        self.hh, self.hl = hh.h.to_numpy(), hh.l.to_numpy()
        self.first, self.last = df.datetime.iloc[0].to_pydatetime(), df.datetime.iloc[-1].to_pydatetime()

    def bar(self, dt):
        i = self.idx.get(dt)
        return None if i is None else (self.h[i], self.l[i], i)

    def prev_hour(self, hk):
        j = bisect.bisect_left(self.hkeys, hk) - 1
        return None if j < 0 else (self.hh[j], self.hl[j], self.hkeys[j])


# ----------------------------------------------------------------- per-trade labels
def pivots(bars, lo, hi, side):
    """Confirmed 1m pivots with centre in [lo, hi] (inclusive): list of (k, price)."""
    out = []
    for k in range(max(lo, 1), hi + 1):
        c, a, z = bars[k], bars[k - 1], bars[k + 1]
        if side == "short" and c.h > a.h and c.h > z.h:
            out.append((k, c.h))
        if side == "long" and c.l < a.l and c.l < z.l:
            out.append((k, c.l))
    return out


def latest_pivot(bars, hi, side, back=3000):
    for k in range(hi, max(hi - back, 1) - 1, -1):
        c, a, z = bars[k], bars[k - 1], bars[k + 1]
        if side == "short" and c.h > a.h and c.h > z.h:
            return k, c.h
        if side == "long" and c.l < a.l and c.l < z.l:
            return k, c.l
    return None


def prev_day(days, day_keys, ds):
    j = bisect.bisect_left(day_keys, ds) - 1
    return None if j < 0 else days[day_keys[j]]


def t27_label(t, ctx):
    bars, idx = ctx["bars"], ctx["idx"]
    side, sh = t["side"], t["side"] == "short"
    i_s = idx[t["setup_dt"]]
    i_b = idx.get(t["breakout_dt"])
    i_f = idx.get(t["fill_dt"].replace(second=0, microsecond=0))
    s, p = bars[i_s], bars[i_s - 1]
    snap = ctx["snaps"][i_s]
    f, used = {}, {}

    # A1 key-level sweep
    pd_ = prev_day(ctx["days"], ctx["day_keys"], snap["day"])
    levels = []
    if pd_:
        levels.append(("PDH" if sh else "PDL", pd_[1] if sh else pd_[2], pd_[4]))
    for name, hi, lo, last in snap["blocks"]:
        levels.append((f"{name}_{'high' if sh else 'low'}", hi if sh else lo, last))
    if (snap["day_hi"] if sh else snap["day_lo"]) is not None:
        levels.append(("day_high" if sh else "day_low", snap["day_hi"] if sh else snap["day_lo"], bars[i_s - 1].dt))
    hit = None
    for nm, L, last in levels:
        ok = (p.h < L <= s.h and s.o < L and s.c < L) if sh else (p.l > L >= s.l and s.o > L and s.c > L)
        if ok:
            hit = nm
            break
    f["key_sweep"], f["key_level_name"] = ("yes" if hit else "no"), hit
    used["key_sweep"] = max([s.dt] + [x[2] for x in levels])

    # A2 equal highs / lows
    pv = [(k, x) for k, x in pivots(bars, i_s - 120, i_s - 2, side) if (x >= s.o if sh else x <= s.o)]
    best = None
    for a in range(len(pv)):
        for b_ in range(a + 1, len(pv)):
            x1, x2 = pv[a][1], pv[b_][1]
            if abs(x1 - x2) > 1.0:
                continue
            ok = (s.h > max(x1, x2) and s.c < min(x1, x2)) if sh else (s.l < min(x1, x2) and s.c > max(x1, x2))
            if ok and (best is None or abs(x1 - x2) < best):
                best = abs(x1 - x2)
    f["eqh"], f["eqh_gap_pts"] = ("yes" if best is not None else "no"), best
    used["eqh"] = s.dt

    # run / CISD level / protected swing
    up = (lambda b: b.c > b.o) if sh else (lambda b: b.c < b.o)
    end = i_s if up(s) else (i_s - 1 if up(p) else None)
    if end is None:
        run_len, cisd = None, None
        prot = s.h if sh else s.l
    else:
        k = end
        while k - 1 >= 0 and up(bars[k - 1]):
            k -= 1
        run = bars[k:end + 1]
        run_len = len(run)
        cisd = min(b.l for b in run) if sh else max(b.h for b in run)
        ext = run + [s]
        prot = max(b.h for b in ext) if sh else min(b.l for b in ext)
    f["cisd_run_len"], f["cisd_level"], f["prot_swing"] = run_len, cisd, prot

    # B1 / B3 / C3 at the breakout candle
    if i_b is None:
        f["cisd_at_trigger"] = f["trig_expansion"] = f["trig_early"] = "na"
        f["trig_body_ratio"] = f["trig_elapsed_min"] = None
    else:
        bo = bars[i_b]
        if cisd is None:
            f["cisd_at_trigger"] = "na"
        else:
            f["cisd_at_trigger"] = "yes" if ((bo.c < cisd) if sh else (bo.c > cisd)) else "no"
        rng = bo.h - bo.l
        f["trig_body_ratio"] = None if rng <= 0 else abs(bo.c - bo.o) / rng
        f["trig_expansion"] = "na" if rng <= 0 else ("yes" if f["trig_body_ratio"] >= 0.6 else "no")
        el = int((bo.dt - hour_of(bo.dt)).total_seconds() // 60) + 1
        f["trig_elapsed_min"], f["trig_early"] = el, ("yes" if el <= 20 else "no")
        for k_ in ("cisd_at_trigger", "trig_expansion", "trig_early"):
            used[k_] = bo.dt

    # C2 test: c3_60 (trade inside the hour after a 1h C2)
    hk = snap["hour"]
    j = bisect.bisect_left(ctx["hour_keys"], hk)
    if j < 2:
        f["c3_60"], f["prev1h_closure"] = "na", None
        used["c3_60"] = s.dt
    else:
        P, PP = ctx["hours"][ctx["hour_keys"][j - 1]], ctx["hours"][ctx["hour_keys"][j - 2]]
        if sh:
            rev = P[1] > PP[1] and P[3] < PP[1]
            cont = P[3] < PP[2]
            form_ok = snap["hr_hi"] is None or snap["hr_hi"] <= P[1]
        else:
            rev = P[2] < PP[2] and P[3] > PP[2]
            cont = P[3] > PP[1]
            form_ok = snap["hr_lo"] is None or snap["hr_lo"] >= P[2]
        f["c3_60"] = "yes" if (rev and form_ok) else "no"
        f["prev1h_closure"] = "reversal_with" if rev else ("continuation_with" if cont else "other")
        used["c3_60"] = max(P[4], s.dt)
    f["setup_vs_1h_open"] = "yes" if ((s.c > snap["hr_open"]) if sh else (s.c < snap["hr_open"])) else "no"
    # K8 (T31): the FORMING 1h candle's own-side wick at the setup close, as a share of its
    # range so far (setup bar included); and the setup candle's own wick in points
    hh = s.h if snap["hr_hi"] is None else max(snap["hr_hi"], s.h)
    hl = s.l if snap["hr_lo"] is None else min(snap["hr_lo"], s.l)
    hrng = hh - hl
    wk = (hh - max(snap["hr_open"], s.c)) if sh else (min(snap["hr_open"], s.c) - hl)
    f["c2_wick_ratio_60"] = None if hrng <= 0 else wk / hrng
    f["c2_wick_small_60"] = "na" if hrng <= 0 else ("yes" if wk / hrng <= 0.4 else "no")
    f["c2_wick_small_60b"] = "na" if hrng <= 0 else ("yes" if wk / hrng <= 0.5 else "no")
    own = (s.h - max(s.o, s.c)) if sh else (min(s.o, s.c) - s.l)
    f["wick_small_pts"] = "yes" if own <= 3.0 else "no"

    # D1 / D2 on the gating 1m gap
    age = t.get("fvg_age_min")
    i_c3 = idx.get(t["setup_dt"] - timedelta(minutes=age)) if age is not None else None
    if i_c3 is None or i_c3 < 25:
        f["fvg_bos"] = f["fvg_disp"] = "na"
        f["fvg_disp_mult"] = None
        used["fvg_bos"] = used["fvg_disp"] = s.dt
    else:
        c2, i_c1 = bars[i_c3 - 1], i_c3 - 2
        lp = latest_pivot(bars, i_c1 - 2, "long" if sh else "short")
        if lp is None:
            f["fvg_bos"] = "na"
        else:
            f["fvg_bos"] = "yes" if ((c2.c < lp[1]) if sh else (c2.c > lp[1])) else "no"
        med = statistics.median(b.h - b.l for b in bars[i_c1 - 20:i_c1])
        f["fvg_disp_mult"] = None if med <= 0 else (c2.h - c2.l) / med
        f["fvg_disp"] = "na" if med <= 0 else ("yes" if f["fvg_disp_mult"] >= 2.0 else "no")
        used["fvg_bos"] = used["fvg_disp"] = bars[i_c3].dt

    # D3 midnight open
    mo = snap["mo"]
    if mo is None or (s.dt - mo[0]) > timedelta(hours=24):
        f["mo_side"], f["mo_hours_since"] = "na", None
    else:
        f["mo_side"] = "yes" if ((s.c > mo[1]) if sh else (s.c < mo[1])) else "no"
        f["mo_hours_since"] = (s.dt - mo[0]).total_seconds() / 3600
    used["mo_side"] = mo[0] if mo else s.dt

    # D4 5m FVG
    g = snap["g5"]["down" if sh else "up"]
    if g is None or g["broken"]:
        f["fvg5_in"], f["fvg5_size"] = "no", None
        used["fvg5_in"] = s.dt
    else:
        f["fvg5_in"] = "yes" if g["lo"] <= s.c <= g["hi"] else "no"
        f["fvg5_size"] = g["hi"] - g["lo"]
        used["fvg5_in"] = g["last"]

    # E2 step 1: setup wick class
    rng = s.h - s.l
    if rng <= 0:
        f["wick_small"], f["wick_ratio"] = "na", None
    else:
        f["wick_ratio"] = ((s.h - max(s.o, s.c)) if sh else (min(s.o, s.c) - s.l)) / rng
        f["wick_small"] = "yes" if f["wick_ratio"] <= 0.5 else "no"
    used["wick_small"] = s.dt

    # E1b room to the structural pool, levels before the FILL bar
    if i_f is None or i_f not in ctx["snaps"]:
        f["room_2r"], f["room_r"], f["room_level_name"] = "na", None, None
        used["room_2r"] = s.dt
    else:
        fs = ctx["snaps"][i_f]
        pool = []
        pdf = prev_day(ctx["days"], ctx["day_keys"], fs["day"])
        if pdf:
            pool.append(("PDL" if sh else "PDH", pdf[2] if sh else pdf[1], pdf[4]))
        for name, hi, lo, last in fs["blocks"]:
            pool.append((f"{name}_{'low' if sh else 'high'}", lo if sh else hi, last))
        dl = fs["day_lo"] if sh else fs["day_hi"]
        if dl is not None:
            pool.append(("day_low" if sh else "day_high", dl, bars[i_f - 1].dt))
        e = t["entry"]
        beyond = [x for x in pool if (x[1] < e if sh else x[1] > e)]
        if not beyond:
            f["room_2r"], f["room_r"], f["room_level_name"] = "na", None, None
        else:
            nm, L, _ = max(beyond, key=lambda x: x[1]) if sh else min(beyond, key=lambda x: x[1])
            f["room_r"] = abs(e - L) / t["r"]
            f["room_level_name"] = nm
            f["room_2r"] = "yes" if f["room_r"] >= 2.0 else "no"
        used["room_2r"] = max([bars[i_f - 1].dt] + [x[2] for x in pool]) if pool else bars[i_f - 1].dt

    # F1 / F1-repl / F2 SMT
    for key, oth in (("smt_es", ctx["es"]), ("smt_ym", ctx["ym"])):
        a, z = oth.bar(s.dt), oth.bar(p.dt)
        if a is None or z is None:
            f[key] = "na"
        else:
            f[key] = "yes" if ((a[0] <= z[0]) if sh else (a[1] >= z[1])) else "no"
        used[key] = s.dt
    if t["feat"].get("c2_60") != "yes":
        f["smt60_es"] = "na"
    else:
        a, ph = ctx["es"].bar(s.dt), ctx["es"].prev_hour(hk)
        if a is None or ph is None:
            f["smt60_es"] = "na"
        else:
            i = a[2]
            f["smt60_es"] = "yes" if ((ctx["es"].form_hi[i] <= ph[0]) if sh else (ctx["es"].form_lo[i] >= ph[1])) else "no"
    used["smt60_es"] = s.dt
    return f, used


# ----------------------------------------------------------------- reporting
def grp(ts):
    s = stats(ts)
    return {"n": s["n"], "wr": s["wr"], "gper": s["gper"], "net": s["net"]}


def null_p(sub, lab, rng, draws=1000):
    yes = [t for t in sub if t["t27"][lab] == "yes"]
    if not yes:
        return None
    obs = sum(t["net_r"] for t in yes)
    by_y = {}
    for t in sub:
        by_y.setdefault(t["year"], []).append(t["net_r"])
    k = {}
    for t in yes:
        k[t["year"]] = k.get(t["year"], 0) + 1
    pools = {y: np.array(by_y[y]) for y in k}
    tot = np.zeros(draws)
    for y, n in k.items():
        arr = pools[y]
        for d in range(draws):
            tot[d] += arr[rng.choice(len(arr), n, replace=False)].sum()
    return round(float((tot >= obs).mean()), 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--same-bar-tp", default="defer", choices=["defer", "allow", "guard", "frac"])
    ap.add_argument("--full-window", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="k=v")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--trades-csv", type=Path)
    ap.add_argument("--baseline-only", action="store_true", help="W1: no labels, just the stream tables")
    ap.add_argument("--window", action="append", default=[], metavar="HH:MM-HH:MM",
                    help="trade only these ET window(s), flattened at the window close")
    ap.add_argument("--market", choices=["ASIA", "LONDON", "NEWYORK"],
                    help="analyse only the trades filled in this market (the engine run is unchanged)")
    a = ap.parse_args()

    cfg = yaml.safe_load(Path(a.config).read_text())
    for kv in a.set:
        k, v = kv.split("=", 1)
        cfg["strategy"][k.strip()] = parse_val(v.strip())
    if a.full_window:
        cfg["session"] = {"mode": "window", "start_et": "16:00", "end_et": "09:30"}
    if a.window:
        cfg["session"] = {"mode": "windows", "windows": [w.split("-") for w in a.window],
                          "start_et": "00:00", "end_et": "23:59", "flatten": "window"}
    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    if lo < datetime(2020, 1, 1):
        print("WARNING: window starts before 2020-01-01 — violates CLAUDE.md RULE 4")
    bars, per_file = load_window(lo, hi, SOURCES)
    version = code_version()
    print(f"=== T27 Stage-L [{version}]  {a.config}  full_window={a.full_window}  same_bar_tp={a.same_bar_tp} ===")
    print(f"{len(bars)} bars  {bars[0].dt} -> {bars[-1].dt}  {per_file}", flush=True)
    trades, _, _ = run(bars, copy.deepcopy(cfg), same_bar_tp=a.same_bar_tp)
    trades = [t for t in trades if t.get("setup_dt") is not None]
    for t in trades:
        t["year"], t["mkt"], t["sess"] = t["fill_dt"].year, coarse_of(t["fill_dt"]), session_of(t["fill_dt"])
        t["split"] = "IS" if t["fill_dt"] < SPLIT else "HO"
        t["net_r"] = net_r(t)
    if a.market:
        trades = [t for t in trades if t["mkt"] == a.market]
    print(f"{len(trades)} trades{' in ' + a.market if a.market else ''}", flush=True)
    res = {"code_version": version, "config": a.config, "window": [a.start, a.end], "bars": len(bars),
           "first_bar": str(bars[0].dt), "last_bar": str(bars[-1].dt), "same_bar_tp": a.same_bar_tp,
           "full_window": a.full_window, "trades": len(trades)}

    # baseline tables
    base = {"ALL": grp(trades)}
    for k in ("IS", "HO"):
        base[k] = grp([t for t in trades if t["split"] == k])
    for m in ("ASIA", "LONDON", "NEWYORK"):
        sub = [t for t in trades if t["mkt"] == m]
        if sub:
            base[m] = grp(sub)
    for y in sorted({t["year"] for t in trades}):
        base[str(y)] = grp([t for t in trades if t["year"] == y])
    full = stats(trades)
    base["ALL"].update(dd=full["dd"], cut=full["cut"], avgR=full["r"])
    for k in ("IS", "HO"):
        s_ = stats([t for t in trades if t["split"] == k])
        base[k].update(dd=s_["dd"], cut=s_["cut"])
    res["baseline"] = base
    print("\nBASELINE")
    for k, v in base.items():
        print(f"  {k:<8} {v['n']:>6}t  WR {v['wr']:5.1f}  g/t {v['gper']:+.4f}  net {v['net']:+8.1f}"
              + (f"  dd {v['dd']}  cut {v['cut']}" if "dd" in v else ""))
    if a.baseline_only:
        if a.output:
            a.output.parent.mkdir(parents=True, exist_ok=True)
            a.output.write_text(json.dumps(res, indent=2, default=str) + "\n")
            print(f"wrote {a.output}")
        return

    # labels
    idx = {b.dt: i for i, b in enumerate(bars)}
    need_s = {idx[t["setup_dt"]] for t in trades}
    need_f = {idx[x] for x in (t["fill_dt"].replace(second=0, microsecond=0) for t in trades) if x in idx}
    snaps, days, hours = prepass(bars, need_s, need_f)
    t26 = snapshot_features(bars, {t["setup_dt"] for t in trades})
    dts = [b.dt for b in bars]
    ctx = {"bars": bars, "idx": idx, "snaps": snaps, "days": days, "day_keys": sorted(days),
           "hours": hours, "hour_keys": sorted(hours),
           "es": Other(ES_FILE, lo, hi), "ym": Other(YM_FILE, lo, hi)}
    viol = {k: 0 for k in LABELS}
    for t in trades:
        t["feat"] = t26_label(t, t26[t["setup_dt"]], bars, dts)
        t["t27"], t["used"] = t27_label(t, ctx)
        t["t27"]["c2_60"] = t["feat"]["c2_60"]
        for k in LABELS:
            bnd = {"setup": t["setup_dt"], "breakout": t["breakout_dt"],
                   "fill-1": t["fill_dt"].replace(second=0, microsecond=0) - M1}[BOUND[k]]
            if t["used"].get(k) is not None and t["used"][k] > bnd:
                viol[k] += 1

    rng = np.random.default_rng(27)
    res["labels"] = {}
    for lab in LABELS + ["c2_60"]:
        out = {"test": TEST_ID[lab]}
        for part in ("ALL", "IS", "HO"):
            sub = trades if part == "ALL" else [t for t in trades if t["split"] == part]
            out[part] = {}
            for v in ("yes", "no", "na"):
                g = [t for t in sub if t["t27"][lab] == v]
                if g:
                    out[part][v] = {**grp(g), "share": round(len(g) / len(sub), 3)}
        out["market"] = {}
        for m in ("ASIA", "LONDON", "NEWYORK"):
            out["market"][m] = {v: grp([t for t in trades if t["mkt"] == m and t["t27"][lab] == v])
                                for v in ("yes", "no")}
        out["year"] = {}
        for y in sorted({t["year"] for t in trades}):
            gy = [t for t in trades if t["year"] == y and t["t27"][lab] == "yes"]
            gn = [t for t in trades if t["year"] == y and t["t27"][lab] == "no"]
            out["year"][y] = {"n_yes": len(gy), "n_no": len(gn),
                              "wr_gap": round(wr(gy) - wr(gn), 1) if gy and gn else None,
                              "net_yes": round(sum(t["net_r"] for t in gy), 1),
                              "net_no": round(sum(t["net_r"] for t in gn), 1)}
        is_ = [t for t in trades if t["split"] == "IS"]
        out["null_p"] = {"IS": null_p(is_, lab, rng),
                         "HO": null_p([t for t in trades if t["split"] == "HO"], lab, rng),
                         "IS_ex2022": null_p([t for t in is_ if t["year"] != 2022], lab, rng)}
        out["r_bucket"] = {}
        for nm, a_, b_ in (("<8", 0, 8), ("8-12", 8, 12), ("12-16", 12, 16), (">=16", 16, 1e9)):
            out["r_bucket"][nm] = {v: grp([t for t in trades if a_ <= t["r"] < b_ and t["t27"][lab] == v])
                                   for v in ("yes", "no")}
        ys = out["ALL"].get("yes", {}).get("share", 0.0)
        out["coverage_flag"] = "yes>85%" if ys > 0.85 else ("yes<3%" if ys < 0.03 else None)
        out["leak_violations"] = viol.get(lab, 0)
        res["labels"][lab] = out

    # extra cuts
    ex = {}
    ex["cisd_by_run_len"] = {}
    for nm, ok in (("1", lambda n: n == 1), ("2", lambda n: n == 2), ("3", lambda n: n == 3), (">=4", lambda n: n >= 4)):
        ex["cisd_by_run_len"][nm] = {v: grp([t for t in trades if t["t27"]["cisd_run_len"] and ok(t["t27"]["cisd_run_len"])
                                            and t["t27"]["cisd_at_trigger"] == v]) for v in ("yes", "no")}
    ex["trig_elapsed_10min"] = {}
    for b0 in range(0, 60, 10):
        ex["trig_elapsed_10min"][f"{b0 + 1}-{b0 + 10}"] = grp(
            [t for t in trades if t["t27"]["trig_elapsed_min"] and b0 < t["t27"]["trig_elapsed_min"] <= b0 + 10])
    ex["prev1h_closure"] = {v: grp([t for t in trades if t["t27"]["prev1h_closure"] == v])
                            for v in ("reversal_with", "continuation_with", "other")}
    ex["setup_vs_1h_open"] = {v: grp([t for t in trades if t["t27"]["setup_vs_1h_open"] == v]) for v in ("yes", "no")}
    ex["es_missing_share"] = round(sum(1 for t in trades if t["t27"]["smt_es"] == "na") / len(trades), 4)
    ex["ym_covered_trades"] = sum(1 for t in trades if t["t27"]["smt_ym"] != "na")
    ex["key_level_names"] = {}
    for t in trades:
        nm = t["t27"]["key_level_name"]
        if nm:
            ex["key_level_names"][nm] = ex["key_level_names"].get(nm, 0) + 1
    res["extra"] = ex

    # leak samples
    random.seed(27)
    samples = {}
    for lab in LABELS:
        pick = random.sample(trades, 3)
        samples[lab] = [{"setup": str(t["setup_dt"]), "breakout": str(t["breakout_dt"]), "fill": str(t["fill_dt"]),
                         "max_stamp_used": str(t["used"].get(lab)), "bound": BOUND[lab], "value": t["t27"][lab]}
                        for t in pick]
    res["leak_samples"] = samples

    # print
    print(f"\n{'label':<16}{'test':>8}{'part':>5}{'yes n':>7}{'share':>7}{'WR y':>6}{'WR n':>6}{'g/t y':>8}"
          f"{'net y':>8}{'net n':>8}{'null p':>7}  leak")
    for lab, o in res["labels"].items():
        for part in ("ALL", "IS", "HO"):
            y, n = o[part].get("yes", {}), o[part].get("no", {})
            pk = {"ALL": None, "IS": o["null_p"]["IS"], "HO": o["null_p"]["HO"]}[part]
            print(f"{lab:<16}{o['test']:>8}{part:>5}{y.get('n', 0):>7}{y.get('share', 0):>7.3f}"
                  f"{y.get('wr', float('nan')):>6.1f}{n.get('wr', float('nan')):>6.1f}{y.get('gper', 0):>+8.4f}"
                  f"{y.get('net', 0):>+8.1f}{n.get('net', 0):>+8.1f}{'' if pk is None else pk:>7}"
                  f"  {o['leak_violations'] if part == 'ALL' else ''}{'  ' + o['coverage_flag'] if part == 'ALL' and o['coverage_flag'] else ''}")
        mk = o["market"]
        print(f"{'':<16}  ASIA WR {mk['ASIA']['yes']['wr']}/{mk['ASIA']['no']['wr']} net {mk['ASIA']['yes']['net']:+.1f}"
              f"   LDN WR {mk['LONDON']['yes']['wr']}/{mk['LONDON']['no']['wr']} net {mk['LONDON']['yes']['net']:+.1f}"
              f"   NY WR {mk['NEWYORK']['yes']['wr']}/{mk['NEWYORK']['no']['wr']} net {mk['NEWYORK']['yes']['net']:+.1f}"
              f"   IS-ex22 p {o['null_p']['IS_ex2022']}")
        print(f"{'':<16}  years gap: " + " ".join(f"{y % 100:02d}:{v['wr_gap']:+.1f}" if v["wr_gap"] is not None else f"{y % 100:02d}:na"
                                                for y, v in o["year"].items()))

    if a.trades_csv:
        a.trades_csv.parent.mkdir(parents=True, exist_ok=True)
        cols = (["setup_dt", "breakout_dt", "fill_dt", "exit_dt", "year", "split", "market", "session", "side",
                 "entry", "stop", "tp", "r", "outcome", "rr", "net_r"] + LABELS + ["c2_60"] + DESC)
        with open(a.trades_csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for t in trades:
                w.writerow([t.get("setup_dt"), t.get("breakout_dt"), t["fill_dt"], t.get("exit_dt"), t["year"],
                            t["split"], t["mkt"], t["sess"], t["side"], t["entry"], t["stop"], t["tp"], t["r"],
                            t["outcome"], t["rr"], round(t["net_r"], 6)]
                           + [t["t27"][k] for k in LABELS + ["c2_60"]] + [t["t27"].get(k) for k in DESC])
        print(f"wrote {a.trades_csv}")
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(res, indent=2, default=str) + "\n")
        print(f"wrote {a.output}")


if __name__ == "__main__":
    main()
