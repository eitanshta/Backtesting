"""T37.B_vix analysis: per-trade files, per-year / period / VIX-tercile tables, mandatory short cousins,
skip null p, family-wise max-z bootstrap over lane phantom cells."""
import json, numpy as np, pandas as pd
from pathlib import Path
B = Path("research/T37/B_vix"); R = B / "runs"; P = B / "pertrade"; P.mkdir(exist_ok=True)
MK = {"asia": "ASIA", "london": "LONDON", "ny": "NEWYORK"}
HO0 = pd.Timestamp("2023-06-01")
dv = pd.read_csv(B / "flags/daily_vix.csv", parse_dates=["day"]).set_index("day")
def prior(ts, col): return dv.loc[pd.Timestamp((ts - pd.Timedelta(hours=18)).date()), col]
def load(p): return pd.read_csv(p, parse_dates=["fill_dt", "exit_dt", "setup_dt"])
out = {}
# ---------- per-trade files ----------
key = ["fill_dt", "side"]
for f in sorted(R.glob("*.json")):
    c = f.stem
    if c.startswith("OFF"): continue
    m = c.split("_")[-1]; off = load(R / f"OFF_{m}.csv"); on = load(R / f"{c}.csv")
    lab = c.split("_", 1)[1].rsplit("_", 1)[0]
    a = off[key + ["market", "setup_dt", "net_rr", "rr"]].rename(columns={"net_rr": "net_off", "rr": "rr_off"})
    b = on[key + ["market", "setup_dt", "net_rr"]].rename(columns={"net_rr": "net_on", "market": "market_on", "setup_dt": "setup_on"})
    j = a.merge(b, on=key, how="outer", indicator=True)
    j["market"] = j.market.fillna(j.market_on); j["setup_dt"] = j.setup_dt.fillna(j.setup_on)
    if c.startswith("PH"):
        ph = load(R / f"{c}_ph.csv"); assert len(j) == len(off), c
        j["flag"] = j.set_index(key).index.isin(ph.set_index(key).index)
        j["net_on"] = j.net_on.fillna(0.0)
        assert (j.loc[~j.flag, "net_on"].round(6) == j.loc[~j.flag, "net_off"].round(6)).all(), c
        assert abs(j.net_on.sum() - on.net_rr.sum()) < 1e-6 and abs(off.net_rr.sum() - on.net_rr.sum() - ph.net_rr.sum()) < 1e-3, c
    else:
        # skip: the trade list changes; flag = would the label match this trade's setup (both lists)
        thr = {"r9_100": ("r9", 1.0), "r9_095": ("r9", .95), "r3m_095": ("r3m", .95)}[lab]
        j["flag"] = (j.side == "short") & (j.setup_dt.map(lambda t: prior(t, thr[0])) >= thr[1])
        j["in_off"] = j._merge != "right_only"; j["in_on"] = j._merge != "left_only"
        assert abs(j.net_on.sum() - on.net_rr.sum()) < 1e-6
    j["label"] = lab; j["half"] = np.where(j.fill_dt < HO0, "IS", "HO")
    j["vix_prior"] = j.setup_dt.map(lambda t: prior(t, "VIXCLS")); j["r9_prior"] = j.setup_dt.map(lambda t: prior(t, "r9"))
    j["r3m_prior"] = j.setup_dt.map(lambda t: prior(t, "r3m"))
    j.drop(columns=["_merge", "market_on", "setup_on"]).sort_values("fill_dt").to_csv(P / f"{c}.csv", index=False, float_format="%.5f")
print("per-trade files written")
# ---------- primary diagnostics (Asia) ----------
A = pd.read_csv(P / "PH_r9_100_asia.csv", parse_dates=["fill_dt", "setup_dt"])
A["year"] = A.fill_dt.dt.year
sh = A[A.side == "short"]
yr = sh.groupby(["year", "flag"]).net_off.agg(["count", "sum"]).unstack()
print("\nAsia shorts per year (flagged / unflagged count, net):\n", yr.round(1))
def period(t):
    if t < HO0: return "IS"
    if t < pd.Timestamp("2024-01-01"): return "2023H2"
    return str(t.year)
A["period"] = A.fill_dt.map(period)
gp = (-A[A.flag].groupby("period").net_off.sum()).reindex(["IS", "2023H2", "2024", "2025", "2026"]).fillna(0)
print("\nPhantom gain by period:", gp.round(1).to_dict(), "share 2025-26:", round((gp["2025"] + gp["2026"]) / gp.sum(), 2))
out["gain_by_period"] = gp.round(2).to_dict()
# WR flagged vs unflagged
for f_ in (True, False):
    s = sh[sh.flag == f_]; print(f"flag={f_}: n {len(s)} WR(rr>0) {100*(s.rr_off>0).mean():.1f} net {s.net_off.sum():+.1f} R/t {s.net_off.mean():+.3f}")
