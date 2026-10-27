"""T48.1 report row (WO#2 step 2): T37.C4P tilt re-score, 1.5 with / 0.5 against / 1.0 neutral (20-day drift),
s_norm = s / mean(s over the market's trades, full window). Reproduction check vs T37 to +-0.1R. No null.
Reads B27 sizes (features/tilt_sizes_<M>.csv) + the base lists' net_rr (B27 outcomes permitted from WO#2)."""
import json
import pandas as pd
from t48lib import HERE, ROOT, SPLIT
REF = {"LONDON": (77.5, 32.0, 45.5), "NEWYORK": (13.2, -6.1, 19.3), "ASIA": (62.0, 27.7, 34.3)}
LIST = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2"}
out = {}
print("| market | half | base | tilt norm | gain | T37 ref | diff | within 0.1 |")
print("|---|---|---|---|---|---|---|---|")
for mk in ("LONDON", "NEWYORK", "ASIA"):
    T = pd.read_csv(ROOT / f"research/T45_range_used/runs/{LIST[mk]}.csv", usecols=["setup_dt", "fill_dt", "side", "net_rr"],
                    parse_dates=["setup_dt", "fill_dt"])
    S = pd.read_csv(HERE / "features" / f"tilt_sizes_{mk}.csv", parse_dates=["setup_dt"])
    M = T.merge(S, on=["setup_dt", "side"], how="left", validate="one_to_one")
    assert M.size_raw.notna().all() and len(M) == len(T)
    M["s_norm"] = M.size_raw / M.size_raw.mean()
    M["on"] = M.s_norm * M.net_rr
    out[mk] = {"mean_size_raw": round(M.size_raw.mean(), 5), "n": {str(k): int(v) for k, v in M.size_raw.value_counts().items()}}
    for i, h in enumerate(("ALL", "IS", "HO")):
        sub = M if h == "ALL" else M[(M.fill_dt < SPLIT) == (h == "IS")]
        b, on = sub.net_rr.sum(), sub.on.sum()
        d = on - REF[mk][i]
        out[mk][h] = {"base": round(b, 2), "tilt_norm": round(on, 2), "gain": round(on - b, 2), "t37_ref": REF[mk][i],
                      "diff": round(d, 2), "within_0.1": bool(abs(d) <= 0.1)}
        print(f"| {mk} | {h} | {b:+.2f} | {on:+.2f} | {on - b:+.2f} | {REF[mk][i]:+.1f} | {d:+.2f} | {abs(d) <= 0.1} |")
(HERE / "results" / "tilt_B27.json").write_text(json.dumps(out, indent=1))
print({k: (v["mean_size_raw"], v["n"]) for k, v in out.items()})
