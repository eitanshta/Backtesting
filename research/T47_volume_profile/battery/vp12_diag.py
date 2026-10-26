"""WO#1 diagnostic (outcome-free): why the VP12 / VP14 keep sets (first tap) are empty. For every any-touch row,
the most recent and the first earlier bar (same Globex day for VP12 / since 09:30 for VP14) whose shifted range
+-2 pt contains the level. No definition is changed."""
import json, sys
from datetime import datetime, time
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import features as F
from src import volume_profile as vp
b = F.load_bars(); rolls = vp.detect_rolls(b); cum = vp.roll_offsets(b, rolls)
H, L, idx = b.high.values, b.low.values, b.index
out = {}
for mk in ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2"):
    f = pd.read_csv(HERE / f"features_{mk}.csv")
    for tag, flagcol, lvls, start in (
            ("VP12", "vp12_any__flag", (("prth", "vah"), ("prth", "val"), ("pon", "vah"), ("pon", "val"), ("pw", "vah"), ("pw", "val")), "gx"),
            ("VP14", "vp14_any__flag", (("pon", "vah"), ("pon", "poc"), ("pon", "val")), "rth")):
        if flagcol not in f:
            continue
        lag, first = [], []
        for r in f[f[flagcol] == 1].itertuples():
            S = datetime.fromisoformat(r.setup_dt); k = idx.searchsorted(S)
            g = idx.searchsorted(vp.globex_day_start(S) if start == "gx" else datetime.combine(S.date(), time(9, 30)))
            for a, c in lvls:
                px = getattr(r, f"{a}_{c}")
                if abs(px - r.line) <= 2:
                    sh = cum[k] - cum[g:k]
                    t = np.flatnonzero((L[g:k] + sh - 2 <= px) & (px <= H[g:k] + sh + 2))
                    lag.append(k - (g + t[-1]) if len(t) else -1); first.append(k - (g + t[0]) if len(t) else -1)
        lag, first = np.array(lag), np.array(first)
        if not len(lag):
            continue
        out[f"{tag}_{mk}"] = dict(any_rows=int(f[flagcol].sum()), level_hits=len(lag), never_touched_before=int((lag < 0).sum()),
                                  last_touch_at_S_minus_1=int((lag == 1).sum()), last_touch_within_3_bars=int(((lag >= 1) & (lag <= 3)).sum()),
                                  bars_since_first_touch_p10_p50_p90=[float(x) for x in np.percentile(first[first > 0], [10, 50, 90])])
print(json.dumps(out, indent=1))
(HERE / "vp12_diagnostic.json").write_text(json.dumps(out, indent=1))
