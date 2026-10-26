"""T46.C4 (WO#10): stale-sweep state per bar x side + per-base-trade features, flag files, checks. No outcomes.

Short: clock hour H of bar t; prevH = max high of bars labelled [H-60, H); pre = max high of bars labelled [H, t)
(empty -> -inf). stale = pre > prevH. Long mirrors with lows. Cousin: stale and the hour's first bar beyond the
previous hour's extreme is > 5 bars before t.

  .venv/bin/python research/T46_ttrades_playbook/wave2/c4/features_c4.py
"""
from __future__ import annotations

import csv
import json
import random
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
W1 = ROOT / "research/T46_ttrades_playbook/wave1"
sys.path.insert(0, str(W1)); sys.path.insert(0, str(ROOT))
from features import load_bars, write_flags, market_mask, groups, SHORT, LONG, BOTH, MARKETS  # noqa: E402
from src.ext_flags import load_ext_flags  # noqa: E402

SPLIT = datetime(2023, 6, 1)
CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}


def compute(A):
    dt, h, l = A["dt"], A["h"], A["l"]
    hr = dt.astype("datetime64[h]")
    s, e = groups(hr)
    keys = hr[s]
    HH = np.maximum.reduceat(h, s); LL = np.minimum.reduceat(l, s)
    # previous CLOCK hour's extreme (must be exactly H-1h, else NaN)
    prevH = np.full(len(s), np.nan); prevL = np.full(len(s), np.nan)
    pos = {k: i for i, k in enumerate(keys)}
    for i, k in enumerate(keys):
        j = pos.get(k - np.timedelta64(1, "h"))
        if j is not None:
            prevH[i], prevL[i] = HH[j], LL[j]
    lab = np.repeat(np.arange(len(s)), e - s)
    pH = prevH[lab]; pL = prevL[lab]
    pre_h = np.full(len(dt), -np.inf); pre_l = np.full(len(dt), np.inf)
    fh = np.full(len(dt), -1, np.int64); fl = np.full(len(dt), -1, np.int64)   # first exceedance idx strictly before t
    first_bar = np.zeros(len(dt), bool)
    for gi, (a, b) in enumerate(zip(s, e)):
        first_bar[a] = True
        if b - a > 1:
            pre_h[a + 1:b] = np.maximum.accumulate(h[a:b - 1])
            pre_l[a + 1:b] = np.minimum.accumulate(l[a:b - 1])
        if not np.isnan(prevH[gi]):
            xh = np.flatnonzero(h[a:b] > prevH[gi]); xl = np.flatnonzero(l[a:b] < prevL[gi])
            if len(xh):
                k = a + xh[0]; fh[k + 1:b] = k           # visible to bars after the first exceedance
            if len(xl):
                k = a + xl[0]; fl[k + 1:b] = k
    stale_s = pre_h > pH; stale_l = pre_l < pL                # NaN prev -> False
    idx = np.arange(len(dt))
    age_s = np.where(fh >= 0, idx - fh, -1); age_l = np.where(fl >= 0, idx - fl, -1)
    return dict(pH=pH, pL=pL, pre_h=pre_h, pre_l=pre_l, stale_s=stale_s, stale_l=stale_l, age_s=age_s, age_l=age_l,
                first_bar=first_bar)


def codes(F, cousin=False):
    ss = F["stale_s"] & ((F["age_s"] > 5) if cousin else True)
    sl = F["stale_l"] & ((F["age_l"] > 5) if cousin else True)
    return np.where(ss & sl, BOTH, np.where(ss, SHORT, np.where(sl, LONG, 0))).astype(np.int8)


def per_trade(A, F, i, side):
    c = A["c"][i]
    if side == "short":
        prev, pre, sx, age, stale = F["pH"][i], F["pre_h"][i], A["h"][i], F["age_s"][i], F["stale_s"][i]
        c2_ok = bool(max(pre, sx) > prev and c < prev) if not np.isnan(prev) else False
        excess = (pre - prev) if np.isfinite(pre) and not np.isnan(prev) else ""
    else:
        prev, pre, sx, age, stale = F["pL"][i], F["pre_l"][i], A["l"][i], F["age_l"][i], F["stale_l"][i]
        c2_ok = bool(min(pre, sx) < prev and c > prev) if not np.isnan(prev) else False
        excess = (prev - pre) if np.isfinite(pre) and not np.isnan(prev) else ""
    return dict(prev_ext=prev if not np.isnan(prev) else "", pre_ext=pre if np.isfinite(pre) else "", s_ext=sx, s_c=c,
                stale=int(bool(stale)), stale_cousin=int(bool(stale) and age > 5), first_exceed_age_bars=int(age) if stale else "",
                pre_excess_pts=round(float(excess), 2) if excess != "" else "", fresh_first_bar=int(F["first_bar"][i]), c2_ok=int(c2_ok))


