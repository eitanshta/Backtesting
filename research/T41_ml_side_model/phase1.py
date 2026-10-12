"""T41 Phase 1 — signal existence on IN-SAMPLE data only (< 2023-06-01), per prereg_phase1.md.

Reads features/dataset_<tag>.parquet, keeps half == "IS" and resolved rows (y in {0,1}), and NEVER
touches a holdout row (asserted). Pools Tier A (S6: Asia + London) and Tier A-NY for training;
evaluates per market (Asia, London, NY) and pooled Tier A.

Grid (21 configurations, fixed): M1 L2-logistic on 9 named features x C in {0.01, 0.1, 1};
M2 HistGradientBoosting 6 configs x feature sets {A, A+B, A+B+D}. M0 = market x side base rates.
CV: purged K=5 by night, 20 chunks, embargo 5 sessions, seeds {0,1,2} (OOF probabilities averaged).
Null: circular shift of labels within each (cell, market, side) stream in time order (keeps every
stream's base rate and the label autocorrelation, breaks the feature-label link), the WHOLE
selection procedure re-run per draw on seed 0; statistic = the selected config's Tier-A AUC.

Usage: .venv/bin/python research/T41_ml_side_model/phase1.py --tag real --perms 200
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")

import argparse
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cv import purged_kfold, walk_forward_years                        # noqa: E402
from build_dataset import GROUP_A, GROUP_B, GROUP_D                     # noqa: E402

warnings.filterwarnings("ignore")
SPLIT = pd.Timestamp("2023-06-01")
M1_FEATS = ["depth20_v", "setup_wick", "setup_vol_rel", "R_v", "prior_pos_s", "sma20_dist_d",
            "vix9d_s", "side", "mkt_asia"]
FSETS = {"A": GROUP_A, "AB": GROUP_A + GROUP_B, "ABD": GROUP_A + GROUP_B + GROUP_D}
M2_GRID = [dict(max_depth=2, learning_rate=0.03, min_samples_leaf=50),
           dict(max_depth=2, learning_rate=0.05, min_samples_leaf=50),
           dict(max_depth=3, learning_rate=0.03, min_samples_leaf=50),
           dict(max_depth=3, learning_rate=0.05, min_samples_leaf=50),
           dict(max_depth=2, learning_rate=0.03, min_samples_leaf=100),
           dict(max_depth=3, learning_rate=0.03, min_samples_leaf=100)]


def configs():
    out = [(f"M1_C{c}", "M1", M1_FEATS, {"C": c}) for c in (0.01, 0.1, 1.0)]
    for fs, cols in FSETS.items():
        for j, g in enumerate(M2_GRID):
            out.append((f"M2_{fs}_g{j}", "M2", cols, g))
    return out


def make_model(kind, params, seed):
    if kind in ("L1", "HGB"):       # T41.2 kinds (t41_2.py); M1 / M2 below are unchanged
        import t41_2
        return t41_2.make_model(kind, params, seed)
    if kind == "SURV":              # T42 speed model (t42.py)
        import t42
        return t42.make_model(kind, params, seed)
    if kind == "M1":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                             LogisticRegression(C=params["C"], max_iter=2000))
    return HistGradientBoostingClassifier(max_iter=200, l2_regularization=1.0, early_stopping=True,
                                          validation_fraction=0.15, n_iter_no_change=20,
                                          random_state=seed, **params)


def oof(X, y, nights, kind, params, seed):
    p = np.full(len(y), np.nan)
    for tr, te in purged_kfold(nights, seed=seed):
        m = make_model(kind, params, seed).fit(X[tr], y[tr])
        p[te] = m.predict_proba(X[te])[:, 1]
    return p


def m0_oof(df, y, nights, seed):
    """Market x side base rates, fitted on the training folds."""
    g = (df["market"] + "_" + df["side_str"]).values
    p = np.full(len(y), np.nan); base = np.full(len(y), np.nan)
    for tr, te in purged_kfold(nights, seed=seed):
        rates = pd.Series(y[tr]).groupby(g[tr]).mean()
        p[te] = pd.Series(g[te]).map(rates).fillna(y[tr].mean()).values
        base[te] = y[tr].mean()
    return p, base


def auc(y, p, mask=None):
    if mask is not None:
        y, p = y[mask], p[mask]
    return float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan")


def shifted_labels(df, y, seed):
    rng = np.random.default_rng(seed)
    y2 = y.copy()
    for _, idx in df.groupby(["cell", "market", "side_str"]).indices.items():
        idx = np.sort(idx)          # df is time-ordered within cell
        n = len(idx)
        k = int(rng.integers(min(50, n // 4), n - min(50, n // 4)))
        y2[idx] = np.roll(y[idx], k)
    return y2


def selection_stat(df, X_by_cfg, y, nights, cfgs, masks):
    """Seed-0 OOF for every config; return (best name, its Tier-A AUC, per-market AUCs of it, all)."""
    res = {}
    for name, kind, cols, params in cfgs:
        p = oof(X_by_cfg[name], y, nights, kind, params, 0)
        res[name] = {k: auc(y, p, m) for k, m in masks.items()}
    best = max(res, key=lambda n: res[n]["TierA"])
    return best, res[best], res


def calib_slope(y, p):
    lp = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    m = LogisticRegression(C=1e6, max_iter=2000).fit(lp.reshape(-1, 1), y)
    return float(m.coef_[0, 0]), float(m.intercept_[0])


def clustered_mda(X, y, nights, kind, params, cols, mask_eval, reps=5):
    """Cluster features on |Spearman| (distance 1-|rho|, average linkage, cut 0.5); permute one
    cluster at a time inside each test fold; importance = drop in eval-set OOF AUC (seed 0)."""
    Xd = pd.DataFrame(X, columns=cols)
    rho = Xd.rank().corr().fillna(0).abs().values.copy()
    np.fill_diagonal(rho, 1.0)
    dist = squareform(1 - rho, checks=False)
    cl = fcluster(linkage(dist, "average"), 0.5, "distance")
    groups = {c: [cols[i] for i in np.flatnonzero(cl == c)] for c in np.unique(cl)}
    rng = np.random.default_rng(0)
    base_p = np.full(len(y), np.nan); perm_p = {c: np.zeros(len(y)) for c in groups}
    for tr, te in purged_kfold(nights, seed=0):
        m = make_model(kind, params, 0).fit(X[tr], y[tr])
        base_p[te] = m.predict_proba(X[te])[:, 1]
        for c, fs in groups.items():
            ix = [cols.index(f) for f in fs]
            acc = np.zeros(len(te))
            for _ in range(reps):
                Xt = X[te].copy()
                pi = rng.permutation(len(te))
                Xt[:, ix] = Xt[pi][:, ix]
                acc += m.predict_proba(Xt)[:, 1]
            perm_p[c][te] = acc / reps
    a0 = auc(y, base_p, mask_eval)
    imp = sorted(((a0 - auc(y, perm_p[c], mask_eval), groups[c]) for c in groups), reverse=True)
    return a0, [{"auc_drop": round(d, 4), "features": fs} for d, fs in imp]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="real")
    ap.add_argument("--perms", type=int, default=200)
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    df = pd.read_parquet(HERE / "features" / f"dataset_{a.tag}.parquet")
    df = df[(df["half"] == "IS") & df["y"].notna()].copy()
    assert (pd.to_datetime(df["fill_dt"]) < SPLIT).all(), "holdout row in Phase 1 data"
    df = df.sort_values(["cell", "fill_dt"]).reset_index(drop=True)
    df["vix9d_s"] = df["vix9d_vix"] * df["side"]          # signed: the T37 hint is side-specific
    y = df["y"].values.astype(int)
    nights = pd.to_datetime(df["session_day"]).map(pd.Timestamp.toordinal).values
    masks = {"TierA": (df["cell"] == "S6").values,
             "Asia": ((df["cell"] == "S6") & (df["market"] == "ASIA")).values,
             "London": ((df["cell"] == "S6") & (df["market"] == "LONDON")).values,
             "NY": (df["cell"] == "NY").values}
    cfgs = configs()
    X_by_cfg = {n: df[cols].astype(float).values for n, _, cols, _ in cfgs}
    out = {"tag": a.tag, "built": datetime.now().isoformat(timespec="seconds"), "n_configs": len(cfgs),
           "n_rows": {k: int(m.sum()) for k, m in masks.items()},
           "win_rate": {k: round(float(y[m].mean()), 4) for k, m in masks.items()}}
    print(json.dumps(out), flush=True)

    # M0
    p0 = np.mean([m0_oof(df, y, nights, s)[0] for s in range(3)], axis=0)
    base = np.mean([m0_oof(df, y, nights, s)[1] for s in range(3)], axis=0)
    out["M0_auc"] = {k: round(auc(y, p0, m), 4) for k, m in masks.items()}

    # every config, 3 seeds averaged
    table = {}
    oofs = {}
    for name, kind, cols, params in cfgs:
        ps = [oof(X_by_cfg[name], y, nights, kind, params, s) for s in range(3)]
        p = np.mean(ps, axis=0); oofs[name] = p
        table[name] = {k: round(auc(y, p, m), 4) for k, m in masks.items()}
        table[name]["seed0_TierA"] = round(auc(y, ps[0], masks["TierA"]), 4)
        print(name, table[name], flush=True)
    out["configs"] = table
    best = max(table, key=lambda n: table[n]["seed0_TierA"])      # selection = the null's statistic
    kind, cols, params = next((k, c, p) for n, k, c, p in cfgs if n == best)
    p = oofs[best]
    out["selected"] = best
    out["selected_auc"] = table[best]

    # calibration, Brier skill, decile lift by year, coverage rows (selected config, 3-seed OOF)
    cal = {}
    for k, m in masks.items():
        sl, ic = calib_slope(y[m], p[m])
        bss = 1 - brier_score_loss(y[m], p[m]) / brier_score_loss(y[m], base[m])
        bss0 = 1 - brier_score_loss(y[m], p0[m]) / brier_score_loss(y[m], base[m])
        cal[k] = {"slope": round(sl, 3), "intercept": round(ic, 3), "BSS": round(float(bss), 4),
                  "BSS_M0": round(float(bss0), 4)}
    out["calibration"] = cal
    years = pd.to_datetime(df["fill_dt"]).dt.year.values
    lo, hi = np.quantile(p[masks["TierA"]], [0.1, 0.9])
    lift = {}
    for k, m in masks.items():
        lift[k] = {}
        for yr in sorted(set(years[m])):
            mm = m & (years == yr)
            top, bot = mm & (p >= hi), mm & (p <= lo)
            lift[k][int(yr)] = {"top_wr": round(float(y[top].mean()), 3) if top.any() else None,
                                "bot_wr": round(float(y[bot].mean()), 3) if bot.any() else None,
                                "n_top": int(top.sum()), "n_bot": int(bot.sum())}
    out["decile_lift_by_year"] = lift
    cov = {}
    for k, m in masks.items():
        q = np.quantile(p[m], [0.1, 0.2])
        cov[k] = {f"bottom{int(f*100)}": {"n": int((m & (p <= t)).sum()),
                                          "wr_flagged": round(float(y[m & (p <= t)].mean()), 3),
                                          "wr_rest": round(float(y[m & (p > t)].mean()), 3)}
                  for f, t in zip((0.1, 0.2), q)}
    out["coverage"] = cov

    # anchored walk-forward inside IS (selected config)
    wf = {}
    for tr, te, yr in walk_forward_years(years):
        mdl = make_model(kind, params, 0).fit(X_by_cfg[best][tr], y[tr])
        pp = mdl.predict_proba(X_by_cfg[best][te])[:, 1]
        wf[int(yr)] = {k: round(auc(y[te], pp, m[te]), 4) for k, m in masks.items() if m[te].sum() > 20}
    out["walk_forward"] = wf

    # clustered MDA (diagnosis only — not a finding unless the gate passes)
    a0, imp = clustered_mda(X_by_cfg[best], y, nights, kind, params, list(cols), masks["TierA"])
    out["clustered_mda"] = {"seed0_TierA_auc": round(a0, 4), "top": imp[:12]}

    # null: whole selection re-run on circularly shifted labels
    real_stat = {k: table[best][k] for k in masks}
    real_stat["TierA_sel"] = table[best]["seed0_TierA"]

    def one(i):
        y2 = shifted_labels(df, y, 1000 + i)
        b, st, _ = selection_stat(df, X_by_cfg, y2, nights, cfgs, masks)
        return st
    if a.perms:
        null = Parallel(n_jobs=a.jobs, verbose=0)(delayed(one)(i) for i in range(a.perms))
        nt = np.array([s["TierA"] for s in null])
        out["null"] = {"draws": a.perms, "TierA_sel_mean": round(float(nt.mean()), 4),
                       "TierA_sel_p95": round(float(np.quantile(nt, 0.95)), 4),
                       "p_TierA": round(float((1 + (nt >= real_stat["TierA_sel"]).sum()) / (1 + len(nt))), 4)}
        for k in ("Asia", "London", "NY"):
            nk = np.array([s[k] for s in null])
            out["null"][f"p_{k}"] = round(float((1 + (nk >= real_stat[k]).sum()) / (1 + len(nk))), 4)
            out["null"][f"{k}_mean"] = round(float(np.nanmean(nk)), 4)

    # gate (prereg_phase1.md §Verdict)
    A = out["selected_auc"]["TierA"]; pA = out.get("null", {}).get("p_TierA", 1.0)
    slope, bss = cal["TierA"]["slope"], cal["TierA"]["BSS"]
    if A < 0.53 or pA > 0.10:
        verdict = "K1 — no signal: stop model work on Groups A+B+D at this n"
    elif slope < 0.5 or bss <= 0:
        verdict = "K2 — ranking not usable for a policy (calibration / Brier)"
    elif A >= 0.55 and pA <= 0.05 and 0.7 <= slope <= 1.3:
        verdict = "GO — Phase 1 passed; Phase 2 (one holdout look) warranted"
    else:
        verdict = "GREY — not killed, not passed; no Phase 2 without the user's decision"
    out["verdict"] = verdict
    alive = {}
    for k in ("Asia", "London", "NY"):
        pk = out.get("null", {}).get(f"p_{k}", 1.0)
        alive[k] = bool(table[best][k] >= 0.55 and pk <= 0.05)
    out["market_alive"] = alive
    (HERE / f"results_phase1_{a.tag}.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: out[k] for k in ("selected", "selected_auc", "M0_auc", "calibration", "null",
                                          "verdict", "market_alive", "walk_forward") if k in out}, indent=1))


if __name__ == "__main__":
    main()
