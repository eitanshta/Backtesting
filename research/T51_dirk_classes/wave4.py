"""T51 wave 4 (bar part): E2 post-release drift, E3 vol-scaled offset, E4 exit grid, E5 release selection + FOMC.
Rules: PREREG_W4.md.   .venv/bin/python research/T51_dirk_classes/wave4.py
"""
import json
import random
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime, date, time as T, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES   # noqa: E402

ND = json.load(open(HERE / "news_dates.json"))
EV = {k: [date.fromisoformat(x) for x in ND[k]] for k in ("CPI", "NFP", "PPI", "RETAIL", "FOMC")}
ALL_EVENT_DAYS = {d for v in EV.values() for d in v}
SPLIT = date(2023, 6, 1)
INST = {
    "NQ": dict(src=SOURCES, tick=0.25, comm=2.86 / 20, ref_px=25000.0),
    "ES": dict(src=["data/ES_1m_2020_2026-10.csv"], tick=0.25, comm=2.86 / 50, ref_px=25000.0),
}


def load(inst):
    bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 2), INST[inst]["src"])
    return {b.dt: b for b in bars}


def scale(inst, P, pts):
    """NQ: points as given. ES: the same fraction of price (pts/25000 of the NQ reference level)."""
    return pts if inst == "NQ" else P * pts / 25000.0


def times_for(ev):
    if ev == "FOMC":
        return T(13, 58), [T(13, m) for m in (59,)] + [T(14, m) for m in range(0, 15)]
    return T(8, 28), [T(8, m) for m in range(29, 45)]


def straddle(idx, inst, d, ev, off_pts, tgt_pts, exit_mode="tgt", off_abs=None, tgt_abs=None):
    """Returns (kind, pnl_pts_net, R_unit) or None. Pessimistic: a bar touching both decision levels = loss."""
    tref, mins = times_for(ev)
    p = idx.get(datetime.combine(d, tref))
    w = [idx[datetime.combine(d, m)] for m in mins if datetime.combine(d, m) in idx]
    if not p or not w:
        return None
    P = p.c
    off = off_abs if off_abs is not None else scale(inst, P, off_pts)
    tgt = tgt_abs if tgt_abs is not None else (scale(inst, P, tgt_pts) if tgt_pts else None)
    tick, comm = INST[inst]["tick"], INST[inst]["comm"]
    fric = 2 * tick + tick + comm
    R = 2 * off
    side = None
    for k, x in enumerate(w):
        if side is None:
            u, l = x.h >= P + off, x.l <= P - off
            if u and l:
                return ("amb", -R - fric, R)
            if u or l:
                side = 1 if u else -1
                lvl, S = P + off * side, P - off * side
                if exit_mode == "tgt" and ((side > 0 and x.h >= lvl + tgt) or (side < 0 and x.l <= lvl - tgt)):
                    return ("win", tgt - fric, R)
                best, half_done, banked, stop = (x.h if side > 0 else x.l), False, 0.0, S
                if exit_mode == "trail" and ((side > 0 and x.h >= lvl + scale(inst, P, 50)) or (side < 0 and x.l <= lvl - scale(inst, P, 50))):
                    half_done, banked = True, 0.5 * scale(inst, P, 50)
                continue
            continue
        # position open
        hit_s = x.l <= stop if side > 0 else x.h >= stop
        if exit_mode == "tgt":
            hit_t = x.h >= lvl + tgt if side > 0 else x.l <= lvl - tgt
            if hit_s:
                return ("loss", (stop - lvl) * side - fric, R)
            if hit_t:
                return ("win", tgt - fric, R)
        elif exit_mode == "time0835":
            if hit_s:
                return ("loss", (stop - lvl) * side - fric, R)
            if x.dt.time() >= T(8, 34):
                return ("time", (x.c - lvl) * side - fric, R)
        elif exit_mode == "trail":
            rem = 0.5 if half_done else 1.0
            if hit_s:
                return ("trail", banked + rem * (stop - lvl) * side - fric, R)
            if not half_done and ((side > 0 and x.h >= lvl + scale(inst, P, 50)) or (side < 0 and x.l <= lvl - scale(inst, P, 50))):
                half_done, banked = True, 0.5 * scale(inst, P, 50)
            best = max(best, x.h) if side > 0 else min(best, x.l)
            stop = max(stop, best - scale(inst, P, 40)) if side > 0 else min(stop, best + scale(inst, P, 40))
    if side is None:
        return None
    last = w[-1].c
    if exit_mode == "trail":
        rem = 0.5 if half_done else 1.0
        return ("time", banked + rem * (last - lvl) * side - fric, R)
    return ("time", (last - lvl) * side - fric, R)


