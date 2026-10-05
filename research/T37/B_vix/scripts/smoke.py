"""Smoke checks for T37.B_vix: flag consistency on every Asia short, 20 printed phantoms checked vs bars,
booked+phantoms == OFF identity."""
import pandas as pd, numpy as np
from pathlib import Path
B = Path("research/T37/B_vix")
dv = pd.read_csv(B/"flags/daily_vix.csv", parse_dates=["day"]).set_index("day")
off = pd.read_csv(B/"runs/OFF_asia.csv", parse_dates=["fill_dt","exit_dt","setup_dt"])
on = pd.read_csv(B/"runs/PH_r9_100_asia.csv", parse_dates=["fill_dt","exit_dt","setup_dt"])
ph = pd.read_csv(B/"runs/PH_r9_100_asia_ph.csv", parse_dates=["fill_dt","exit_dt","setup_dt"])
def r9(ts): return dv.loc[pd.Timestamp((ts - pd.Timedelta(hours=18)).date()), "r9"]
off["r9"] = off.setup_dt.map(r9)
key = ["fill_dt","side"]
off["is_ph"] = off.set_index(key).index.isin(ph.set_index(key).index)
sh = off[off.side=="short"]
print("Asia shorts", len(sh), "flagged by engine", int(sh.is_ph.sum()), "r9>=1 by my lookup", int((sh.r9>=1).sum()),
      "mismatch", int(((sh.r9>=1)!=sh.is_ph).sum()), "| longs flagged", int(off[off.side=="long"].is_ph.sum()))
comb = pd.concat([on[off.columns.intersection(on.columns)], ph[off.columns.intersection(ph.columns)]]).sort_values("fill_dt").reset_index(drop=True)
cols = ["fill_dt","exit_dt","side","entry","stop","tp","r","rr","outcome","exit_kind"]
o2 = off.sort_values("fill_dt").reset_index(drop=True)
print("booked+phantom == OFF:", len(comb)==len(o2) and (comb[cols].values==o2[cols].values).all(),
      "| net check OFF", round(off.net_rr.sum(),2), "= on", round(on.net_rr.sum(),2), "+ ph", round(ph.net_rr.sum(),2))
# bars
bars = pd.concat([pd.read_csv(f, parse_dates=["datetime"]) for f in ["data/NQ_1m_10yr.csv","data/NQ_1m_oos.csv"]])
bars = bars[(bars.datetime>="2020-01-01")&(bars.datetime<"2026-10-02")].drop_duplicates("datetime").set_index("datetime")
print("last bar loaded", bars.index.max())
s = ph.iloc[np.linspace(0, len(ph)-1, 20).astype(int)]
for _, t in s.iterrows():
    fb, eb = bars.loc[t.fill_dt], bars.loc[t.exit_dt]
    fill_ok = fb.low <= t.entry <= fb.high
    if t.exit_kind=="SL": ex_ok = eb.high >= t.stop
    elif t.exit_kind=="TP": ex_ok = eb.low <= t.tp
    else: ex_ok = None
    D = (t.setup_dt - pd.Timedelta(hours=18)).date()
    print(f"{t.setup_dt} D={D} r9={r9(t.setup_dt):.3f} fill {t.fill_dt} @{t.entry} bar[{fb.low},{fb.high}] ok={fill_ok} "
          f"stop {t.stop} tp {t.tp} exit {t.exit_kind} {t.exit_dt} bar[{eb.low},{eb.high}] ok={ex_ok} rr {t.rr} net {t.net_rr}")
