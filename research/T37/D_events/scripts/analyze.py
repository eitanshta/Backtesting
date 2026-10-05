"""T37-D analysis: stage 1 / power / phantom-null / cousin / vol24 kill / per-trade files.
Reads only files inside research/T37/D_events/out; writes out/analysis.json and out/pertrade_*.csv."""
import json, os, sys, subprocess
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(HERE, "..")); O = os.path.join(D, "out")
ROOT = os.path.abspath(os.path.join(D, "../../..")); sys.path.insert(0, ROOT)
from src.ext_flags import load_ext_flags
PY = os.path.join(ROOT, ".venv/bin/python"); SPLIT = pd.Timestamp("2023-06-01")
YEARS = list(range(2020, 2027))
def load(p):
    t = pd.read_csv(p, parse_dates=["fill_dt", "setup_dt"]); t["half"] = np.where(t.fill_dt < SPLIT, "IS", "HO"); t["year"] = t.fill_dt.dt.year
    return t
def st(t):
    if len(t) == 0: return dict(n=0, wr=0, net=0.0, gross=0.0, gpt=0.0, dd=0.0)
    c = t.sort_values("fill_dt").net_rr.cumsum().values; dd = float(np.max(np.maximum.accumulate(np.r_[0, c]) - np.r_[0, c]))
    return dict(n=int(len(t)), wr=round(100 * (t.outcome == "win").sum() / max(1, t.outcome.isin(["win", "loss"]).sum()), 1), net=round(t.net_rr.sum(), 2), gross=round(t.rr.sum(), 2),
                gpt=round(t.rr.mean(), 4), dd=round(dd, 2))
def block(t):
    r = {"ALL": st(t), "IS": st(t[t.half == "IS"]), "HO": st(t[t.half == "HO"])}
    for y in YEARS: r[str(y)] = st(t[t.year == y])
    for s in ("long", "short"): r[s] = st(t[t.side == s])
    return r
def stage1(on, off, ny=False):
    dIS, dHO = on["IS"]["net"] - off["IS"]["net"], on["HO"]["net"] - off["HO"]["net"]
    a = dIS >= -3 and dHO >= -3 and (dIS > 0 or dHO > 0)
    yrs = sum(1 for y in YEARS if on[str(y)]["net"] >= off[str(y)]["net"] - 1e-9)
    c = on["ALL"]["gpt"] > 0
    ok = a and yrs >= 4 and c
    if ny: ok = ok and on["IS"]["net"] > 0 and on["HO"]["net"] > 0
    return dict(dIS=round(dIS, 2), dHO=round(dHO, 2), years_not_worse=f"{yrs}/7", a=a, b=yrs >= 4, c=c, pass_=bool(ok))
def key(t): return list(zip(t.fill_dt.astype(str), t.side))
def null(base_csv, flagged_csv, tag, strata="market,side,half"):
    sv = os.path.join(O, f"null_{tag}.json")
    r = subprocess.run([PY, os.path.join(ROOT, "scripts/sweep_tools.py"), "phantom-null", "--trades", base_csv, "--flagged", flagged_csv,
                        "--draws", "5000", "--seed", "1", "--strata", strata, "--save", sv], cwd=ROOT, capture_output=True, text=True)
    if r.returncode: return {"error": r.stderr.strip().splitlines()[-1:]}
    j = json.load(open(sv)); return j
def power(off, flag):
    out = {}
    for h in ("ALL", "IS", "HO"):
        t = off if h == "ALL" else off[off.half == h]; N = len(t); f = flag[t.index]; q = f.mean() if N else 0
        sd = 0.98 * np.sqrt(q * (1 - q) * N); nullmean = -q * t.net_rr.sum(); need_gain = nullmean + 2 * sd
        nflag = int(f.sum()); unfl = t.net_rr[~f].mean() if (~f).sum() else 0
        out[h] = dict(N=N, n_flag=nflag, q=round(q, 4), null_sd=round(sd, 2), null_mean_gain=round(nullmean, 2), need_gain_2sd=round(need_gain, 2),
                      need_flag_R_per_trade=round(-need_gain / nflag, 4) if nflag else None, base_R_per_trade=round(t.net_rr.mean(), 4),
                      actual_flag_R_per_trade=round(t.net_rr[f].mean(), 4) if nflag else None)
    return out
def vol_kill(off, flag):
    cuts = off.vol24.quantile([1 / 3, 2 / 3]).values; terc = np.digitize(off.vol24, cuts)
    rows = []
    for k in range(3):
        m = terc == k; fl, un = off.net_rr[m & flag], off.net_rr[m & ~flag]
        rows.append(dict(tercile=k + 1, n_flag=int(len(fl)), n_unfl=int(len(un)), flag_mean=round(fl.mean(), 4) if len(fl) else None,
                         unfl_mean=round(un.mean(), 4), gap=round(fl.mean() - un.mean(), 4) if len(fl) else None))
    neg = sum(1 for r in rows if r["gap"] is not None and r["gap"] < 0)
    return dict(cuts=[round(c, 3) for c in cuts], rows=rows, n_neg=neg, killed=neg < 2)
