"""T48 WO#1 step 7 (outcome-free): set overlaps of flagged base trades, matched per trade via ExtFlags on setup_dt.
Merges results/overlap_B33_vs_T37A.json (step 3) into results/overlap.json."""
import csv, json
from datetime import datetime
from t48lib import HERE, ROOT, MARKETS
from src.ext_flags import load_ext_flags

def flagged(mk, path):
    X = load_ext_flags(path)
    rows = list(csv.DictReader(open(HERE / "features" / f"features_cap_{mk}.csv")))   # setup_dt/side only used
    return {(r["setup_dt"], r["side"]) for r in rows if X.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None}, len(rows)

def ov(a, b, n, na, nb):
    i = len(a & b)
    return {"set1": na, "set2": nb, "N": n, "n1": len(a), "n2": len(b), "intersection": i,
            "jaccard": round(i / len(a | b), 4) if a | b else None,
            "expected_if_independent": round(len(a) * len(b) / n, 1)}

F = lambda s, mk: HERE / "flags" / f"{s}_{mk}.csv"
out = {}
a, n = flagged("NEWYORK", F("B27_against20", "NEWYORK"))
b, _ = flagged("NEWYORK", ROOT / "research/T46_ttrades_playbook/wave1/flags/A2_NEWYORK.csv")
out["B27_against20_NY_vs_T46_A2_NY"] = ov(a, b, n, "B27_against20", "T46 A2_NEWYORK")
a, n = flagged("LONDON", F("B27_against20", "LONDON"))
b, _ = flagged("LONDON", F("B29_opex_short", "LONDON"))
out["B27_against20_vs_B29_opex_short_LONDON"] = ov(a, b, n, "B27_against20", "B29_opex_short")
for mk in MARKETS:
    a, n = flagged(mk, F("B33_cap18", mk))
    b, _ = flagged(mk, F("B27_against20", mk))
    out[f"B33_cap18_vs_B27_against20_{mk}"] = ov(a, b, n, "B33_cap18", "B27_against20")
    c, _ = flagged(mk, F("B29_opex_short", "LONDON"))
    out[f"B33_cap18_vs_B29_opex_short_{mk}"] = ov(a, c, n, "B33_cap18", "B29_opex_short")
out["B33_vs_T37A_PH_k200"] = json.load(open(HERE / "results" / "overlap_B33_vs_T37A.json"))
print(json.dumps(out, indent=1))
(HERE / "results" / "overlap.json").write_text(json.dumps(out, indent=1))
