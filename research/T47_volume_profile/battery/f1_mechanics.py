"""T47 Wave F.1 (VP-X1) WO#18 step 3 — mechanics of the POC-reclaim exit from the v0.54.0 record runs.

  .venv/bin/python research/T47_volume_profile/battery/f1_mechanics.py

Reads ONLY fill_dt, side, entry, stop, tp, r, setup_dt and the vpx_* columns of runs/F1/REC_<m>.csv (accept) and
RECX_<m>.csv (recross) for steps 1-2. Bars 2019-12-01 -> 2026-10-02 (exclusive).
  1. 20 would-be reclaims (10 accept, 10 recross; Asia + London pooled, random.Random(1)): fill, entry, stop, target,
     POC at the fill (+ side), the reclaim bar dt / close / POC, bars to reclaim; the POC at the fill (bars before the
     fill bar) and at the reclaim bar (bars through it) re-derived by the exact-Fraction histogram (max |diff|); the
     firing re-decided by code (the reclaim bar qualifies; no earlier bar after the fill qualifies, using the engine's
     own POC helper) -> defsample/definition_sample_VPX1.csv
  2. firing counts per market x half (accept / recross) -> results/F1/firing.json
  3. bar-order check: 3 real trades (Asia) whose FIRST qualifying (accept) bar after the fill also touches the stop
     or the target, walked through PaperSimEngine._walk_one in reclaim mode with that bar's POC -> the stop / target
     wins the bar (this reads the exit KIND of those 3 trades only).
"""
from __future__ import annotations

import csv
import json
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
from src import volume_profile as vp                  # noqa: E402
from src.sim_engine import PaperSimEngine              # noqa: E402
from e1_mechanics import brute_profile, Bar            # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
RUNS, RES = HERE / "runs" / "F1", HERE / "results" / "F1"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
READ = ["fill_dt", "side", "entry", "stop", "tp", "r", "setup_dt", "vpx_poc_fill", "vpx_poc_side", "vpx_reclaim_dt",
        "vpx_reclaim_px", "vpx_bars_to_reclaim", "vpx_fired"]


def load(tag, m):
    df = pd.read_csv(RUNS / f"{tag}_{MKTS[m]}.csv", usecols=READ, keep_default_na=False)
    T = df.to_dict("records")
    for t in T:
        t["fill"] = datetime.fromisoformat(t["fill_dt"])
        t["half"] = "IS" if t["fill"] < SPLIT else "HO"
        t["fired"] = str(t["vpx_fired"]) == "1"
    return T