def stats(rows):
    """rows: (date, R_multiple)"""
    if not rows:
        return dict(n=0)
    v = [r for _, r in rows]
    random.seed(11)
    bs = [st.mean(random.choices(v, k=len(v))) for _ in range(4000)]
    IS = sum(r for d, r in rows if d < SPLIT)
    HO = sum(r for d, r in rows if d >= SPLIT)
    return dict(n=len(v), R=round(sum(v), 2), per=round(st.mean(v), 3), IS=round(IS, 2), HO=round(HO, 2),
                p_le0=round(sum(b <= 0 for b in bs) / len(bs), 4))


# ----------------------------------------------------------------------------- E2 drift
def drift(idx, inst, days, entry_t, mode):
    out = []
    tick, comm = INST[inst]["tick"], INST[inst]["comm"]
    for d in days:
        p = idx.get(datetime.combine(d, T(8, 28)))
        e = idx.get(datetime.combine(d, entry_t))
        if not p or not e:
            continue
        P, C = p.c, e.c
        thr = scale(inst, P, 30)
        mv = C - P
        if abs(mv) <= thr:
            continue
        s = 1 if mv > 0 else -1
        side = s if mode == "cont" else -s
        entry = C + tick * side
        path = [idx[datetime.combine(d, T(8, m))] for m in range(29, 60) if datetime.combine(d, T(8, m)) in idx
                and T(8, m) <= entry_t]
        if mode == "cont":
            stop = P
        else:
            ext = max(b.h for b in path) if s > 0 else min(b.l for b in path)
            stop = ext + tick * s
        R = abs(entry - stop)
        if R <= 0:
            continue
        exit_px, last, cur = None, None, datetime.combine(d, entry_t) + timedelta(minutes=1)
        end = datetime.combine(d, T(9, 24))
        while cur <= end:
            b = idx.get(cur)
            cur += timedelta(minutes=1)
            if not b:
                continue
            if (side > 0 and b.o <= stop) or (side < 0 and b.o >= stop):
                exit_px = b.o; break
            if (side > 0 and b.l <= stop) or (side < 0 and b.h >= stop):
                exit_px = stop; break
            last = b
        if exit_px is None:
            exit_px = last.c if last is not None else entry
        pnl = (exit_px - entry) * side - tick - comm
        out.append((d, pnl / R))
    return out


