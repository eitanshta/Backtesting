"""T47 Wave E.4 (VP12-E) WO#16 step 3 — outcome-free mechanics of the vp_level runs.

  .venv/bin/python research/T47_volume_profile/battery/e4_mechanics.py

Reads ONLY fill_dt, side, entry, stop, tp, r, setup_dt and the vpl_* columns of runs/E4/<cell>_<market>.csv.
  1. marketable check (the close of the bar before the fill at / through the ORDER level) = 0 for every run
  2. 20 fills of P (pooled over asia / london / ny, random.Random(1)) re-derived: independent window code + the
     exact-Fraction histogram (e1_mechanics.brute_profile) -> VAH / VAL / POC / VA width (max |diff|); the order
     re-decided (level untouched by the day before the fill bar, nearest untouched level on its side inside the
     close, fill price, stop / R / target) -> defsample/definition_sample_VP12E.csv (matches_idea by code)
  4. S6 overlap (S6 OFF lists, fill_dt / exit_dt only)
  5. MDE input (SD of the market's S6 OFF net per trade)
-> results/E4/mechanics.json
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from src import volume_profile as vp                    # noqa: E402
from e1_mechanics import brute_profile, Bar              # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
RUNS, RES = HERE / "runs" / "E4", HERE / "results" / "E4"
MARKETS = ("asia", "london", "ny")
CELLS = ("P", "s", "t", "addpoc", "sp", "sm")
S6 = {"asia": "OFF_asia", "london": "OFF_london", "ny": "OFF_ny_c2"}
READ = ["fill_dt", "side", "entry", "stop", "tp", "r", "setup_dt", "vpl_profile", "vpl_kind", "vpl_level",
        "vpl_va_width", "vpl_gap_fill", "vpl_gap_pts", "vpl_n_levels_day", "vpl_fill_idx_day"]


def load(name):
    df = pd.read_csv(RUNS / f"{name}.csv", usecols=READ)
    T = df.to_dict("records")
    for t in T:
        t["fill"] = datetime.fromisoformat(t["fill_dt"])
        t["half"] = "IS" if t["fill"] < SPLIT else "HO"
    return T


def gx(t):
    d = t.date() if t.time() >= time(17) else t.date() - timedelta(days=1)
    return datetime(d.year, d.month, d.day, 18)


def main():
    df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < RESERVE)]
    assert df.index[-1] < RESERVE
    idx = df.index
    BARS = [Bar(t.to_pydatetime(), o, h, l, c, v) for t, o, h, l, c, v in
            zip(idx, df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["volume"].values)]
    POS = {b.dt: i for i, b in enumerate(BARS)}

    def first_at_or_after(t):
        return int(idx.searchsorted(t))

    def slice_(a, b):
        return BARS[first_at_or_after(a):first_at_or_after(b)]

    out = {}
    # ---------------------------------------------------------------- 1. marketable
    mk = {}
    for m in MARKETS:
        for c in CELLS:
            T = load(f"{c}_{m}")
            n_mk = n_op = 0
            for t in T:
                k = POS[t["fill"]]
                pc, fo = BARS[k - 1].c, BARS[k].o
                lvl = t["vpl_level"]
                n_mk += (pc >= lvl) if t["side"] == "short" else (pc <= lvl)
                n_op += (fo >= lvl) if t["side"] == "short" else (fo <= lvl)
            mk[f"{c}_{m}"] = dict(n=len(T), marketable=int(n_mk), fill_bar_open_through_level=int(n_op),
                                  gap_fills=int(sum(t["vpl_gap_fill"] == 1 for t in T)))
    out["marketable"] = mk

    # ---------------------------------------------------------------- 2. twenty fills
    pool = [(m, t) for m in MARKETS for t in load(f"P_{m}")]
    rng = random.Random(1)
    pick = rng.sample(pool, 20)
    rows, lines, maxd, k_ok = [], [], {}, 0
    for m, t in pick:
        F = t["fill"]
        k = POS[F]
        first = None
        # the day's first in-window bar = the first bar of this Globex day inside the cell's window
        day = gx(F)
        rth_cell = m == "ny"
        win = (lambda b: b.dt.time() >= time(20)) if m == "asia" else \
              (lambda b: time(2) <= b.dt.time() < time(9, 30)) if m == "london" else \
              (lambda b: time(9, 30) <= b.dt.time() < time(16))
        j = first_at_or_after(day)
        while not win(BARS[j]):
            j += 1
        first = BARS[j].dt
        # independent windows
        d = day.date() if True else None
        # prior RTH: the most recent 09:30-16:00 with >= 60 bars that ended before this Globex day's 18:00
        rd = day.date()
        for _ in range(10):
            a_, b_ = datetime.combine(rd, time(9, 30)), datetime.combine(rd, time(16))
            if len(slice_(a_, b_)) >= 60 and b_ <= day:
                break
            rd -= timedelta(days=1)
        rth = slice_(datetime.combine(rd, time(9, 30)), datetime.combine(rd, time(16)))
        # prior overnight: the most recent [prev 18:00, 09:30) with >= 60 bars whose 09:30 <= the first window bar
        od = first.date() if first.time() >= time(9, 30) else first.date() - timedelta(days=1)
        for _ in range(10):
            e_ = datetime.combine(od, time(9, 30))
            s_ = gx(e_ - timedelta(minutes=1))
            if len(slice_(s_, e_)) >= 60 and e_ <= first:
                break
            od -= timedelta(days=1)
        on = slice_(gx(datetime.combine(od, time(9, 30)) - timedelta(minutes=1)), datetime.combine(od, time(9, 30)))
        prof = {"rth": brute_profile(rth), "on": brute_profile(on)}
        bp = prof[t["vpl_profile"]]
        exp_level = bp["vah"] if t["vpl_kind"] == "vah" else bp["val"]
        diffs = dict(level=abs(exp_level - t["vpl_level"]), va_width=abs((bp["vah"] - bp["val"]) - t["vpl_va_width"]))
        for kk, v in diffs.items():
            maxd[kk] = max(maxd.get(kk, 0.0), v)
        start = datetime.combine(F.date(), time(9, 30)) if rth_cell else day
        before = slice_(start, F)
        hi, lo = max(b.h for b in before), min(b.l for b in before)
        pc = BARS[k - 1].c
        fb = BARS[k]
        if t["side"] == "short":
            untouched = hi < exp_level
            inside = pc < exp_level
            others = [p["vah"] for p in prof.values() if hi < p["vah"] and pc < p["vah"]]
            nearest = min(others) == exp_level if others else False
            fill = exp_level if fb.o < exp_level else fb.o
            stop, tp = fill + 12.0, fill - 12.0
            touched = fb.h >= exp_level
        else:
            untouched = lo > exp_level
            inside = pc > exp_level
            others = [p["val"] for p in prof.values() if lo > p["val"] and pc > p["val"]]
            nearest = max(others) == exp_level if others else False
            fill = exp_level if fb.o > exp_level else fb.o
            stop, tp = fill - 12.0, fill + 12.0
            touched = fb.l <= exp_level
        ny_ok = (not rth_cell) or (F >= datetime.combine(F.date(), time(10)))
        ok = (untouched and inside and nearest and touched and ny_ok and t["entry"] == fill and t["stop"] == stop
              and t["tp"] == tp and t["r"] == 12.0 and diffs["level"] == 0)
        k_ok += ok
        note = (f"{m} {t['side']} {t['vpl_profile']}.{t['vpl_kind']} level {t['vpl_level']} (independent {exp_level}; "
                f"RTH {rd} VA [{prof['rth']['val']},{prof['rth']['vah']}] POC {prof['rth']['poc']}; ON ->{od} VA "
                f"[{prof['on']['val']},{prof['on']['vah']}] POC {prof['on']['poc']}); day {'RTH' if rth_cell else 'Globex'} "
                f"range before fill [{lo},{hi}] -> {'untouched' if untouched else 'TOUCHED'}; close before fill {pc} "
                f"({'inside' if inside else 'NOT inside'}); nearest on its side {nearest}; fill bar O {fb.o} H {fb.h} "
                f"L {fb.l} -> fill {t['entry']} (expected {fill}, gap {t['vpl_gap_fill']}); stop {t['stop']} R {t['r']} "
                f"target {t['tp']}; fill #{t['vpl_fill_idx_day']} of the day")
        lines.append(f"{'y' if ok else 'N'} | {t['fill_dt'][:16]} | {note}")
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market=m, side=t["side"], profile=t["vpl_profile"],
                         kind=t["vpl_kind"], level=t["vpl_level"], va_width=t["vpl_va_width"], close_before_fill=pc,
                         fill_o=fb.o, fill_h=fb.h, fill_l=fb.l, fill=t["entry"], stop=t["stop"], R=t["r"], target=t["tp"],
                         gap_fill=t["vpl_gap_fill"], matches_idea="y" if ok else "n",
                         note=note + " | checked by code on the user's behalf; TradingView visual check not done"))
    with (HERE / "defsample" / "definition_sample_VP12E.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    out["sample20"] = dict(selection="random.Random(1).sample of P fills pooled over asia / london / ny",
                           rederive_max_abs_diff=maxd, definition_tally=f"{k_ok}/20",
                           tradingview_visual_check="not done", print=lines)

    # ---------------------------------------------------------------- 4. S6 overlap
    ov = {}
    for m in MARKETS:
        s6 = [(datetime.fromisoformat(r["fill_dt"]), datetime.fromisoformat(r["exit_dt"]))
              for r in csv.DictReader(open(RUNS / f"{S6[m]}.csv"))]
        s6_days = {gx(a) for a, b in s6}
        for c in CELLS:
            T = load(f"{c}_{m}")
            for h in ("ALL", "IS", "HO"):
                S = [t for t in T if h == "ALL" or t["half"] == h]
                fam_days = {gx(t["fill"]) for t in S}
                inside = sum(1 for t in S if any(a <= t["fill"] <= b for a, b in s6 if abs((a - t["fill"]).days) <= 1))
                ov[f"{c}_{m}_{h}"] = dict(family_days=len(fam_days), days_both_fire=len(fam_days & s6_days),
                                          family_fills=len(S), inside_open_S6=inside,
                                          share_inside=round(inside / max(1, len(S)), 4))
    out["s6_overlap"] = ov

    # ---------------------------------------------------------------- 5. MDE
    mde = {}
    for m in MARKETS:
        net = {h: [float(r["net_rr"]) for r in csv.DictReader(open(RUNS / f"{S6[m]}.csv"))
                   if h == "ALL" or (r["fill_dt"] < "2023-06-01") == (h == "IS")] for h in ("ALL", "IS", "HO")}
        for c in CELLS:
            cnt = json.load(open(RES / f"counts_{c}_{m}.json"))
            for h in ("ALL", "IS", "HO"):
                sd = float(np.std(net[h], ddof=1)); n = cnt[h]["trades"]
                mde[f"{c}_{m}_{h}"] = dict(sd_S6=round(sd, 4), n=n, n_ge_20=n >= 20,
                                           mde_per_trade=round(2.49 * sd / math.sqrt(n), 4) if n else None,
                                           mde_total=round(2.49 * sd * math.sqrt(n), 2) if n else None)
    out["mde_input"] = mde
    (RES / "mechanics.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out["marketable"]))
    print("\n".join(lines))
    print("rederive max |diff|", maxd, "tally", f"{k_ok}/20")


if __name__ == "__main__":
    main()
