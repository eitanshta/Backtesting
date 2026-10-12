"""T41.2 leakage test: MTF features from bars[s:fill] must equal those from bars[s:fill+5000]
(same start, so indicator warm-up is identical; the only difference is the future)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from scripts.bar_window import load_window, SOURCES
from scripts.version_report import RESERVE
from build_dataset import to_arrays, session_table, EPOCH
from build_mtf import build

ds = pd.read_parquet(HERE / "features/dataset_real.parquet")
bars, _ = load_window(EPOCH, RESERVE, SOURCES)
A = to_arrays(bars)
rng = np.random.default_rng(1)
rows = ds.iloc[rng.choice(len(ds), 40, replace=False)]
bad = 0
for _, r in rows.iterrows():
    fm = int((pd.Timestamp(r["fill_dt"]) - pd.Timestamp(EPOCH)).total_seconds() // 60)
    fi = int(np.searchsorted(A[0], fm)); s = max(0, fi - 400000)
    one = pd.DataFrame([r])
    cut = tuple(a[s:fi] for a in A); more = tuple(a[s:fi + 5000] for a in A)
    f1 = build(cut, session_table(cut[0]), one).iloc[0]; f2 = build(more, session_table(more[0]), one).iloc[0]
    for c in f1.index:
        x, y = f1[c], f2[c]
        if not ((pd.isna(x) and pd.isna(y)) or np.isclose(x, y)):
            bad += 1; print("LEAK", r["fill_dt"], c, x, y)
print(f"MTF prefix test: 40 trades x {len(f1)} features, mismatches {bad}")
assert bad == 0
