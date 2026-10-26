"""T46 W1 check 1: ExtFlags.match on every flag file == the features CSV flag column, every base trade, every cell."""
import csv, json, sys
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags
COL = {"B2": "b2_flag", "B2_cousin": "b2_cousin", "B4": "b4_flag", "B4_cousin": "b4_cousin", "B4_rep_norun": "b4_rep_norun",
       "B4_rep_first": "b4_rep_first"}
out = {}
for mk in ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2"):
    rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
    for f in sorted((HERE / "flags").glob(f"*_{mk}.csv")):
        stem = f.stem[: -len(mk) - 1]
        if mk == "NEWYORK" and stem.endswith("_NEWYORK"):
            continue
        if stem.endswith("_NEWYORK") or (mk == "NEWYORK" and f.stem.endswith("noc2")):
            continue
        X = load_ext_flags(f)
        col = COL.get(stem, stem.lower() + "__flag")
        bad = sum(int(X.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None) != int(r[col]) for r in rows)
        out[f"{stem}_{mk}"] = dict(n=len(rows), mismatches=bad, flagged=sum(int(r[col]) for r in rows))
    # c3 per-trade vs bar-level column, fvg_in
    out[f"c3_pertrade_vs_bar_{mk}"] = sum(int(r["c3_flag"]) != int(r["c3__flag"]) for r in rows)
    out[f"fvg_in_false_{mk}"] = sum(int(r["fvg_in"]) == 0 for r in rows)
print(json.dumps(out, indent=0))
(HERE / "agreement.json").write_text(json.dumps(out, indent=1))
