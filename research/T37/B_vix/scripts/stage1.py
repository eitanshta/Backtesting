"""Stage-1 table for every T37.B_vix cell vs its market's OFF cell (pre-registered rule; years strict)."""
import json, glob, sys
from pathlib import Path
R = Path("research/T37/B_vix/runs"); YEARS = [str(y) for y in range(2020, 2027)]
MK = {"asia": "ASIA", "london": "LONDON", "ny": "NEWYORK"}
def row(d, M):
    s, i, h = d[M], d[f"{M}_IS"], d[f"{M}_HO"]
    yrs = [d["market_year"].get(f"{M}_{y}", {"net": 0.0})["net"] for y in YEARS]
    return dict(n=s["n"], wr=s["wr"], net=s["net"], gross=s["gross"], IS=i["net"], HO=h["net"], dd=s["dd"],
                ddIS=i["dd"], ddHO=h["dd"], gper=s["gper"], years=yrs, nIS=i["n"], nHO=h["n"],
                wrIS=i["wr"], wrHO=h["wr"], inst=d["setups_installed"], cv=d["code_version"], last=d["last_bar"])
out = {}
for f in sorted(R.glob("*.json")):
    name = f.stem; m = name.split("_")[-1]; M = MK[m]
    d = json.load(open(f)); off = json.load(open(R / f"OFF_{m}.json"))
    o, n = row(off, M), row(d, M)
    yw = sum(1 for a, b in zip(n["years"], o["years"]) if a >= b - 1e-9)
    if M == "NEWYORK":
        c1 = n["IS"] > 0 and n["HO"] > 0
    else:
        c1 = n["IS"] >= o["IS"] - 3 and n["HO"] >= o["HO"] - 3 and (n["IS"] > o["IS"] or n["HO"] > o["HO"])
    st = dict(on=n, off=o, years_not_worse=f"{yw}/7", c1=c1, c2=yw >= 4, c3=n["gper"] > 0,
              stage1=bool(c1 and yw >= 4 and n["gper"] > 0) if not name.startswith("OFF") else None,
              phantom=d.get("PHANTOM", {}).get(M))
    out[name] = st
    print(f"{name:20s} {M:8s} n {n['n']:5d} wr {n['wr']:5.1f} net {n['net']:+7.1f} IS {n['IS']:+6.1f} HO {n['HO']:+6.1f} "
          f"| dIS {n['IS']-o['IS']:+5.1f} dHO {n['HO']-o['HO']:+5.1f} dd {n['dd']:5.1f}/{o['dd']:5.1f} yrs {yw}/7 "
          f"gper {n['gper']:+.3f} inst {n['inst']} S1 {st['stage1']} {n['cv']} {n['last']}")
    print("   years ON ", [round(x, 1) for x in n["years"]], " OFF", [round(x, 1) for x in o["years"]])
json.dump(out, open("research/T37/B_vix/stage1.json", "w"), indent=1)
