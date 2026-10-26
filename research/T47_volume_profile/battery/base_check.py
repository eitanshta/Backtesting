"""T47 WO#1 Step 0 — base-list identity (deviation: no engine re-run, see WO1 executor note).
HEAD moved to cc3a91c (v0.48.0, default-OFF line_mode). The base lists were re-produced at this HEAD by T46 Wave 2
(research/T46_ttrades_playbook/wave2/runs/OFF_*.csv, clean stamp) and are byte-identical (cmp) to the T45 lists."""
import filecmp, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sh = lambda c: subprocess.run(c, shell=True, cwd=ROOT, capture_output=True, text=True).stdout.strip()
out = {"head": sh("git rev-parse --short HEAD"),
       "git_status_porcelain_src_scripts_config": sh("git status --porcelain -- src scripts config").splitlines(),
       "git_diff_8d45338_HEAD_src_scripts_config": sh("git diff --name-only 8d45338 HEAD -- src scripts config").splitlines(),
       "deviation": ("WO1 step 0.1 expected only 4 research files in the diff and step 0.2 an Asia engine re-run; HEAD is now "
                     "cc3a91c = v0.48.0 (T46.B1 line_mode, default OFF) so engine files appear in the diff (expected). "
                     "Per the executor brief the engine was NOT re-run: identity is cited from the T46 Wave-2 OFF runs at "
                     "this HEAD (clean stamp), compared byte-for-byte with cmp/filecmp to research/T45_range_used/runs."),
       "markets": {}}
for m in ("asia", "london", "ny_c2", "ny_noc2"):
    a = ROOT / f"research/T46_ttrades_playbook/wave2/runs/OFF_{m}.csv"; b = ROOT / f"research/T45_range_used/runs/OFF_{m}.csv"
    js = json.loads((a.with_suffix(".json")).read_text())
    n = sum(1 for _ in open(b)) - 1
    out["markets"][m] = {"wave2_run": str(a.relative_to(ROOT)), "stamp": js["code_version"], "config": js["config"],
                         "identical": filecmp.cmp(a, b, shallow=False), "n": n, "n_json": js["ALL"]["n"],
                         "last_bar": js["last_bar"]}
out["stamp"] = out["markets"]["asia"]["stamp"]
out["identical"] = all(v["identical"] for v in out["markets"].values())
out["n"] = {m: v["n"] for m, v in out["markets"].items()}
out["last_bar"] = out["markets"]["asia"]["last_bar"]
print(json.dumps(out, indent=1))
(HERE / "base_check.json").write_text(json.dumps(out, indent=1))
