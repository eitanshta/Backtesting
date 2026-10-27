"""T48.3 NY confirmation (WO#4 A2): absolute-cap confound flags from features_cap_NEWYORK.csv (r, vol24 only).
abs18 = r > 18; abs24 = r > 24; abs18_notvol = r > 18 and r <= 2*vol24 (wide in points, not wide for the vol)."""
import json
import pandas as pd
from t48lib import HERE, SPLIT, write_trade_flags, side_half_counts
T = pd.read_csv(HERE / "features" / "features_cap_NEWYORK.csv", parse_dates=["setup_dt", "fill_dt"])
T["half"] = (T.fill_dt < SPLIT).map({True: "IS", False: "HO"})
m = {"B33_abs18": T.r > 18, "B33_abs24": T.r > 24, "B33_abs18_notvol": (T.r > 18) & (T.r <= 2 * T.vol24)}
assert ((T.r > 18) & (T.r > 2 * T.vol24)).eq(T.flag18 == 1).all()       # cap18 == R > 18 and R > 2 vol24
out = {}
for stem, mask in m.items():
    write_trade_flags(HERE / "flags" / f"{stem}_NEWYORK.csv", T, mask, stem)
    out[stem] = side_half_counts(T, mask)
    print(stem, {h: (v["k"], v["k_long"], v["k_short"]) for h, v in out[stem].items()})
(HERE / "results" / "counts_B33_abs_NY.json").write_text(json.dumps(out, indent=1))
