"""Collect power/*.json into results/power_table.json + a markdown table; PREREG §1.5 label on the full-rule MDE G."""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROLE = {"B27_against20": {"LONDON": "judged", "NEWYORK": "judged", "ASIA": "report"},
        "B27_against10": {"LONDON": "cousin", "NEWYORK": "cousin"},
        "B29_opex_short": {"LONDON": "judged", "ASIA": "report", "NEWYORK": "report"},
        "B29_opex_short_nonq": {"LONDON": "cousin"},
        "B33_cap18": {"ASIA": "judged", "LONDON": "judged", "NEWYORK": "judged"},
        "B33_cap24": {"ASIA": "cousin", "LONDON": "cousin", "NEWYORK": "cousin"}}
def label(g):
    if g is None: return "sign row (MDE not reached)"
    return "adequately powered" if g <= 27 else ("underpowered" if g <= 54 else "sign row")
rows, md = [], ["| cell | role | half | n | k | noise SD(G) | MDE G | gap R/t | WR pts | shift-0 p_ALL / full | full-rule MDE gap R/t / G | label |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for stem, mks in ROLE.items():
    for mk, role in mks.items():
        d = json.load(open(HERE / "power" / f"{stem}_{mk}.json"))
        (m,) = d["markets"].values()
        pc0 = next(p for p in m["positive_control"] if p["shift"] == 0.0)
        g, gpt = m.get("full_rule_mde_total"), m.get("full_rule_mde_per_trade")
        for h in ("ALL", "IS", "HO"):
            x = m["mde"][h]
            r = dict(cell=f"{stem}_{mk}", role=role, half=h, n=x["n"], k=x["k"], sd_gain=x["sd_gain"],
                     mde_G=x["mde_total"], gap=x["mde_per_trade"], wr=x["mde_wr_pts"],
                     shift0_pall=pc0["det_null_all"], shift0_full=pc0["det_full"],
                     full_gap=gpt, full_G=g, label=label(g))
            rows.append(r)
            md.append(f"| {r['cell']} | {role} | {h} | {r['n']} | {r['k']} | {r['sd_gain']} | {r['mde_G']} | {r['gap']} | {r['wr']} | "
                      + (f"{pc0['det_null_all']:.3f} / {pc0['det_full']:.3f} | {gpt} / {g} | {label(g)} |" if h == "ALL" else "| | |"))
(HERE / "results" / "power_table.json").write_text(json.dumps(rows, indent=1))
(HERE / "results" / "power_table.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
