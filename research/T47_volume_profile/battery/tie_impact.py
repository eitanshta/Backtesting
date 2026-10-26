"""T47 WO#1 — impact of the tool's floating-point tie handling (found by check 3.3), outcome-free.

src/volume_profile.histogram (uniform) builds volumes with a cumsum of diffs, so two rows that hold EXACTLY the
same volume can differ by ~1e-13; value_area's "tie -> grow both sides" and the POC "tie -> nearest the middle"
rules then pick a side at random. Here value_area is monkeypatched IN THIS PROCESS ONLY (src/ is not edited) with a
copy that treats |a - b| <= 1e-9 * max(vols) as a tie, every base setup is recomputed, and every level / feature /
flag is compared with the features CSVs. The patched levels are also checked against the exact (Fraction)
brute-force re-derivation of the 140 definition-sample trades (rederive.py).
"""
import csv, json, sys, time as _t
from datetime import datetime
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import features as Fm
from features import vp

TOL = 1e-9


def value_area_tol(vols, pct=vp.VA_PCT, method="tv"):
    v = np.asarray(vols, float)
    n = len(v)
    eps = TOL * float(v.max()) if n else 0.0
    top = np.flatnonzero(v >= v.max() - eps)
    poc = int(top[np.argmin(np.abs(top - (n - 1) / 2.0))])
    target = pct * v.sum()
    lo = hi = poc
    acc = v[poc]
    step = 1 if method == "tv" else 2
    while acc < target - eps and (lo > 0 or hi < n - 1):
        up = v[hi + 1: hi + 1 + step].sum() if hi < n - 1 else -1.0
        dn = v[max(lo - step, 0): lo].sum() if lo > 0 else -1.0
        if up > dn + eps:
            hi = min(hi + step, n - 1); acc += up
        elif dn > up + eps:
            lo = max(lo - step, 0); acc += dn
        else:
            if hi < n - 1: hi = min(hi + step, n - 1); acc += up
            if lo > 0: lo = max(lo - step, 0); acc += dn
    return poc, lo, hi


def main():
    t0 = _t.time()
    bars = Fm.load_bars(); rolls = vp.detect_rolls(bars)
    vp.value_area = value_area_tol                      # in-process patch only
    ctx = Fm.Ctx(bars, rolls)
    out = {"tol_rel": TOL, "markets": {}}
    level_cols = None
    cache = {}
    for mk in Fm.MARKETS:
        rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
        ny = mk.startswith("NEWYORK")
        changed_fields, changed_setups = {}, 0
        flag_changes = {}
        for r in rows:
            key = (r["setup_dt"], r["side"], ny)
            if key not in cache:
                cache[key] = Fm.compute(ctx, datetime.fromisoformat(r["setup_dt"]), r["side"], float(r["line"]),
                                        float(r["R"]), ny)
            o = cache[key]
            any_ch = False
            for k, v in o.items():
                if str(v) != r[k]:
                    changed_fields[k] = changed_fields.get(k, 0) + 1; any_ch = True
                    if k.endswith("__flag"):
                        flag_changes.setdefault(k, {"0->1": 0, "1->0": 0})["0->1" if v else "1->0"] += 1
            changed_setups += any_ch
        lv = {k: v for k, v in changed_fields.items() if not k.endswith("__flag")}
        out["markets"][mk] = dict(n=len(rows), setups_with_any_change=changed_setups,
                                  changed_level_or_feature_fields=dict(sorted(lv.items(), key=lambda x: -x[1])),
                                  flag_changes=flag_changes)
        print(mk, changed_setups, "setups changed;", "flags:", flag_changes, flush=True)
    # exact brute force (Fraction) vs the patched tool on the 140 definition-sample trades
    import rederive as RD
    fe = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / "features_LONDON.csv"))}
    mx, n = 0.0, 0
    for e in RD.ENTRIES:
        for r in csv.DictReader(open(HERE / "defsample" / f"definition_sample_{e}.csv")):
            S = datetime.fromisoformat(r["setup_dt"])
            o = cache[(r["setup_dt"], r["side"], False)]
            lv = RD.levels(S)
            for k, nm in RD.CMP:
                mx = max(mx, abs(float(lv[k][nm]) - float(o[f"{k}_{nm}"]))); n += 1
    out["patched_vs_exact_bruteforce"] = dict(level_comparisons=n, max_abs_diff=mx)
    out["seconds"] = round(_t.time() - t0, 1)
    print(json.dumps(out["patched_vs_exact_bruteforce"]))
    (HERE / "tie_impact.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
