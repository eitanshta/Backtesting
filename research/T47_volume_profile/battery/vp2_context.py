"""T47 WO#1 step 4 — for 3 flagged VP2 trades of the London definition sample, print the bars around S (in S's
contract) with the node prices, for a later human eyeball. DEVIATION (hard rule: no outcome of a flagged set may be
printed): only bars S-30 .. S are printed by default; the 30 bars AFTER S (which would show the trade's outcome)
are withheld until the entry is scored — rerun with `--after 30` then.
  .venv/bin/python research/T47_volume_profile/battery/vp2_context.py [--after 0]"""
import argparse, csv, sys
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import features as Fm
from features import vp
ap = argparse.ArgumentParser(); ap.add_argument("--after", type=int, default=0); a = ap.parse_args()
bars = Fm.load_bars(); rolls = vp.detect_rolls(bars); cum = vp.roll_offsets(bars, rolls)
FE = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / "features_LONDON.csv"))}
smp = [r for r in csv.DictReader(open(HERE / "defsample" / "definition_sample_VP2.csv")) if r["flagged"] == "1"][:3]
out = [f"# VP2 context, London, bars S-30 .. S+{a.after} (prices shifted into S's contract); last bar loaded {bars.index[-1]}"]
for r in smp:
    F = FE[(r["setup_dt"], r["side"])]
    S = datetime.fromisoformat(r["setup_dt"]); k = bars.index.get_loc(S)
    line, R = float(F["line"]), float(F["R"])
    nodes = [(float(t.split(":")[0]), f"devHVN s={float(t.split(':')[3]):.2f}") for t in F["dev_hvns"].split(";") if t]
    nodes += [(float(F["prth_poc"]), "pRTH.poc"), (float(F["pon_poc"]), "pON.poc")]
    pa, pb = (line - R, line - 0.25 * R) if r["side"] == "short" else (line + 0.25 * R, line + R)
    out.append(f"\n== {r['setup_dt']} {r['side']} line {line} R {R} path ({pa:.2f}, {pb:.2f}); nodes: "
               + ", ".join(f"{p} [{n}]{' <-- ON PATH' if pa < p < pb else ''}" for p, n in sorted(nodes)))
    for j in range(k - 30, k + a.after + 1):
        sh = cum[k] - cum[j]; b = bars.iloc[j]
        mark = " <== S (setup candle)" if j == k else ""
        out.append(f"  {bars.index[j]:%Y-%m-%d %H:%M}  O {b.open + sh:9.2f} H {b.high + sh:9.2f} L {b.low + sh:9.2f} "
                   f"C {b.close + sh:9.2f} V {int(b.volume):6d}{mark}")
txt = "\n".join(out) + "\n"
(HERE / "defsample" / "vp2_context.txt").write_text(txt); print(txt[:3000])