def main():
    res = {}
    idx = {i: load(i) for i in ("NQ", "ES")}
    # ---- E2
    weekdays = sorted({dt.date() for dt in idx["NQ"] if dt.weekday() < 5 and dt.time() == T(8, 28)})
    null_days = [d for d in weekdays if d not in ALL_EVENT_DAYS]
    print("== E2 post-release drift (R per trade; stop P for continuation)")
    for mode in ("cont", "fade"):
        for et in (T(8, 31), T(8, 35)):
            for inst in ("NQ", "ES"):
                r_cpi = stats(drift(idx[inst], inst, EV["CPI"], et, mode))
                r_null = stats(drift(idx[inst], inst, null_days, et, mode))
                res[f"E2_{mode}_{et:%H%M}_{inst}"] = dict(cpi=r_cpi, null=r_null)
                print(f"{mode:4} {et:%H:%M} {inst}: CPI {r_cpi}   | null (non-event days) {r_null}")
            for ev in ("NFP", "PPI", "RETAIL"):
                r = stats(drift(idx["NQ"], "NQ", EV[ev], et, mode))
                res[f"E2_{mode}_{et:%H%M}_NQ_{ev}"] = r
                print(f"        NQ {ev}: {r}")
    # ---- E3
    print("\n== E3 vol-scaled offset (CPI, R = 2*offset)")
    for inst in ("NQ", "ES"):
        rows = []
        for d in EV["CPI"]:
            pre = [idx[inst].get(datetime.combine(d, T(8, m))) for m in range(0, 29)]
            pre = [b for b in pre if b]
            if len(pre) < 20:
                continue
            off = 3 * st.median(b.h - b.l for b in pre)
            r = straddle(idx[inst], inst, d, "CPI", None, None, "tgt", off_abs=off, tgt_abs=off * 5 / 3)
            if r:
                rows.append((d, r[1] / r[2]))
        res[f"E3_vol_{inst}"] = stats(rows)
        fixed = [(d, r[1] / r[2]) for d in EV["CPI"] for r in [straddle(idx[inst], inst, d, "CPI", 30, 50)] if r]
        res[f"E3_fixed_{inst}"] = stats(fixed)
        print(f"{inst}: vol-scaled {res[f'E3_vol_{inst}']}   | fixed 30/50 {res[f'E3_fixed_{inst}']}")
    # ---- E4
    print("\n== E4 exit grid (CPI, offset 30, stop opposite level)")
    for name, tgt, mode in (("T50", 50, "tgt"), ("T80", 80, "tgt"), ("NOTGT_0835", None, "time0835"), ("HALF50_TRAIL40", None, "trail")):
        for inst in ("NQ", "ES"):
            rows = [(d, r[1] / r[2]) for d in EV["CPI"] for r in [straddle(idx[inst], inst, d, "CPI", 30, tgt, mode)] if r]
            res[f"E4_{name}_{inst}"] = stats(rows)
            print(f"{name:15} {inst}: {res[f'E4_{name}_{inst}']}")
    # ---- E5
    print("\n== E5 release selection by trailing first-move + FOMC")
    allrel = []
    for ev, ds in EV.items():
        tref, _ = times_for(ev)
        t1 = T(8, 31) if ev != "FOMC" else T(14, 1)
        hist = []
        for d in sorted(ds):
            p = idx["NQ"].get(datetime.combine(d, tref)); q = idx["NQ"].get(datetime.combine(d, t1))
            fm = abs(q.c - p.c) if p and q else None
            med = st.median(hist[-6:]) if len(hist) >= 6 else None
            r = straddle(idx["NQ"], "NQ", d, ev, 30, 50)
            allrel.append(dict(d=d, ev=ev, med=med, R=(r[1] / r[2]) if r else None))
            if fm is not None:
                hist.append(fm)
    best = None
    for X in (20, 30, 40, 50):
        ins = [(r["d"], r["R"]) for r in allrel if r["d"] < SPLIT and r["med"] is not None and r["med"] >= X and r["R"] is not None]
        tot = sum(x for _, x in ins)
        print(f"X={X}: first half {len(ins)} trades {tot:+.2f}R")
        if best is None or tot > best[1]:
            best = (X, tot)
    X = best[0]
    ho = [(r["d"], r["R"]) for r in allrel if r["d"] >= SPLIT and r["med"] is not None and r["med"] >= X and r["R"] is not None]
    by_ev = defaultdict(float)
    for r in allrel:
        if r["d"] >= SPLIT and r["med"] is not None and r["med"] >= X and r["R"] is not None:
            by_ev[r["ev"]] += r["R"]
    res["E5_selection"] = dict(X=X, second_half=stats(ho), by_event={k: round(v, 2) for k, v in by_ev.items()})
    print(f"chosen X={X} -> second half {res['E5_selection']}")
    for inst in ("NQ", "ES"):
        rows = [(d, r[1] / r[2]) for d in EV["FOMC"] for r in [straddle(idx[inst], inst, d, "FOMC", 30, 50)] if r]
        res[f"E5_FOMC_{inst}"] = stats(rows)
        print(f"FOMC straddle 30/50 {inst}: {res[f'E5_FOMC_{inst}']}")
    json.dump(res, open(HERE / "results" / "wave4.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
