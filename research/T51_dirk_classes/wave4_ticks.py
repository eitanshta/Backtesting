"""T51 wave 4 E1 (+ tick confirmation of E4 exits): CPI straddle on trade ticks, MNQ and MES.
Entry-fill variants: first print through the level (base), worst print within 1 s / 2 s after the trigger second,
stop-limit 10 / 20 pts through the level (missed if no print inside the limit band; then never filled).
Exits: target +50 (T50), no target + flat at 08:35:00 (NOTGT), half off at +50 + 40-pt trail, flat 08:45 (TRAIL).
Stop = opposite order level, exited at the first print at/through it. P = last print before 08:29:50.
RAW ticks headline; bar-range-cleaned beside it for MNQ. MES sizes = the same % of price (30/25000 etc.).
  .venv/bin/python research/T51_dirk_classes/wave4_ticks.py
"""
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
TD = HERE / "ticks"
sys.path.insert(0, str(HERE.parents[1]))
from scripts.bar_window import load_window, SOURCES   # noqa: E402

PCUT = "08:29:50"


def load(f):
    return [(r["time"], float(r["price"])) for r in csv.DictReader(open(TD / f))]


def tsec(t):
    h, m, s = map(int, t.split(":")); return h * 3600 + m * 60 + s


def sim(rows, inst, fillmode="first", exitmode="T50", comm=0.143):
    pre = [r for r in rows if r[0] < PCUT]
    if not pre:
        return None
    P = pre[-1][1]
    k = 1.0 if inst == "MNQ" else P / 25000.0 * 1.0
    sc = (lambda x: x) if inst == "MNQ" else (lambda x: P * x / 25000.0)
    off, tgt, trail, part = sc(30), sc(50), sc(40), sc(50)
    post = [r for r in rows if PCUT <= r[0] < "08:45:00"]
    side = None
    i = 0
    while i < len(post):
        t, px = post[i]
        if px >= P + off or px <= P - off:
            side = 1 if px >= P + off else -1
            lvl = P + off * side
            break
        i += 1
    if side is None:
        return dict(kind="nofill")
    t0 = tsec(post[i][0])
    if fillmode == "first":
        fill, j = post[i][1], i
    elif fillmode in ("w1", "w2"):
        lim = t0 + (1 if fillmode == "w1" else 2)
        seg = [(n, p) for n, (tt, p) in enumerate(post) if n >= i and tsec(tt) <= lim]
        fill = max(p for _, p in seg) if side > 0 else min(p for _, p in seg)
        j = seg[-1][0]
    else:
        band = 10 if fillmode == "sl10" else 20
        band = sc(band)
        j = next((n for n in range(i, len(post)) if (lvl <= post[n][1] <= lvl + band if side > 0 else lvl - band <= post[n][1] <= lvl)), None)
        if j is None:
            # what would the trade have done? report outcome of the base fill for the 'missed' analysis
            base = sim(rows, inst, "first", exitmode, comm)
            return dict(kind="missed", base=base)
        fill = post[j][1]
    S = P - off * side
    best, half, banked, stop = fill, False, 0.0, S
    for tt, px in post[j + 1:]:
        if exitmode == "NOTGT" and tt >= "08:35:00":
            return dict(kind="time", pts=(px - fill) * side - comm, slip=(fill - lvl) * side)
        if (px - stop) * side <= 0:
            rem = 0.5 if half else 1.0
            return dict(kind="stop", pts=banked + rem * (px - fill) * side - comm, slip=(fill - lvl) * side)
        if exitmode == "T50" and (px - (lvl + (tgt + 0.25) * side)) * side >= 0:
            return dict(kind="win", pts=(lvl + tgt * side - fill) * side - comm, slip=(fill - lvl) * side)
        if exitmode == "TRAIL":
            if not half and (px - (lvl + (part + 0.25) * side)) * side >= 0:
                half, banked = True, 0.5 * ((lvl + part * side - fill) * side)
            best = max(best, px) if side > 0 else min(best, px)
            stop = max(stop, best - trail) if side > 0 else min(stop, best + trail)
    last = post[-1][1]
    rem = 0.5 if half else 1.0
    return dict(kind="time", pts=banked + rem * (last - fill) * side - comm, slip=(fill - lvl) * side)


def run(chosen, inst, cleaner=None):
    out = {}
    for ex in ("T50", "NOTGT", "TRAIL"):
        for fm in ("first", "w1", "w2", "sl10", "sl20"):
            rs = []
            for d, f in chosen.items():
                if not f:
                    continue
                rows = load(f)
                if cleaner:
                    rows = cleaner(rows, d)
                r = sim(rows, inst, fm, ex)
                if r:
                    rs.append(r)
            filled = [r for r in rs if r["kind"] not in ("nofill", "missed")]
            missed = [r for r in rs if r["kind"] == "missed"]
            pts = sum(r["pts"] for r in filled)
            mb = [r["base"]["pts"] for r in missed if r["base"] and "pts" in r["base"]]
            out[f"{ex}_{fm}"] = dict(fills=len(filled), pts=round(pts, 1),
                                     wins=sum(r["pts"] > 0 for r in filled),
                                     missed=len(missed), missed_would_have=round(sum(mb), 1))
            print(f"{inst} {ex:5} {fm:5}: {len(filled):2} fills {pts:+8.1f} pts  wins {out[f'{ex}_{fm}']['wins']:2}"
                  + (f"  missed {len(missed)} (would have made {sum(mb):+.1f})" if missed else ""))
    return out


def main():
    res = {}
    mnq = json.load(open(TD / "chosen.json"))
    bars, _ = load_window(datetime(2024, 11, 1), datetime(2026, 10, 2), SOURCES)
    idx = {b.dt: b for b in bars}

    def clean(rows, d):
        out = []
        for t, px in rows:
            b = idx.get(datetime.fromisoformat(f"{d} {t[:5]}:00"))
            if b is None or b.l - 0.25 <= px <= b.h + 0.25:
                out.append((t, px))
        return out
    print("== MNQ raw ticks"); res["MNQ_raw"] = run(mnq, "MNQ")
    print("\n== MNQ cleaned ticks"); res["MNQ_clean"] = run(mnq, "MNQ", clean)
    mes_f = TD / "chosen_MES.json"
    if mes_f.exists():
        print("\n== MES raw ticks (sizes as % of price)"); res["MES_raw"] = run(json.load(open(mes_f)), "MES")
    json.dump(res, open(HERE / "results" / "wave4_ticks.json", "w"), indent=1)


if __name__ == "__main__":
    main()
