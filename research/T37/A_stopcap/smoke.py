"""T37.A smoke test: does max_r_vol_mult fire, and is R > k*vol24 true at the breakout bar when
recomputed independently from the raw bars? Runs a short slice (no reserve bars)."""
import copy
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES  # noqa: E402
from scripts.backtest_sim import run, phantoms_of     # noqa: E402

K = 2.0
cfg = yaml.safe_load(open(ROOT / "config/t31_asia.yaml"))
cfg["strategy"]["same_bar_tp"] = "defer"
bars, _ = load_window(datetime(2024, 1, 1), datetime(2024, 4, 1), SOURCES)
assert bars[-1].dt < datetime(2026, 10, 2)
idx = {b.dt: i for i, b in enumerate(bars)}


def vol24_at(i):
    trs = []
    for j in range(max(1, i - 1439), i + 1):
        p = bars[j - 1].c
        trs.append(max(bars[j].h - bars[j].l, abs(bars[j].h - p), abs(bars[j].l - p)))
    return sum(trs) / len(trs) if len(trs) >= 200 else 0.0


out = {}
for action in ("skip", "phantom"):
    c = copy.deepcopy(cfg)
    c["strategy"].update(max_r_vol_mult=K, filter_action=action)
    trades, events, _ = run(bars, c, same_bar_tp="defer")
    out[action] = (trades, events)
    print(f"\n=== {action}: trades {len(trades)}  event kinds {dict(Counter(e['kind'] for e in events))}")
    rej = [e for e in events if e.get("reason") == "above_vol_cap"]
    print("above_vol_cap rejections:", len(rej))
    if action == "phantom":
        ph = phantoms_of(events)
        print("phantoms:", len(ph), Counter(p.get("phantom") for p in ph))
        print("fill_dt             side   entry    stop     r      bo_dt               vol24@bo(indep) k*vol  r>k*vol  rr")
        bad = 0
        for p in ph:
            i = idx[p["breakout_dt"]]
            v = vol24_at(i)
            ok = p["r"] > K * v
            bad += (not ok)
        for p in ph[:20]:
            i = idx[p["breakout_dt"]]
            v = vol24_at(i)
            print(f"{p['fill_dt']} {p['side']:5s} {p['entry']:8.2f} {p['stop']:8.2f} {p['r']:6.2f} {p['breakout_dt']} "
                  f"{v:7.3f} {K*v:7.2f}  {p['r'] > K*v}   {p['rr']:+.2f}")
        print(f"phantoms where independent r <= k*vol24 at breakout: {bad} of {len(ph)} "
              "(non-zero is possible when the final R at the touch differs from the provisional R)")

# OFF on same slice: booked(phantom) + phantoms == OFF list
c = copy.deepcopy(cfg)
toff, _, _ = run(bars, c, same_bar_tp="defer")
key = lambda t: (t["fill_dt"], t["side"], t["entry"], t["stop"], round(t["rr"], 6))
tp, ep = out["phantom"]
merged = sorted([key(t) for t in tp] + [key(p) for p in phantoms_of(ep)])
print(f"\nOFF slice {len(toff)}t; phantom booked {len(tp)} + phantoms {len(phantoms_of(ep))}; "
      f"identity booked+phantoms == OFF: {merged == sorted(key(t) for t in toff)}")
# skip: trades not in OFF = substitutes
offk = {key(t) for t in toff}
sk = out["skip"][0]
print(f"skip slice {len(sk)}t; of which not in OFF (substitutes): {sum(key(t) not in offk for t in sk)}")
