"""T37.E analysis: per-trade files, flag join check, power pre-check, stage-1 tables, report rows."""
import json, sys, math
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags
D = ROOT / "research/T37/E_yen"; R = D / "runs"
FL = D / "flags/yen_flags.csv"
SPLIT = pd.Timestamp("2023-06-01"); YEARS = list(range(2020, 2027))
LAB = {"yen2": "yen_dn2_5d", "yen3": "yen_dn3_5d", "boj": "boj_night"}

def flags_for(df):
    out = {}
    for k, lab in LAB.items():
        F = load_ext_flags(str(FL), labels=lab)
        out[k] = [F.match(s, pd.Timestamp(t).to_pydatetime()) is not None for s, t in zip(df.side, df.setup_dt)]
    return pd.DataFrame(out, index=df.index)

def dd(x):
    c = np.cumsum(x); return float(np.max(np.maximum.accumulate(np.r_[0, c]) - np.r_[0, c]))

def stats(df, col="net_rr"):
    x = df[col].values
    return dict(n=len(df), wr=round(100 * (df.rr > 0).mean(), 1) if len(df) else 0, net=round(x.sum(), 1), dd=round(dd(x), 1),
                gper=round(df.rr.mean(), 4) if len(df) else 0)

def block(df, col="net_rr"):
    o = {"ALL": stats(df, col), "IS": stats(df[df.fill < SPLIT], col), "HO": stats(df[df.fill >= SPLIT], col)}
    for y in YEARS: o[y] = stats(df[df.fill.dt.year == y], col)
    return o

def load(name):
    t = pd.read_csv(R / f"{name}.csv"); t["fill"] = pd.to_datetime(t.fill_dt); return t

