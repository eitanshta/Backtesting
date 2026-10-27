"""T48.3 (B33) diagnostics (WO#3 step 2). Outcomes of the B33 sets + T37.A PH_k200 phantom sets only.
G = -(sum net R of flagged), ON = kept. Drawdowns in base list order (fill time), from 0 at each half's start."""
import json
import numpy as np
import pandas as pd
from t48lib import HERE, ROOT, SPLIT
LIST = {"ASIA": ("OFF_asia", "asia"), "LONDON": ("OFF_london", "london"), "NEWYORK": ("OFF_ny_c2", "ny")}
T37A = {"ASIA": 5.9, "LONDON": 9.0, "NEWYORK": -43.7}

def wr(d):
    w, l = (d.outcome == "win").sum(), (d.outcome == "loss").sum()
    return round(100 * w / (w + l), 1) if w + l else None

def mdd(x):
    c = np.concatenate([[0.0], np.cumsum(x)])
    return round(float((np.maximum.accumulate(c) - c).max()), 2)

def cell(d):
    return {"n": len(d), "net": round(d.net_rr.sum(), 2), "Rt": round(d.net_rr.mean(), 4) if len(d) else None, "WR": wr(d)}

def risk(T, col):
    o = {}
    for h in ("IS", "HO"):
        s = T[T.half == h]; k = s[s[col] == 0]
        o[h] = {"OFF_maxdd": mdd(s.net_rr.values), "ON_maxdd": mdd((s.net_rr * (s[col] == 0)).values),
                "cost_minusG": round(s.net_rr[s[col] == 1].sum(), 2), "kept_n": len(k),
                "kept_Rt": round(k.net_rr.mean(), 4), "kept_WR": wr(k), "OFF_net": round(s.net_rr.sum(), 2), "ON_net": round(k.net_rr.sum(), 2)}
    return o

