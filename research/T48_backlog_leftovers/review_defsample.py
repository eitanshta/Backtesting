"""T48 WO#1 step 5: by-code review of the definition samples, on the user's behalf (TradingView check NOT done).

Independent re-derivation from the RAW bar CSVs with a plain csv loop (no pandas, no merge_asof, no t48lib bars):
  B27: collect the 15:59 closes per date, D = latest close date < sd, walk back 20 closes, r20 = ln(cD/cD20);
       assert D < sd, D 15:59 < setup_dt, sign -> against.
  B29: 3rd Friday + [Sun 18:00, Fri 18:00) recomputed with plain datetime arithmetic (no build_calendar.py).
  B33: vol24 = mean of the last 1,440 TRs (TR with previous close) ending at the fill bar (variant A) and ending at
       the bar before it (variant B); flag18 = r > max(18, 2 * vol24_csv).
Fills matches_idea (y / n) and note in each defsample/*.csv; writes results/defsample_review.json.
OUTCOME-FREE: reads only r / vol24 / setup_dt / fill_dt / side of the features files and raw OHLC bars.
"""
import bisect
import csv
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LO, HI = datetime(2019, 12, 1), datetime(2026, 10, 2)

# ---------------------------------------------------------------- raw bars, plain loop
dts, H, L, C, seen = [], [], [], [], set()
for rel in ("data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv"):
    with open(ROOT / rel) as f:
        for row in csv.DictReader(f):
            d = datetime.fromisoformat(row["datetime"])
            if d < LO or d >= HI or d in seen:
                continue
            seen.add(d)
            dts.append(d); H.append(float(row["high"])); L.append(float(row["low"])); C.append(float(row["close"]))
order = sorted(range(len(dts)), key=dts.__getitem__)
dts = [dts[i] for i in order]; H = [H[i] for i in order]; L = [L[i] for i in order]; C = [C[i] for i in order]
assert dts[-1] < HI, "RESERVE BREACHED"
print("raw bars", len(dts), "last", dts[-1])
closes = {}
for d, c in zip(dts, C):
    if d.hour == 15 and d.minute == 59:
        closes[d.date()] = c
cdates = sorted(closes)
pos = {d: i for i, d in enumerate(dts)}

review = {}


def finish(name, rows, fields, checks):
    with open(HERE / "defsample" / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    fl = [r for r in rows if r["flagged"] == "1"]
    review[name] = {"k_matched": sum(r["matches_idea"] == "y" for r in rows), "of": len(rows),
                    "flagged_n": [r["setup_dt"] + " " + r["note"] for r in fl if r["matches_idea"] != "y"],
                    "unflagged_n": [r["setup_dt"] + " " + r["note"] for r in rows if r["flagged"] != "1"
                                    and r["matches_idea"] != "y"], **checks}


def load(name):
    with open(HERE / "defsample" / name) as f:
        rd = csv.DictReader(f)
        return list(rd), rd.fieldnames


# ---------------------------------------------------------------- B27
for mk, name in (("NEWYORK", "definition_sample_B27_NY.csv"), ("LONDON", "definition_sample_B27_LONDON.csv")):
    rows, fields = load(name)
    feat = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / "features" / f"features_drift_{mk}.csv"))}
    maxdiff = 0.0
    for r in rows:
        st = datetime.fromisoformat(r["setup_dt"])
        sd = (st + timedelta(hours=6)).date()
        i = bisect.bisect_left(cdates, sd) - 1
        D, D20 = cdates[i], cdates[i - 20]
        r20 = math.log(closes[D]) - math.log(closes[D20])
        ok_time = D < sd and datetime.combine(D, datetime.min.time()) + timedelta(hours=15, minutes=59) < st
        against = (r["side"] == "long" and r20 < 0) or (r["side"] == "short" and r20 > 0)
        fr = feat[(r["setup_dt"], r["side"])]
        same = (abs(r20 - float(r["value"])) < 1e-9 and str(D) == fr["D"] and abs(closes[D] - float(fr["close_D"])) < 1e-9
                and abs(closes[D20] - float(fr["close_D20"])) < 1e-9)
        maxdiff = max(maxdiff, abs(r20 - float(r["value"])))
        good = ok_time and same and (int(against) == int(r["flagged"]))
        r["matches_idea"] = "y" if good else "n"
        r["note"] = (f"side={r['side']} D={D} close_D={closes[D]} close_D20={closes[D20]} (D-20={D20}) "
                     f"r20_indep={r20:+.5f} against={int(against)}" + ("" if good else " MISMATCH"))
    finish(name, rows, fields, {"max_abs_r20_diff": maxdiff})

