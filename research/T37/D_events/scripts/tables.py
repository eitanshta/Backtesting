import json
r = json.load(open('out/analysis.json')); Y = [str(y) for y in range(2020, 2027)]
NM = dict(asia="ASIA", london="LONDON", nynoc2="NEWYORK (noc2)", nyc2="NEWYORK (c2)")
print("| market | cell | n | WR | net | IS | HO | dIS | dHO | gross/t | DD IS | DD HO | yrs ≥ OFF | stage 1 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for m, x in r.items():
    o = x["OFF"]; print(f"| {NM[m]} | OFF | {o['ALL']['n']} | {o['ALL']['wr']} | {o['ALL']['net']:+.1f} | {o['IS']['net']:+.1f} | {o['HO']['net']:+.1f} | | | {o['ALL']['gpt']:+.4f} | {o['IS']['dd']:.1f} | {o['HO']['dd']:.1f} | | |")
    for c in ("Aph", "Ask", "Aft", "Bph", "B075"):
        if c not in x: continue
        a = x[c]["ON"]; s = x[c]["stage1"]
        print(f"| {NM[m]} | {c} | {a['ALL']['n']} | {a['ALL']['wr']} | {a['ALL']['net']:+.1f} | {a['IS']['net']:+.1f} | {a['HO']['net']:+.1f} | {s['dIS']:+.1f} | {s['dHO']:+.1f} | {a['ALL']['gpt']:+.4f} | {a['IS']['dd']:.1f} | {a['HO']['dd']:.1f} | {s['years_not_worse']} | {'PASS' if s['pass_'] else 'fail'} |")
print("\nPer-year net R (OFF / cell)\n")
print("| market | cell | " + " | ".join(Y) + " |"); print("|---|---|" + "---|" * 7)
for m, x in r.items():
    for c in ("OFF", "Aph", "Ask", "Aft", "Bph", "B075"):
        if c not in x: continue
        a = x[c] if c == "OFF" else x[c]["ON"]
        print(f"| {NM[m]} | {c} | " + " | ".join(f"{a[y]['net']:+.1f} ({a[y]['n']})" for y in Y) + " |")
print("\nLong / short (net R)\n")
print("| market | cell | long n | long net | short n | short net |"); print("|---|---|---|---|---|---|")
for m, x in r.items():
    for c in ("OFF", "Aph", "Ask"):
        a = x[c] if c == "OFF" else x[c]["ON"]
        print(f"| {NM[m]} | {c} | {a['long']['n']} | {a['long']['net']:+.1f} | {a['short']['n']} | {a['short']['net']:+.1f} |")
