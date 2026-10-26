"""T47 WO#1 check 3.1: ExtFlags.match(side, setup_dt) on every flag file == the features CSV flag column, every
base trade of the market, every stem. Also: every flag-file row is one flagged base setup (row count == k)."""
import csv, json, sys
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from src.ext_flags import load_ext_flags
from features import STEMS, NY_STEMS, MARKETS, col
out, tot_bad, tot_pts = {}, 0, 0
for mk in MARKETS:
    rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
    for stem in STEMS + (NY_STEMS if mk.startswith("NEWYORK") else []):
        p = HERE / "flags" / f"{stem}_{mk}.csv"
        X = load_ext_flags(p)
        c = col(stem)
        bad = [r["setup_dt"] for r in rows
               if int(X.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None) != int(r[c])]
        k = sum(int(r[c]) for r in rows)
        out[f"{stem}_{mk}"] = dict(n=len(rows), flagged=k, file_rows=X.n_rows, mismatches=len(bad), examples=bad[:3])
        assert X.n_rows == k
        tot_bad += len(bad); tot_pts += len(rows)
out["_total"] = dict(files=len(out), trade_checks=tot_pts, mismatches=tot_bad)
print(json.dumps(out["_total"]))
(HERE / "agreement.json").write_text(json.dumps(out, indent=1))