RB = [-np.inf, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, np.inf]; RL = ["<1.0", "1.0-1.5", "1.5-2.0", "2.0-2.5", "2.5-3.0", "3.0-3.5", "3.5-4.0", "4.0+"]
PB = [-np.inf, 12, 18, 24, 30, 36, 42, np.inf]; PL = ["<12", "12-18", "18-24", "24-30", "30-36", "36-42", "42+"]
out = {}
for mk, (lst, m) in LIST.items():
    T = pd.read_csv(ROOT / f"research/T45_range_used/runs/{lst}.csv", usecols=["fill_dt", "setup_dt", "side", "net_rr", "outcome"],
                    parse_dates=["setup_dt", "fill_dt"])
    F = pd.read_csv(HERE / "features" / f"features_cap_{mk}.csv", usecols=["setup_dt", "side", "r", "vol24", "ratio", "flag18", "flag24", "flag12", "diff_12_18"],
                    parse_dates=["setup_dt"])
    T = T.merge(F, on=["setup_dt", "side"], how="left", validate="one_to_one")
    assert T.flag18.notna().all()
    T["half"] = np.where(T.fill_dt < SPLIT, "IS", "HO"); T["year"] = T.fill_dt.dt.year
    Fl = T[T.flag18 == 1]; G = -Fl.net_rr.sum()
    per = {"IS": Fl.fill_dt < SPLIT, "2023-H2": (Fl.fill_dt >= SPLIT) & (Fl.year == 2023), "2024": Fl.year == 2024,
           "2025": Fl.year == 2025, "2026": Fl.year == 2026}
    Gp = {k: round(-Fl.net_rr[v].sum(), 2) for k, v in per.items()}
    top_n = int(np.ceil(0.05 * len(Fl)))
    top = Fl.reindex(Fl.net_rr.abs().sort_values(ascending=False).index[:top_n])
    d = {"G": round(G, 2), "G_by_period": Gp, "share_G_2025_26": round((Gp["2025"] + Gp["2026"]) / G, 3) if G else None,
         "G_per_year": {int(y): round(-g.net_rr.sum(), 2) for y, g in Fl.groupby("year")},
         "top5pct": {"n": top_n, "G_contrib": round(-top.net_rr.sum(), 2), "share_of_G": round(-top.net_rr.sum() / G, 3) if G else None,
                     "n_neg": int((top.net_rr < 0).sum()), "n_pos": int((top.net_rr > 0).sum())},
         "sides": {}}
    for h in ("ALL", "IS", "HO"):
        s = T if h == "ALL" else T[T.half == h]
        for sd in ("long", "short"):
            x = s[s.side == sd]
            d["sides"][f"{h}_{sd}"] = {"flag": cell(x[x.flag18 == 1]), "kept": cell(x[x.flag18 == 0])}
    d["risk"] = {"cap18": risk(T, "flag18"), "cap24": risk(T, "flag24")}
    if mk == "NEWYORK":
        d["NY_ON"] = {h: round(T.net_rr[(T.half == h) & (T.flag18 == 0)].sum(), 2) for h in ("IS", "HO")}
    T["rb"] = pd.cut(T.ratio, RB, labels=RL, right=False); T["pb"] = pd.cut(T.r, PB, labels=PL, right=False)
    d["shape_ratio"] = {h: {str(b): cell(g) for b, g in (T if h == "ALL" else T[T.half == h]).groupby("rb", observed=False)} for h in ("ALL", "IS", "HO")}
    d["shape_r"] = {h: {str(b): cell(g) for b, g in (T if h == "ALL" else T[T.half == h]).groupby("pb", observed=False)} for h in ("ALL", "IS", "HO")}
    # T37.A comparison (PH_k200 read in full; joined to the base on (fill_dt, side))
    P = pd.read_csv(ROOT / f"research/T37/A_stopcap/runs/PH_k200_{m}_ph.csv", parse_dates=["fill_dt"])
    P["key"] = list(zip(P.fill_dt, P.side)); T["key"] = list(zip(T.fill_dt, T.side))
    pk = set(P.key); T["ph"] = T.key.isin(pk).astype(int)
    assert T.ph.sum() == len(P)
    cmp = {"t37_reported_arm_net": T37A[mk], "PH_k200_net_own_file": round(P.net_rr.sum(), 2),
           "PH_k200_net_via_base": round(T.net_rr[T.ph == 1].sum(), 2), "PH_n": len(P)}
    for f in ("flag12", "flag18"):
        a, b = T[f] == 1, T.ph == 1
        cmp[f] = {"fill_set": cell(T[a]), "both": cell(T[a & b]), "fill_only": cell(T[a & ~b]), "arm_only": cell(T[~a & b]),
                  "symdiff": cell(T[a ^ b])}
        for h in ("IS", "HO"):
            hh = T.half == h
            cmp[f][f"{h}"] = {"fill_set_net": round(T.net_rr[a & hh].sum(), 2), "arm_set_net": round(T.net_rr[b & hh].sum(), 2),
                              "fill_only_net": round(T.net_rr[a & ~b & hh].sum(), 2), "arm_only_net": round(T.net_rr[~a & b & hh].sum(), 2)}
    d["t37a_compare"] = cmp
    out[mk] = d
    print(f"== {mk} G {d['G']:+.2f} per {Gp} share25-26 {d['share_G_2025_26']} years {d['G_per_year']} top5 {d['top5pct']}")
    for k, v in d["sides"].items(): print(f"   {k}: flag {v['flag']} kept {v['kept']}")
    for c in ("cap18", "cap24"): print(f"   risk {c}: {d['risk'][c]}")
    if mk == "NEWYORK": print("   NY ON", d["NY_ON"])
    for h in ("ALL", "IS", "HO"):
        print(f"   ratio {h}: " + "  ".join(f"{b}: {v['n']}t {v['net']:+.1f} {v['Rt'] if v['Rt'] is None else round(v['Rt'],3)} wr{v['WR']}" for b, v in d["shape_ratio"][h].items()))
    for h in ("ALL", "IS", "HO"):
        print(f"   r     {h}: " + "  ".join(f"{b}: {v['n']}t {v['net']:+.1f} {v['Rt'] if v['Rt'] is None else round(v['Rt'],3)} wr{v['WR']}" for b, v in d["shape_r"][h].items()))
    print(f"   T37A: {json.dumps(cmp, default=float)}")
(HERE / "results" / "diag_B33.json").write_text(json.dumps(out, indent=1, default=float))
