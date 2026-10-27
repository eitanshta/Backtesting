"""T48.2 (B29) — monthly opex-week calendar flags + per-trade features (calendar arithmetic only, no bars).

Opex Friday = 3rd Friday of the month; window [Sunday 18:00 before, Friday 18:00) naive ET, half-open; months
2020-01 .. 2026-09, the last end clipped at 2026-10-02 00:00. OUTCOME-FREE.

  cd research/T48_backlog_leftovers && ../../.venv/bin/python features_opex.py
"""
import csv
import json
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from t48lib import HERE, ROOT, RESERVE, load_base, side_half_counts, MARKETS

FMT = "%Y-%m-%d %H:%M"


def third_friday(y, m):
    d = date(y, m, 1)
    return d + timedelta(days=(4 - d.weekday()) % 7 + 14)


def window(fri):
    return (datetime.combine(fri - timedelta(days=5), datetime.min.time()) + timedelta(hours=18),
            datetime.combine(fri, datetime.min.time()) + timedelta(hours=18))


months = [(y, m) for y in range(2020, 2027) for m in range(1, 13) if (y, m) <= (2026, 9)]
CAL = []
for y, m in months:
    f = third_friday(y, m)
    s, e = window(f)
    CAL.append((f, s, min(e, RESERVE), m in (3, 6, 9, 12)))
assert len(CAL) == 81


def write_cal(name, rows, side, label):
    with open(HERE / "flags" / name, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["start_et", "end_et", "side", "label"])
        for f, s, e, q in rows:
            w.writerow([s.strftime(FMT), e.strftime(FMT), side, label])
    return len(rows)


nrows = {"B29_opex_short_LONDON.csv": write_cal("B29_opex_short_LONDON.csv", CAL, "short", "opex_short"),
         "B29_opex_short_nonq_LONDON.csv": write_cal("B29_opex_short_nonq_LONDON.csv", [x for x in CAL if not x[3]],
                                                     "short", "opex_short_nonq"),
         "B29_opex_short_q_LONDON.csv": write_cal("B29_opex_short_q_LONDON.csv", [x for x in CAL if x[3]],
                                                  "short", "opex_short_q"),
         "B29_opex_long_LONDON.csv": write_cal("B29_opex_long_LONDON.csv", CAL, "long", "opex_long")}

# identity vs T37.D pooled.csv opex_short rows
ref = [r for r in csv.reader(open(ROOT / "research/T37/D_events/flags/pooled.csv")) if len(r) == 4 and r[3] == "opex_short"]
mine = list(csv.reader(open(HERE / "flags" / "B29_opex_short_LONDON.csv")))[1:]
diff = [(a, b) for a, b in zip(ref, mine) if a != b] + ([("len", len(ref), len(mine))] if len(ref) != len(mine) else [])
if diff:
    print(diff[:10])
    raise SystemExit("B29 calendar differs from T37 pooled.csv opex_short rows")
print(f"B29 opex_short calendar: {len(mine)} rows, row-identical to T37 pooled.csv opex_short ({len(ref)})")

# per-trade features (calendar extended through 2026-12 only so late-Sep trades get a 'next' opex Friday)
EXT = CAL + [(third_friday(2026, m), *window(third_friday(2026, m)), m in (3, 6, 9, 12)) for m in (10, 11, 12)]
ends = np.array([np.datetime64(e) for _, _, e, _ in EXT])
counts, boundary = {}, {}
for mk in MARKETS:
    T = load_base(mk)
    st = T.setup_dt.values
    j = np.searchsorted(ends, st, side="right")                       # first window with end > setup_dt
    fr = [EXT[i][0] for i in j]
    ws = pd.to_datetime([EXT[i][1] for i in j])
    we = pd.to_datetime([EXT[i][2] for i in j])
    T["opex_friday"] = pd.to_datetime(fr)
    T["week_start"], T["week_end"] = ws, we
    T["sd"] = (T.setup_dt + pd.Timedelta(hours=6)).dt.normalize()
    T["days_to_opex"] = (T.opex_friday - T.sd).dt.days
    T["in_opex_week"] = ((T.setup_dt >= T.week_start) & (T.setup_dt < T.week_end)).astype(int)
    T["opex_short"] = ((T.in_opex_week == 1) & (T.side == "short")).astype(int)
    T["quarterly"] = T.opex_friday.dt.month.isin([3, 6, 9, 12]).astype(int)
    assert (T.days_to_opex[T.in_opex_week == 1].between(0, 5)).all()
    boundary[mk] = int(((T.setup_dt == T.week_start) | (T.setup_dt == T.week_end)).sum())
    F = T[["setup_dt", "fill_dt", "side", "market", "opex_friday", "week_start", "week_end", "days_to_opex",
           "in_opex_week", "opex_short", "quarterly"]].copy()
    F["opex_friday"] = F.opex_friday.dt.strftime("%Y-%m-%d")
    F.to_csv(HERE / "features" / f"features_opex_{mk}.csv", index=False)
    q = T.quarterly == 1
    counts[mk] = {"in_opex_week": side_half_counts(T, T.in_opex_week == 1),
                  "opex_short": side_half_counts(T, T.opex_short == 1),
                  "opex_short_nonq": side_half_counts(T, (T.opex_short == 1) & ~q),
                  "opex_short_q": side_half_counts(T, (T.opex_short == 1) & q),
                  "opex_long": side_half_counts(T, (T.in_opex_week == 1) & (T.side == "long")),
                  "per_year_opex_short": {int(y): {"n": int(len(g)), "k": int(g.opex_short.sum())}
                                          for y, g in T.groupby("year")}}
    print(mk, "in_week", int(T.in_opex_week.sum()), "opex_short", int(T.opex_short.sum()),
          "q shorts", int((T.opex_short.astype(bool) & q).sum()), "boundary", boundary[mk])

out = {"calendar_rows": nrows, "t37_pooled_identity": {"rows_ref": len(ref), "rows_t48": len(mine), "differences": 0},
       "boundary_setups": boundary, "counts": counts}
(HERE / "results" / "counts_B29.json").write_text(json.dumps(out, indent=1))
