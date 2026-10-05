"""T37 shared input: VIX term-structure ext-flag intervals for filter_action / ext_flags_file.

Rule (brainstorm 2026-10-05 idea 2, as measured): the night whose session date is sd (a 1m bar t
belongs to sd = (t + 6h).date(), i.e. sd covers [sd-1 18:00, sd 18:00) ET) uses the LAST CLOSE
dated <= sd-1 (the prior close, published ~16:15 ET, known before the 18:00 open). So calendar day
D's close (forward-filled over weekends/holidays) flags the interval [D 18:00, D+1 18:00).

Labels (side = short):  vix9d_vix_ge_1.00, vix9d_vix_ge_0.95, vix_vix3m_ge_0.95
Data: research/brainstorm_2026-10-05/work/regime/ext (CBOE VIX9D/VIX3M closes, FRED VIXCLS).
Nothing dated 2026-10-02 or later is used (fresh reserve); the last interval is cut at 2026-10-02.

  .venv/bin/python research/T37/flags/build_vix_flags.py   ->  research/T37/flags/vix_flags.csv
"""
from datetime import timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / "research/brainstorm_2026-10-05/work/regime/ext"
OUT = Path(__file__).resolve().parent / "vix_flags.csv"
CUT = pd.Timestamp("2026-10-01")            # last close allowed
END_CAP = pd.Timestamp("2026-10-02 00:00")


def cboe(name):
    d = pd.read_csv(EXT / f"{name}.csv")
    d.columns = [c.strip().upper() for c in d.columns]
    d["DATE"] = pd.to_datetime(d["DATE"])
    return d.set_index("DATE")["CLOSE"].rename(name)


def fred(name):
    d = pd.read_csv(EXT / f"{name}.csv")
    d.columns = ["date", name]
    d["date"] = pd.to_datetime(d["date"])
    d[name] = pd.to_numeric(d[name], errors="coerce")
    return d.dropna().set_index("date")[name]


def main():
    X = pd.concat([fred("VIXCLS"), cboe("VIX9D"), cboe("VIX3M")], axis=1, sort=True)
    X = X[(X.index >= "2019-06-01") & (X.index <= CUT)].ffill()
    cal = pd.date_range("2019-12-01", CUT, freq="D")
    X = X.reindex(cal, method="ffill")
    feats = {"vix9d_vix_ge_1.00": X.VIX9D / X.VIXCLS >= 1.0,
             "vix9d_vix_ge_0.95": X.VIX9D / X.VIXCLS >= 0.95,
             "vix_vix3m_ge_0.95": X.VIXCLS / X.VIX3M >= 0.95}
    rows = []
    for label, flag in feats.items():
        run = None                                   # [start, end] of the open interval
        for d, on in flag.items():
            s, e = d + timedelta(hours=18), min(d + timedelta(days=1, hours=18), END_CAP)
            if on and run is not None and run[1] == s:
                run[1] = e                           # extend a run of flagged days
            elif on:
                if run is not None:
                    rows.append((run[0], run[1], label))
                run = [s, e]
            elif run is not None:
                rows.append((run[0], run[1], label))
                run = None
        if run is not None:
            rows.append((run[0], run[1], label))
    with OUT.open("w") as f:
        f.write("start_et,end_et,side,label\n")
        for s, e, lab in rows:
            f.write(f"{s:%Y-%m-%d %H:%M},{e:%Y-%m-%d %H:%M},short,{lab}\n")
    print(f"{OUT}: {len(rows)} intervals", {k: int(v.sum()) for k, v in feats.items()})


if __name__ == "__main__":
    main()
