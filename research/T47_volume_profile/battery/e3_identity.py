"""T47 Wave E WO#14 step 2 (VP11, v0.52.0) — identities at v0.50.0: OFF byte-identical to the T45 lists, record identical on the
old columns + the five vp_stop columns filled, node cap 0 identical to OFF on Asia. -> results/E3/identity.json"""
import csv, filecmp, json
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
T45 = ROOT / "research" / "T45_range_used" / "runs"
E1 = HERE / "runs" / "E3"
OLD = ["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind", "bars_held",
       "vol24", "setup_dt", "net_rr"]
VP = ["vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio"]


def rows(p):
    return list(csv.DictReader(open(p)))


def meta(p):
    d = json.load(open(p))
    return dict(stamp=d["code_version"], n=d["ALL"]["n"], net=d["ALL"]["net"], IS=d["IS"]["net"], HO=d["HO"]["net"],
                override=d["override"])


out = {}
for m in ("asia", "london", "ny_c2", "ny_noc2"):
    ref = T45 / f"OFF_{m}.csv"
    r = dict(T45=meta(T45 / f"OFF_{m}.json"))
    r["OFF"] = dict(**meta(E1 / f"OFF_{m}.json"), byte_identical_to_T45=filecmp.cmp(ref, E1 / f"OFF_{m}.csv", shallow=False),
                    header=list(rows(E1 / f"OFF_{m}.csv")[0].keys()) == OLD)
    R, B = rows(E1 / f"REC_{m}.csv"), rows(ref)
    r["REC"] = dict(**meta(E1 / f"REC_{m}.json"), columns_added=[c for c in R[0].keys() if c not in OLD],
                    old_columns_identical=[{k: x[k] for k in OLD} for x in R] == B,
                    vp_filled=all(x[k] != "" for x in R for k in ("vp_stop_src", "vp_r_swing")),
                    vp_r_node_filled_unless_none=all((x["vp_r_node"] == "") == (x["vp_stop_src"] == "none") for x in R),
                    vp_r_swing_equals_r=all(float(x["vp_r_swing"]) == float(x["r"]) for x in R),
                    src=dict(Counter(x["vp_stop_src"] for x in R)))
    if m == "asia":
        N = rows(E1 / "NODE0_asia.csv")
        r["NODE_cap0"] = dict(**meta(E1 / "NODE0_asia.json"),
                                  old_columns_identical_to_OFF=[{k: x[k] for k in OLD} for x in N] == B,
                                  fills_node_stop_taken=sum(x["vp_stop_src"] == "node" for x in N),
                                  src=dict(Counter(x["vp_stop_src"] for x in N)))
    out[m] = r
    print(m, json.dumps(r, default=str))
(HERE / "results" / "E3" / "identity.json").write_text(json.dumps(out, indent=1, default=str))
