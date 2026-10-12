"""T40 (descriptive, not a strategy test): what happened to S6's LOSING trades after they lost.

For every S6 loser (net R < 0) we follow the 1m bars after the exit and ask:
  mirror   - the opposite trade from the SAME entry with the bracket swapped (stop<->target): does it win?
             For a loser that hit its stop this is a win by construction (same 1:1 bracket); reported anyway.
  cont_k   - from the exit price, does price go a further k x R AGAINST the original trade (continuation /
             "the reversion was cancelled") before it comes back to the original entry? k = 0.5, 1, 2.
  hunt     - does price, after the stop, still reach the original TARGET (stop hunt: reversion was right,
             stop too tight) within the horizon?
Walk starts on the bar AFTER the exit bar (the exit bar's order of high/low is unknown on 1m bars).
Horizon: 480 bars, cut at any gap > 60 min (weekend / maintenance break). Bars 2020-01-01 -> reserve only.
"""
import json, sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES   # noqa: E402
from scripts.version_report import RESERVE             # noqa: E402

EPOCH = datetime(2020, 1, 1)
F = ["fill", "setup", "trig", "exit", "swing", "fvg", "w0", "w1", "side", "entry", "stop", "tp", "exit_px",
     "fvg_lo", "fvg_hi", "fvg_kind", "prot", "rr", "net", "outcome", "exit_kind", "market", "c2", "r_pts"]
EK = ["TP", "SL", "session_end", "session_gap", "max_hold", "trail", "breakeven", "data_end", "other"]
HORIZON, GAP = 480, 60

rows = [dict(zip(F, r)) for r in json.load(open(ROOT / "dashboard/data/trades_S6.json"))]
bars, _ = load_window(EPOCH, RESERVE, SOURCES)
assert bars[-1].dt < RESERVE
T = np.array([int((b.dt - EPOCH).total_seconds() // 60) for b in bars])
H = np.array([b.h for b in bars]); L = np.array([b.l for b in bars])


def walk(i0, side, target, back):
    """side=+1 means we want price UP to `target`, with `back` below. Returns 'win'|'loss'|'none'|'ambig'."""
    for j in range(i0, min(i0 + HORIZON, len(T))):
        if j > i0 and T[j] - T[j - 1] > GAP:
            return "none"
        up_hit = H[j] >= target if side > 0 else L[j] <= target
        bk_hit = L[j] <= back if side > 0 else H[j] >= back
        if up_hit and bk_hit:
            return "ambig"
        if up_hit:
            return "win"
        if bk_hit:
            return "loss"
    return "none"


out = []
for r in rows:
    if r["net"] >= 0:
        continue
    d = -1 if r["side"] == 1 else 1          # side code 1 = short; d = original direction (+1 long)
    entry, stop, tp = r["entry"] / 4, r["stop"] / 4, r["tp"] / 4
    R = abs(entry - stop); xp = r["exit_px"] / 4
    ie = int(np.searchsorted(T, r["exit"])); ifl = int(np.searchsorted(T, r["fill"]))
    rec = dict(market=["Asia", "London", "NY"][r["market"]], side="long" if d > 0 else "short",
               exit_kind=EK[r["exit_kind"]], year=(EPOCH + timedelta(minutes=r["exit"])).year)
    # mirror: opposite direction from the same entry, target = original stop, stop = original target
    rec["mirror"] = walk(ifl + 1, -d, stop, tp)
    for k in (0.5, 1, 2):   # continuation against the original trade, measured from the exit price
        rec[f"cont_{k}"] = walk(ie + 1, -d, xp - d * k * R, entry)
    rec["hunt"] = walk(ie + 1, d, tp, xp - d * 2 * R)   # back to original target before another 2R against
    out.append(rec)


def pct(xs, key):
    n = len(xs); c = defaultdict(int)
    for x in xs:
        c[x[key]] += 1
    return n, {k: round(100 * c[k] / n, 1) for k in ("win", "loss", "ambig", "none")}


res = {}
groups = [("ALL", lambda x: True)] + [(f"{m} {s}", (lambda m, s: lambda x: x["market"] == m and x["side"] == s)(m, s))
                                      for m in ("Asia", "London") for s in ("long", "short")]
for name, f in groups:
    xs = [x for x in out if f(x)]
    res[name] = {"n_losers": len(xs), **{k: pct(xs, k)[1] for k in ("mirror", "cont_0.5", "cont_1", "cont_2", "hunt")}}
    sl = [x for x in xs if x["exit_kind"] == "SL"]
    res[name]["SL_only"] = {k: pct(sl, k)[1] for k in ("cont_0.5", "cont_1", "cont_2", "hunt")} if sl else None
res["by_year_cont_1"] = {y: pct([x for x in out if x["year"] == y], "cont_1")[1] for y in sorted({x["year"] for x in out})}
(Path(__file__).parent / "results.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