# VIX terciles (over Asia shorts)
sh = sh.copy(); sh["vt"] = pd.qcut(sh.vix_prior, 3, labels=["low", "mid", "high"])
edges = pd.qcut(sh.vix_prior, 3, retbins=True)[1]
tt = sh.groupby(["vt", "flag"], observed=False).net_off.agg(["count", "sum", "mean"]).round(3)
print("\nVIX terciles over Asia shorts, edges", edges.round(2), "\n", tt)
out["vix_terciles"] = {"edges": edges.round(2).tolist(), "table": {f"{k[0]}|{k[1]}": v for k, v in tt.to_dict("index").items()}}
# within-tercile null (flagged vs random same-size draws within tercile x half)
rng = np.random.default_rng(1)
for t in ["low", "mid", "high"]:
    s = sh[sh.vt == t]; obs = -s[s.flag].net_off.sum(); g = []
    for _ in range(5000):
        tot = 0
        for h in ["IS", "HO"]:
            sub = s[s.half == h]; k = int(sub.flag.sum())
            if k: tot -= rng.choice(sub.net_off.values, k, replace=False).sum()
        g.append(tot)
    g = np.array(g); print(f"tercile {t}: flagged {int(s.flag.sum())}/{len(s)} gain {obs:+.1f} null {g.mean():+.1f}±{g.std():.1f} p {(np.sum(g>=obs)+1)/5001:.4f}")
    out["vix_terciles"][f"null_{t}"] = dict(n=int(s.flag.sum()), N=len(s), gain=round(obs, 2), null_mean=round(g.mean(), 2), p=round((np.sum(g >= obs) + 1) / 5001, 4))
# mandatory short cousins, raw R at fixed long size (re-score of the OFF list)
L = A[A.side == "long"]; S = A[A.side == "short"]
rows = {"S6 base": (A.net_off, A.half), "phantom r9_100 (primary)": (A.net_on, A.half),
        "all Asia shorts 0.5x": (pd.concat([L.net_off, 0.5 * S.net_off]), pd.concat([L.half, S.half])),
        "no Asia shorts": (L.net_off, L.half)}
print("\nmandatory short cousins (net R, raw, fixed long size):")
out["short_cousins"] = {}
for k, (v, h) in rows.items():
    d = dict(total=round(v.sum(), 1), IS=round(v[h == "IS"].sum(), 1), HO=round(v[h == "HO"].sum(), 1))
    out["short_cousins"][k] = d; print(f"  {k:28s} {d}")
# drawdown of per-trade curves (closed-trade, R) per half
def dd(x):
    c = np.cumsum(x); return float(np.max(np.maximum.accumulate(np.concatenate([[0], c]))[1:] - c)) if len(x) else 0.0
for col in ["net_off", "net_on"]:
    print(f"  dd {col}: IS {dd(A[A.half=='IS'][col].values):.1f} HO {dd(A[A.half=='HO'][col].values):.1f} all {dd(A[col].values):.1f}")
# London shorts per year + Asia longs per year (report rows)
for c in ["PH_r9_100_london", "PH_r9_100L_asia", "PH_r9_100_ny"]:
    X = pd.read_csv(P / f"{c}.csv", parse_dates=["fill_dt"]); X["year"] = X.fill_dt.dt.year
    print(f"\n{c} flagged net by year:", X[X.flag].groupby("year").net_off.sum().round(1).to_dict())
    out[f"{c}_flagged_by_year"] = X[X.flag].groupby("year").net_off.sum().round(2).to_dict()
# ---------- skip null p (in-engine, 25 seeds) ----------
cell = json.load(open(R / "SK_r9_100_asia.json"))
nulls = [json.load(open(f)) for f in sorted((B / "null_skip").glob("*.json"))]
ps = {}
for k in ["ASIA", "ASIA_IS", "ASIA_HO"]:
    v = cell[k]["net"]; arr = np.array([n[k]["net"] for n in nulls]); kk = int(np.sum(arr >= v))
    ps[k] = dict(cell=v, null_mean=round(arr.mean(), 1), null_sd=round(arr.std(), 1), k=kk, p=round((kk + 1) / (len(arr) + 1), 4),
                 null_n_mean=float(np.mean([n["ASIA"]["n"] for n in nulls])), cell_n=cell["ASIA"]["n"])
print("\nskip in-engine null (q=0.1065, 25 seeds):", ps); out["skip_null"] = ps
# ---------- family-wise max-z over lane phantom short cells (Asia/London/NY x 3 labels) ----------
fam = [f"PH_{l}_{m}" for m in ["asia", "london", "ny"] for l in ["r9_100", "r9_095", "r3m_095"]]
D = 5000; rng = np.random.default_rng(7); Z = np.zeros((D, len(fam))); zobs = []
for i, c in enumerate(fam):
    X = pd.read_csv(P / f"{c}.csv"); obs = -X[X.flag].net_off.sum(); g = np.zeros(D)
    strata = [X[(X.side == s) & (X.half == h)] for s in ["long", "short"] for h in ["IS", "HO"]]
    for sub in strata:
        k = int(sub.flag.sum())
        if k == 0: continue
        vals = sub.net_off.values
        g -= np.array([rng.choice(vals, k, replace=False).sum() for _ in range(D)])
    mu, sd = g.mean(), g.std(); Z[:, i] = (g - mu) / sd; zobs.append((obs - mu) / sd)
mx = Z.max(axis=1)
fw = {c: dict(z=round(z, 2), p_single=round((np.sum(Z[:, i] >= z) + 1) / (D + 1), 4), p_fwe=round((np.sum(mx >= z) + 1) / (D + 1), 4)) for i, (c, z) in enumerate(zip(fam, zobs))}
print("\nfamily-wise max-z (9 lane cells, independent draws):"); [print(" ", k, v) for k, v in fw.items()]
out["familywise_lane"] = fw
json.dump(out, open(B / "analysis.json", "w"), indent=1, default=str)
