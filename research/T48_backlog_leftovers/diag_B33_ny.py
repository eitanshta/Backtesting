"""T48.3 NY confirmation rows (WO#4 A3/A4, post hoc): width buckets by half x {all, cap18, abs18}; per-year shares."""
import json
import numpy as np
import pandas as pd
from t48lib import HERE, ROOT, SPLIT

def wr(d):
    w, l = (d.outcome == "win").sum(), (d.outcome == "loss").sum()
    return round(100 * w / (w + l), 1) if w + l else None

def cell(d):
    return {"n": len(d), "net": round(d.net_rr.sum(), 2), "Rt": round(d.net_rr.mean(), 4) if len(d) else None, "WR": wr(d)}

T = pd.read_csv(ROOT / "research/T45_range_used/runs/OFF_ny_c2.csv", usecols=["fill_dt", "setup_dt", "side", "net_rr", "outcome"], parse_dates=["setup_dt", "fill_dt"])
F = pd.read_csv(HERE / "features" / "features_cap_NEWYORK.csv", usecols=["setup_dt", "side", "r", "vol24", "flag18"], parse_dates=["setup_dt"])
T = T.merge(F, on=["setup_dt", "side"], how="left", validate="one_to_one")
T["abs18"] = (T.r > 18).astype(int); T["half"] = np.where(T.fill_dt < SPLIT, "IS", "HO"); T["year"] = T.fill_dt.dt.year
B = [-np.inf, 12, 18, 21, 24, 30, np.inf]; L = ["<12", "12-18", "18-21", "21-24", "24-30", "30+"]
T["wb"] = pd.cut(T.r, B, labels=L, right=True)        # (12,18] etc: r == 18 sits in 12-18 (cap is strict r > 18)
out = {"buckets": {}, "per_year": {}}
print("| half | bucket | all n/net/Rt/WR | cap18 | abs18 |\n|---|---|---|---|---|")
for h in ("IS", "HO"):
    s = T[T.half == h]
    for b in L:
        x = s[s.wb == b]
        r = {"all": cell(x), "cap18": cell(x[x.flag18 == 1]), "abs18": cell(x[x.abs18 == 1])}
        out["buckets"][f"{h}_{b}"] = r
        f = lambda c: f"{c['n']} / {c['net']:+.1f} / {c['Rt'] if c['Rt'] is None else round(c['Rt'], 3)} / {c['WR']}"
        print(f"| {h} | {b} | {f(r['all'])} | {f(r['cap18'])} | {f(r['abs18'])} |")
for y, g in T.groupby("year"):
    out["per_year"][int(y)] = {"n": len(g), "cap18_share": round(g.flag18.mean(), 3), "abs18_share": round(g.abs18.mean(), 3),
                               "share_r_18_24": round(((g.r > 18) & (g.r <= 24)).mean(), 3)}
print(json.dumps(out["per_year"]))
(HERE / "results" / "diag_B33_ny_confirm.json").write_text(json.dumps(out, indent=1, default=float))
