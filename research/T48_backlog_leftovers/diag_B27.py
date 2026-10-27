"""T48.1 (B27) diagnostics (WO#2 step 3) on the primary flag against20, per market. Outcomes of the B27 sets only.
G = -(sum net R of flagged), ON = kept. Order for drawdowns = the base list order (fill time)."""
import json
import numpy as np
import pandas as pd
from t48lib import HERE, ROOT, SPLIT
LIST = {"LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "ASIA": "OFF_asia"}

def wr(d):
    w, l = (d.outcome == "win").sum(), (d.outcome == "loss").sum()
    return round(100 * w / (w + l), 1) if w + l else None

def mdd(x):
    c = np.concatenate([[0.0], np.cumsum(x)])
    return round(float((np.maximum.accumulate(c) - c).max()), 2)

out = {}
for mk, lst in LIST.items():
    T = pd.read_csv(ROOT / f"research/T45_range_used/runs/{lst}.csv", usecols=["setup_dt", "fill_dt", "side", "net_rr", "outcome"],
                    parse_dates=["setup_dt", "fill_dt"])
    F = pd.read_csv(HERE / "features" / f"features_drift_{mk}.csv", usecols=["setup_dt", "side", "r20", "against20"],
                    parse_dates=["setup_dt"])
    T = T.merge(F, on=["setup_dt", "side"], how="left", validate="one_to_one")
    assert T.against20.notna().all()
    T["half"] = np.where(T.fill_dt < SPLIT, "IS", "HO"); T["year"] = T.fill_dt.dt.year
    fl = T.against20 == 1
    Fl, K = T[fl], T[~fl]
    G = -Fl.net_rr.sum()
    per = {"IS": Fl.fill_dt < SPLIT, "2023-H2": (Fl.fill_dt >= SPLIT) & (Fl.year == 2023), "2024": Fl.year == 2024,
           "2025": Fl.year == 2025, "2026": Fl.year == 2026}
    Gp = {k: round(-Fl.net_rr[m].sum(), 2) for k, m in per.items()}
    top_n = max(1, int(np.ceil(0.05 * len(Fl))))
    top = Fl.reindex(Fl.net_rr.abs().sort_values(ascending=False).index[:top_n])
    small = Fl[Fl.r20.abs() < 0.01]
    d = {"G": round(G, 2), "G_by_period": Gp, "share_G_2025_26": round((Gp["2025"] + Gp["2026"]) / G, 3) if G else None,
         "G_per_year": {int(y): round(-g.net_rr.sum(), 2) for y, g in Fl.groupby("year")},
         "top5pct": {"n": top_n, "G_contrib": round(-top.net_rr.sum(), 2), "share_of_G": round(-top.net_rr.sum() / G, 3) if G else None,
                     "n_pos": int((top.net_rr > 0).sum()), "n_neg": int((top.net_rr < 0).sum())},
         "abs_r20_lt_0.01": {"n_flagged": len(small), "G_contrib": round(-small.net_rr.sum(), 2)},
         "flagged_share_per_year": {int(y): round(float((g.against20 == 1).mean()), 3) for y, g in T.groupby("year")}}
    d["dd"] = {}
    for h in ("IS", "HO"):
        sub = T[T.half == h]
        d["dd"][h] = {"OFF_maxdd": mdd(sub.net_rr.values), "ON_maxdd": mdd(sub.net_rr.values * (sub.against20 != 1).values),
                      "OFF_net": round(sub.net_rr.sum(), 2), "ON_net": round(sub.net_rr[sub.against20 != 1].sum(), 2)}
    d["sides"] = {}
    for h in ("ALL", "IS", "HO"):
        sub = T if h == "ALL" else T[T.half == h]
        for sd in ("long", "short"):
            s = sub[sub.side == sd]; f, k = s[s.against20 == 1], s[s.against20 != 1]
            d["sides"][f"{h}_{sd}"] = {"flag_n": len(f), "flag_Rt": round(f.net_rr.mean(), 4) if len(f) else None, "flag_WR": wr(f),
                                       "kept_n": len(k), "kept_Rt": round(k.net_rr.mean(), 4) if len(k) else None, "kept_WR": wr(k)}
    if mk == "NEWYORK":
        d["NY_kept"] = {h: {"ON": round(K.net_rr[K.half == h].sum(), 2),
                            "long_n": int(((K.half == h) & (K.side == "long")).sum()), "long_net": round(K.net_rr[(K.half == h) & (K.side == "long")].sum(), 2),
                            "short_n": int(((K.half == h) & (K.side == "short")).sum()), "short_net": round(K.net_rr[(K.half == h) & (K.side == "short")].sum(), 2)}
                        for h in ("IS", "HO")}
    out[mk] = d
    print(f"== {mk} G {d['G']:+.2f} by period {Gp} share25-26 {d['share_G_2025_26']}")
    print(f"   per year {d['G_per_year']}")
    print(f"   top5% {d['top5pct']}  |r20|<.01 {d['abs_r20_lt_0.01']}")
    print(f"   dd {d['dd']}")
    for k, v in d["sides"].items():
        print(f"   {k}: {v}")
    print(f"   flagged share/yr {d['flagged_share_per_year']}")
    if mk == "NEWYORK":
        print(f"   NY kept {d['NY_kept']}")
(HERE / "results" / "diag_B27.json").write_text(json.dumps(out, indent=1))
