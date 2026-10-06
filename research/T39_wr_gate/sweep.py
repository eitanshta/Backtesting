"""T39 — win-rate trailing gate with phantom tracking and cooldown (rules in prereg.md)."""
import csv, json, math, datetime as Dt
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; RUNS = ROOT / "research/T38_ma_distance/runs"
SPLIT = Dt.datetime(2023, 6, 1)
def load(name, mk):
    out = []
    for t in csv.DictReader(open(RUNS / f"{name}.csv")):
        out.append(dict(mk=mk, side=t["side"], net=float(t["net_rr"]), oc=t["outcome"], setup=Dt.datetime.fromisoformat(t["setup_dt"]),
                        fill=Dt.datetime.fromisoformat(t["fill_dt"]), exit=Dt.datetime.fromisoformat(t["exit_dt"])))
    return out
T = load("OFF_asia", "ASIA") + load("OFF_london", "LONDON") + load("OFF_ny", "NEWYORK")
for t in T: t["half"] = "IS" if t["fill"] < SPLIT else "HO"; t["year"] = t["fill"].year
STREAMS = {f"{mk}:{sd}": [t for t in T if t["mk"] == mk and t["side"] == sd] for mk in ("ASIA", "LONDON", "NEWYORK") for sd in ("long", "short")}
STREAMS.update({f"POOLED:{sd}": [t for t in T if t["mk"] in ("ASIA", "LONDON") and t["side"] == sd] for sd in ("long", "short")})
for s in STREAMS.values(): s.sort(key=lambda t: (t["setup"], t["fill"]))
def gate(stream, N, d, u, C):
    """closed flag per trade, evaluated at each trade's setup with trades resolved by then."""
    by_exit = sorted(range(len(stream)), key=lambda i: stream[i]["exit"])
    res, j, state, peak, trough, since, out = [], 0, "open", None, None, 10**9, []
    for t in stream:
        while j < len(by_exit) and stream[by_exit[j]]["exit"] <= t["setup"]:
            x = stream[by_exit[j]]; j += 1
            if x["oc"] != "flatten": res.append(1 if x["oc"] == "win" else 0)
        if len(res) < N: out.append(False); since += 1; continue
        wr = 100 * sum(res[-N:]) / N
        if state == "open":
            peak = wr if peak is None else max(peak, wr)
            if wr <= peak - d and since >= C: state, trough, since = "closed", wr, 0
        else:
            trough = min(trough, wr)
            if wr >= trough + u and since >= C: state, peak, since = "open", wr, 0
        out.append(state == "closed"); since += 1
    return out
GRID = [(N, d, u, C) for N in (20, 40) for d in (5, 10) for u in (5, 10) for C in (0, 5, 15)]
FRACS = [round(0.05 + 0.005 * k, 3) for k in range(181)]
def gains(stream, flags, mk):
    g = {"IS": 0.0, "HO": 0.0}; yrs = {y: 0.0 for y in range(2020, 2027)}; n = {"IS": 0, "HO": 0}
    for t, f in zip(stream, flags):
        if f and t["mk"] == mk: g[t["half"]] -= t["net"]; yrs[t["year"]] -= t["net"]; n[t["half"]] += 1
    return g, yrs, n
base = {mk: {h: sum(t["net"] for t in T if t["mk"] == mk and t["half"] == h) for h in ("IS", "HO")} for mk in ("ASIA", "LONDON", "NEWYORK")}
cells = []
for sname, stream in STREAMS.items():
    mks = ["ASIA", "LONDON"] if sname.startswith("POOLED") else [sname.split(":")[0]]
    for prm in GRID:
        flags = gate(stream, *prm)
        L = len(stream)
        for mk in mks:
            g, yrs, n = gains(stream, flags, mk)
            G = g["IS"] + g["HO"]
            nulls = []
            for f in FRACS:
                k = int(round(f * L)); sh = flags[-k:] + flags[:-k]
                gg, _, _ = gains(stream, sh, mk); nulls.append((gg["IS"], gg["HO"]))
            pt = lambda obs, arr: (sum(1 for a in arr if a >= obs) + 1) / (len(arr) + 1)
            gated = [t for t, f in zip(stream, flags) if f and t["mk"] == mk]
            cells.append(dict(stream=sname, market=mk, N=prm[0], d=prm[1], u=prm[2], C=prm[3], n_is=n["IS"], n_ho=n["HO"],
                share=round((n["IS"] + n["HO"]) / max(1, sum(1 for t in stream if t["mk"] == mk)), 3),
                gated_net=round(-G, 2), gated_wr=round(100 * sum(t["oc"] == "win" for t in gated) / max(1, sum(t["oc"] != "flatten" for t in gated)), 1),
                gain_is=round(g["IS"], 2), gain_ho=round(g["HO"], 2), gain=round(G, 2), contrarian_gain=round(-0.5 * G, 2),
                on_is=round(base[mk]["IS"] + g["IS"], 2), on_ho=round(base[mk]["HO"] + g["HO"], 2),
                years_ok=sum(1 for v in yrs.values() if v >= -0.5),
                p_all=pt(G, [a + b for a, b in nulls]), p_is=pt(g["IS"], [a for a, _ in nulls]), p_ho=pt(g["HO"], [b for _, b in nulls]),
                _null=[a + b for a, b in nulls]))