def main():
    A = load_bars(); dt = A["dt"]
    F = compute(A)
    (HERE / "flags").mkdir(exist_ok=True)
    counts = {}; rows_all = {}
    for mk, name in CELLS.items():
        mask = market_mask(dt, mk)
        for stem, cz in (("C4", False), ("C4_cousin", True)):
            write_flags(HERE / "flags" / f"{stem}_{mk}.csv", dt, codes(F, cz), mask, stem.lower())
        rows = []
        for r in csv.DictReader(open(ROOT / "research/T45_range_used/runs" / f"{name}.csv")):
            i = int(np.searchsorted(dt, np.datetime64(r["setup_dt"], "m"))); assert dt[i] == np.datetime64(r["setup_dt"], "m")
            rows.append(dict(setup_dt=r["setup_dt"], fill_dt=r["fill_dt"], market=r["market"], side=r["side"],
                             half="IS" if datetime.fromisoformat(r["fill_dt"]) < SPLIT else "HO", **per_trade(A, F, i, r["side"])))
        rows_all[mk] = rows
        with open(HERE / f"features_c4_{mk}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        c = {}
        for col in ("stale", "stale_cousin", "fresh_first_bar", "c2_ok"):
            c[col] = {h: dict(n=sum(1 for x in rows if h == "ALL" or x["half"] == h),
                              k=sum(int(x[col]) for x in rows if h == "ALL" or x["half"] == h),
                              long=sum(int(x[col]) for x in rows if (h == "ALL" or x["half"] == h) and x["side"] == "long"),
                              short=sum(int(x[col]) for x in rows if (h == "ALL" or x["half"] == h) and x["side"] == "short"))
                      for h in ("ALL", "IS", "HO")}
        ages = [int(x["first_exceed_age_bars"]) for x in rows if x["stale"] == 1]
        c["age_buckets"] = {"1-5": sum(1 <= a <= 5 for a in ages), "6-20": sum(6 <= a <= 20 for a in ages), "21+": sum(a >= 21 for a in ages)}
        ex = sorted(float(x["pre_excess_pts"]) for x in rows if x["stale"] == 1)
        c["pre_excess_pts_quartiles"] = [ex[int(q * (len(ex) - 1))] for q in (.25, .5, .75)] if ex else None
        c["c2_violations_first5"] = [dict(setup=x["setup_dt"], side=x["side"], prev=x["prev_ext"], pre=x["pre_ext"], s_ext=x["s_ext"], s_c=x["s_c"])
                                     for x in rows if x["c2_ok"] == 0][:5]
        counts[mk] = c
        # agreement
        for stem, col in (("C4", "stale"), ("C4_cousin", "stale_cousin")):
            X = load_ext_flags(HERE / "flags" / f"{stem}_{mk}.csv")
            c[f"agree_{stem}_mismatches"] = sum(int(X.match(x["side"], datetime.fromisoformat(x["setup_dt"])) is not None) != int(x[col]) for x in rows)
        print(mk, json.dumps({k: v for k, v in c.items() if k != "c2_violations_first5"}), "c2 viol ex:", c["c2_violations_first5"][:2], flush=True)
    # prefix test: recompute on truncated arrays (from 3 hours back to S)
    rng = random.Random(46); bad = 0; pts = []
    for mk in ("ASIA", "LONDON", "NEWYORK"):
        pts += [(x["setup_dt"], x["side"]) for x in rng.sample(rows_all[mk], 100)]
    lo = int(np.searchsorted(dt, np.datetime64("2020-01-03", "m")))
    pts += [(str(dt[i].astype(datetime)), rng.choice(("long", "short"))) for i in rng.sample(range(lo, len(dt)), 100)]
    for t, sd in pts:
        i = int(np.searchsorted(dt, np.datetime64(t, "m")))
        a = int(np.searchsorted(dt, dt[i] - np.timedelta64(180, "m")))
        T = {k: v[a:i + 1] for k, v in A.items()}
        G = compute(T)
        full = per_trade(A, F, i, sd); trunc = per_trade(T, G, len(T["c"]) - 1, sd)
        bad += any(str(full[k]) != str(trunc[k]) for k in full)
    counts["prefix_test"] = dict(points=len(pts), mismatches=bad)
    print("prefix test", counts["prefix_test"])
    (HERE / "counts_c4.json").write_text(json.dumps(counts, indent=1, default=str))


if __name__ == "__main__":
    main()
