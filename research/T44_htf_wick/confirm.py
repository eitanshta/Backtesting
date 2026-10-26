"""T44 engine confirmation: build a flag file from BARS ALONE (every 1m bar x side whose feature >= the
pre-registered threshold), run the cell in-engine with filter_action=phantom + ext_flags_file, and compare
the engine's phantoms with the screen's flagged trades.

  .venv/bin/python research/T44_htf_wick/confirm.py ASIA rel q67      # writes flags + prints the command
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from features import load_arrays, all_bars, EPOCH   # noqa: E402

CFG = {"ASIA": ("config/t31_asia.yaml", "OFF_asia"), "LONDON": ("config/t31_london.yaml", "OFF_london"),
       "NEWYORK": ("config/t31_ny_c2.yaml", "OFF_ny_c2")}


def intervals(T, mask):
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    brk = np.flatnonzero((np.diff(idx) != 1) | (np.diff(T[idx]) != 1)) + 1
    return [(T[g[0]], T[g[-1]] + 1) for g in np.split(idx, brk)]


def main(mk, form, q):
    A = load_arrays()
    thr = json.loads((HERE / "thresholds.json").read_text())["thresholds"][mk][f"{form}_{q}"]
    rs, rl, vol = all_bars(A)
    tag = f"{mk.lower()}_{form}_{q}"
    path = HERE / "runs" / f"flags_{tag}.csv"
    fmt = lambda m: (EPOCH + timedelta(minutes=int(m))).strftime("%Y-%m-%d %H:%M")
    n = 0
    with path.open("w") as f:
        f.write("start_et,end_et,side,label\n")
        for side, run in (("short", rs), ("long", rl)):
            val = run / vol if form == "rel" else run
            with np.errstate(invalid="ignore"):
                m = np.isfinite(val) & (val >= thr)
            for a, b in intervals(A["T"], m):
                f.write(f"{fmt(a)},{fmt(b)},{side},t44_{tag}\n"); n += 1
    print(f"{path.name}: {n} intervals, thr {thr}", flush=True)
    cfg, _ = CFG[mk]
    out = HERE / "runs" / f"ENGINE_{tag}"
    cmd = [str(ROOT / ".venv/bin/python"), "scripts/t27_c1.py", "--cell", f"T44_{tag}", "--config", cfg,
           "--keep-session", "--set", "filter_action=phantom", "--set", f"ext_flags_file={path}",
           "--output", f"{out}.json", "--trades-out", f"{out}_trades.csv", "--phantoms-out", f"{out}_phantoms.csv"]
    subprocess.run(cmd, cwd=ROOT, check=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
