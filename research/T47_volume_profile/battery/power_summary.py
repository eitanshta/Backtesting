"""Compact table of the WO#1 power checks (power/*.json) with the PREREG §1.6 mechanical labels:
underpowered if the full-rule MDE G > 27R (or above the search ceiling); sign row if flagged share >= 50 %."""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
rows = {}
lines = [f"{'cell':18s} {'h':3s} {'n':>5s} {'k':>5s} {'share':>6s} {'sdG':>5s} {'MDE_G':>6s} {'gap':>6s} {'WRpt':>5s} | "
         f"{'shift0 pALL':>11s} {'full@0':>6s} | {'fullMDE gap':>11s} {'G':>6s} | label"]
for st in ("VP2", "VP7", "VP8", "VP9", "VP4", "VP6", "VP2_n05", "VP7_d"):
    for M in ("ASIA", "LONDON", "NEWYORK"):
        d = json.loads((HERE / "power" / f"power_{st}_{M}.json").read_text())["markets"]
        (mk, r), = d.items()
        pc0 = r["positive_control"][0]
        fm, fg = r.get("full_rule_mde_per_trade"), r.get("full_rule_mde_total")
        share = r["mde"]["ALL"]["k"] / r["mde"]["ALL"]["n"]
        lab = []
        lab.append("underpowered" if (fm is None or fg > 27) else "powered")
        if share >= 0.5: lab.append("SIGN ROW (share>=50%)")
        rows[f"{st}_{M}"] = dict(mde=r["mde"], shift0=pc0, planted=r["positive_control"][1], full_rule_gap=fm,
                                 full_rule_G=fg, share=round(share, 4), label=" / ".join(lab))
        for h in ("ALL", "IS", "HO"):
            x = r["mde"][h]
            tail = (f"| {pc0['det_null_all']:11.3f} {pc0['det_full']:6.3f} | "
                    f"{('>ceiling' if fm is None else f'{fm:+.3f}'):>11s} {('' if fg is None else f'{fg:+.1f}'):>6s} | {' / '.join(lab)}") if h == "ALL" else ""
            lines.append(f"{st + '_' + M:18s} {h:3s} {x['n']:5d} {x['k']:5d} {x['k'] / x['n']:6.3f} {x['sd_gain']:5.1f} "
                         f"{x['mde_total']:+6.1f} {x['mde_per_trade']:+6.3f} {x['mde_wr_pts']:5.1f} {tail}")
for p in sorted((HERE / "power").glob("power_VP1*_frac_*.json")):
    d = json.loads(p.read_text())["markets"]
    for mk, r in d.items():
        x = r["mde"]["ALL"]
        lines.append(f"{p.stem:32s} ALL n {x['n']} k {x['k']} MDE G {x['mde_total']} gap {x['mde_per_trade']} WR {x['mde_wr_pts']} "
                     f"| IS k {r['mde']['IS']['k']} gap {r['mde']['IS']['mde_per_trade']} | HO k {r['mde']['HO']['k']} gap {r['mde']['HO']['mde_per_trade']}")
txt = "\n".join(lines)
print(txt)
(HERE / "power" / "power_summary.txt").write_text(txt + "\n")
(HERE / "power" / "power_summary.json").write_text(json.dumps(rows, indent=1))
