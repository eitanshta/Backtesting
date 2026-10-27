"""T48 WO#1 step 4: ExtFlags.match(side, setup_dt) == the features column, every base trade, every flag file
(adapted from research/T46_ttrades_playbook/wave1/check_agree.py). The B29 calendar files are checked on all three
lists. Writes results/agreement.json.
"""
import csv
import json
from datetime import datetime

from t48lib import HERE, MARKETS
from src.ext_flags import load_ext_flags

i = int
SPEC = {  # stem -> (features file prefix, function(row) -> expected 0/1, per-market file?)
    "B27_against20": ("drift", lambda r: i(r["against20"]), True),
    "B27_against10": ("drift", lambda r: i(r["against10"]), True),
    "B27_against20_short": ("drift", lambda r: i(r["against20"]) * (r["side"] == "short"), True),
    "B27_against20_long": ("drift", lambda r: i(r["against20"]) * (r["side"] == "long"), True),
    "B33_cap18": ("cap", lambda r: i(r["flag18"]), True),
    "B33_cap24": ("cap", lambda r: i(r["flag24"]), True),
    "B33_cap12": ("cap", lambda r: i(r["flag12"]), True),
    "B33_diff1218": ("cap", lambda r: i(r["diff_12_18"]), True),
    "B29_opex_short": ("opex", lambda r: i(r["opex_short"]), False),
    "B29_opex_short_nonq": ("opex", lambda r: i(r["opex_short"]) * (1 - i(r["quarterly"])), False),
    "B29_opex_short_q": ("opex", lambda r: i(r["opex_short"]) * i(r["quarterly"]), False),
    "B29_opex_long": ("opex", lambda r: i(r["in_opex_week"]) * (r["side"] == "long"), False),
}
out, total_bad, files = {}, 0, 0
for stem, (pref, fn, per_mk) in SPEC.items():
    for mk in MARKETS:
        rows = list(csv.DictReader(open(HERE / "features" / f"features_{pref}_{mk}.csv")))
        f = HERE / "flags" / f"{stem}_{mk if per_mk else 'LONDON'}.csv"
        X = load_ext_flags(f)
        bad = sum(i(X.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None) != i(fn(r)) for r in rows)
        out[f"{stem}__{mk}"] = dict(file=f.name, flag_rows=X.n_rows, n=len(rows), mismatches=bad,
                                    flagged=sum(i(fn(r)) for r in rows))
        total_bad += bad
        files += 1
out["_summary"] = {"checks": files, "total_mismatches": total_bad}
print(json.dumps(out, indent=0))
(HERE / "results" / "agreement.json").write_text(json.dumps(out, indent=1))
