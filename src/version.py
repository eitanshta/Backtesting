"""Execution-code version — stamped into every backtest/sim report so a report
maps back to the exact code that produced it.

BUMP `STRATEGY_VERSION` on every commit that changes execution behaviour, and put
the new version in the commit message. `code_version()` also appends the short
git hash (+ "-dirty" if the tree has uncommitted changes), so a report can be
traced to an exact commit even between version bumps.

CHANGELOG
  0.1.0  first versioned build: winning config (extreme stop, same_side_replace,
         vol-cap 2.0, vol-gate 7.75, R-floor 8); per-run persistence; perf module.
  0.1.1  OOS/cross-config analysis tool (scripts/analyze.py), backtest_sim OOS
         date-slicing, overext_filter research option (off; didn't bank in-engine).
  0.1.2  be_r breakeven-stop research option (off). 60%-win-rate goal concluded a
         structural ceiling: WR is ~53-55%; no lever reaches 60% without cutting R.
  0.1.3  scripts/multi_ticker.py (cross-ticker generalization via Databento).
         OOS: edge survives but config partly overfit; cross-ticker: works on
         NQ+ES, marginal GC, FAILS on RTY+YM (large-cap-index edge, not universal).
  0.1.4  Clean proven baseline: every param OOS-justified one-at-a-time (CONFIG.md).
         Dropped redundant max_r_pts; swing REJECTED, vol-cap PROMOTED (lower DD).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

STRATEGY_VERSION = "0.1.1"
_ROOT = Path(__file__).resolve().parent.parent


def git_hash() -> str | None:
    try:
        h = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=_ROOT,
            stderr=subprocess.DEVNULL).decode().strip()
        dirty = subprocess.call(
            ["git", "diff", "--quiet"], cwd=_ROOT,
            stderr=subprocess.DEVNULL) != 0
        return h + ("-dirty" if dirty else "")
    except Exception:
        return None


def code_version() -> str:
    """e.g. 'v0.1.0+21b8201' or 'v0.1.0+21b8201-dirty' or 'v0.1.0' (no git)."""
    h = git_hash()
    return f"v{STRATEGY_VERSION}" + (f"+{h}" if h else "")
