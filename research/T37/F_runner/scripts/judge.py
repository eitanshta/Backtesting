"""T37.F judge: stage 1, P2-X tail guards, paired-night bootstrap null — per prereg.md.
  python judge.py --off runs/OFF_asia.csv --on runs/F1_asia.csv --name F1_asia --market ASIA [--cousin runs/F1c_asia.csv]
Reads t27_c1 --trades-out csvs (net_rr includes bar_window friction with slip_frac)."""
import argparse, json
from pathlib import Path
import numpy as np, pandas as pd

PV, TICK, COMM = 20.0, 0.25, 2.86
SPLIT = pd.Timestamp("2023-06-01")
YEARS = list(range(2020, 2027))
HERE = Path(__file__).resolve().parent.parent


def load(p):
    d = pd.read_csv(p, parse_dates=["fill_dt", "exit_dt"])
    d["half"] = np.where(d.fill_dt < SPLIT, "IS", "HO")
    d["year"] = d.fill_dt.dt.year
    d["night"] = (d.fill_dt + pd.Timedelta(hours=8)).dt.normalize()
    return d


def stress_net(d, stop_t=2, flat_t=4):
    out = []
    for t in d.itertuples():
        ek = str(t.exit_kind)
        runner = ek.startswith("TP+")
        base_kind = ek[3:] if runner else ek
        sf = (1 - (t.rr_part if False else 0)) if False else None
        if runner:
            # slip_frac = 1-f; recover f from rr: not stored -> use global f
            sf = SF
        else:
            sf = 1.0
        if base_kind == "TP":
            ticks = 0
        elif base_kind == "SL":
            ticks = stop_t
        else:
            ticks = flat_t
        out.append(t.rr - (COMM + ticks * TICK * PV * sf) / (t.r * PV))
    return np.array(out)


def dd(x):
    eq = np.cumsum(x); peak = np.maximum.accumulate(np.concatenate([[0], eq]))[1:]
    return float((peak - eq).max()) if len(x) else 0.0


def maxconsec(outc):
    m = c = 0
    for o in outc:
        c = c + 1 if o == "loss" else 0; m = max(m, c)
    return m


def stat(d):
    return dict(n=int(len(d)), wr=round(100 * (d.outcome == "win").sum() / max(1, ((d.outcome == "win") | (d.outcome == "loss")).sum()), 1),
                gross=round(d.rr.sum(), 1), net=round(d.net_rr.sum(), 1), dd=round(dd(d.net_rr.values), 1),
                gper=round(d.rr.mean(), 4) if len(d) else 0)


def boot(diff, draws=5000, seed=0, block=5):
    """stationary bootstrap (mean block 5) of centred nightly diffs; p = (k+1)/(D+1), k = draws with sum >= observed."""
    x = np.asarray(diff, float); n = len(x); obs = x.sum(); xc = x - x.mean()
    rng = np.random.default_rng(seed)
    new = rng.random((draws, n)) < 1.0 / block; new[:, 0] = True
    starts = rng.integers(n, size=(draws, n))
    t = np.arange(n)
    last = np.maximum.accumulate(np.where(new, t, 0), axis=1)
    idx = (np.take_along_axis(starts, last, axis=1) + (t - last)) % n
    sums = xc[idx].sum(axis=1)
    k = int((sums >= obs).sum())
    return dict(obs=round(obs, 2), null_sd=round(float(sums.std()), 2), p=round((k + 1) / (draws + 1), 4))


