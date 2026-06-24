"""Analyze persisted run logs: slice win-rate & net-R by trade features, with
TRAIN/TEST columns side-by-side so a discriminator only counts if it holds in
BOTH halves (the anti-overfitting guard). Also compares configs (cross-run).

Reads reports/<run>/trades.csv (the columns backtest_sim/paper_sim write).

Usage:
  python scripts/analyze.py reports/<run>/ --train-end 2026-02-01     # slice + OOS
  python scripts/analyze.py reports/<runA>/ reports/<runB>/ --compare # cross-config
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def _dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).strip())
    except Exception:
        return None


def load(run_dir):
    p = Path(run_dir) / "trades.csv"
    out = []
    with p.open() as f:
        for row in csv.DictReader(f):
            try:
                rr = float(row["rr"])
                r = float(row["r"])
            except Exception:
                continue
            fill = _dt(row.get("fill_ts_et"))
            setup = _dt(row.get("setup_dt"))
            brk = _dt(row.get("breakout_dt"))
            t = dict(side=row["side"], r=r, rr=rr, outcome=row["outcome"],
                     fill=fill, hour=fill.hour if fill else None,
                     weekday=fill.strftime("%a") if fill else None,
                     bars_held=int(row["bars_held"]) if row.get("bars_held") else None,
                     setup_age=int((brk - setup).total_seconds() // 60) if (brk and setup) else None,
                     wait=int((fill - brk).total_seconds() // 60) if (fill and brk) else None)
            out.append(t)
    return out


def stats(trades):
    w = sum(1 for t in trades if t["outcome"] == "win")
    l = sum(1 for t in trades if t["outcome"] == "loss")
    wr = w / (w + l) * 100 if (w + l) else 0.0
    return len(trades), wr, sum(t["rr"] for t in trades)


def _rbucket(r):
    for hi, lab in [(10, "08-10"), (13, "10-13"), (18, "13-18"), (25, "18-25")]:
        if r < hi:
            return lab
    return "25+"


def _agebucket(a):
    if a is None:
        return "?"
    for hi, lab in [(3, "0-2"), (6, "3-5"), (11, "6-10"), (21, "11-20")]:
        if a < hi:
            return lab
    return "21+"


FEATURES = {
    "side": lambda t: t["side"],
    "hour_ET": lambda t: f"{t['hour']:02d}" if t["hour"] is not None else "?",
    "weekday": lambda t: t["weekday"] or "?",
    "R_pts": lambda t: _rbucket(t["r"]),
    "setup_age_min": lambda t: _agebucket(t["setup_age"]),
    "wait_min": lambda t: _agebucket(t["wait"]),
}


def slice_report(trades, train_end):
    train = [t for t in trades if t["fill"] and t["fill"] < train_end] if train_end else trades
    test = [t for t in trades if t["fill"] and t["fill"] >= train_end] if train_end else []
    n, wr, nr = stats(trades)
    tn, twr, tnr = stats(train)
    en, ewr, enr = stats(test)
    print(f"OVERALL  all: n={n} WR={wr:.1f}% netR={nr:+.1f}", end="")
    if train_end:
        print(f"   |  TRAIN(<{train_end:%Y-%m-%d}): n={tn} WR={twr:.1f}% netR={tnr:+.1f}"
              f"   |  TEST(>=): n={en} WR={ewr:.1f}% netR={enr:+.1f}")
    else:
        print()
    for fname, fn in FEATURES.items():
        print(f"\n[{fname}]    {'value':>8} | {'TRAIN  n / WR% / netR':>24} | {'TEST  n / WR% / netR':>24}")
        groups = sorted(set(fn(t) for t in trades))
        for g in groups:
            gt = [t for t in train if fn(t) == g]
            ge = [t for t in test if fn(t) == g]
            a, awr, anr = stats(gt)
            b, bwr, bnr = stats(ge)
            mark = ""
            if a >= 30 and b >= 15:
                if awr >= 58 and bwr >= 58:
                    mark = "  <== high-WR BOTH"
                elif awr <= 48 and bwr <= 48:
                    mark = "  <== low-WR BOTH (drop?)"
            print(f"{'':>13}{g:>8} | {a:>6} /{awr:>5.1f} /{anr:>+7.1f} | {b:>6} /{bwr:>5.1f} /{bnr:>+7.1f}{mark}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", help="one run dir (slice) or several (--compare)")
    ap.add_argument("--train-end", type=lambda s: datetime.fromisoformat(s), default=None)
    ap.add_argument("--compare", action="store_true")
    args = ap.parse_args()

    if args.compare or len(args.runs) > 1:
        print(f"{'run':<55} {'n':>6} {'WR%':>6} {'netR':>8}")
        for r in args.runs:
            n, wr, nr = stats(load(r))
            print(f"{Path(r).name:<55} {n:>6} {wr:>5.1f}% {nr:>+8.1f}")
        return
    slice_report(load(args.runs[0]), args.train_end)


if __name__ == "__main__":
    main()
