"""T38 sweep — phantom trades on sessions where the prior close is >= t% below the 20-session SMA (pre-registered
in prereg.md). Phantom identity (T37, verified in-engine on the pre-named cell): gain = -(sum net R of flagged)."""
import csv, json, datetime as Dt, random, math
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
SPLIT = Dt.date(2023, 6, 1)
rows = json.load(open(ROOT / "dashboard/data/daily.json"))["rows"]
days = [Dt.date.fromisoformat(r[0]) for r in rows]; close = [r[4] for r in rows]
def sma(v, n):
    o = [None]*len(v); s = 0
    for i, x in enumerate(v):
        s += x
        if i >= n: s -= v[i-n]
        if i >= n-1: o[i] = s/n
    return o
m20 = sma(close, 20)
# per-session state on the PRIOR session
dist = [None]*len(days); slope = [None]*len(days)
for i in range(1, len(days)):
    p = i-1
    if m20[p] is None: continue
    dist[i] = (close[p]-m20[p])/m20[p]*100
    if p >= 5 and m20[p-5] is not None: slope[i] = 1 if m20[p] > m20[p-5] else -1
idx = {d: i for i, d in enumerate(days)}
def load(name, mk):
    out = []
    for t in csv.DictReader(open(HERE / f"runs/{name}.csv")):
        f = Dt.datetime.fromisoformat(t["fill_dt"]); sd = (f + Dt.timedelta(hours=6)).date()
        if sd not in idx: continue
        out.append(dict(mk=mk, side=t["side"], net=float(t["net_rr"]), win=t["outcome"] == "win", loss=t["outcome"] == "loss",
                        half="IS" if f.date() < SPLIT else "HO", year=f.year, si=idx[sd]))
    return out
T = load("OFF_asia", "ASIA") + load("OFF_london", "LONDON") + load("OFF_ny", "NEWYORK")
THR = [0, 0.5, 1, 1.5, 2, 3]; SLOPES = ["any", "rising", "falling"]; SIDES = ["long", "short", "both"]; MKS = ["ASIA", "LONDON", "NEWYORK"]
def cond(si, t, sl, shift=0):
    j = si - shift
    if j < 1 or j >= len(days): return False
    d = dist[j]
    if d is None or d > -t: return False
    if sl == "rising": return slope[j] == 1
    if sl == "falling": return slope[j] == -1
    return True
cells = [(mk, sd, sl, t) for mk in MKS for sd in SIDES for sl in SLOPES for t in THR]
pool = {(mk, sd): [x for x in T if x["mk"] == mk and (sd == "both" or x["side"] == sd)] for mk in MKS for sd in SIDES}
def flagged(c, shift=0):
    mk, sd, sl, t = c
    return [x for x in pool[(mk, sd)] if cond(x["si"], t, sl, shift)]
# identity check vs the in-engine VERIFY cell
v = flagged(("ASIA", "both", "any", 1)); print("identity: re-score flagged", len(v), round(sum(x["net"] for x in v), 1), "(engine: 480t, +33.8)")
rng = random.Random(1)
res = []
base = {mk: {h: sum(x["net"] for x in T if x["mk"] == mk and x["half"] == h) for h in ("IS", "HO")} for mk in MKS}
for c in cells:
    mk, sd, sl, t = c; F = flagged(c); P = pool[(mk, sd)]
    G = {h: -sum(x["net"] for x in F if x["half"] == h) for h in ("IS", "HO")}; G["ALL"] = G["IS"] + G["HO"]
    years = {y: -sum(x["net"] for x in F if x["year"] == y) for y in range(2020, 2027)}
    # trade-matched null: same count per half from the same pool half
    ps = {}
    for h in ("ALL", "IS", "HO"):
        Ph = P if h == "ALL" else [x for x in P if x["half"] == h]; Fh = F if h == "ALL" else [x for x in F if x["half"] == h]
        k = len(Fh)
        if k == 0 or k >= len(Ph): ps[h] = None; continue
        obs = -sum(x["net"] for x in Fh); ge = 0
        for _ in range(2000):
            if -sum(x["net"] for x in rng.sample(Ph, k)) >= obs: ge += 1
        ps[h] = (ge + 1) / 2001
    on = {h: base[mk][h] - (0 if sd == "both" and False else 0) for h in ("IS", "HO")}
    booked = [x for x in P if x not in F]
    wr = lambda L: round(100*sum(x["win"] for x in L)/max(1, sum(x["win"] or x["loss"] for x in L)), 1)
    mk_trades = [x for x in T if x["mk"] == mk]; fset = set(map(id, F)); kept = [x for x in mk_trades if id(x) not in fset]
    res.append(dict(market=mk, side=sd, slope=sl, thr=t, n_flag=len(F), flag_net=round(-G["ALL"], 2), flag_wr=wr(F),
                    gain_is=round(G["IS"], 2), gain_ho=round(G["HO"], 2), gain=round(G["ALL"], 2),
                    on_is=round(base[mk]["IS"] + G["IS"], 2), on_ho=round(base[mk]["HO"] + G["HO"], 2), wr_on=wr(kept), wr_base=wr(mk_trades),
                    years_ok=sum(1 for y in years.values() if y >= -0.5), p_all=ps["ALL"], p_is=ps["IS"], p_ho=ps["HO"]))
