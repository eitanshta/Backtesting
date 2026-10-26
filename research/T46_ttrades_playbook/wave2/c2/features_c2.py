"""T46.C2 (WO#12 step 4): bars-only replica of the gap tracker (Wave-1 C3 replica, validated 3,869/3,869) extended
with the two inversion slots, per bar x side ifvg_in (directional and any, age cap 240 / 120), candidate-sweep-bar
counts per market x half (expected added share), prefix test. No outcomes.

  .venv/bin/python research/T46_ttrades_playbook/wave2/c2/features_c2.py
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "research/T46_ttrades_playbook/wave1"))
from features import load_bars, market_mask, ENGINE_START  # noqa: E402

SPLIT = np.datetime64(datetime(2023, 6, 1), "m")
MIN = np.timedelta64(1, "m")


def replica(A, max_age=240, i_to=None):
    """Per bar i, state BEFORE bar i: fvg gating gap (any mode) in/out, and inverted zones (res for shorts, sup for
    longs) alive at bar i with lo/hi/inv_idx. Mirrors StateMachine._fvg_advance + _inv_advance order."""
    dt, h, l, c = A["dt"], A["h"], A["l"], A["c"]
    N = len(c) if i_to is None else i_to
    i0 = int(np.searchsorted(dt, np.datetime64(ENGINE_START, "m")))
    fvg_in = np.zeros(N, bool)
    out = {k: np.full(N, np.nan) for k in ("res_lo", "res_hi", "sup_lo", "sup_hi")}
    res_i = np.full(N, -1, np.int64); sup_i = np.full(N, -1, np.int64)
    down = up = None          # [lo, hi, t3_idx, broken]
    res = sup = None          # [lo, hi, inv_idx]
    age = lambda z, i: (dt[i] - dt[z[2]]) / MIN
    for i in range(i0, N):
        g = None
        if down is not None and (up is None or down[2] > up[2]):
            g = down
        elif up is not None:
            g = up
        ci = c[i]
        if g is not None and not g[3]:
            fvg_in[i] = g[0] <= ci <= g[1]
        if res is not None and age(res, i) <= max_age:
            out["res_lo"][i], out["res_hi"][i], res_i[i] = res[0], res[1], res[2]
        if sup is not None and age(sup, i) <= max_age:
            out["sup_lo"][i], out["sup_hi"][i], sup_i[i] = sup[0], sup[1], sup[2]
        # --- update (after judging): gap breaks, inversion kill, inversion create, gap detection
        pre = [(x, x[3]) for x in (down, up) if x is not None]
        if down is not None and not down[3] and ci > down[1]:
            down[3] = True
        if up is not None and not up[3] and ci < up[0]:
            up[3] = True
        newdown = newup = None
        if i - i0 >= 2:
            j = i - 2
            if h[i] < l[j]:
                newdown = [h[i], l[j], i, False]
            elif l[i] > h[j]:
                newup = [h[j], l[i], i, False]
        if res is not None and (ci > res[1] or age(res, i) > max_age):
            res = None
        if sup is not None and (ci < sup[0] or age(sup, i) > max_age):
            sup = None
        for x, was in pre:
            if not was and x[3]:
                if x is up:
                    res = [x[0], x[1], i]
                else:
                    sup = [x[0], x[1], i]
        if newdown is not None:
            down = newdown
        if newup is not None:
            up = newup
    return fvg_in, out, res_i, sup_i


def ifvg_in(A, R, side_mode="directional"):
    """per bar: (short_in, long_in)."""
    c = A["c"]; _, o, ri, si = R
    s_in = (o["res_lo"] <= c) & (c <= o["res_hi"])
    l_in = (o["sup_lo"] <= c) & (c <= o["sup_hi"])
    if side_mode == "any":
        # most recent alive zone of either kind
        use_res = ri > si
        z_in = np.where(use_res, s_in, l_in) & ((ri >= 0) | (si >= 0))
        return z_in, z_in
    return s_in, l_in


def main():
    A = load_bars(); dt, h, l, c = A["dt"], A["h"], A["l"], A["c"]
    res = {}
    for age_cap in (240, 120):
        R = replica(A, age_cap)
        fvg_in = R[0]
        for mode in ("directional", "any"):
            s_in, l_in = ifvg_in(A, R, mode)
            prev_h = np.r_[np.nan, h[:-1]]; prev_l = np.r_[np.nan, l[:-1]]
            sweep_s = (h > prev_h) & (c < prev_h); sweep_l = (l < prev_l) & (c > prev_l)
            for mk in ("ASIA", "LONDON", "NEWYORK"):
                m = market_mask(dt, mk) & (dt >= np.datetime64(ENGINE_START, "m"))
                for half, hm in (("ALL", m), ("IS", m & (dt < SPLIT)), ("HO", m & (dt >= SPLIT))):
                    cand_fvg = int(((sweep_s | sweep_l) & fvg_in & hm).sum())
                    add_s = sweep_s & s_in & ~fvg_in & hm; add_l = sweep_l & l_in & ~fvg_in & hm
                    both = int(((sweep_s & s_in) | (sweep_l & l_in))[fvg_in & hm].sum())
                    res[f"age{age_cap}|{mode}|{mk}|{half}"] = dict(cand_fvg=cand_fvg, added_ifvg_only=int(add_s.sum() + add_l.sum()),
                                                                     both=both, added_share=round(float((add_s.sum() + add_l.sum()) / max(1, cand_fvg)), 4))
        if age_cap == 240:
            np.savez(HERE / "replica240.npz", fvg_in=R[0], res_lo=R[1]["res_lo"], res_hi=R[1]["res_hi"], sup_lo=R[1]["sup_lo"],
                     sup_hi=R[1]["sup_hi"], res_i=R[2], sup_i=R[3])
    for k, v in res.items():
        print(k, v)
    # prefix test: 100 bars where an ifvg-only short/long sweep exists (directional, 240)
    z = np.load(HERE / "replica240.npz")
    s_in = (z["res_lo"] <= c) & (c <= z["res_hi"]); l_in = (z["sup_lo"] <= c) & (c <= z["sup_hi"])
    prev_h = np.r_[np.nan, h[:-1]]; prev_l = np.r_[np.nan, l[:-1]]
    cand = np.flatnonzero(((h > prev_h) & (c < prev_h) & s_in) | ((l < prev_l) & (c > prev_l) & l_in))
    rng = random.Random(46); pts = rng.sample(list(cand), 30); bad = 0
    for i in pts:
        T = {k: v[: i + 1] for k, v in A.items()}
        Rt = replica(T, 240)
        for k in ("res_lo", "res_hi", "sup_lo", "sup_hi"):
            a, b = Rt[1][k][-1], z[k][i]
            bad += not ((np.isnan(a) and np.isnan(b)) or a == b)
        bad += Rt[0][-1] != z["fvg_in"][i]
    res["prefix_test"] = dict(points=len(pts), mismatches=int(bad))
    print("prefix", res["prefix_test"])
    (HERE / "features_c2.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
