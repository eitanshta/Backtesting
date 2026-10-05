"""Same mapping as research/T37/B_vix/scripts/build_flags.py, for 2016-05 -> 2019-12.
Day D close (ffill) flags [D 18:00, D+1 18:00) ET. VIX from CBOE VIX_History.csv, VIX9D/VIX3M from the brainstorm ext files."""
from datetime import timedelta
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parents[1]; ROOT = HERE.parents[3]
EXT = ROOT / "research/brainstorm_2026-10-05/work/regime/ext"
def cboe(p, n):
    d = pd.read_csv(p); d.columns = [c.strip().upper() for c in d.columns]
    d["DATE"] = pd.to_datetime(d["DATE"]); return d.set_index("DATE")["CLOSE"].rename(n)
X = pd.concat([cboe(HERE / "data/VIX_History.csv", "VIX"), cboe(EXT / "VIX9D.csv", "VIX9D"), cboe(EXT / "VIX3M.csv", "VIX3M")], axis=1, sort=True)
X = X[(X.index >= "2016-01-01") & (X.index <= "2019-12-31")]
X = X.ffill().reindex(pd.date_range("2016-05-01", "2019-12-31", freq="D"), method="ffill")
X["r9"] = X.VIX9D / X.VIX; X["r3m"] = X.VIX / X.VIX3M
X.rename_axis("day").to_csv(HERE / "flags/daily_vix_2016_19.csv", float_format="%.5f")
END = pd.Timestamp("2020-01-01 00:00")
feats = [("r9_100", X.r9 >= 1.0, "short"), ("r9_095", X.r9 >= 0.95, "short"), ("r3m_095", X.r3m >= 0.95, "short"), ("r9_100_long", X.r9 >= 1.0, "long")]
rows = []
for lab, flag, side in feats:
    run = None
    for d, on in flag.items():
        s, e = d + timedelta(hours=18), min(d + timedelta(days=1, hours=18), END)
        if on and run is not None and run[1] == s: run[1] = e
        elif on:
            if run is not None: rows.append((run[0], run[1], side, lab))
            run = [s, e]
        elif run is not None: rows.append((run[0], run[1], side, lab)); run = None
    if run is not None: rows.append((run[0], run[1], side, lab))
with open(HERE / "flags/flags_2016_19.csv", "w") as f:
    f.write("start_et,end_et,side,label\n")
    for s, e, sd, lab in rows: f.write(f"{s:%Y-%m-%d %H:%M},{e:%Y-%m-%d %H:%M},{sd},{lab}\n")
wk = X[X.index.dayofweek < 5]
print(len(rows), "intervals; share of weekdays flagged:", {l: round(float((fl[X.index.dayofweek < 5]).mean()), 3) for l, fl, _ in feats})
