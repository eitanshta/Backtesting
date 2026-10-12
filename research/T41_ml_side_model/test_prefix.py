"""T41 Phase 0 leakage test: every feature of a trade must be unchanged when every bar from the
fill bar onward is replaced by garbage (prefix invariance at the decision bar d = fill - 1)."""
import copy, sys
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd, yaml
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from scripts.bar_window import load_window, SOURCES
from build_dataset import to_arrays, session_table, daily_context, build_rows, run_cell, GROUP_A, GROUP_B, GROUP_D, EPOCH

bars, _ = load_window(datetime(2021, 6, 1), datetime(2022, 3, 1), SOURCES)
arr = to_arrays(bars); sess = session_table(arr[0]); S, cal = daily_context()
trades = run_cell(bars, "config/current.yaml", flow=True)
rng = np.random.default_rng(0)
pick = rng.choice(len(trades), 40, replace=False)
feats = [f for f in GROUP_A + GROUP_D if not f.startswith("flow")] + ["flow_n_same", "flow_n_opp", "flow_wr_same", "flow_wr_opp"]
bad = 0
for i in pick:
    t = trades[i]
    full = build_rows([t], arr, sess, S, cal, "S6").iloc[0]
    fi = int(np.searchsorted(arr[0], int((t["fill_dt"] - EPOCH).total_seconds() // 60)))
    junk = [a.copy() for a in arr]
    for a in junk[1:]:
        a[fi:] = rng.uniform(1, 99999, len(a) - fi)
    cut = build_rows([t], tuple(junk), sess, S, cal, "S6").iloc[0]
    for f in feats:
        x, y = full[f], cut[f]
        if not ((pd.isna(x) and pd.isna(y)) or np.isclose(x, y)):
            bad += 1; print("LEAK", t["fill_dt"], f, x, y)
print(f"prefix test: {len(pick)} trades x {len(feats)} features, mismatches {bad}")
assert bad == 0