MK = dict(asia="ASIA", london="LONDON", nynoc2="NEWYORK", nyc2="NEWYORK")
pooled = load_ext_flags(os.path.join(D, "flags/pooled.csv"))
res = {}
for m in MK:
    offp = os.path.join(O, f"OFF_{m}.csv")
    if not os.path.exists(offp): continue
    off = load(offp); offb = block(off); res[m] = {"OFF": offb}
    for cell in ("Aph", "Ask", "Bph", "B075"):
        onp = os.path.join(O, f"{cell}_{m}.csv")
        if not os.path.exists(onp): continue
        on = load(onp); onb = block(on); R = {"ON": onb, "stage1": stage1(onb, offb, ny=m.startswith("ny"))}
        php = os.path.join(O, f"{cell}_{m}_ph.csv")
        if os.path.exists(php):
            ph = load(php); kb, kp, ko = set(key(on)), set(key(ph)), key(off)
            R["identity"] = dict(booked_plus_ph_eq_off=(kb | kp) == set(ko) and not (kb & kp) and len(kb) + len(kp) == len(ko), n_ph=len(ph),
                                 ph_net=round(ph.net_rr.sum(), 2), gain=round(onb["ALL"]["net"] - offb["ALL"]["net"], 2))
            fset = set(kp); flag = pd.Series([k in fset for k in ko], index=off.index)
            R["power"] = power(off, flag)
            if len(ph): R["null"] = null(offp, php, f"{cell}_{m}"); R["vol24"] = vol_kill(off, flag)
            # gains by period
            g = -off.net_rr[flag]; per = {"IS": g[off.fill_dt < SPLIT].sum(), "2023H2": g[(off.fill_dt >= SPLIT) & (off.year == 2023)].sum()}
            for y in (2024, 2025, 2026): per[str(y)] = g[off.year == y].sum()
            R["gain_by_period"] = {k: round(v, 2) for k, v in per.items()}
            R["gain_without_best_year"] = round(g.sum() - max(g.groupby(off.year).sum().max(), 0), 2)
            pt = off[["fill_dt", "side", "market", "half", "year", "vol24", "setup_dt"]].copy(); pt["net_off"] = off.net_rr; pt["flag"] = flag.astype(int)
            pt["net_on"] = np.where(flag, 0.0, off.net_rr); pt.to_csv(os.path.join(O, f"pertrade_{cell}_{m}.csv"), index=False)
            if cell == "Aph":   # components (diagnostic) + fill-time cousin
                lab = pd.Series([pooled.match(s, d) for s, d in zip(off.side, off.setup_dt)], index=off.index)
                R["setup_label_check"] = int(((lab.notna()) != flag).sum())
                comp = {}
                for L in ("macro_am", "earn_night", "opex_short"):
                    fl = load_ext_flags(os.path.join(D, "flags/pooled.csv"), labels=L)
                    f2 = pd.Series([fl.match(s, d) is not None for s, d in zip(off.side, off.setup_dt)], index=off.index)
                    comp[L] = dict(n=int(f2.sum()), R=round(off.net_rr[f2].sum(), 2), R_IS=round(off.net_rr[f2 & (off.half == "IS")].sum(), 2),
                                   R_HO=round(off.net_rr[f2 & (off.half == "HO")].sum(), 2))
                R["components_setup_time"] = comp
                ft = pd.Series([pooled.match(s, d.to_pydatetime()) is not None for s, d in zip(off.side, off.fill_dt)], index=off.index)
                fcsv = os.path.join(O, f"Aft_{m}_flagged.csv"); off.loc[ft, ["fill_dt", "side"]].to_csv(fcsv, index=False)
                on_ft = off[~ft]; cb = block(on_ft)
                C = {"ON": cb, "stage1": stage1(cb, offb, ny=m.startswith("ny")), "n_flag": int(ft.sum()), "flag_R": round(off.net_rr[ft].sum(), 2),
                     "power": power(off, ft)}
                if ft.sum(): C["null"] = null(offp, fcsv, f"Aft_{m}"); C["vol24"] = vol_kill(off, ft)
                pt2 = pt.copy(); pt2["flag"] = ft.astype(int); pt2["net_on"] = np.where(ft, 0.0, off.net_rr); pt2.to_csv(os.path.join(O, f"pertrade_Aft_{m}.csv"), index=False)
                res[m]["Aft"] = C
        res[m][cell] = R
json.dump(res, open(os.path.join(O, "analysis.json"), "w"), indent=1, default=str)
for m, r in res.items():
    o = r["OFF"]; print(f"== {m} OFF {o['ALL']['n']}t net {o['ALL']['net']} IS {o['IS']['net']} HO {o['HO']['net']}")
    for c in ("Aph", "Ask", "Aft", "Bph", "B075"):
        if c in r:
            x = r[c]; s = x["stage1"]; on = x["ON"]
            nl = x.get("null", {}); 
            print(f"  {c}: {on['ALL']['n']}t net {on['ALL']['net']} IS {on['IS']['net']} HO {on['HO']['net']} dIS {s['dIS']} dHO {s['dHO']} yrs {s['years_not_worse']} S1 {s['pass_']}"
                  f" id {x.get('identity',{}).get('booked_plus_ph_eq_off')} vk {x.get('vol24',{}).get('killed')}")