def main():
    global SF
    ap = argparse.ArgumentParser()
    ap.add_argument("--off", required=True); ap.add_argument("--on", required=True)
    ap.add_argument("--name", required=True); ap.add_argument("--market", required=True)
    ap.add_argument("--f", type=float, default=1.0, help="tp_fraction of ON (for stress slip share)")
    ap.add_argument("--cousin"); ap.add_argument("--null", action="store_true")
    a = ap.parse_args()
    SF = 1 - a.f
    off, on = load(a.off), load(a.on)
    off = off[off.market == a.market]; on = on[on.market == a.market]
    R = {"name": a.name, "market": a.market}
    for k, d in (("OFF", off), ("ON", on)):
        R[k] = {"ALL": stat(d), "IS": stat(d[d.half == "IS"]), "HO": stat(d[d.half == "HO"]),
                "years": {y: round(d[d.year == y].net_rr.sum(), 1) for y in YEARS},
                "maxconsec_loss": maxconsec(d.outcome.tolist())}
        m = d.groupby(d.fill_dt.dt.to_period("M")).net_rr.sum().sort_values()
        R[k]["worst3m"] = {str(i): round(v, 1) for i, v in m.head(3).items()}
    gIS = R["ON"]["IS"]["net"] - R["OFF"]["IS"]["net"]; gHO = R["ON"]["HO"]["net"] - R["OFF"]["HO"]["net"]
    yrs_ok = sum(R["ON"]["years"][y] >= R["OFF"]["years"][y] - 0.5 for y in YEARS)
    c1 = gIS >= -3 and gHO >= -3 and (gIS > 0 or gHO > 0)
    c2 = yrs_ok >= 4; c3 = R["ON"]["ALL"]["gper"] > 0
    if a.market == "NEWYORK":
        c1 = R["ON"]["IS"]["net"] > 0 and R["ON"]["HO"]["net"] > 0
    R["stage1"] = dict(gain_IS=round(gIS, 1), gain_HO=round(gHO, 1), years_not_worse=f"{yrs_ok}/7",
                       c1=c1, c2=c2, c3=c3, PASS=bool(c1 and c2 and c3))
    gain = R["ON"]["ALL"]["net"] - R["OFF"]["ALL"]["net"]
    top = lambda d: float(np.sort(d.rr.values)[::-1][:max(1, len(d) // 20)].sum())
    tail = top(on) - top(off)
    yg = {y: round(R["ON"]["years"][y] - R["OFF"]["years"][y], 1) for y in YEARS}
    best = max(yg, key=yg.get)
    per = {"IS": gIS,
           "2023H2": on[(on.fill_dt >= SPLIT) & (on.year == 2023)].net_rr.sum() - off[(off.fill_dt >= SPLIT) & (off.year == 2023)].net_rr.sum(),
           "2024": yg[2024], "2025": yg[2025], "2026": yg[2026]}
    st = {h: (stress_net(on[on.half == h]).sum(), None) for h in ("IS", "HO")}
    SF_on = SF; SF = 0.0
    st_off = {h: stress_net(off[off.half == h]).sum() for h in ("IS", "HO")}
    SF = SF_on
    R["p2x"] = dict(gain=round(gain, 1), tail_gain=round(tail, 1), concentration=bool(gain > 0 and tail <= 0.5 * gain),
                    dd_IS=(R["ON"]["IS"]["dd"], R["OFF"]["IS"]["dd"]), dd_HO=(R["ON"]["HO"]["dd"], R["OFF"]["HO"]["dd"]),
                    dd_ok=bool(R["ON"]["IS"]["dd"] <= 1.25 * R["OFF"]["IS"]["dd"] and R["ON"]["HO"]["dd"] <= 1.25 * R["OFF"]["HO"]["dd"]),
                    year_gain=yg, max_year_share=round(max(yg.values()) / gain, 3) if gain > 0 else None,
                    year_ok=bool(gain > 0 and max(yg.values()) <= 0.4 * gain),
                    ex_best_year=round(gain - yg[best], 1), best_year=best,
                    share_2026=round(yg[2026] / gain, 3) if gain > 0 else None,
                    kill_2026=bool(gain > 0 and yg[2026] > 0.5 * gain),
                    periods={k: round(v, 1) for k, v in per.items()},
                    share_2025_26=round((yg[2025] + yg[2026]) / gain, 3) if gain > 0 else None,
                    stress={h: (round(st[h][0], 1), round(st_off[h], 1)) for h in ("IS", "HO")},
                    stress_ok=bool(all(st[h][0] >= st_off[h] for h in ("IS", "HO"))))
    R["p2x"]["PASS"] = bool(R["p2x"]["concentration"] and R["p2x"]["dd_ok"] and R["p2x"]["year_ok"]
                            and R["p2x"]["ex_best_year"] >= 0 and not R["p2x"]["kill_2026"] and R["p2x"]["stress_ok"])
    # paired nights
    nights = pd.DataFrame({"net_off": off.groupby("night").net_rr.sum(), "net_on": on.groupby("night").net_rr.sum()}).fillna(0.0)
    nights["diff"] = nights.net_on - nights.net_off
    nights["half"] = np.where(nights.index < SPLIT, "IS", "HO"); nights["market"] = a.market
    nights.index.name = "night"
    nights.to_csv(HERE / f"pernight_{a.name}.csv")
    if a.null:
        R["null"] = {"pooled": boot(nights["diff"].values)}
        for h in ("IS", "HO"):
            R["null"][h] = boot(nights[nights.half == h]["diff"].values)
    if a.cousin:
        co = load(a.cousin); co = co[co.market == a.market]
        R["cousin"] = {h: round(co[co.half == h].net_rr.sum() - off[off.half == h].net_rr.sum(), 1) for h in ("IS", "HO")}
    (HERE / f"judge_{a.name}.json").write_text(json.dumps(R, indent=1, default=str))
    print(json.dumps({k: R[k] for k in R if k not in ("ON", "OFF")}, default=str))
    for k in ("OFF", "ON"):
        print(k, R[k]["ALL"], "IS", R[k]["IS"]["net"], R[k]["IS"]["dd"], "HO", R[k]["HO"]["net"], R[k]["HO"]["dd"], R[k]["years"], "consec", R[k]["maxconsec_loss"], R[k]["worst3m"])


SF = 0.0
if __name__ == "__main__":
    main()
