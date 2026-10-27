"""T47 Wave F.1 WO#18 step 2 — identities at v0.54.0: OFF byte-identical to T45; record (accept REC_, recross RECX_)
identical on the old columns + vpx_* filled; reclaim with vp_exit_confirm 10^6 on Asia identical to OFF.
-> results/F1/identity.json"""
import csv, filecmp, json
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
T45, F1 = ROOT / "research" / "T45_range_used" / "runs", HERE / "runs" / "F1"
OLD = ["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind", "bars_held",
       "vol24", "setup_dt", "net_rr"]
rows = lambda p: list(csv.DictReader(open(p)))


def meta(p):
    d = json.load(open(p))
    return dict(stamp=d["code_version"], n=d["ALL"]["n"], net=d["ALL"]["net"], IS=d["IS"]["net"], HO=d["HO"]["net"],
                override=d["override"])


out = {}
for m in ("asia", "london", "ny_c2", "ny_noc2"):
    ref = T45 / f"OFF_{m}.csv"
    B = rows(ref)
    r = dict(OFF=dict(**meta(F1 / f"OFF_{m}.json"), byte_identical_to_T45=filecmp.cmp(ref, F1 / f"OFF_{m}.csv", shallow=False)))
    for tag in ("REC", "RECX"):
        R = rows(F1 / f"{tag}_{m}.csv")
        r[tag] = dict(**meta(F1 / f"{tag}_{m}.json"), columns_added=[c for c in R[0] if c not in OLD],
                      old_columns_identical=[{k: x[k] for k in OLD} for x in R] == B,
                      poc_side=dict(Counter(x["vpx_poc_side"] for x in R)),
                      fired=sum(x["vpx_fired"] == "1" for x in R),
                      fired_rows_have_dt=all((x["vpx_fired"] == "1") == (x["vpx_reclaim_dt"] != "") for x in R))
    if m == "asia":
        N = rows(F1 / "BIG_asia.csv")
        r["RECLAIM_confirm_1e6"] = dict(**meta(F1 / "BIG_asia.json"),
                                        old_columns_identical_to_OFF=[{k: x[k] for k in OLD} for x in N] == B,
                                        fired=sum(x["vpx_fired"] == "1" for x in N),
                                        vp_reclaim_exits=sum(x["exit_kind"] == "vp_reclaim" for x in N))
    out[m] = r
    print(m, json.dumps(r))
(HERE / "results" / "F1" / "identity.json").write_text(json.dumps(out, indent=1))
