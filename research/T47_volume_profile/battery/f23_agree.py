"""WO#20 Part A.2: ExtFlags.match(side, setup_dt) on every F23 flag file == the features_F23 flag column, every base
trade of every market; flag-file rows == k. -> results/F23/agreement.json"""
import csv, json, sys
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags
FLAGS = ("F2_keep", "F2_keep_c", "F2_break_only", "F3_keep", "F3_keep_c", "F3_vaonly")
out, bad_t, pts = {}, 0, 0
for mk in ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2"):
    rows = list(csv.DictReader(open(HERE / f"features_F23_{mk}.csv")))
    for fl in FLAGS:
        X = load_ext_flags(HERE / "flags" / "F23" / f"{fl}_{mk}.csv")
        bad = [r["setup_dt"] for r in rows if int(X.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None)
               != int(r[fl.lower()])]
        k = sum(int(r[fl.lower()]) for r in rows)
        out[f"{fl}_{mk}"] = dict(n=len(rows), k=k, file_rows=X.n_rows, mismatches=len(bad), examples=bad[:3])
        bad_t += len(bad); pts += len(rows)
out["_total"] = dict(files=len(out), trade_checks=pts, mismatches=bad_t)
print(json.dumps(out["_total"]))
(HERE / "results" / "F23" / "agreement.json").write_text(json.dumps(out, indent=1))
