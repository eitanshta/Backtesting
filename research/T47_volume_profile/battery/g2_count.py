"""T47 Wave G.2 (VP-A, stacked-level fade) — outcome-free count on the E.4 P fills (PREREG_G §G.2, WO#22 step 5).

  .venv/bin/python research/T47_volume_profile/battery/g2_count.py

For every E.4 P fill (runs/E4/P_<m>.csv: fill_dt, side, setup_dt, vpl_level only — no outcome column is read): at the
bar before the fill, Wave-L Levels(bars, rolls from counts.json; uniform, roll-adjusted).at(ts) and
vp.confluence(lv, entry_level, tol) over the 12 value levels (pW / pRTH / pON / dev x VAH / POC / VAL); n = the count
(the entry level itself is one of them). Keep = n >= 2 (tol 2); cousin tol 4; report n >= 3.
-> results/G/counts_G2.json, flags/G/G2_{keep,keep_c,n3}_<M>.csv (per-setup rows on the trade's setup_dt)
"""
import csv, json, sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from features import load_bars, vp, write_setup_flags   # noqa: E402
SPLIT = datetime(2023, 6, 1)
bars = load_bars()
assert bars.index[-1] < datetime(2026, 10, 2)
rolls = pd.Series({pd.Timestamp(k): v for k, v in json.load(open(HERE / "counts.json"))["_meta"]["rolls"].items()}).sort_index()
LV = vp.Levels(bars, rolls=rolls)
out, FL = {}, HERE / "flags" / "G"
FL.mkdir(parents=True, exist_ok=True)
for m, M in (("asia", "ASIA"), ("london", "LONDON"), ("ny", "NEWYORK")):
    df = pd.read_csv(HERE / "runs" / "E4" / f"P_{m}.csv", usecols=["fill_dt", "side", "setup_dt", "vpl_level"])
    rows = []
    for r in df.itertuples(index=False):
        F = datetime.fromisoformat(r.fill_dt)
        lv = LV.at(F - timedelta(minutes=1), with_vwap=False)
        n2 = len(vp.confluence(lv, float(r.vpl_level), 2.0))
        n4 = len(vp.confluence(lv, float(r.vpl_level), 4.0))
        rows.append(dict(setup_dt=r.setup_dt, fill_dt=r.fill_dt, side=r.side, level=r.vpl_level,
                         half="IS" if F < SPLIT else "HO", year=F.year, n2=n2, n4=n4,
                         names2=";".join(vp.confluence(lv, float(r.vpl_level), 2.0))))
    with open(HERE / "results" / "G" / f"g2_rows_{M}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for flag, cond in (("G2_keep", lambda x: x["n2"] >= 2), ("G2_keep_c", lambda x: x["n4"] >= 2),
                       ("G2_n3", lambda x: x["n2"] >= 3)):
        write_setup_flags(FL / f"{flag}_{M}.csv", [(x["setup_dt"], x["side"]) for x in rows if cond(x)], flag.lower())
        for h in ("ALL", "IS", "HO"):
            S = [x for x in rows if h == "ALL" or x["half"] == h]
            K = [x for x in S if cond(x)]
            out[f"{flag}_{M}_{h}"] = dict(n=len(S), k=len(K), share=round(len(K) / max(1, len(S)), 4),
                                         sides=dict(Counter(x["side"] for x in K)),
                                         years=dict(sorted(Counter(x["year"] for x in K).items())) if h == "ALL" else None)
        out[f"{flag}_{M}_ge20_per_half"] = all(out[f"{flag}_{M}_{h}"]["k"] >= 20 for h in ("IS", "HO"))
    out[f"n2_dist_{M}"] = dict(sorted(Counter(x["n2"] for x in rows).items()))
    print(M, {f: (out[f"{f}_{M}_IS"]["k"], out[f"{f}_{M}_HO"]["k"]) for f in ("G2_keep", "G2_keep_c", "G2_n3")},
          out[f"n2_dist_{M}"], flush=True)
(HERE / "results" / "G" / "counts_G2.json").write_text(json.dumps(out, indent=1))
