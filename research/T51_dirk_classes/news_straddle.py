"""T51 D+ — Dirk's 8:30 straddle on every 8:30 ET release 2020-01 -> 2026-09: CPI, NFP, PPI, retail sales
(dates: news_dates.json, official BLS/Census archives). One straddle per release DAY (days with two releases
count once, tagged with both).

Rule (Dirk, bkg/L08): P = 08:29 close; buy stop P+off, sell stop P-off (OCO). After the fill: win = +tgt beyond
the fill level before price returns to the opposite order level (risk 2*off); time exit 08:45 close.
Classified minute by minute on 1m bars: a minute touching both decision levels is AMBIGUOUS. Headline counts
every ambiguous release as a full loss (pessimistic); "opt" drops them (upper bound).
Friction per fill: entry slippage (default 2 ticks) + 1 tick exit + $2.86 RT (0.143 pt).
Sizes: 'pts' = fixed points (Dirk's 30/50 at NQ ~25k); 'pct' = the same as a % of price (30/25000, 50/25000),
which keeps the rule comparable when NQ was ~9k-16k in 2020-22.

  .venv/bin/python research/T51_dirk_classes/news_straddle.py
"""
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, date, time as T
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES   # noqa: E402

HERE = Path(__file__).resolve().parent
ND = json.load(open(HERE / "news_dates.json"))
DAYS = defaultdict(set)
for ev in ("CPI", "NFP", "PPI", "RETAIL"):
    for d in ND[ev]:
        DAYS[date.fromisoformat(d)].add(ev)
bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 1), SOURCES)
IDX = {b.dt: b for b in bars}


def one(d, off, tgt, mode):
    p = IDX.get(datetime.combine(d, T(8, 28)))
    w = [IDX[datetime.combine(d, T(8, m))] for m in range(29, 45) if datetime.combine(d, T(8, m)) in IDX]
    if not p or not w:
        return None
    P = p.c
    if mode == "pct":
        off, tgt = P * off / 25000, P * tgt / 25000
    side, out = None, None
    for x in w:
        if side is None:
            u, l = x.h >= P + off, x.l <= P - off
            if u and l:
                return ("amb", -2 * off, off)
            if u or l:
                side = 1 if u else -1
                if (side > 0 and x.h >= P + off + tgt) or (side < 0 and x.l <= P - off - tgt):
                    return ("win", tgt, off)
                continue
        else:
            th = x.h >= P + off + tgt if side > 0 else x.l <= P - off - tgt
            sh = x.l <= P - off if side > 0 else x.h >= P + off
            if th and sh:
                return ("amb", -2 * off, off)
            if th:
                return ("win", tgt, off)
            if sh:
                return ("loss", -2 * off, off)
    if side is None:
        return ("nofill", 0.0, off)
    return ("time", (w[-1].c - (P + off * side)) * side, off)


def run(off=30, tgt=50, mode="pts", slip=0.5, events=None):
    fric = slip + 0.25 + 2.86 / 20
    rows = []
    for d, evs in sorted(DAYS.items()):
        if events and not (evs & events):
            continue
        r = one(d, off, tgt, mode)
        if r is None or r[0] == "nofill":
            continue
        k, pts, o = r
        rows.append(dict(d=d, evs=evs, kind=k, pts=pts - fric, r=2 * o))
    return rows


def summ(rows, opt=False):
    rs = [r for r in rows if not (opt and r["kind"] == "amb")]
    n = len(rs)
    if not n:
        return dict(n=0)
    pts = sum(r["pts"] for r in rs)
    R = sum(r["pts"] / r["r"] for r in rs)
    dec = [r for r in rs if r["kind"] in ("win", "loss", "time")]
    wins = sum(1 for r in dec if r["kind"] == "win")
    return dict(n=n, amb=sum(1 for r in rs if r["kind"] == "amb"), wr_decided=round(wins / max(len(dec), 1), 3),
                pts=round(pts, 1), R=round(R, 2), R_per=round(R / n, 3))


def boot(rows, k=5000, seed=7):
    random.seed(seed)
    v = [r["pts"] / r["r"] for r in rows]
    if not v:
        return None
    ms = sorted(sum(random.choice(v) for _ in v) / len(v) for _ in range(k))
    return round(ms[int(0.05 * k)], 3), round(ms[int(0.95 * k)], 3), round(sum(m <= 0 for m in ms) / k, 4)


def main():
    out = {}
    print("== headline (offset 30 / target 50 pts, ambiguous = loss), R = points / (2*offset)")
    for evs in (None, {"CPI"}, {"NFP"}, {"PPI"}, {"RETAIL"}):
        name = "ALL" if evs is None else next(iter(evs))
        rows = run(events=evs)
        IS = [r for r in rows if r["d"] < date(2023, 6, 1)]
        HO = [r for r in rows if r["d"] >= date(2023, 6, 1)]
        yr = defaultdict(list)
        for r in rows:
            yr[r["d"].year].append(r)
        o = dict(all=summ(rows), opt=summ(rows, True), IS=summ(IS), HO=summ(HO), boot90=boot(rows),
                 years={y: summ(v)["R"] for y, v in sorted(yr.items())})
        out[name] = o
        print(f"{name:7} {o['all']}  | opt {o['opt']['R']}R | IS {o['IS'].get('R')}R n={o['IS'].get('n')} "
              f"| HO {o['HO'].get('R')}R n={o['HO'].get('n')} | boot90 meanR/trade {o['boot90']} | years {o['years']}")
    print("\n== robustness grid, ALL events (net R, ambiguous = loss): IS / HO")
    grid = {}
    for mode in ("pts", "pct"):
        for off in (20, 30, 40):
            for tgt in (30, 50, 80):
                rows = run(off, tgt, mode)
                IS = summ([r for r in rows if r["d"] < date(2023, 6, 1)])
                HO = summ([r for r in rows if r["d"] >= date(2023, 6, 1)])
                grid[f"{mode}_{off}_{tgt}"] = (IS.get("R"), HO.get("R"), IS.get("n"), HO.get("n"))
                print(f"{mode} off {off:2} tgt {tgt:2}: IS {IS.get('R'):+7.2f}R (n={IS.get('n')})  HO {HO.get('R'):+7.2f}R (n={HO.get('n')})")
    print("\n== entry slippage sensitivity, ALL events, 30/50 pts (net points per contract)")
    sl = {}
    for s in (0.5, 2, 5, 10, 15):
        a = summ(run(slip=s))
        sl[s] = a["pts"]
        print(f"slip {s:4} pts: net {a['pts']:+.1f} pts  ({a['R']:+.2f}R over {a['n']} fills)")
    json.dump(dict(headline=out, grid=grid, slippage=sl), open(HERE / "results" / "news_straddle.json", "w"),
              indent=1, default=str)


if __name__ == "__main__":
    main()