def main():
    out = {}
    base = {m: load(f"OFF_{m}") for m in ("asia", "london", "ny")}
    allb = []
    for m, t in base.items():
        f = flags_for(t); t = pd.concat([t, f], axis=1)
        t["flag_P"] = t.yen2 | t.boj; t["flag_C3"] = t.yen3 | t.boj
        base[m] = t; allb.append(t)
    B = pd.concat(allb, ignore_index=True)
    # per-trade file (all three markets, base net, flags; net_on for the Asia-only rule)
    pt = B[["fill_dt", "exit_dt", "side", "market", "setup_dt", "r", "rr", "outcome", "vol24", "net_rr", "yen2", "yen3", "boj", "flag_P", "flag_C3"]].rename(columns={"net_rr": "net_off"})
    asia_long = (pt.market == "ASIA") & (pt.side == "long")
    for c in ("P", "C3"):
        pt[f"net_on_{c}_phantom"] = np.where(asia_long & pt[f"flag_{c}"], 0.0, pt.net_off)
    pt.to_csv(D / "per_trade_base_flags.csv", index=False)
    # join check: engine phantoms == computed flagged Asia longs
    for c in ("P", "C3"):
        ph = pd.read_csv(R / f"{c}_phantom_ph.csv")
        a = base["asia"]; fl = a[a.flag_P if c == "P" else a.flag_C3]; fl = fl[fl.side == "long"]
        k1 = set(zip(ph.fill_dt, ph.side)); k2 = set(zip(fl.fill_dt, fl.side))
        bk = load(f"{c}_phantom"); kb = set(zip(bk.fill_dt, bk.side)); ka = set(zip(a.fill_dt, a.side))
        out[f"join_{c}"] = dict(n_engine_ph=len(ph), n_computed=len(fl), sym_diff=len(k1 ^ k2),
                                booked_plus_ph_eq_base=(kb | k1) == ka and not (kb & k1),
                                ph_net=round(ph.net_rr.sum(), 2), computed_net=round(fl.net_rr.sum(), 2))
    # power pre-check (counts only)
    pw = {}
    for m, t in base.items():
        for c in ("P", "C3", ):
            N = len(t); n = int((t[f"flag_{c}"] & (t.side == "long")).sum()); q = n / N
            sd = 0.98 * math.sqrt(q * (1 - q) * N)
            pw[f"{m}_{c}"] = dict(N=N, n_flagged_longs=n, q=round(q, 4), null_sd=round(sd, 2), gain_2sd=round(2 * sd, 1),
                                  mde_per_trade=round(2 * sd / n, 3) if n else None,
                                  n_IS=int((t[f"flag_{c}"] & (t.side == "long") & (t.fill < SPLIT)).sum()))
        for k in ("yen2", "boj"):
            n = int((t[k] & (t.side == "long")).sum()); pw[f"{m}_{k}"] = dict(n_flagged_longs=n)
    out["power"] = pw
    # cells from engine JSON
    cells = {}
    for name in ("OFF_asia", "OFF_london", "OFF_ny", "P_phantom", "P_skip", "C3_phantom", "C3_skip"):
        j = json.load(open(R / f"{name}.json")); t = load(name)
        cells[name] = dict(code=j["code_version"], last_bar=j["last_bar"], installed=j.get("setups_installed"),
                           gates=j.get("setup_filtered_by_gate"), blk=block(t),
                           json_ASIA=j["ASIA"], json_IS=j["ASIA_IS"], json_HO=j["ASIA_HO"],
                           long=stats(t[t.side == "long"]), short=stats(t[t.side == "short"]),
                           phantom=j.get("PHANTOM", {}).get("ALL"))
    out["cells"] = cells
    # stage 1 (Asia)
    off = cells["OFF_asia"]["blk"]; s1 = {}
    for c in ("P_phantom", "P_skip", "C3_phantom", "C3_skip"):
        on = cells[c]["blk"]
        dIS = on["IS"]["net"] - off["IS"]["net"]; dHO = on["HO"]["net"] - off["HO"]["net"]
        yrs = sum(1 for y in YEARS if on[y]["net"] >= off[y]["net"])
        c1 = dIS >= -3 and dHO >= -3 and (dIS > 0 or dHO > 0)
        s1[c] = dict(dIS=round(dIS, 1), dHO=round(dHO, 1), years_not_worse=f"{yrs}/7", gper=on["ALL"]["gper"],
                     pass_=bool(c1 and yrs >= 4 and on["ALL"]["gper"] > 0),
                     year_delta={y: round(on[y]["net"] - off[y]["net"], 1) for y in YEARS})
    out["stage1"] = s1
    # report rows: flagged-long R per market and driver (label view on base trades, no engine)
    rr = {}
    for m, t in base.items():
        L = t[t.side == "long"]
        for k in ("flag_P", "flag_C3", "yen2", "yen3", "boj"):
            f = L[L[k]]; u = L[~L[k]]
            rr[f"{m}_{k}"] = dict(n=len(f), net=round(f.net_rr.sum(), 1), IS=round(f[f.fill < SPLIT].net_rr.sum(), 1),
                                  HO=round(f[f.fill >= SPLIT].net_rr.sum(), 1), wr=round(100 * (f.rr > 0).mean(), 1) if len(f) else None,
                                  per=round(f.net_rr.mean(), 3) if len(f) else None, unflag_per=round(u.net_rr.mean(), 3),
                                  by_year={y: round(f[f.fill.dt.year == y].net_rr.sum(), 1) for y in YEARS})
    out["report_rows"] = rr
    # vol24 terciles (Asia longs), period split of primary phantom gain
    a = base["asia"]; L = a[a.side == "long"].copy()
    L["terc"] = pd.qcut(L.vol24, 3, labels=["lo", "mid", "hi"])
    vt = {}
    for k in ("flag_P", "flag_C3"):
        vt[k] = {str(g): dict(n_flag=int(x[k].sum()), flag_per=round(x[x[k]].net_rr.mean(), 3) if x[k].any() else None,
                              unflag_per=round(x[~x[k]].net_rr.mean(), 3)) for g, x in L.groupby("terc", observed=True)}
    out["vol24_terciles"] = vt
    per = {}
    for k in ("flag_P", "flag_C3"):
        f = L[L[k]]
        g = lambda s: round(-s.net_rr.sum(), 1)
        per[k] = {"IS": g(f[f.fill < SPLIT]), "2023H2": g(f[(f.fill >= SPLIT) & (f.fill.dt.year == 2023)]),
                  "2024": g(f[f.fill.dt.year == 2024]), "2025": g(f[f.fill.dt.year == 2025]), "2026": g(f[f.fill.dt.year == 2026])}
    out["period_gain"] = per
    json.dump(out, open(D / "analysis.json", "w"), indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("join_P", "join_C3", "power", "stage1", "period_gain", "vol24_terciles")}, indent=1, default=str))

if __name__ == "__main__":
    main()
