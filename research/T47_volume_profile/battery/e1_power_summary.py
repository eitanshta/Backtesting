"""Compact table of the E.1.5 power checks (power/E1/*.json), PREREG §1.6 labels (underpowered if full-rule MDE G > 27R)."""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
rows, lines = {}, []
for st in ("VP10skip", "VP10skip6"):
    for M in ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2"):
        d = json.loads((HERE / "power" / "E1" / f"power_{st}_{M}.json").read_text())["markets"]
        (mk, r), = d.items()
        fm, fg = r.get("full_rule_mde_per_trade"), r.get("full_rule_mde_total")
        lab = "underpowered" if (fm is None or fg > 27) else "powered"
        rows[f"{st}_{M}"] = dict(mde=r["mde"], shift0=r["positive_control"][0], full_rule_gap=fm, full_rule_G=fg, label=lab)
        for h in ("ALL", "IS", "HO"):
            x = r["mde"][h]
            lines.append(f"{st + '_' + M:24s} {h:3s} n {x['n']:5d} k {x['k']:4d} share {x['k'] / x['n']:.3f} sdG {x['sd_gain']:5.1f} "
                         f"MDE G {x['mde_total']:+6.1f} gap {x['mde_per_trade']:+.3f} WRpt {x['mde_wr_pts']:4.1f}"
                         + (f" | full-rule MDE gap {fm if fm is None else round(fm, 3)} G {fg if fg is None else round(fg, 1)} -> {lab}" if h == "ALL" else ""))
txt = "\n".join(lines); print(txt)
(HERE / "power" / "E1" / "power_summary.txt").write_text(txt + "\n")
(HERE / "power" / "E1" / "power_summary.json").write_text(json.dumps(rows, indent=1))
