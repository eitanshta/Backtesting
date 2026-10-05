"""T37.B_vix flag builder. Day D close (ffill) flags [D 18:00, D+1 18:00) ET. Closes <= 2026-10-01 only.
Labels: r9_100 (short), r9_095 (short), r3m_095 (short), r9_100_long (long, report row).
Also writes flags/daily_vix.csv (calendar day -> VIX, VIX9D, VIX3M, ratios) for tercile analysis."""
from datetime import timedelta
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
EXT = ROOT / "research/brainstorm_2026-10-05/work/regime/ext"
CUT = pd.Timestamp("2026-10-01"); END_CAP = pd.Timestamp("2026-10-02 00:00")

def cboe(n):
    d = pd.read_csv(EXT / f"{n}.csv"); d.columns = [c.strip().upper() for c in d.columns]
    d["DATE"] = pd.to_datetime(d["DATE"]); return d.set_index("DATE")["CLOSE"].rename(n)
def fred(n):
    d = pd.read_csv(EXT / f"{n}.csv"); d.columns = ["date", n]; d["date"] = pd.to_datetime(d["date"])
    d[n] = pd.to_numeric(d[n], errors="coerce"); return d.dropna().set_index("date")[n]

X = pd.concat([fred("VIXCLS"), cboe("VIX9D"), cboe("VIX3M")], axis=1, sort=True)
X = X[(X.index >= "2019-06-01") & (X.index <= CUT)]
print("last raw close dates:", {c: str(X[c].dropna().index.max().date()) for c in X})
X = X.ffill().reindex(pd.date_range("2019-12-01", CUT, freq="D"), method="ffill")
X["r9"] = X.VIX9D / X.VIXCLS; X["r3m"] = X.VIXCLS / X.VIX3M
X.rename_axis("day").to_csv(HERE / "flags/daily_vix.csv", float_format="%.5f")
feats = [("r9_100", X.r9 >= 1.0, "short"), ("r9_095", X.r9 >= 0.95, "short"),
         ("r3m_095", X.r3m >= 0.95, "short"), ("r9_100_long", X.r9 >= 1.0, "long")]
rows = []
for lab, flag, side in feats:
    run = None
    for d, on in flag.items():
        s, e = d + timedelta(hours=18), min(d + timedelta(days=1, hours=18), END_CAP)
        if on and run is not None and run[1] == s: run[1] = e
        elif on:
            if run is not None: rows.append((run[0], run[1], side, lab))
            run = [s, e]
        elif run is not None: rows.append((run[0], run[1], side, lab)); run = None
    if run is not None: rows.append((run[0], run[1], side, lab))
with open(HERE / "flags/b_vix_flags.csv", "w") as f:
    f.write("start_et,end_et,side,label\n")
    for s, e, sd, lab in rows: f.write(f"{s:%Y-%m-%d %H:%M},{e:%Y-%m-%d %H:%M},{sd},{lab}\n")
print(len(rows), "intervals", {l: int(fl.sum()) for l, fl, _ in feats})
