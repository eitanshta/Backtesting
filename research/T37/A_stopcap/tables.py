import json,csv
from pathlib import Path
D=Path(__file__).resolve().parent; R=D/"runs"
S=json.loads((D/"stage1_summary.json").read_text())
MK={"asia":"ASIA","london":"LONDON","ny":"NEWYORK"}
Y=[str(y) for y in range(2020,2027)]
L=[]
for m,M in MK.items():
    L.append(f"\n### {M}\n")
    L.append("| cell | n | WR | net | IS | HO | dd | dd IS | dd HO | g/t | "+" | ".join(Y)+" | yrs ok | S1 |")
    L.append("|"+"---|"*(10+len(Y)+2))
    off=json.loads((R/f"OFF_{m}.json").read_text())
    def line(name,j,extra):
        s,i,h=j[M],j[M+"_IS"],j[M+"_HO"]
        yrs=[j["market_year"].get(f"{M}_{y}",{"net":0})["net"] for y in Y]
        return f"| {name} | {s['n']} | {s['wr']} | {s['net']:+.1f} | {i['net']:+.1f} | {h['net']:+.1f} | {s['dd']} | {i['dd']} | {h['dd']} | {s['gper']:+.3f} | "+" | ".join(f"{v:+.1f}" for v in yrs)+f" | {extra}"
    L.append(line("OFF (S6 cell)",off,"— | — |"))
    for t in ("k175","k200","k250"):
        for a in ("SK","PH"):
            n=f"{a}_{t}_{m}"; j=json.loads((R/f"{n}.json").read_text()); r=S[n]
            L.append(line(n,j,f"{r['years_ok']}/7 | {'PASS' if r['stage1'] else 'no'} |"))
    L.append("\n| cell | removed share | removed net R | substitutes (net) | friction share of removed | dNet = dGross + friction part | gain IS / 2023H2 / 2024 / 2025 / 2026 | phantom-null p pooled / IS / HO |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in ("k175","k200","k250"):
        for a in ("SK","PH"):
            n=f"{a}_{t}_{m}"; r=S[n]; g=r["gain_by_period"]
            p="—"
            if a=="PH":
                pn=json.loads((D/f"nulls/pnull_{n}.json").read_text())["rows"][M]
                p=f"{pn['pooled']['p']:.3f} / {pn['IS']['p']:.3f} / {pn['HO']['p']:.3f} (null mean gain {pn['pooled']['null_mean_gain']:+.1f})"
            L.append(f"| {n} | {r['removed_share']:.0%} ({r['n_removed']}) | {r['removed_net']:+.1f} | {r['n_subs']} ({r['subs_net']:+.1f}) | {r['friction_share_removed']:.0%} | {r['d_net']:+.1f} = {r['d_gross']:+.1f} + {r['d_friction_part']:+.1f} | "+" / ".join(f"{g[k]:+.1f}" for k in ("IS","2023H2","2024","2025","2026"))+f" | {p} |")
# floor interaction: 2k*vol24 < 12 => cap blocks everything
L.append("\n### Cap x 12-pt floor interaction (phantoms with k*vol24 < 12 at fill, i.e. no R could pass both)\n")
for m in MK:
  for t,k in (("k175",1.75),("k200",2.0),("k250",2.5)):
    ph=list(csv.DictReader(open(R/f"PH_{t}_{m}_ph.csv")))
    blk=[p for p in ph if float(p["vol24"])*k<12]
    L.append(f"- PH_{t}_{m}: {len(blk)}/{len(ph)} phantoms had k*vol24 < 12 (net {sum(float(p['net_rr']) for p in blk):+.1f}); rest net {sum(float(p['net_rr']) for p in ph if p not in blk):+.1f}")
(D/"tables.md").write_text("\n".join(L)+"\n"); print("\n".join(L))
