"""T47 Wave E.2 (VP13) WO#11 steps 3.1 / 3.4 / 4 — outcome-free mechanics of the vp_balance runs.

  .venv/bin/python research/T47_volume_profile/battery/e2_mechanics.py

Reads ONLY fill_dt, side, entry, stop, tp, r, setup_dt and the vpb_* columns of runs/E2/<cell>.csv (never rr /
outcome / exit_* / net_rr). Bars 2019-12-01 -> 2026-10-02 (exclusive).
  3.1  20 fills of the primary (seed 1) re-derived with the exact-Fraction histogram of e1_mechanics.brute_profile
       on the completed bars of the Globex day before the fill bar; the order re-decided from the independent levels
       (shape D, entry at the edge, stop at the range edge +/- 3, R >= 12, opposite-edge target, the fill bar touches
       the level and not the other side's order) -> matches_idea, by code -> defsample/definition_sample_VP13.csv
  extra fills on the bar right after the (re)placement, fills whose fill-bar OPEN is already through the level
       (the limit would have been marketable; the engine books the level = pessimistic) — counts, all cells
  3.4  overlap with S6 Asia (runs/E1/OFF_asia.csv fill_dt / exit_dt only): nights both fill; family fills inside an
       open S6 position (S6 fill <= family fill <= S6 exit)
  4    MDE input: SD(net) per trade of S6 Asia OFF per half x the family's n per half
-> results/E2/mechanics.json
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from src import volume_profile as vp                 # noqa: E402
from e1_mechanics import brute_profile, Bar           # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
RUNS, RES = HERE / "runs" / "E2", HERE / "results" / "E2"
CELLS = ["P", "f", "t", "n", "sp", "sm", "L", "w19"]
READ = ["fill_dt", "side", "entry", "stop", "tp", "r", "setup_dt", "vpb_shape_pos", "vpb_vah", "vpb_val",
        "vpb_rng_hi", "vpb_rng_lo", "vpb_n_bars", "vpb_orders_night", "vpb_gap_fill", "vpb_gap_pts"]


def load(cell):
    df = pd.read_csv(RUNS / f"{cell}.csv", usecols=READ)
    assert sorted(df.columns) == sorted(READ)
    T = df.to_dict("records")
    for t in T:
        t["fill"] = datetime.fromisoformat(t["fill_dt"])
        t["setup"] = datetime.fromisoformat(t["setup_dt"])
    return T


def main():
    df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < RESERVE)]
    assert df.index[-1] < RESERVE
    idx = df.index
    BARS = [Bar(t.to_pydatetime(), o, h, l, c, v) for t, o, h, l, c, v in
            zip(idx, df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["volume"].values)]
    POS = {b.dt: i for i, b in enumerate(BARS)}
    out = {}

    # ---------------------------------------------------------------- fill timing, all cells
    timing = {}
    for c in CELLS:
        T = load(c)
        nxt = sum(1 for t in T if POS[t["fill"]] - 1 >= 0 and BARS[POS[t["fill"]] - 1].dt == t["setup"])
        mk = sum(1 for t in T if ((BARS[POS[t["fill"]]].o >= t["entry"]) if t["side"] == "short"
                                  else (BARS[POS[t["fill"]]].o <= t["entry"])))
        timing[c] = dict(n=len(T), fill_on_bar_after_last_level_change=nxt, fill_bar_open_through_level=mk,
                         share_open_through=round(mk / max(1, len(T)), 4))
    out["fill_timing"] = timing

    # ---------------------------------------------------------------- 3.1 twenty fills
    P = load("P")
    rng = random.Random(2)                       # WO#12: a fresh draw (seed 2) after the v0.51.1 patch
    pick = sorted(rng.sample(range(len(P)), 20))
    rows, lines, maxd, k_ok = [], [], {}, 0
    for i in pick:
        t = P[i]
        k = POS[t["fill"]]
        gx = vp.globex_day_start(BARS[k - 1].dt + timedelta(minutes=1))
        j = k
        while j > 0 and BARS[j - 1].dt >= gx:
            j -= 1
        dev = BARS[j:k]
        bp = brute_profile(dev)
        hi, lo = bp["prices"][-1], bp["prices"][0]
        pos = (bp["poc"] - lo) / (hi - lo) if hi > lo else 0.5
        d = dict(vah=abs(bp["vah"] - t["vpb_vah"]), val=abs(bp["val"] - t["vpb_val"]), hi=abs(hi - t["vpb_rng_hi"]),
                 lo=abs(lo - t["vpb_rng_lo"]), n_bars=abs(len(dev) - t["vpb_n_bars"]),
                 shape_pos=abs(pos - t["vpb_shape_pos"]))
        for kk, v in d.items():
            maxd[kk] = max(maxd.get(kk, 0.0), v)
        shapeD = 0.35 <= pos <= 0.65
        pc = BARS[k - 1].c                                  # close of the bar before the fill (placement)
        fb = BARS[k]
        if t["side"] == "short":
            lvl, s_exp, tp_exp = bp["vah"], hi + 3.0, bp["val"]
            o_line, o_stop = bp["val"], lo - 3.0
            inside, o_inside = pc < lvl, pc > o_line
            fill_exp = lvl if fb.o < lvl else fb.o
        else:
            lvl, s_exp, tp_exp = bp["val"], lo - 3.0, bp["vah"]
            o_line, o_stop = bp["vah"], hi + 3.0
            inside, o_inside = pc > lvl, pc < o_line
            fill_exp = lvl if fb.o > lvl else fb.o
        e_exp = fill_exp
        r_exp = abs(s_exp - fill_exp)
        other_live = abs(o_stop - o_line) >= 12.0 and o_inside
        touched = (fb.h >= lvl) if t["side"] == "short" else (fb.l <= lvl)
        other_touched = other_live and ((fb.l <= o_line) if t["side"] == "short" else (fb.h >= o_line))
        gap_ok = (int(t["vpb_gap_fill"]) == int(fill_exp != lvl or fb.o == lvl)) and abs(t["vpb_gap_pts"] - abs(fill_exp - lvl)) < 1e-9
        ok = (shapeD and len(dev) >= 120 and inside and t["entry"] == e_exp and t["stop"] == s_exp
              and abs(t["r"] - r_exp) < 1e-9 and r_exp >= 12.0 and t["tp"] == tp_exp and touched and not other_touched
              and gap_ok)
        k_ok += ok
        note = (f"{t['side']} fill {t['fill_dt'][:16]} (levels set {t['setup_dt'][11:16]}); dev {dev[0].dt:%H:%M}->"
                f"{dev[-1].dt:%H:%M} {len(dev)} bars; independent POC {bp['poc']} VA [{bp['val']},{bp['vah']}] range "
                f"[{lo},{hi}] pos {pos:.3f} ({'D' if shapeD else 'not D'}); entry {t['entry']} stop {t['stop']} R "
                f"{t['r']} target {t['tp']} (expected {e_exp}/{s_exp}/{r_exp}/{tp_exp}); close before fill {pc} "
                f"({'inside' if inside else 'NOT inside'}); other side {'live' if other_live else 'not live'} at "
                f"{o_line}; fill bar O {fb.o} H {fb.h} L {fb.l}; gap_fill {t['vpb_gap_fill']} ({t['vpb_gap_pts']} pt) "
                f"-> touches {'yes' if touched else 'NO'}, other side {'TOUCHED' if other_touched else 'not touched'}; "
                f"orders that night {t['vpb_orders_night']}")
        lines.append(f"{'y' if ok else 'N'} | {note}")
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market="ASIA", side=t["side"],
                         shape_pos=round(t["vpb_shape_pos"], 4), poc=bp["poc"], vah=t["vpb_vah"], val=t["vpb_val"],
                         rng_hi=t["vpb_rng_hi"], rng_lo=t["vpb_rng_lo"], n_bars=t["vpb_n_bars"], entry=t["entry"],
                         close_before_fill=pc, fill_o=fb.o, fill_h=fb.h, fill_l=fb.l, level=lvl, fill_price=t["entry"],
                         gap_fill=t["vpb_gap_fill"], gap_pts=t["vpb_gap_pts"],
                         stop=t["stop"], R=t["r"], target=t["tp"], orders_night=t["vpb_orders_night"],
                         matches_idea="y" if ok else "n",
                         note=note + " | checked by code on the user's behalf; TradingView visual check not done"))
    with (HERE / "defsample" / "definition_sample_VP13_v2.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    out["sample20"] = dict(selection="random.Random(2).sample of the primary's fills (v0.51.1)", rederive_max_abs_diff=maxd,
                           definition_tally=f"{k_ok}/20", tradingview_visual_check="not done", print=lines)

    # ---------------------------------------------------------------- 3.4 overlap with S6 Asia
    S6 = [(datetime.fromisoformat(r["fill_dt"]), datetime.fromisoformat(r["exit_dt"]))
          for r in csv.DictReader(open(HERE / "runs" / "E1" / "OFF_asia.csv"))]
    s6_nights = Counter(vp.globex_day_start(a) for a, b in S6)
    ov = {}
    for c in ("P", "f", "t", "n", "sp", "sm", "w19"):
        T = load(c)
        for h in ("ALL", "IS", "HO"):
            S = [t for t in T if h == "ALL" or (t["fill"] < SPLIT) == (h == "IS")]
            fam_n = Counter(vp.globex_day_start(t["fill"]) for t in S)
            both = [n for n in fam_n if n in s6_nights]
            inside = 0
            for t in S:
                if any(a <= t["fill"] <= b for a, b in S6 if a.date() >= t["fill"].date() - timedelta(days=1)
                       and a <= t["fill"]):
                    inside += 1
            ov[f"{c}_{h}"] = dict(family_nights=len(fam_n), nights_both_fill=len(both),
                                  family_fills=len(S), family_fills_inside_open_S6=inside,
                                  share_inside=round(inside / max(1, len(S)), 4))
    out["s6_overlap"] = ov

    # ---------------------------------------------------------------- 4 MDE input
    net = {h: [float(r["net_rr"]) for r in csv.DictReader(open(HERE / "runs" / "E1" / "OFF_asia.csv"))
               if h == "ALL" or (r["fill_dt"] < "2023-06-01") == (h == "IS")] for h in ("ALL", "IS", "HO")}
    mde = {}
    for c in CELLS:
        cnt = json.load(open(RES / f"counts_{c}.json"))
        for h in ("ALL", "IS", "HO"):
            sd = float(np.std(net[h], ddof=1)); n = cnt[h]["trades"]
            mde[f"{c}_{h}"] = dict(sd_net_per_trade_S6_asia=round(sd, 4), n_family=n, n_ge_20=n >= 20,
                                   mde_total_R=round(2.49 * sd * math.sqrt(n), 2) if n else None,
                                   mde_per_trade_R=round(2.49 * sd / math.sqrt(n), 4) if n else None)
    out["mde_input"] = mde
    (RES / "mechanics.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v for k, v in out.items() if k != "sample20"}, indent=1, default=str))
    print("\n".join(lines))
    print("rederive max |diff|", maxd, "tally", f"{k_ok}/20")


if __name__ == "__main__":
    main()
