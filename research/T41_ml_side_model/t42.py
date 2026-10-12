"""T42: HMM market-regime features, and a competing-outcome (speed) model, on S6 triggers. IS only.

Runs per prereg_t42.md. There are two rows. Each row gets its own selection, null and verdict,
through the unchanged phase1.main.

  hmm   Filtered (causal, forward-only) Gaussian-HMM state posteriors.
        Two observation sets: 5-minute candles and daily CME sessions. K in {2, 3, 4}.
        Fitted on bars 2020-01-01 -> 2023-06-01 only. No labels are used in the fit.
  surv  4-class multinomial logistic (win/loss x fast/slow, split at the training-fold median
        bars_held per outcome) -> P(win) = P(win fast) + P(win slow). Inputs: M1's 9, or Group A.

Usage: .venv/bin/python research/T41_ml_side_model/t42.py --tag real|synth1 --row build|hmm|surv|states [--perms 200]
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import talib
from hmmlearn.hmm import GaussianHMM
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")

SPLIT_DT = pd.Timestamp("2023-06-01")
KS = (2, 3, 4)
TFS = ("5m", "D")
CTRL = ["side", "mkt_asia", "mkt_ny"]


def hmm_cols(tf, k):
    p = f"h{tf}k{k}"
    return [f"{p}_p{s}" for s in range(k)] + [f"{p}_drift_s", f"{p}_vol"]


# ---------------------------------------------------------------- observations + fit
def obs_5m(c, h, l):
    rng = h - l + 0.25
    ref = pd.Series(rng).rolling(288, min_periods=288).mean().values          # causal: includes candle t
    r = np.diff(c, prepend=np.nan)
    absd = pd.Series(np.abs(r)).rolling(12, min_periods=12).sum().values
    num = c - np.concatenate([np.full(12, np.nan), c[:-12]])
    er = np.where(absd > 0, num / np.where(absd > 0, absd, 1), np.where(np.isnan(absd), np.nan, 0.0))   # 12 flat candles -> 0
    X = np.c_[r / ref, np.log(rng / ref), er]
    return np.clip(X, -10, 10)


def obs_daily(c, h, l):
    atr = talib.ATR(h, l, c, 20)
    X = np.c_[np.diff(c, prepend=np.nan) / atr, np.log((h - l) / atr), (c - l) / np.maximum(h - l, 0.25) - 0.5]
    return np.clip(X, -10, 10)


def fit_hmm(X, k):
    best = None
    for s in range(3):
        m = GaussianHMM(n_components=k, covariance_type="full", n_iter=300, tol=1e-4, random_state=s).fit(X)
        sc = m.score(X)
        if best is None or sc > best[0]:
            best = (sc, m)
    m = best[1]
    order = np.argsort(m.means_[:, 1])                                     # state 0 = quietest
    m2 = GaussianHMM(n_components=k, covariance_type="full")
    m2.startprob_ = m.startprob_[order]; m2.transmat_ = m.transmat_[order][:, order]
    m2.means_ = m.means_[order]; m2.covars_ = m.covars_[order]
    return m2, float(best[0])


def filtered(m, X):
    """Forward-only posterior P(state_t | x_1..x_t). Value t never reads x_{t+1..}."""
    logB = m._compute_log_likelihood(X)
    B = np.exp(logB - logB.max(axis=1, keepdims=True))
    A = m.transmat_
    out = np.empty_like(B)
    a = m.startprob_ * B[0]; out[0] = a / a.sum()
    for t in range(1, len(B)):
        a = (out[t - 1] @ A) * B[t]
        s = a.sum()
        out[t] = a / s if s > 0 else np.full(len(a), 1.0 / len(a))
    return out


# ---------------------------------------------------------------- build features
def build(tag):
    from scripts.bar_window import load_window, SOURCES
    from build_dataset import to_arrays, synthetic_bars, session_table, EPOCH
    from build_mtf import candles
    ds = pd.read_parquet(HERE / "features" / f"dataset_{tag}.parquet")
    bars, _ = load_window(EPOCH, SPLIT_DT.to_pydatetime(), SOURCES)      # in-sample bars only
    assert bars[-1].dt < SPLIT_DT.to_pydatetime()
    if tag.startswith("synth"):
        bars = synthetic_bars(bars, int(tag[5:]))
    T, O, H, L, C, V = to_arrays(bars); sess = session_table(T)
    isrow = (ds["half"] == "IS").values
    dec = ((pd.to_datetime(ds["dec_dt"]) - pd.Timestamp(EPOCH)).dt.total_seconds() // 60).astype(np.int64).values
    side = ds["side"].values.astype(float)
    feats = {}; meta = {}
    for tf in TFS:
        if tf == "5m":
            end, o, h, l, c, v = candles(T, O, H, L, C, V, 5, sess)
            X = obs_5m(c, h, l)
            j = np.searchsorted(end, dec + 1, side="right") - 1
        else:
            end, o, h, l, c, v = candles(T, O, H, L, C, V, "D", sess)
            X = obs_daily(c, h, l)
            j = np.searchsorted(sess[0], (dec + 6 * 60) // 1440, side="left") - 1
        good = np.isfinite(X).all(axis=1)
        first = int(np.argmax(good)); assert good[first:].all(), f"{tf}: NaN inside the series"
        Xg = X[first:]
        for k in KS:
            m, ll = fit_hmm(Xg, k)
            post = filtered(m, Xg)
            # prefix check: the posterior at t from x_1..x_t only equals the full-run value
            for t in np.linspace(50, len(Xg) - 1, 5).astype(int):
                assert np.allclose(filtered(m, Xg[:t + 1])[-1], post[t], atol=1e-9), "filter not causal"
            P = np.full((len(X), k), np.nan); P[first:] = post
            jj = np.where((j >= first) & isrow, j, -1)
            ok = jj >= 0
            pr = np.where(ok[:, None], P[np.clip(jj, 0, None)], np.nan)
            cols = hmm_cols(tf, k)
            for s in range(k):
                feats[cols[s]] = pr[:, s]
            feats[cols[k]] = pr @ m.means_[:, 0] * side
            feats[cols[k + 1]] = pr @ m.means_[:, 1]
            meta[f"{tf}_k{k}"] = {"loglik": round(ll, 1), "n_obs": len(Xg),
                                  "means": np.round(m.means_, 3).tolist(),
                                  "stay_prob": np.round(np.diag(m.transmat_), 3).tolist(),
                                  "occupancy": np.round(post.mean(axis=0), 3).tolist()}
            print(tf, k, meta[f"{tf}_k{k}"], flush=True)
    f = pd.DataFrame(feats, index=ds.index)
    miss = f[isrow].isna().mean().max()
    print(f"{tag}: IS rows {isrow.sum()}, max NaN share {miss:.3f}")
    out = pd.concat([ds, f], axis=1)
    out.to_parquet(HERE / "features" / f"dataset_{tag}_t42.parquet", index=False)
    (HERE / "features" / f"hmm_meta_{tag}.json").write_text(json.dumps(meta, indent=1))


# ---------------------------------------------------------------- models / configs
class SpeedLR(ClassifierMixin, BaseEstimator):
    """Last input column = bars_held, used ONLY to form the training classes; never read at predict."""
    def __init__(self, C=1.0):
        self.C = C

    def fit(self, X, y):
        Xf, d = X[:, :-1], X[:, -1]
        y = np.asarray(y).astype(int)
        slow = np.zeros(len(y), int)
        for c in (0, 1):
            m = y == c
            slow[m] = d[m] > np.median(d[m])
        self.m_ = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                LogisticRegression(C=self.C, max_iter=3000)).fit(Xf, 2 * y + slow)
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        P = self.m_.predict_proba(X[:, :-1])
        pw = P[:, self.m_.classes_ >= 2].sum(axis=1)
        return np.c_[1 - pw, pw]


def make_model(kind, params, seed):
    assert kind == "SURV"
    return SpeedLR(C=params["C"])


def configs_hmm():
    out = [(f"HMM_{tf}_k{k}", "M1", CTRL + hmm_cols(tf, k), {"C": 1.0}) for tf in TFS for k in KS]
    out.append(("HMM_all", "M1", CTRL + [c for tf in TFS for k in KS for c in hmm_cols(tf, k)], {"C": 0.1}))
    return out


def configs_surv():
    import phase1
    from build_dataset import GROUP_A
    assert "bars_held" not in GROUP_A and "bars_held" not in phase1.M1_FEATS
    return [("SURV_M1", "SURV", phase1.M1_FEATS + ["bars_held"], {"C": 1.0}),
            ("SURV_A", "SURV", GROUP_A + ["bars_held"], {"C": 0.1})]


# ---------------------------------------------------------------- descriptive state table + CV phantom gate
def states(tag):
    from cv import purged_kfold
    df = pd.read_parquet(HERE / "features" / f"dataset_{tag}_t42.parquet")
    df = df[(df["half"] == "IS") & df["y"].notna()].sort_values(["cell", "fill_dt"]).reset_index(drop=True)
    y = df["y"].values.astype(int)
    nights = pd.to_datetime(df["session_day"]).map(pd.Timestamp.toordinal).values
    res = {}
    for tf in TFS:
        for k in KS:
            cols = hmm_cols(tf, k)[:k]
            ok = df[cols].notna().all(axis=1).values
            st = np.where(ok, np.nanargmax(df[cols].fillna(-1).values, axis=1), -1)
            tab = {}
            for mk in ("ASIA", "LONDON", "NEWYORK"):
                mm = (df["market"] == mk).values if mk != "NEWYORK" else (df["cell"] == "NY").values
                if mk != "NEWYORK":
                    mm = mm & (df["cell"] == "S6").values
                tab[mk] = {int(s): {"n": int((mm & (st == s)).sum()),
                                    "wr": round(float(y[mm & (st == s)].mean()), 3) if (mm & (st == s)).any() else None}
                           for s in range(k)}
            # purged-CV phantom rule: phantom a (cell, market, state) whose TRAINING WR < 0.50 with n >= 30
            g = (df["cell"] + "_" + df["market"] + "_" + pd.Series(st).astype(str)).values
            ph = np.zeros(len(y), bool)
            for tr, te in purged_kfold(nights, seed=0):
                s_tr = pd.DataFrame({"g": g[tr], "y": y[tr]}).groupby("g")["y"].agg(["mean", "size"])
                bad = set(s_tr.index[(s_tr["mean"] < 0.5) & (s_tr["size"] >= 30)])
                ph[te] = np.isin(g[te], list(bad))
            gate = {}
            for mk, mm in (("ASIA", (df["cell"] == "S6").values & (df["market"] == "ASIA").values),
                           ("LONDON", (df["cell"] == "S6").values & (df["market"] == "LONDON").values),
                           ("NEWYORK", (df["cell"] == "NY").values)):
                r = 2 * y - 1                                                  # 1:1 bracket, in R
                gate[mk] = {"n": int(mm.sum()), "n_phantom": int((mm & ph).sum()),
                            "R_all": int(r[mm].sum()), "R_kept": int(r[mm & ~ph].sum()),
                            "wr_phantomed": round(float(y[mm & ph].mean()), 3) if (mm & ph).any() else None}
            res[f"{tf}_k{k}"] = {"wr_by_state": tab, "cv_phantom_gate": gate}
            print(tf, k, json.dumps(gate), flush=True)
    (HERE / f"results_t42_states_{tag}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="real")
    ap.add_argument("--row", required=True, choices=["build", "hmm", "surv", "states"])
    ap.add_argument("--perms", default="200")
    ap.add_argument("--jobs", default="8")
    a = ap.parse_args()
    if a.row == "build":
        build(a.tag)
    elif a.row == "states":
        states(a.tag)
    else:
        import phase1
        src = HERE / "features" / f"dataset_{a.tag}_t42.parquet"
        dst = HERE / "features" / f"dataset_{a.tag}_t42{a.row}.parquet"
        dst.write_bytes(src.read_bytes())
        phase1.configs = configs_hmm if a.row == "hmm" else configs_surv
        sys.argv = ["phase1", "--tag", f"{a.tag}_t42{a.row}", "--perms", a.perms, "--jobs", a.jobs]
        phase1.main()
