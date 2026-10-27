"""Merge results/counts_B27|B29|B33.json into results/counts.json and print compact tables."""
import json
from t48lib import HERE
R = HERE / "results"
c = {k: json.load(open(R / f"counts_{k}.json")) for k in ("B27", "B29", "B33")}
(R / "counts.json").write_text(json.dumps(c, indent=1))
def line(name, d):
    return " | ".join(f"{h} {d[h]['k']}/{d[h]['n']} (L{d[h]['k_long']} S{d[h]['k_short']})" for h in ("ALL", "IS", "HO"))
for mk in ("ASIA", "LONDON", "NEWYORK"):
    print("==", mk)
    b = c["B27"]["counts"][mk]
    for k in ("against20", "against10", "neutral20", "neutral10", "against20_short", "against20_long", "abs_r20_lt_0.01"):
        print(f"  B27 {k:18s}", line(k, b[k]))
    print("  B27 per-year against20 share", {y: v["share"] for y, v in b["per_year_against20"].items()})
    print("  B27 per-year against10 share", {y: v["share"] for y, v in b["per_year_against10"].items()})
    b = c["B29"]["counts"][mk]
    for k in ("in_opex_week", "opex_short", "opex_short_nonq", "opex_short_q", "opex_long"):
        print(f"  B29 {k:18s}", line(k, b[k]))
    print("  B29 per-year opex_short", {y: v["k"] for y, v in b["per_year_opex_short"].items()})
    b = c["B33"]["counts"][mk]
    for k in ("flag18", "flag24", "flag12", "diff_12_18"):
        print(f"  B33 {k:18s}", line(k, b[k]))
    print("  B33 vol24==0", b["vol24_zero"], "plain r>2vol24", b["plain_2vol24"], "r_min", b["r_min"])
    for h in ("ALL", "IS", "HO"):
        print(f"  ratio hist {h}", c["B33"]["ratio_hist"][mk][h])
print("no-close dates", c["B27"]["no_close_dates"]["n"], c["B27"]["no_close_dates"]["dates"])
print("B29 boundary", c["B29"]["boundary_setups"])
