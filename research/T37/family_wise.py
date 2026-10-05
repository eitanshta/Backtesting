"""T37 family-wise Romano-Wolf over every PRIMARY cell (19), stationary bootstrap over calendar weeks.

Per cell: a per-trade gain series d_i = net_on_i - net_off_i (ON-only trades count net_on, OFF-only count -net_off),
stamped at the OFF fill time (or the ON fill time for substitutes). Aggregated per calendar week over the common
2020-01-01 .. 2026-10-01 axis so that every cell is resampled on the SAME weeks (keeps cross-cell dependence).
Stationary bootstrap (Politis-Romano), mean block 4 weeks (~12-20 trades/market), 5000 draws, seed 1, on the
CENTRED weekly series (H0: expected gain 0). Studentised t = G / sd_boot(G). Stepdown max-t adjusted p.
Families: pooled gain, IS gain (fill < 2023-06-01), HO gain. Pass rule used in the synthesis: pooled adjusted
p <= .10 AND IS single p <= .10, plus the owner's stage-1 / stage-2 verdict.
"""
import json, sys
import numpy as np, pandas as pd

ROOT = "/Users/eitanshtainkort/Documents/Backtesting/research/T37/"
IS_END = pd.Timestamp("2023-06-01")
B = 5000
SEED = 1
MEAN_BLOCK = 4  # weeks

def diff_generic(path, on="net_on", off="net_off", dt="fill_dt", market=None, **kw):
    d = pd.read_csv(path)
    if market is not None:
        d = d[d.market == market]
    out = pd.DataFrame({"dt": pd.to_datetime(d[dt]),
                        "d": d[on].fillna(0).astype(float) - d[off].fillna(0).astype(float)})
    return out

def diff_e_skip():
    off = pd.read_csv(ROOT + "E_yen/runs/OFF_asia.csv")
    on = pd.read_csv(ROOT + "E_yen/runs/P_skip.csv")
    m = off[["fill_dt", "side", "net_rr"]].merge(on[["fill_dt", "side", "net_rr"]], on=["fill_dt", "side"],
                                                how="outer", suffixes=("_off", "_on"))
    return pd.DataFrame({"dt": pd.to_datetime(m.fill_dt),
                         "d": m.net_rr_on.fillna(0) - m.net_rr_off.fillna(0)})

CELLS = [
    # key, test, market, arm, loader
    ("A.skip-2.0-asia",      "A_stopcap", "ASIA",    "skip",    lambda: diff_generic(ROOT+"A_stopcap/per_trade/SK_k200_asia.csv")),
    ("A.phantom-2.0-asia",   "A_stopcap", "ASIA",    "phantom", lambda: diff_generic(ROOT+"A_stopcap/per_trade/PH_k200_asia.csv")),
    ("A.skip-2.0-london",    "A_stopcap", "LONDON",  "skip",    lambda: diff_generic(ROOT+"A_stopcap/per_trade/SK_k200_london.csv")),
    ("A.phantom-2.0-london", "A_stopcap", "LONDON",  "phantom", lambda: diff_generic(ROOT+"A_stopcap/per_trade/PH_k200_london.csv")),
    ("A.skip-2.0-ny",        "A_stopcap", "NEWYORK", "skip",    lambda: diff_generic(ROOT+"A_stopcap/per_trade/SK_k200_ny.csv")),
    ("A.phantom-2.0-ny",     "A_stopcap", "NEWYORK", "phantom", lambda: diff_generic(ROOT+"A_stopcap/per_trade/PH_k200_ny.csv")),
    ("B.phantom-r9_100-asia","B_vix",     "ASIA",    "phantom", lambda: diff_generic(ROOT+"B_vix/pertrade/PH_r9_100_asia.csv")),
    ("B.skip-r9_100-asia",   "B_vix",     "ASIA",    "skip",    lambda: diff_generic(ROOT+"B_vix/pertrade/SK_r9_100_asia.csv")),
    ("C.C3P-asia-long-tilt", "C_tilts",   "ASIA",    "size",    lambda: diff_generic(ROOT+"C_tilts/pertrade/C3P.csv", on="net_on_norm")),
    ("C.C4P-london-drift-tilt","C_tilts", "LONDON",  "size",    lambda: diff_generic(ROOT+"C_tilts/pertrade/C4P.csv", on="net_on_norm")),
    ("D.A-pooled-phantom-asia","D_events","ASIA",    "phantom", lambda: diff_generic(ROOT+"D_events/out/pertrade_Aph_asia.csv")),
    ("D.A-pooled-skip-asia",  "D_events", "ASIA",    "skip",    lambda: diff_generic(ROOT+"D_events/out/pertrade_Ask_asia.csv")),
    ("D.B-earnfade-phantom-asia","D_events","ASIA",  "phantom", lambda: diff_generic(ROOT+"D_events/out/pertrade_Bph_asia.csv")),
    ("D.A-pooled-phantom-london","D_events","LONDON","phantom", lambda: diff_generic(ROOT+"D_events/out/pertrade_Aph_london.csv")),
    ("D.A-pooled-skip-london","D_events", "LONDON",  "skip",    lambda: diff_generic(ROOT+"D_events/out/pertrade_Ask_london.csv")),
    ("E.phantom-yen-boj-asia","E_yen",    "ASIA",    "phantom", lambda: diff_generic(ROOT+"E_yen/per_trade_base_flags.csv", on="net_on_P_phantom", market="ASIA")),
    ("E.skip-yen-boj-asia",   "E_yen",    "ASIA",    "skip",    diff_e_skip),
    ("F.F1-runner-0000-asia", "F_runner", "ASIA",    "exit",    lambda: diff_generic(ROOT+"F_runner/pertrade_F1_asia.csv")),
    ("F.F2-runner-0930-asia", "F_runner", "ASIA",    "exit",    lambda: diff_generic(ROOT+"F_runner/pertrade_F2_asia.csv")),
]

