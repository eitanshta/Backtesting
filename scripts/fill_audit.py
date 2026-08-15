"""Pool the live fill-quality audit — how much of our live P&L is broker fiction?

IBKR's paper engine fabricates the second lot of a SPLIT multi-lot stop at a fixed
~29.5-30pt offset, at prices the market never traded. Measured 2026-08-14 across
2026-08-03..08-13: 12 of 81 stops, -21.74R — 75% of the whole live-vs-backtest gap.
paper_bot logs a `fill_audit` record when each exit's own 1m bar closes; this pools
them so the tax is a number we watch, not something spotted by eye.

`max_contracts: 1` (set 2026-08-15) should drive the impossible count to ZERO,
because a split needs qty>=2. If impossible fills keep appearing on 1-lot exits,
that is a NEW artifact and the single-lot theory is wrong — say so loudly.

Usage:
  .venv/bin/python scripts/fill_audit.py [runs/paper/events-*.jsonl]
"""
from __future__ import annotations

import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(paths: list[str]) -> list[dict]:
    out = []
    for p in paths:
        try:
            with open(p) as f:
                for line in f:
                    if '"fill_audit"' not in line:
                        continue
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if d.get("kind") == "fill_audit":
                        d["_file"] = Path(p).name
                        out.append(d)
        except OSError:
            continue
    return out


def main() -> int:
    paths = sys.argv[1:] or sorted(glob.glob(str(ROOT / "runs/paper/events-*.jsonl")))
    rows = load(paths)
    if not rows:
        print("No fill_audit records yet.")
        print("They are written by paper_bot (v0.14.0+) when each exit's 1m bar closes,")
        print("so run a live session first — one record per closed trade.")
        return 0

    bad = [r for r in rows if r.get("impossible")]
    fic = sum(r["fiction_r"] for r in bad if r.get("fiction_r") is not None)
    print(f"=== live fill-quality audit — {len(rows)} exits across "
          f"{len({r['_file'] for r in rows})} session file(s) ===\n")
    print(f"  fills inside their own bar (ok) : {len(rows)-len(bad):4d}")
    print(f"  IMPOSSIBLE (outside the bar)    : {len(bad):4d} "
          f"({100*len(bad)/len(rows):.1f}%)")
    if not bad:
        print("\n  No impossible fills. If max_contracts is 1, that is the expected")
        print("  result and the single-lot fix is holding.")
        return 0

    print(f"\n  booked R across those {len(bad)}: "
          f"{sum(r['booked_r'] for r in bad):+.2f}R")
    print(f"  truthful bound                 : "
          f"{sum(r['booked_r'] - (r.get('fiction_r') or 0) for r in bad):+.2f}R")
    print(f"  ==> BROKER FICTION             : {fic:+.2f}R\n")

    per = defaultdict(float)
    for r in bad:
        per[r["_file"]] += r.get("fiction_r") or 0.0
    for k in sorted(per):
        print(f"     {k}: {per[k]:+.2f}R")

    qty = defaultdict(int)
    for r in bad:
        qty[r.get("qty")] += 1
    print(f"\n  by contract qty: {dict(sorted(qty.items(), key=lambda kv: str(kv[0])))}")
    if any(q == 1 for q in qty):
        print("  *** WARNING: an impossible fill on a 1-LOT exit. A split needs qty>=2,")
        print("  *** so the single-lot theory does NOT explain it. Investigate before")
        print("  *** trusting any live R.")
    else:
        print("  All on multi-lot exits — consistent with the SPLIT-stop artifact.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
