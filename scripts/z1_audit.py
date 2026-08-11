"""Aggregate the live Z1 fill-bar audit — does the backtest's same-bar TP survive?

THE QUESTION. On the fill bar the backtest has only that bar's OHLC, so when the
bar's range reaches the TP it books +1R without knowing whether that extreme
printed BEFORE or AFTER the entry filled. Those trades are 16-18% of all trades
but carry 64-70% of ALL backtest R, and the two defensible resolutions differ by
~210R after costs on a single half — enough to flip the strategy's sign. 1m OHLC
cannot settle it. Live fills CAN, for free: paper_bot logs a `z1` record when each
fill's bar completes, saying what the backtest would have booked and what actually
happened. This script pools those records.

  would_book_tp = the fill bar reached the TP and did NOT reach the stop
                  => the BACKTEST scores this +1.00R
  CONFIRMED     = we really did exit at TP inside that bar
  ILLUSORY      = we did not (still open, or exited some other way)

The CONFIRMED share is the credit fraction the backtest is implicitly assuming to
be 100%. `guard_ok` splits it by whether the bar opened at/through the entry (the
subset the v0.10.0 "guard" mode credits).

Usage:
  .venv/bin/python scripts/z1_audit.py [runs/paper/events-*.jsonl]
"""
from __future__ import annotations

import glob
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        try:
            with open(p) as f:
                for line in f:
                    line = line.strip()
                    if not line or '"z1"' not in line:
                        continue
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if d.get("kind") == "z1":
                        d["_file"] = Path(p).name
                        rows.append(d)
        except OSError:
            continue
    return rows


def main() -> int:
    paths = sys.argv[1:] or sorted(glob.glob(str(ROOT / "runs/paper/events-*.jsonl")))
    rows = load(paths)
    if not rows:
        print("No z1 records found yet.")
        print("They are written by paper_bot (v0.12.0+) once a fill's 1m bar closes,")
        print("so run a live session first — roughly 1 record per filled trade.")
        return 0

    same_bar = [r for r in rows if r.get("would_book_tp")]
    conf = [r for r in same_bar if r.get("verdict") == "CONFIRMED"]
    print(f"=== Z1 live fill-bar audit — {len(rows)} filled trades across "
          f"{len({r['_file'] for r in rows})} session file(s) ===\n")
    print(f"  backtest would book a SAME-BAR TP : {len(same_bar):4d} "
          f"({100*len(same_bar)/len(rows):.1f}% of fills)")
    if not same_bar:
        print("\n  No same-bar-TP cases yet — nothing to decide. Keep accumulating.")
        return 0

    share = 100 * len(conf) / len(same_bar)
    print(f"    CONFIRMED (really exited TP in that bar) : {len(conf):4d} ({share:.1f}%)")
    print(f"    ILLUSORY  (did not)                     : "
          f"{len(same_bar)-len(conf):4d} ({100-share:.1f}%)")
    print(f"\n  => the backtest assumes this credit fraction is 100%; "
          f"live says {share:.1f}%")

    for flag, name in ((True, "bar OPENED at/through entry  (guard credits these)"),
                       (False, "bar opened on the far side   (guard defers these)")):
        sub = [r for r in same_bar if bool(r.get("guard_ok")) is flag]
        if not sub:
            continue
        c = sum(1 for r in sub if r.get("verdict") == "CONFIRMED")
        print(f"     {name}: {c}/{len(sub)} confirmed ({100*c/len(sub):.0f}%)")

    print("\n  what the ILLUSORY ones actually did:")
    for k, v in Counter(r.get("actual_exit") for r in same_bar
                        if r.get("verdict") == "ILLUSORY").most_common():
        print(f"     {str(k):12s} {v}")

    n = len(same_bar)
    print(f"\n  NOTE on power: at n={n} the 95% CI on the credit fraction is roughly "
          f"+/-{196*(0.25/n)**0.5:.0f}pt.")
    if n < 30:
        print("  That is too wide to act on — keep running sessions. ~30+ cases before "
              "reading anything into it, per the project's own noise-floor discipline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