# ---------------------------------------------------------------- B29


def third_fri(y, m):
    for day in range(15, 22):
        if date(y, m, day).weekday() == 4:
            return date(y, m, day)


rows, fields = load("definition_sample_B29_LONDON.csv")
for r in rows:
    st = datetime.fromisoformat(r["setup_dt"])
    y, m = st.year, st.month
    cands = []
    for k in (-1, 0, 1, 2):
        yy, mm = y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1
        fri = third_fri(yy, mm)
        ws = datetime(fri.year, fri.month, fri.day, 18) - timedelta(days=5)
        we = datetime(fri.year, fri.month, fri.day, 18)
        cands.append((fri, ws, we))
    nxt = min((c for c in cands if c[2] > st), key=lambda c: c[2])
    in_w = nxt[1] <= st < nxt[2]
    flag = in_w and r["side"] == "short"
    dto = (nxt[0] - (st + timedelta(hours=6)).date()).days
    good = (int(flag) == int(r["flagged"])) and dto == int(r["value"]) and nxt[1].weekday() == 6
    r["matches_idea"] = "y" if good else "n"
    r["note"] = (f"side={r['side']} opex_fri={nxt[0]} window=[{nxt[1]:%a %Y-%m-%d %H:%M}, {nxt[2]:%a %Y-%m-%d %H:%M}) "
                 f"in_window={int(in_w)} days_to_opex_indep={dto} quarterly={int(nxt[0].month in (3, 6, 9, 12))}"
                 + ("" if good else " MISMATCH"))
finish("definition_sample_B29_LONDON.csv", rows, fields, {})

# ---------------------------------------------------------------- B33
for mk, name in (("LONDON", "definition_sample_B33_LONDON.csv"), ("ASIA", "definition_sample_B33_ASIA.csv")):
    rows, fields = load(name)
    feat = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / "features" / f"features_cap_{mk}.csv"))}
    va = vb = 0
    detail = []
    for r in rows:
        fr = feat[(r["setup_dt"], r["side"])]
        fd = datetime.fromisoformat(r["fill_dt"])
        j = pos[fd]

        def vol_end(e):
            trs = [max(H[t] - L[t], abs(H[t] - C[t - 1]), abs(L[t] - C[t - 1])) for t in range(e - 1439, e + 1)]
            return sum(trs) / len(trs)
        a, b = vol_end(j), vol_end(j - 1)
        v = float(fr["vol24"]); rr = float(fr["r"])
        ma, mb = abs(a - v) <= 0.01, abs(b - v) <= 0.01
        va += ma; vb += mb
        cap = max(18.0, 2.0 * v)
        flag = rr > cap
        good = int(flag) == int(r["flagged"]) and abs(cap - float(fr["cap18"])) < 1e-9
        r["matches_idea"] = "y" if good else "n"
        r["note"] = (f"vol24={v} cap18={cap:.2f} ratio={rr / v:.2f} r={rr} vol_indep_fillbar={a:.3f} "
                     f"vol_indep_barbefore={b:.3f}" + ("" if good else " MISMATCH"))
        detail.append({"fill_dt": r["fill_dt"], "vol24_csv": v, "A_fillbar": round(a, 4), "B_barbefore": round(b, 4)})
    finish(name, rows, fields, {"vol24_variant_A_fillbar_matches": va, "vol24_variant_B_barbefore_matches": vb,
                                "vol_detail": detail})

print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "vol_detail"} for k, v in review.items()}, indent=1))
(HERE / "results" / "defsample_review.json").write_text(json.dumps(review, indent=1, default=str))
