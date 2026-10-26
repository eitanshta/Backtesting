"""Definition-check sample (optimize-research skill, "Definition check"): ~10 flagged + ~10 unflagged base
trades, WITHOUT outcomes, for the user to eyeball on the trade-review dashboard before any result is computed.

  .venv/bin/python scripts/definition_sample.py --features research/T46_x/features.csv --value-col ru20 \\
      --threshold 0.5994 [--below] [--n 10] [--seed 1] --out research/T46_x/definition_sample.csv
  .venv/bin/python scripts/definition_sample.py --features feats.csv --value-col run_rel --flag-col flagged --out ...

Input: one row per base trade with setup_dt, side, market (fill_dt optional) and the feature column; the flag
is `value >= threshold` (`--below`: `value <= threshold`) or an existing 0/1 / true/false column.
Output columns (the sample file format the skill names):
  setup_dt, fill_dt, market, side, feature, value, threshold, flagged, matches_idea, note
`matches_idea` and `note` are left blank for the reviewer (y / n + why). Outcome columns (net_rr, rr,
outcome, exit_*, tp, ...) are never written, even when present in the input: the sample must not show results.
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

OUT_COLS = ["setup_dt", "fill_dt", "market", "side", "feature", "value", "threshold", "flagged",
            "matches_idea", "note"]
TRUE = {"1", "true", "yes", "y", "t"}


def sample(rows, value_col, threshold=None, flag_col=None, below=False, n=10, seed=1):
    """Return n flagged + n unflagged rows (fewer if a group is smaller), sorted by setup_dt."""
    def flagged(r):
        if flag_col:
            return str(r[flag_col]).strip().lower() in TRUE
        v = float(r[value_col])
        return v <= threshold if below else v >= threshold

    rng = random.Random(seed)
    fl = [r for r in rows if flagged(r)]
    un = [r for r in rows if not flagged(r)]
    pick = [(r, True) for r in rng.sample(fl, min(n, len(fl)))] + \
           [(r, False) for r in rng.sample(un, min(n, len(un)))]
    out = [{"setup_dt": r["setup_dt"], "fill_dt": r.get("fill_dt", ""), "market": r.get("market", ""),
            "side": r["side"], "feature": value_col, "value": r[value_col],
            "threshold": "" if threshold is None else threshold, "flagged": int(f),
            "matches_idea": "", "note": ""} for r, f in pick]
    return sorted(out, key=lambda x: x["setup_dt"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--features", required=True)
    ap.add_argument("--value-col", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--threshold", type=float)
    g.add_argument("--flag-col")
    ap.add_argument("--below", action="store_true", help="flag when value <= threshold")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = list(csv.DictReader(open(a.features)))
    out = sample(rows, a.value_col, a.threshold, a.flag_col, a.below, a.n, a.seed)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        w.writerows(out)
    print(f"{a.out}: {sum(r['flagged'] for r in out)} flagged + {sum(1 - r['flagged'] for r in out)} unflagged")
    return out


if __name__ == "__main__":
    main()
