"""T37.E flag builder: yen_dn2_5d, yen_dn3_5d (FRED DEXJPUS, prior-day 5-obs change) and boj_night.
Night D = session opening D 18:00 ET; flag interval [D 18:00, D+1 18:00), side long.
Nothing dated >= 2026-10-02 used."""
from datetime import timedelta
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "flags" / "yen_flags.csv"
END_CAP = pd.Timestamp("2026-10-02 00:00")
CUT = pd.Timestamp("2026-10-01")

# BoJ decision (statement) dates, Tokyo calendar, from boj.or.jp past.htm (minutes list g-YYMMDD) + 2026 index
BOJ = """2020-01-21 2020-03-16 2020-04-27 2020-05-22 2020-06-16 2020-07-15 2020-09-17 2020-10-29 2020-12-18
2021-01-21 2021-03-19 2021-04-27 2021-06-18 2021-07-16 2021-09-22 2021-10-28 2021-12-17
2022-01-18 2022-03-18 2022-04-28 2022-06-17 2022-07-21 2022-09-22 2022-10-28 2022-12-20
2023-01-18 2023-03-10 2023-04-28 2023-06-16 2023-07-28 2023-09-22 2023-10-31 2023-12-19
2024-01-23 2024-03-19 2024-04-26 2024-06-14 2024-07-31 2024-09-20 2024-10-31 2024-12-19
2025-01-24 2025-03-19 2025-05-01 2025-06-17 2025-07-31 2025-09-19 2025-10-30 2025-12-19
2026-01-23 2026-03-19 2026-04-28 2026-06-16 2026-07-31 2026-09-18""".split()


def nights_yen(th):
    d = pd.read_csv(HERE / "data/DEXJPUS_raw.csv")
    d.columns = ["date", "v"]
    d["date"] = pd.to_datetime(d["date"]); d["v"] = pd.to_numeric(d["v"], errors="coerce")
    s = d.dropna().set_index("date")["v"]
    s = s[s.index <= CUT]
    r5 = s / s.shift(5) - 1
    out = {}
    for D in pd.date_range("2019-12-15", CUT, freq="D"):
        prior = r5[r5.index <= D - timedelta(days=1)].dropna()
        if len(prior) == 0:
            continue
        out[D] = (prior.iloc[-1] <= -th, prior.index[-1], prior.iloc[-1])
    return out


def main():
    rows, nights = [], []
    for lab, th in (("yen_dn2_5d", 0.02), ("yen_dn3_5d", 0.03)):
        for D, (on, obs, val) in nights_yen(th).items():
            nights.append((D.date(), lab, on, obs.date(), round(val, 5)))
            if on:
                rows.append((D + timedelta(hours=18), min(D + timedelta(days=1, hours=18), END_CAP), lab))
    for t in BOJ:
        D = pd.Timestamp(t) - timedelta(days=1)
        nights.append((D.date(), "boj_night", True, pd.Timestamp(t).date(), None))
        rows.append((D + timedelta(hours=18), D + timedelta(days=1, hours=18), "boj_night"))
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w") as f:
        f.write("start_et,end_et,side,label\n")
        for s, e, lab in sorted(rows):
            f.write(f"{s:%Y-%m-%d %H:%M},{e:%Y-%m-%d %H:%M},long,{lab}\n")
    pd.DataFrame(nights, columns=["night_D", "label", "flag", "obs_or_tokyo_date", "r5"]).to_csv(
        OUT.parent / "nights_audit.csv", index=False)
    print(OUT, len(rows), pd.Series([r[2] for r in rows]).value_counts().to_dict())


if __name__ == "__main__":
    main()
