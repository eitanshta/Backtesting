"""T37 D_events: build the pooled event calendar and the ext-flag interval files.
Inputs (all on disk, none dated >= 2026-10-02 used):
  BLS CPI/NFP/PPI : research/brainstorm_2026-10-05/work/regime/r2/macro.py strings (BLS archive hrefs)
  FOMC (scheduled): research/brainstorm_2026-10-05/work/regime/features.py list minus the two
                    unscheduled 2020 emergency actions (2020-03-03, 2020-03-15) -> not known in advance
  BEA PCE / GDP   : data/bea_titles.csv (bea.gov news archive 2020-24; FRED release calendar 2025-26)
  Earnings        : data/edgar_802.csv (SEC EDGAR 8-K item 2.02), accepted 16:00-20:00 ET on a weekday
  Opex            : 3rd Friday of each month (computed)
Outputs: data/calendar_days.csv, flags/pooled.csv (Arm A), flags/armB_1.00.csv, flags/armB_0.75.csv,
         data/earn_moves.csv
"""
import re, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
OUT = os.path.join(HERE, ".."); RESERVE = pd.Timestamp("2026-10-02"); LO = pd.Timestamp("2020-01-01")
src = open(os.path.join(ROOT, "research/brainstorm_2026-10-05/work/regime/r2/macro.py")).read()
def strs(name):
    return set(pd.to_datetime(re.search(name + r'="([0-9 ]+)"', src).group(1).split(), format="%m%d%Y"))
CPI, NFP, PPI = strs("cpi"), strs("nfp"), strs("ppi")
CPI.add(pd.Timestamp("2020-01-14")); NFP.add(pd.Timestamp("2020-01-10")); PPI.add(pd.Timestamp("2020-01-15"))
fsrc = open(os.path.join(ROOT, "research/brainstorm_2026-10-05/work/regime/features.py")).read()
flist = re.search(r"FOMC=pd.to_datetime\(\[(.*?)\]\)", fsrc, re.S).group(1)
FOMC = set(pd.to_datetime(re.findall(r"'(\d{4}-\d\d-\d\d)'", flist))) - {pd.Timestamp("2020-03-03"), pd.Timestamp("2020-03-15")}
bt = pd.read_csv(os.path.join(OUT, "data/bea_titles.csv")); bt["d"] = pd.to_datetime(bt.date, format="%B %d, %Y")
PCE = set(bt[((bt.src == "bea") & (bt["prod"] == 476) & bt.title.str.startswith("Personal Income and Outlays")) | ((bt.src == "fred") & (bt["prod"] == 54))].d)
GDP = set(bt[((bt.src == "bea") & (bt["prod"] == 451) & bt.title.str.contains("Gross Domestic Product")) | ((bt.src == "fred") & (bt["prod"] == 53))].d)
ed = pd.read_csv(os.path.join(OUT, "data/edgar_802.csv")); ed["et"] = pd.to_datetime(ed.acceptanceDateTime).dt.tz_convert("America/New_York").dt.tz_localize(None)
ah = ed[(ed.et.dt.hour >= 16) & (ed.et.dt.hour < 20) & (ed.et.dt.dayofweek < 5)].copy(); ah["d"] = ah.et.dt.normalize()
EARN = ah.groupby("d").ticker.apply(lambda s: "+".join(sorted(set(s))))
months = pd.date_range("2019-12-01", "2026-12-01", freq="MS")
OPEX = set(m + pd.offsets.WeekOfMonth(week=2, weekday=4) for m in months)  # 3rd Friday
rows = []
for typ, S in [("CPI", CPI), ("NFP", NFP), ("PPI", PPI), ("PCE", PCE), ("GDP", GDP), ("FOMC", FOMC)]:
    rows += [(d, typ, "") for d in S]