# stage 1 / neighbour / stage 2
key = lambda r: (r["market"], r["side"], r["slope"])
by = {}
for r in res: by.setdefault(key(r), []).append(r)
for r in res:
    s1 = r["gain_is"] >= -3 and r["gain_ho"] >= -3 and max(r["gain_is"], r["gain_ho"]) > 0 and r["years_ok"] >= 4 and r["n_flag"] > 0
    if r["market"] == "NEWYORK": s1 = s1 and r["on_is"] > 0 and r["on_ho"] > 0
    r["stage1"] = s1
    row = sorted(by[key(r)], key=lambda x: x["thr"]); i = [x["thr"] for x in row].index(r["thr"])
    nb = [row[j] for j in (i-1, i+1) if 0 <= j < len(row)]
    r["neighbours_ok"] = bool(nb) and all(x["gain_is"] > 0 and x["gain_ho"] > 0 for x in nb)
    r["stage2"] = s1 and r["p_all"] is not None and r["p_all"] <= .05 and (r["p_is"] or 1) <= .10 and (r["p_ho"] or 1) <= .10 and r["neighbours_ok"]
# family: single-step max-T over circular shifts of the daily condition series
shifts = list(range(20, len(days) - 20, 7))
null = {c: [] for c in cells}
for k in shifts:
    for c in cells:
        null[c].append(-sum(x["net"] for x in flagged(c, k)))
stats = {}
for c, r in zip(cells, res):
    arr = null[c]; mu = sum(arr)/len(arr); sd = math.sqrt(sum((a-mu)**2 for a in arr)/max(1, len(arr)-1)) or 1e-9
    stats[c] = (mu, sd); r["z"] = round((r["gain"] - mu)/sd, 2)
maxz = [max((null[c][j] - stats[c][0])/stats[c][1] for c in cells) for j in range(len(shifts))]
for r in res: r["p_family"] = round((sum(1 for m in maxz if m >= r["z"]) + 1)/(len(maxz) + 1), 3)
for r in res: r["PASS"] = r["stage2"] and r["p_family"] <= .10
json.dump(res, open(HERE / "results.json", "w"), indent=1)
print(f"{len(res)} cells; stage1 {sum(r['stage1'] for r in res)}; stage2 {sum(r['stage2'] for r in res)}; PASS {sum(r['PASS'] for r in res)}; shifts {len(shifts)}")
for r in sorted(res, key=lambda r: -r["z"])[:15]:
    print(f"{r['market']:8} {r['side']:5} {r['slope']:7} t={r['thr']:<3} flag {r['n_flag']:4}t {r['flag_net']:+7.1f}R wr {r['flag_wr']:5.1f} | gain IS {r['gain_is']:+6.1f} HO {r['gain_ho']:+6.1f} | WR {r['wr_base']}->{r['wr_on']} | p {r['p_all']} {r['p_is']} {r['p_ho']} fam {r['p_family']} | s1 {r['stage1']} s2 {r['stage2']}")
