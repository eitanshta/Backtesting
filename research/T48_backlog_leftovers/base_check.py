"""T48 WO#1 step 0: HEAD, clean tree, NY-c2 identity (engine re-run done by t27_c1.py beforehand), T37-vs-T45 lists.

Reads only (fill_dt, side, setup_dt, r) of the lists. Writes results/base_check.json.
"""
import filecmp
import json
import subprocess
import sys

import pandas as pd

from t48lib import HERE, ROOT, SCRATCH

git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
out = {"head": git("rev-parse", "--short", "HEAD"), "head_subject": git("log", "-1", "--format=%s"),
       "porcelain_src_scripts_config": git("status", "--porcelain", "--", "src", "scripts", "config")}
sys.path.insert(0, str(ROOT))
from src.version import code_version, STRATEGY_VERSION  # noqa: E402
out["strategy_version"] = STRATEGY_VERSION
out["code_version_now"] = code_version()

run = json.load(open(SCRATCH / "base_ny_c2.json"))
new_csv, ref_csv = SCRATCH / "base_ny_c2.csv", ROOT / "research/T45_range_used/runs/OFF_ny_c2.csv"
n_new = sum(1 for _ in open(new_csv)) - 1
out["identity_ny_c2"] = {"cell": run["cell"], "config": run["config"], "stamp": run["code_version"],
                         "dirty": "dirty" in run["code_version"], "last_bar": run["last_bar"],
                         "trades": n_new, "byte_identical": filecmp.cmp(new_csv, ref_csv, shallow=False),
                         "reference": str(ref_csv.relative_to(ROOT))}

KEY = ["fill_dt", "side", "setup_dt", "r"]
pairs = {"asia": "asia", "london": "london", "ny": "ny_c2"}
same = {}
for t37 in ("C_tilts", "A_stopcap"):
    for a, b in pairs.items():
        A = pd.read_csv(ROOT / f"research/T37/{t37}/runs/OFF_{a}.csv", usecols=KEY)[KEY]
        B = pd.read_csv(ROOT / f"research/T45_range_used/runs/OFF_{b}.csv", usecols=KEY)[KEY]
        if len(A) != len(B):
            diff = abs(len(A) - len(B))
        else:
            diff = int((A.astype(str).values != B.astype(str).values).any(axis=1).sum())
        same[f"T37/{t37}/OFF_{a} vs T45/OFF_{b}"] = {"n_t37": len(A), "n_t45": len(B), "differing_rows": diff}
out["t37_vs_t45_same_trades"] = same
print(json.dumps(out, indent=1))
(HERE / "results" / "base_check.json").write_text(json.dumps(out, indent=1))