rows += [(d, "EARN", t) for d, t in EARN.items()]
rows += [(d, "OPEX", "") for d in OPEX]
cal = pd.DataFrame(rows, columns=["date", "type", "info"])
cal = cal[(cal.date >= LO - pd.Timedelta(days=7)) & (cal.date < RESERVE)].sort_values(["date", "type"])
cal.to_csv(os.path.join(OUT, "data/calendar_days.csv"), index=False, date_format="%Y-%m-%d")
print(cal[cal.date >= LO].groupby([cal.date.dt.year, "type"]).size().unstack(fill_value=0))
f = lambda t: t.strftime("%Y-%m-%d %H:%M")
macro_days = sorted(set(cal[cal.type.isin(["CPI", "NFP", "PPI", "PCE", "GDP", "FOMC"])].date))
macro_days = [d for d in macro_days if d.dayofweek < 5]
fl = []
for d in macro_days:
    fl.append((f(d + pd.Timedelta(hours=7)), f(d + pd.Timedelta(hours=9, minutes=30)), "both", "macro_am"))
for d in sorted(EARN.index):
    if LO - pd.Timedelta(days=2) <= d < RESERVE:
        fl.append((f(d + pd.Timedelta(hours=16)), f(d + pd.Timedelta(hours=26)), "both", "earn_night"))
for fr in sorted(OPEX):
    a, b = fr - pd.Timedelta(days=5) + pd.Timedelta(hours=18), fr + pd.Timedelta(hours=18)   # Sun 18:00 -> Fri 18:00
    if b >= LO and a < RESERVE:
        fl.append((f(a), f(min(b, RESERVE)), "short", "opex_short"))
hdr = "# T37 D_events pooled event flags (Arm A). built by scripts/build_calendar.py; matched on setup-candle time\n"
pd.DataFrame(fl, columns=["start_et", "end_et", "side", "label"]).to_csv(os.path.join(OUT, "flags/pooled.csv"), index=False)
print("pooled rows", pd.Series([r[3] for r in fl]).value_counts().to_dict())
# ---- Arm B: earnings-night fade side, move 16:00->17:59 (close of 16:59 bar vs close of 15:59 bar) vs ATR14 of 60m bars
srcs = [os.path.join(ROOT, "data/NQ_1m_10yr.csv"), os.path.join(ROOT, "data/NQ_1m_oos.csv")]
bars = []
for p in srcs:
    b = pd.read_csv(p, parse_dates=["datetime"]); b = b[(b.datetime >= "2019-12-01") & (b.datetime < RESERVE)]; bars.append(b)
B = pd.concat(bars).drop_duplicates("datetime").set_index("datetime").sort_index()
assert B.index.max() < RESERVE
H = B.resample("60min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
pc = H.close.shift(1); H["tr"] = np.maximum(H.high - H.low, np.maximum((H.high - pc).abs(), (H.low - pc).abs()))
mv = []
for d in sorted(EARN.index):
    if not (LO <= d < RESERVE): continue
    c0 = B.close[:d + pd.Timedelta(hours=15, minutes=59)]; c1 = B.close[:d + pd.Timedelta(hours=16, minutes=59)]
    if len(c0) == 0 or c0.index[-1] < d + pd.Timedelta(hours=15): continue
    hh = H[H.index < d + pd.Timedelta(hours=16)].tail(14)
    atr = hh.tr.mean(); move = c1.iloc[-1] - c0.iloc[-1]
    mv.append(dict(date=d.strftime("%Y-%m-%d"), tickers=EARN[d], c1559=c0.iloc[-1], c1659=c1.iloc[-1], t1659=str(c1.index[-1]), move=move, atr60=atr, k=move / atr))
mv = pd.DataFrame(mv); mv.to_csv(os.path.join(OUT, "data/earn_moves.csv"), index=False)
print("earn nights", len(mv), "|k|>1:", (mv.k.abs() > 1).sum(), "|k|>0.75:", (mv.k.abs() > .75).sum())
for thr in (1.00, 0.75):
    r = []
    for _, x in mv[mv.k.abs() > thr].iterrows():
        d = pd.Timestamp(x.date)
        r.append((f(d + pd.Timedelta(hours=16)), f(d + pd.Timedelta(hours=26)), "short" if x.move > 0 else "long", f"earnfade_{thr:.2f}"))
    pd.DataFrame(r, columns=["start_et", "end_et", "side", "label"]).to_csv(os.path.join(OUT, f"flags/armB_{thr:.2f}.csv"), index=False)
