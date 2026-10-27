"""WO#14 step 4 sanity (no net printed): for every would-be node trade, the excursion path at the node stop (target 1R
of the node R) equals a plain bar-by-bar walk with that stop / target price -> mismatch counts only."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rescore_vp11 import Walker, load_trades, load_rec, in_day_of, fmt, MKTS, RES   # noqa: E402
W = Walker()
out = {}
for m in MKTS:
    T, idf = load_trades(m), in_day_of(m)
    R = load_rec(m, T)
    n = mm = 0
    for t, r in zip(T, R):
        if r["vp_stop_src"] != "node":
            continue
        stop = float(r["vp_stop_px"]); s = abs(stop - t["entry"])
        tp = t["entry"] - s if t["side"] == "short" else t["entry"] + s
        n += 1
        mm += fmt(W.at(W.path(t, idf), s, s)) != fmt(W.direct(t, idf, stop, tp))
    out[m] = dict(node_trades=n, path_vs_direct_mismatches=mm)
    print(m, out[m], flush=True)
(RES / "stop_path_check.json").write_text(json.dumps(out, indent=1))
