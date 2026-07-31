"""Phase 0 signal-existence scan: cross-ticker features vs strategy outcomes.

Bar (pre-registered, mirrors H1's discipline):
  * Session-level Spearman(feature, session net_R): SAME SIGN in train AND test
    with |rho| >= 0.15 in both — chance rate across ~137 features is ~1-2
    survivors, so survivors additionally need FAMILY COHERENCE (sibling tickers /
    horizons agree) and an economic story to graduate to an in-engine test.
  * Trade-level win-rate spread (top vs bottom tercile, terciles fit on TRAIN
    only) reported alongside — but the effective N is ~sessions, not trades.
  * Redundancy: |corr with session mean vol24| > 0.5 => it's a vol proxy (H2
    died that way), flagged.

Usage:
  python research/corr_tickers/phase0_scan.py --ds <scratch>/corr_ds [--split 2026-02-01]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

META = {"net_R", "n_trades", "wins", "mean_rr", "mean_vol24", "wr"}


def scan(ds_dir: Path, split: str):
    ses = pd.read_csv(ds_dir / "sessions.csv", parse_dates=["session_date"])
    tr = pd.read_csv(ds_dir / "trades_tagged.csv", parse_dates=["fill_ts_et", "session_date"])
    split_ts = pd.Timestamp(split)

    ses_tr = ses[ses.session_date < split_ts]
    ses_te = ses[ses.session_date >= split_ts]
    trd_tr = tr[tr.session_date < split_ts]
    trd_te = tr[tr.session_date >= split_ts]
    print(f"sessions: train {len(ses_tr)} / test {len(ses_te)}   "
          f"trades: train {len(trd_tr)} / test {len(trd_te)}")
    print(f"baseline session net_R: train mean {ses_tr.net_R.mean():+.2f} "
          f"test {ses_te.net_R.mean():+.2f} | trade WR train "
          f"{trd_tr.win.mean():.3f} test {trd_te.win.mean():.3f}\n")

    feats = [c for c in ses.columns if c not in META and c != "session_date"
             and ses[c].dtype != object]

    rows = []
    for c in feats:
        r_tr = spearmanr(ses_tr[c], ses_tr.net_R, nan_policy="omit")
        r_te = spearmanr(ses_te[c], ses_te.net_R, nan_policy="omit")
        n_tr = ses_tr[c].notna().sum()
        n_te = ses_te[c].notna().sum()
        if n_tr < 40 or n_te < 30:
            continue

        # trade-level tercile WR spread, tercile edges from TRAIN only
        q = trd_tr[c].quantile([1 / 3, 2 / 3]).values
        def spread(d):
            lo = d[d[c] <= q[0]].win
            hi = d[d[c] > q[1]].win
            if len(lo) < 50 or len(hi) < 50:
                return np.nan
            return hi.mean() - lo.mean()
        vol_red = ses[[c, "mean_vol24"]].corr(method="spearman").iloc[0, 1]

        rows.append(dict(
            feature=c, rho_tr=r_tr.statistic, rho_te=r_te.statistic,
            n_tr=n_tr, n_te=n_te,
            wr_spread_tr=spread(trd_tr), wr_spread_te=spread(trd_te),
            vol24_corr=vol_red,
        ))

    df = pd.DataFrame(rows)
    df["same_sign"] = np.sign(df.rho_tr) == np.sign(df.rho_te)
    df["min_abs_rho"] = np.minimum(df.rho_tr.abs(), df.rho_te.abs())
    df["pass_bar"] = df.same_sign & (df.min_abs_rho >= 0.15)
    df = df.sort_values("min_abs_rho", ascending=False)

    pd.set_option("display.width", 200)
    fmt = df.copy()
    for c in ("rho_tr", "rho_te", "wr_spread_tr", "wr_spread_te", "vol24_corr", "min_abs_rho"):
        fmt[c] = fmt[c].map(lambda v: f"{v:+.3f}" if pd.notna(v) else "  -  ")

    print("=== TOP 25 by min(|rho_train|,|rho_test|), session net_R ===")
    print(fmt.head(25).to_string(index=False))

    n_pass = int(df.pass_bar.sum())
    print(f"\nfeatures scanned: {len(df)}   passing both-halves |rho|>=0.15 same-sign: {n_pass}")
    if n_pass:
        print("\n=== PASSING ===")
        print(fmt[df.pass_bar.values].to_string(index=False))

    df.to_csv(ds_dir / "phase0_scan.csv", index=False)
    print(f"\nfull table -> {ds_dir}/phase0_scan.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True)
    ap.add_argument("--split", default="2026-02-01")
    a = ap.parse_args()
    scan(Path(a.ds), a.split)
