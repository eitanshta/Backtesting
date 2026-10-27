"""T48.2 (B29) diagnostics (WO#4 B2), London primary opex_short. G = -(sum net R of flagged), ON = kept."""
import json
import numpy as np
import pandas as pd
from t48lib import HERE, ROOT, SPLIT

def wr(d):
    w, l = (d.outcome == "win").sum(), (d.outcome == "loss").sum()
    return round(100 * w / (w + l), 1) if w + l else None

def mdd(x):
    c = np.concatenate([[0.0], np.cumsum(x)])
    return round(float((np.maximum.accumulate(c) - c).max()), 2)

def cell(d):
    return {"n": len(d), "net": round(d.net_rr.sum(), 2), "G": round(-d.net_rr.sum(), 2), "Rt": round(d.net_rr.mean(), 4) if len(d) else None, "WR": wr(d)}

T = pd.read_csv(ROOT / "research/T45_range_used/runs/OFF_london.csv", usecols=["fill_dt", "setup_dt", "side", "net_rr", "outcome"], parse_dates=["setup_dt", "fill_dt"])
F = pd.read_csv(HERE / "features" / "features_opex_LONDON.csv", usecols=["setup_dt", "side", "days_to_opex", "opex_short", "quarterly"], parse_dates=["setup_dt"])
T = T.merge(F, on=["setup_dt", "side"], how="left", validate="one_to_one")
T["half"] = np.where(T.fill_dt < SPLIT, "IS", "HO"); T["year"] = T.fill_dt.dt.year
Fl = T[T.opex_short == 1]; G = -Fl.net_rr.sum()
per = {"IS": Fl.fill_dt < SPLIT, "2023-H2": (Fl.fill_dt >= SPLIT) & (Fl.year == 2023), "2024": Fl.year == 2024, "2025": Fl.year == 2025, "2026": Fl.year == 2026}
Gp = {k: round(-Fl.net_rr[v].sum(), 2) for k, v in per.items()}
top_n = int(np.ceil(0.05 * len(Fl))); top = Fl.reindex(Fl.net_rr.abs().sort_values(ascending=False).index[:top_n])
d = {"G": round(G, 2), "G_by_period": Gp, "share_G_2025_26": round((Gp["2025"] + Gp["2026"]) / G, 3),
     "G_per_year": {int(y): round(-g.net_rr.sum(), 2) for y, g in Fl.groupby("year")},
     "top5pct": {"n": top_n, "G_contrib": round(-top.net_rr.sum(), 2), "share_of_G": round(-top.net_rr.sum() / G, 3), "n_neg": int((top.net_rr < 0).sum())},
     "dd": {h: {"OFF_maxdd": mdd(T.net_rr[T.half == h].values), "ON_maxdd": mdd((T.net_rr * (T.opex_short == 0))[T.half == h].values)} for h in ("IS", "HO")},
     "flag_vs_kept": {}, "by_dow": {}, "by_days_to_opex": {}}
for h in ("ALL", "IS", "HO"):
    s = T if h == "ALL" else T[T.half == h]
    d["flag_vs_kept"][h] = {"flag": cell(s[s.opex_short == 1]), "kept_all": cell(s[s.opex_short == 0]),
                            "kept_shorts": cell(s[(s.opex_short == 0) & (s.side == "short")])}
    f = s[s.opex_short == 1]
    d["by_dow"][h] = {n: cell(f[f.setup_dt.dt.weekday == i]) for i, n in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri"])}
    d["by_days_to_opex"][h] = {int(k): cell(f[f.days_to_opex == k]) for k in (4, 3, 2, 1, 0)}
d["t37d_reference"] = {"n": 124, "net": -9.1, "IS": -5.0, "HO": -4.1, "p": [0.062, 0.081, 0.195]}
d["reproduced"] = {"n": len(Fl), "net": round(Fl.net_rr.sum(), 2), "IS": round(Fl.net_rr[Fl.half == "IS"].sum(), 2), "HO": round(Fl.net_rr[Fl.half == "HO"].sum(), 2)}
print(json.dumps(d, indent=0, default=float))
(HERE / "results" / "diag_B29.json").write_text(json.dumps(d, indent=1, default=float))