def main():
    df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < RESERVE)]
    assert df.index[-1] < RESERVE
    idx = df.index
    BARS = [Bar(t.to_pydatetime(), o, h, l, c, v) for t, o, h, l, c, v in
            zip(idx, df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["volume"].values)]
    POS = {b.dt: i for i, b in enumerate(BARS)}
    eng = PaperSimEngine(in_session=lambda d: True, vp_exit_mode="record")      # its POC helper only

    def eng_poc_through(k):          # engine helper: developing POC through bar k (bars before k + bar k)
        return eng._vpx_dev_poc(BARS[max(0, k - 4095):k], BARS[k])

    def brute_dev(k_last):           # exact: dev bars from the Globex day of the minute after bar k_last, through it
        start = vp.globex_day_start(BARS[k_last].dt + timedelta(minutes=1))
        j = k_last
        while j > 0 and BARS[j - 1].dt >= start:
            j -= 1
        return brute_profile(BARS[j:k_last + 1])["poc"]

    out = {}
    # ---------------------------------------------------------------- 1. twenty
    rng = random.Random(1)
    pick = []
    for tag, wording in (("REC", "accept"), ("RECX", "recross")):
        pool = [(m, t) for m in ("ASIA", "LONDON") for t in load(tag, m) if t["fired"]]
        pick += [(wording, m, t) for m, t in rng.sample(pool, 10)]
    rows, lines, maxd, k_ok = [], [], {}, 0
    for wording, m, t in pick:
        k0 = POS[t["fill"]]
        kr = POS[datetime.fromisoformat(t["vpx_reclaim_dt"])]
        poc_fill_b = brute_dev(k0 - 1)
        poc_rec_b = brute_dev(kr)
        poc_rec_e = eng_poc_through(kr)
        d = dict(poc_fill=abs(poc_fill_b - t["vpx_poc_fill"]), poc_reclaim=abs(poc_rec_b - poc_rec_e))
        for kk, v in d.items():
            maxd[kk] = max(maxd.get(kk, 0.0), v)
        e, sd = t["entry"], t["side"]

        def qual(k, poc, ext):
            c = BARS[k].c
            if wording == "accept":
                return (poc > e and c > poc) if sd == "short" else (poc < e and c < poc)
            return (poc < e and ext < poc and c > poc) if sd == "short" else (poc > e and ext > poc and c < poc)
        ext, first = None, None
        for k in range(k0 + 1, kr + 1):
            ext = (BARS[k].l if ext is None else min(ext, BARS[k].l)) if sd == "short" else \
                (BARS[k].h if ext is None else max(ext, BARS[k].h))
            poc = poc_rec_b if k == kr else eng_poc_through(k)
            if qual(k, poc, ext):
                first = k
                break
        side_fill = "at" if poc_fill_b == e else (("target" if poc_fill_b < e else "stop") if sd == "short"
                                                  else ("target" if poc_fill_b > e else "stop"))
        ok = (first == kr and kr - k0 == int(t["vpx_bars_to_reclaim"]) and BARS[kr].c == float(t["vpx_reclaim_px"])
              and side_fill == t["vpx_poc_side"] and d["poc_fill"] == 0 and d["poc_reclaim"] == 0)
        k_ok += ok
        note = (f"[{wording}] {m} {sd} fill {t['fill_dt'][:16]} entry {e} stop {t['stop']} target {t['tp']}; POC at "
                f"fill {t['vpx_poc_fill']} ({t['vpx_poc_side']}; independent {poc_fill_b}); reclaim bar "
                f"{t['vpx_reclaim_dt'][:16]} close {t['vpx_reclaim_px']} POC {poc_rec_e} (independent {poc_rec_b}); "
                f"bars to reclaim {t['vpx_bars_to_reclaim']}; first qualifying bar by code: "
                f"{BARS[first].dt:%m-%d %H:%M}" if first is not None else "none")
        lines.append(f"{'y' if ok else 'N'} | {note}")
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market=m, side=sd, wording=wording, entry=e,
                         stop=t["stop"], target=t["tp"], poc_fill=t["vpx_poc_fill"], poc_side=t["vpx_poc_side"],
                         reclaim_dt=t["vpx_reclaim_dt"], reclaim_close=t["vpx_reclaim_px"], poc_reclaim=poc_rec_e,
                         bars_to_reclaim=t["vpx_bars_to_reclaim"], matches_idea="y" if ok else "n",
                         note=note + " | checked by code on the user's behalf; TradingView visual check not done"))
    with (HERE / "defsample" / "definition_sample_VPX1.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    out["sample20"] = dict(selection="10 accept (REC) + 10 recross (RECX) fired trades, ASIA+LONDON pooled, random.Random(1)",
                           rederive_max_abs_diff=maxd, definition_tally=f"{k_ok}/20",
                           tradingview_visual_check="not done", print=lines)

    # ---------------------------------------------------------------- 2. firing counts
    rolls = sorted({datetime.fromisoformat(k).date() for k in json.load(open(HERE / "counts.json"))["_meta"]["rolls"]})
    B = [(1, 5), (6, 15), (16, 60), (61, 10 ** 9)]
    fire = {}
    for tag in ("REC", "RECX"):
        for m in MKTS:
            T = load(tag, m)
            for h in ("ALL", "IS", "HO"):
                S = [t for t in T if h == "ALL" or t["half"] == h]
                F = [t for t in S if t["fired"]]
                btr = [int(t["vpx_bars_to_reclaim"]) for t in F]
                ps = Counter(t["vpx_poc_side"] for t in S)
                fire[f"{tag}_{m}_{h}"] = dict(
                    n=len(S), fired=len(F), fired_share=round(len(F) / max(1, len(S)), 4),
                    btr_hist={f"{a}-{b}" if b < 10 ** 9 else f">{a - 1}": sum(a <= x <= b for x in btr) for a, b in B},
                    btr_p50=float(np.median(btr)) if btr else None,
                    poc_side_share={k: round(v / max(1, len(S)), 4) for k, v in ps.items()},
                    fired_share_by_poc_side={k: round(sum(t["fired"] for t in S if t["vpx_poc_side"] == k) / v, 4)
                                             for k, v in ps.items()},
                    roll_evening_fills=[(t["fill_dt"], t["fired"]) for t in S
                                        if t["fill"].date() in rolls and t["fill"].time() >= time(18)] if h == "ALL" else None)
    out["firing"] = fire

    # ---------------------------------------------------------------- 3. bar-order check (3 real trades)
    off = list(csv.DictReader(open(RUNS / "OFF_asia.csv")))
    found = []
    for r in off:
        F = datetime.fromisoformat(r["fill_dt"]); k0 = POS[F]
        e, sd, stop, tp = float(r["entry"]), r["side"], float(r["stop"]), float(r["tp"])
        ke = POS[datetime.fromisoformat(r["exit_dt"])]
        for k in range(k0 + 1, ke + 1):
            poc = eng_poc_through(k)
            c = BARS[k].c
            q = (poc > e and c > poc) if sd == "short" else (poc < e and c < poc)
            if q:
                touch = ((BARS[k].h >= stop) or (BARS[k].l <= tp)) if sd == "short" else \
                        ((BARS[k].l <= stop) or (BARS[k].h >= tp))
                if touch:
                    found.append((r, k, poc))
                break
        if len(found) == 3:
            break
    chk = []
    for r, k, poc in found:
        F = datetime.fromisoformat(r["fill_dt"]); k0 = POS[F]
        e = PaperSimEngine(in_session=lambda d: True, vp_exit_mode="reclaim", max_hold_bars=10 ** 6)
        p = {"side": r["side"], "entry": float(r["entry"]), "stop": float(r["stop"]), "tp": float(r["tp"]),
             "r": float(r["r"]), "setup_dt": F, "breakout_dt": F, "stop_dt": None, "fill_dt": F, "vol24": 0.0,
             "be_armed": False, "trail_armed": False, "hwm": float(r["entry"]), "tp_done": False, "phantom": None,
             "span": 1, "vpx_poc_fill": None, "vpx_poc_side": None, "vpx_reclaim_dt": None, "vpx_reclaim_px": None,
             "vpx_bars_to_reclaim": None, "vpx_fired": 0, "_vpx_run": 0, "_vpx_ext": None}
        e.positions.append(p)
        e.last_bar = BARS[k0]
        e._vpx_poc_at = lambda bar, kk=k, pc=poc: pc if bar.dt == BARS[kk].dt else -1e18 if r["side"] == "long" else 1e18
        for j in range(k0 + 1, k + 1):
            if e._walk_one(p, BARS[j]):
                break
            e.last_bar = BARS[j]
        tr = e.trades[-1] if e.trades else None
        chk.append(dict(fill_dt=r["fill_dt"], side=r["side"], qualifying_bar=str(BARS[k].dt), bar_ohlc=(BARS[k].o, BARS[k].h,
                        BARS[k].l, BARS[k].c), poc=poc, stop=r["stop"], target=r["tp"],
                        engine_exit_kind=None if tr is None else tr["exit_kind"],
                        engine_exit_dt=None if tr is None else str(tr["exit_dt"])))
    out["bar_order_check"] = chk
    (RES / "mechanics.json").write_text(json.dumps(out, indent=1, default=str))
    print("\n".join(lines))
    print("rederive", maxd, "tally", f"{k_ok}/20")
    print(json.dumps(chk, default=str))


if __name__ == "__main__":
    main()
