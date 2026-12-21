"""T51 D on every CPI release 2020-01 -> 2026-09 (80 dates, BLS archive), classified minute by minute.
P = 08:29 close. Buy stop P+30 / sell stop P-30 (OCO). After the fill: win = +50 beyond the fill level
(P+-80) before the opposite order level (P-+30, Dirk has no hard stop in an eval; the opposite level is the
natural invalidation). Ambiguous = both levels touched inside one 1m bar (cannot be ordered on bars).
Points: win +50, loss -60; friction 2 ticks entry + 1 tick exit + $2.86 (=0.143 pt) per trade."""
import sys
from datetime import datetime, date, time as T
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
S = """2020-01-14 2020-02-13 2020-03-11 2020-04-10 2020-05-12 2020-06-10 2020-07-14 2020-08-12 2020-09-11 2020-10-13
2020-11-12 2020-12-10 2021-01-13 2021-02-10 2021-03-10 2021-04-13 2021-05-12 2021-06-10 2021-07-13 2021-08-11 2021-09-14
2021-10-13 2021-11-10 2021-12-10 2022-01-12 2022-02-10 2022-03-10 2022-04-12 2022-05-11 2022-06-10 2022-07-13 2022-08-10
2022-09-13 2022-10-13 2022-11-10 2022-12-13 2023-01-12 2023-02-14 2023-03-14 2023-04-12 2023-05-10 2023-06-13 2023-07-12
2023-08-10 2023-09-13 2023-10-12 2023-11-14 2023-12-12 2024-01-11 2024-02-13 2024-03-12 2024-04-10 2024-05-15 2024-06-12
2024-07-11 2024-08-14 2024-09-11 2024-10-10 2024-11-13 2024-12-11 2025-01-15 2025-02-12 2025-03-12 2025-04-10 2025-05-13
2025-06-11 2025-07-15 2025-08-12 2025-09-11 2025-10-24 2025-12-18 2026-01-13 2026-02-13 2026-03-11 2026-04-10 2026-05-12
2026-06-10 2026-07-14 2026-08-12 2026-09-11"""
D = [date.fromisoformat(x) for x in S.split()]
bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 1), SOURCES)
idx = {b.dt: b for b in bars}
FR = 0.5 + 0.25 + 2.86 / 20
res = []
for d in D:
    p = idx.get(datetime.combine(d, T(8, 28)))
    w = [idx[datetime.combine(d, T(8, m))] for m in range(29, 45) if datetime.combine(d, T(8, m)) in idx]
    if not p or not w:
        res.append((d, "missing")); continue
    P = p.c; side = None; out = None
    for k, x in enumerate(w):
        if side is None:
            u, l = x.h >= P + 30, x.l <= P - 30
            if u and l: out = "ambiguous_fill"; break
            if u or l:
                side = 1 if u else -1
                if (side > 0 and x.h >= P + 80) or (side < 0 and x.l <= P - 80): out = "win"; break
                continue
        else:
            t_hit = x.h >= P + 80 if side > 0 else x.l <= P - 80
            s_hit = x.l <= P - 30 if side > 0 else x.h >= P + 30
            if t_hit and s_hit: out = "ambiguous_exit"; break
            if t_hit: out = "win"; break
            if s_hit: out = "loss"; break
    if out is None:
        out = "no_fill" if side is None else "time"
        pts = 0.0 if side is None else (w[-1].c - (P + 30 * side)) * side
    else:
        pts = {"win": 50.0, "loss": -60.0}.get(out, 0.0)
    res.append((d, out, round(pts, 2)))
from collections import Counter, defaultdict
c = Counter(r[1] for r in res); print(c)
for half, f in (("2020-01..2023-05", lambda d: d < date(2023, 6, 1)), ("2023-06..2026-09", lambda d: d >= date(2023, 6, 1))):
    rs = [r for r in res if f(r[0]) and r[1] not in ("missing",)]
    dec = [r for r in rs if r[1] in ("win", "loss", "time")]
    amb = [r for r in rs if r[1].startswith("ambiguous")]
    pts = sum(r[2] for r in dec) - FR * len(dec)
    pts_pess = pts - (60 + FR) * len(amb)
    wins = sum(1 for r in dec if r[1] == "win")
    print(f"{half}: releases {len(rs)}  decided {len(dec)} wins {wins} ({wins/max(len(dec),1):.0%})  ambiguous {len(amb)}  "
          f"net pts decided {pts:+.1f}  | with ambiguous as losses {pts_pess:+.1f}  (= ${pts_pess*20:+,.0f} per NQ, ${pts_pess*2:+,.0f} per MNQ)")
yr = defaultdict(list)
for r in res: yr[r[0].year].append(r[1])
print({y: Counter(v) for y, v in sorted(yr.items())})
