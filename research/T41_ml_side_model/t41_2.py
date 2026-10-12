"""T41.2 — the Phase-1 pipeline (phase1.py, unchanged) with the multi-timeframe indicator panel and
raw return windows (build_mtf.py), per prereg_t41_2.md. Same CV, null, selection and verdict code;
only the grid and the feature sets differ (21 configurations again).

Usage: .venv/bin/python research/T41_ml_side_model/t41_2.py --tag real --perms 200
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
import sys
from pathlib import Path
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import phase1                                                   # noqa: E402
from build_dataset import GROUP_A, GROUP_B, GROUP_D             # noqa: E402
from build_mtf import MTF_COLS, WIN_COLS                        # noqa: E402

BASE = ["side", "mkt_asia", "mkt_london", "mkt_ny", "min_into_win", "dow", "R_v"]
FSETS = {"I": BASE + MTF_COLS, "W": BASE + WIN_COLS, "IWP": GROUP_A + GROUP_B + GROUP_D + MTF_COLS + WIN_COLS}
HGB = [dict(max_depth=2, learning_rate=0.03, min_samples_leaf=50),
       dict(max_depth=3, learning_rate=0.03, min_samples_leaf=50),
       dict(max_depth=2, learning_rate=0.05, min_samples_leaf=100),
       dict(max_depth=3, learning_rate=0.05, min_samples_leaf=100)]


def configs():
    out = []
    for fs, cols in FSETS.items():
        out += [(f"L1_{fs}_C{c}", "L1", cols, {"C": c}) for c in (0.01, 0.03, 0.1)]
        out += [(f"HGB_{fs}_g{j}", "HGB", cols, g) for j, g in enumerate(HGB)]
    return out


def make_model(kind, params, seed):
    if kind == "L1":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                             LogisticRegression(penalty="l1", solver="liblinear", C=params["C"], max_iter=5000))
    return HistGradientBoostingClassifier(max_iter=200, l2_regularization=1.0, early_stopping=True,
                                          validation_fraction=0.15, n_iter_no_change=20, max_features=0.3,
                                          random_state=seed, **params)


if __name__ == "__main__":
    tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else "real"
    ds = pd.read_parquet(HERE / "features" / f"dataset_{tag}.parquet")
    mt = pd.read_parquet(HERE / "features" / f"mtf_{tag}.parquet")
    assert (ds[["cell", "side_str"]].values == mt[["cell", "side_str"]].values).all()
    assert (pd.to_datetime(ds["fill_dt"]) == pd.to_datetime(mt["fill_dt"])).all()
    pd.concat([ds, mt.drop(columns=["cell", "fill_dt", "side_str"])], axis=1).to_parquet(
        HERE / "features" / f"dataset_{tag}_t412.parquet", index=False)
    phase1.configs = configs
    phase1.make_model = make_model
    sys.argv = [a if a != tag else f"{tag}_t412" for a in sys.argv]
    phase1.main()