# stage 1, neighbours, stage 2
idx = {(c["stream"], c["market"], c["N"], c["d"], c["u"], c["C"]): c for c in cells}
STEPS = {"N": (20, 40), "d": (5, 10), "u": (5, 10), "C": (0, 5, 15)}
for c in cells:
    s1 = c["gain_is"] >= -3 and c["gain_ho"] >= -3 and max(c["gain_is"], c["gain_ho"]) > 0 and c["years_ok"] >= 4 and c["n_is"] > 0 and c["n_ho"] > 0
    if c["market"] == "NEWYORK": s1 = s1 and c["on_is"] > 0 and c["on_ho"] > 0
    c["stage1"] = s1
    nb = []
    for p, vals in STEPS.items():
        i = vals.index(c[p])
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                k = dict(N=c["N"], d=c["d"], u=c["u"], C=c["C"]); k[p] = vals[j]
                nb.append(idx[(c["stream"], c["market"], k["N"], k["d"], k["u"], k["C"])])
    c["neighbours_ok"] = sum(1 for x in nb if x["gain_is"] > 0 and x["gain_ho"] > 0) > len(nb) / 2
    c["stage2"] = s1 and c["p_all"] <= .05 and c["p_is"] <= .10 and c["p_ho"] <= .10 and c["neighbours_ok"]
# family max-T
for c in cells:
    a = c["_null"]; mu = sum(a) / len(a); sd = math.sqrt(sum((x - mu) ** 2 for x in a) / (len(a) - 1)) or 1e-9
    c["_mu"], c["_sd"] = mu, sd; c["z"] = round((c["gain"] - mu) / sd, 2)
maxz = [max((c["_null"][j] - c["_mu"]) / c["_sd"] for c in cells) for j in range(len(FRACS))]
for c in cells: c["p_family"] = round((sum(1 for m in maxz if m >= c["z"]) + 1) / (len(maxz) + 1), 3); c["PASS"] = c["stage2"] and c["p_family"] <= .10
out = [{k: v for k, v in c.items() if not k.startswith("_")} for c in cells]
json.dump(out, open(HERE / "results.json", "w"), indent=1)
print(f"{len(out)} cells; stage1 {sum(c['stage1'] for c in out)}; stage2 {sum(c['stage2'] for c in out)}; PASS {sum(c['PASS'] for c in out)}")
print("\nTop 12 by z:")
for c in sorted(out, key=lambda c: -c["z"])[:12]:
    print(f"{c['stream']:14} {c['market']:7} N{c['N']} d{c['d']} u{c['u']} C{c['C']:<2} gated {c['share']*100:4.0f}% {c['gated_net']:+6.1f}R wr {c['gated_wr']:4.1f} | gain IS {c['gain_is']:+6.1f} HO {c['gain_ho']:+6.1f} | p {c['p_all']:.3f}/{c['p_is']:.3f}/{c['p_ho']:.3f} fam {c['p_family']} s1 {c['stage1']} s2 {c['stage2']}")
print("\nPer stream: share of the 24 settings with gain > 0 in BOTH halves; mean gain; mean contrarian gain")
from collections import defaultdict
agg = defaultdict(list)
for c in out: agg[(c["stream"], c["market"])].append(c)
for k, v in agg.items():
    print(f"{k[0]:14} {k[1]:7} both-halves+ {sum(1 for c in v if c['gain_is']>0 and c['gain_ho']>0):2}/24  mean gain {sum(c['gain'] for c in v)/24:+6.1f}R  mean gated share {sum(c['share'] for c in v)/24*100:4.0f}%  contrarian {sum(c['contrarian_gain'] for c in v)/24:+6.1f}R")
pre = [c for c in out if c["stream"] == "ASIA:short" and c["N"] == 20]
print("\nPre-named (Asia short, N=20):"); [print(f"  d{c['d']} u{c['u']} C{c['C']:<2} gain IS {c['gain_is']:+5.1f} HO {c['gain_ho']:+5.1f} p {c['p_all']:.3f} fam {c['p_family']}") for c in pre]
