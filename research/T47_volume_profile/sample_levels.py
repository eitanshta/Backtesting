"""T47 definition sample — prints the volume-profile levels the tool computes, and how much each
level moves with the 1m-bar allocation assumption. Reads no trade outcomes (spends no test).

    .venv/bin/python research/T47_volume_profile/sample_levels.py > research/T47_volume_profile/sample_levels.txt
"""
import sys
import time as _t
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src import volume_profile as vp       # noqa: E402

bars = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
bars = bars[(bars.index >= "2020-01-01") & (bars.index < "2026-10-02")]      # RULE 4 + fresh reserve

# 1. Contract rolls: the stitched series is NOT back-adjusted; the tool detects the roll jumps
#    and shifts older bars into the contract trading at the time a profile is read.
rolls = vp.detect_rolls(bars)
print(f"== detected roll jumps ({len(rolls)}; points, new - old contract)")
print(rolls.round(2).to_string())

# 2. Sample: the levels known at a few S6-style moments (Asia 21:00, London 04:00).
lv = vp.Levels(bars, rolls=rolls)
moments = [datetime(2024, 3, 5, 21, 0), datetime(2024, 3, 6, 4, 0),
           datetime(2025, 11, 12, 21, 0), datetime(2026, 9, 16, 4, 0)]
for ts in moments:
    out = lv.at(ts)
    print(f"\n== levels known at {ts:%Y-%m-%d %H:%M} ET (close {bars.loc[ts, 'close']:.2f})")
    for k in vp.KINDS:
        p = out.get(k)
        if p is None:
            print(f"  {k:15s} n/a"); continue
        nodes = ", ".join(f"{n.price:.2f}[{n.lower_edge:.2f}-{n.upper_edge:.2f}]" for n in p.hvns()[:4])
        print(f"  {k:15s} {p.start:%m-%d %H:%M}->{p.end:%m-%d %H:%M}  VAH {p.vah:9.2f}  POC {p.poc:9.2f}  "
              f"VAL {p.val:9.2f}  shape {p.shape()}  HVN {nodes}")
    w = out["vwap"]
    print(f"  {'vwap(18:00)':15s} {w['vwap']:.2f}  1sd [{w['dn1']:.2f}, {w['up1']:.2f}]  2sd [{w['dn2']:.2f}, {w['up2']:.2f}]")
    print("  confluence within 3pt of close:", vp.confluence(out, bars.loc[ts, "close"], 3.0) or "none")

# 3. Approximation check: prior-RTH and developing-at-04:00 levels under uniform vs close vs hlc3
#    allocation, every trading day 2020 -> 2026-10-01. Small differences = the level does not
#    hinge on where inside the minute the volume traded.
print("\n== allocation sensitivity at 1-pt rows (points; uniform vs alternative), every day 2020-01 -> 2026-10-01")
days = sorted({d for d in bars.index.normalize() if d.weekday() < 5})[1:]
rows = []
t0 = _t.time()
ROW = 1.0                                     # compare at 1-point rows (single-price allocation
L = {a: vp.Levels(bars, alloc=a, row_pts=ROW, rolls=rolls)    # leaves holes at tick rows)
     for a in ("uniform", "close", "hlc3")}
for d in days:
    for kind, ts in (("prev_rth", d + pd.Timedelta(hours=21)), ("dev", d + pd.Timedelta(hours=4))):
        ts = ts.to_pydatetime()
        if ts not in bars.index:
            continue
        ps = {a: L[a].profile(kind, ts) for a in L}
        if any(p is None for p in ps.values()):
            continue
        for a in ("close", "hlc3"):
            for lvl in ("poc", "vah", "val"):
                rows.append((kind, a, lvl, abs(getattr(ps["uniform"], lvl) - getattr(ps[a], lvl))))
df = pd.DataFrame(rows, columns=["profile", "alt", "level", "diff"])
print(df.groupby(["profile", "alt", "level"])["diff"].describe(percentiles=[.5, .9])
        [["count", "50%", "90%", "max"]].round(2).to_string())
print(f"(computed in {_t.time() - t0:.0f}s)")

# 4. VA method: TradingView one-row vs CBOT two-row expansion.
rows = []
for d in days[::5]:
    ts = (d + pd.Timedelta(hours=21)).to_pydatetime()
    if ts not in bars.index:
        continue
    w = vp.window("prev_rth", ts, bars.index)
    sl = bars.iloc[bars.index.searchsorted(w[0]):bars.index.searchsorted(w[1])]
    a, b = vp.build_profile(sl), vp.build_profile(sl, va_method="cbot")
    rows.append((abs(a.vah - b.vah), abs(a.val - b.val)))
r = np.array(rows)
print(f"\n== VA method tv vs cbot (prev_rth, {len(r)} days): median |dVAH| {np.median(r[:,0]):.2f}, "
      f"|dVAL| {np.median(r[:,1]):.2f}, 90% {np.percentile(r, 90):.2f} pts")