weeks = pd.date_range("2019-12-30", "2026-10-06", freq="W-MON")  # Monday-anchored week starts
W = len(weeks) - 1
names, G, series = [], {}, {}
for key, test, mkt, arm, loader in CELLS:
    d = loader()
    assert d.dt.min() >= pd.Timestamp("2020-01-01") and d.dt.max() < pd.Timestamp("2026-10-02"), key
    wk = np.searchsorted(weeks.values, d.dt.values, side="right") - 1
    pooled = np.bincount(wk, weights=d.d.values, minlength=W)[:W]
    is_mask = (d.dt < IS_END).values
    isw = np.bincount(wk[is_mask], weights=d.d.values[is_mask], minlength=W)[:W]
    how = pooled - isw
    series[key] = {"pooled": pooled, "IS": isw, "HO": how}
    G[key] = {"pooled": float(pooled.sum()), "IS": float(isw.sum()), "HO": float(how.sum()),
              "n_rows": int(len(d)), "test": test, "market": mkt, "arm": arm}
    names.append(key)

K = len(names)
rng = np.random.default_rng(SEED)
p_restart = 1.0 / MEAN_BLOCK

def stationary_indices(n):
    idx = np.empty(n, dtype=int)
    i = rng.integers(0, n)
    for t in range(n):
        if t == 0 or rng.random() < p_restart:
            i = rng.integers(0, n)
        else:
            i = (i + 1) % n
        idx[t] = i
    return idx

results = {}
for fam in ["pooled", "IS", "HO"]:
    M = np.stack([series[k][fam] for k in names])          # K x W
    Mc = M - M.mean(axis=1, keepdims=True)                   # centre: H0 mean gain 0
    obs = M.sum(axis=1)
    boot = np.empty((B, K))
    rng = np.random.default_rng(SEED)
    for b in range(B):
        idx = stationary_indices(W)
        boot[b] = Mc[:, idx].sum(axis=1)
    sd = boot.std(axis=0, ddof=1)
    t_obs = obs / sd
    t_boot = boot / sd
    single_p = (1 + (boot >= obs).sum(axis=0)) / (B + 1)
    # Romano-Wolf stepdown on studentised stats
    order = np.argsort(-t_obs)
    adj = np.empty(K)
    prev = 0.0
    for j, k in enumerate(order):
        rest = order[j:]
        maxt = t_boot[:, rest].max(axis=1)
        p = (1 + (maxt >= t_obs[k]).sum()) / (B + 1)
        p = max(p, prev)
        adj[k] = p
        prev = p
    results[fam] = {names[k]: {"gain": float(obs[k]), "sd": float(sd[k]), "t": float(t_obs[k]),
                               "single_p": float(single_p[k]), "rw_adj_p": float(adj[k])} for k in range(K)}

out = {"method": __doc__, "B": B, "seed": SEED, "mean_block_weeks": MEAN_BLOCK, "weeks": W, "n_primary": K,
       "cells": {k: G[k] for k in names}, "families": results}
json.dump(out, open(ROOT + "family_wise.json", "w"), indent=1)

print(f"{'cell':34s} {'arm':8s} {'gain':>7s} {'sd':>6s} {'t':>6s} {'p1':>7s} {'RWp':>7s} | {'IS':>7s} {'p1IS':>7s} {'RWpIS':>7s} | {'HO':>7s} {'p1HO':>7s} {'RWpHO':>7s}")
for k in sorted(names, key=lambda k: results["pooled"][k]["rw_adj_p"]):
    P, I, H = results["pooled"][k], results["IS"][k], results["HO"][k]
    print(f"{k:34s} {G[k]['arm']:8s} {P['gain']:+7.1f} {P['sd']:6.1f} {P['t']:6.2f} {P['single_p']:7.4f} {P['rw_adj_p']:7.4f} | "
          f"{I['gain']:+7.1f} {I['single_p']:7.4f} {I['rw_adj_p']:7.4f} | {H['gain']:+7.1f} {H['single_p']:7.4f} {H['rw_adj_p']:7.4f}")
