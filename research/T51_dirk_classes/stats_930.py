"""T51 E/F claim check (no trades): does price at 09:30 go to the midnight open (E) / the single untaken
Asia-London level (F) by 11:10 more often than to a CONTROL level the same distance on the other side?"""
import sys
from datetime import datetime, time as T, timedelta
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
bars, _ = load_window(datetime(2025, 9, 28), datetime(2026, 10, 1), SOURCES)
days = defaultdict(list)
for b in bars:
    d = (b.dt + timedelta(hours=6)).date()      # Globex day key (18:00 -> next date)
    days[d].append(b)
res = {"E": [], "F": []}
for d, B in sorted(days.items()):
    if d < datetime(2025, 10, 1).date(): continue
    if any(abs(B[k].o - B[k-1].c) > 150 for k in range(1, len(B))): continue   # roll day
    at = lambda t: next((b for b in B if b.dt.time() >= t and b.dt.date() == d), None)
    m, p, x = at(T(0, 0)), at(T(8, 30)), at(T(9, 30))
    if not (m and p and x) or x.dt.time() > T(9, 31): continue
    win = [b for b in B if b.dt.date() == d and T(9, 30) <= b.dt.time() < T(11, 10)]
    hi, lo = max(b.h for b in win), min(b.l for b in win)
    reach = lambda lvl: (hi >= lvl) if lvl > x.o else (lo <= lvl)
    M, P, X = m.o, p.o, x.o
    lv = [M] + ([P] if abs(M - P) <= 30 else [])
    if X > max(lv) or X < min(lv):
        res["E"].append((reach(M), reach(2 * X - M), abs(X - M)))
    pre = lambda a, b_: [b for b in B if a <= b.dt.time() < b_ and not (b.dt.date() == d and b.dt.time() >= T(18, 0))]
    asia = [b for b in B if b.dt.time() >= T(20, 0)]
    lon = [b for b in B if b.dt.date() == d and T(2, 0) <= b.dt.time() < T(5, 0)]
    post_a = [b for b in B if b.dt.date() == d and T(0, 0) <= b.dt.time() < T(9, 30)]
    post_l = [b for b in B if b.dt.date() == d and T(5, 0) <= b.dt.time() < T(9, 30)]
    if not (asia and lon and post_l): continue
    AH, AL = max(b.h for b in asia), min(b.l for b in asia)
    LH, LL = max(b.h for b in lon), min(b.l for b in lon)
    un = []
    if max(b.h for b in post_a) <= AH: un.append(AH)
    if min(b.l for b in post_a) >= AL: un.append(AL)
    if max(b.h for b in post_l) <= LH: un.append(LH)
    if min(b.l for b in post_l) >= LL: un.append(LL)
    if len(un) == 1 and un[0] != X:
        res["F"].append((reach(un[0]), reach(2 * X - un[0]), abs(X - un[0])))
for k, v in res.items():
    n = len(v)
    if not n: print(k, "no days"); continue
    hit = sum(a for a, _, _ in v); ctl = sum(b for _, b, _ in v)
    dist = sorted(d for _, _, d in v)[n // 2]
    print(f"{k}: days={n}  reached target by 11:10 = {hit/n:.0%}   control (same distance, other side) = {ctl/n:.0%}   median distance {dist:.1f} pts")
