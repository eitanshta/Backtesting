"""T44 feature: the opposing run of the FORMING clock-hour candle at the setup candle's close.

Definitions (see PREREG.md):
  hour      = the ET clock hour containing the setup candle, floor(bar.dt, 1h) -- the same
              boundary the engine's htf_c2 (60m) uses (`_htf_start`, anchor 0).
  hour_open = open of the FIRST 1m bar of that hour present in the data.
  short run = max(high of the hour's bars up to and INCLUDING the setup bar) - hour_open
  long  run = hour_open - min(low of the hour's bars up to and including the setup bar)
  vol24     = mean true range of the last 1440 1m bars ending WITH the setup bar (the engine's
              `vol24`, updated before the state machine sees the bar); < 200 TR samples -> NaN.
  rel       = run / vol24  (primary form);  pts = run in points (cousin form).

Only bars with index <= the setup bar's index are read: `feature_at(arrays, i, side)` touches
arrays[..i] only, so truncating the arrays after i cannot change the value (prefix test).
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

EPOCH = datetime(2020, 1, 1)
VOL_WIN, VOL_MIN = 1440, 200
CACHE = Path("/private/tmp/claude-501/-Users-eitanshtainkort-Documents-Backtesting/"
             "7318e9a0-c09b-495d-966a-2ce97e77898f/scratchpad/t44_bars.npz")


def load_arrays():
    """Bars 2020-01-01 -> 2026-10-02 (exclusive) as minute-index + OHLC arrays. Reserve never loaded."""
    from scripts.bar_window import load_window, SOURCES
    RESERVE = datetime(2026, 10, 2)
    if CACHE.exists():
        z = np.load(CACHE)
        A = {k: z[k] for k in ("T", "O", "H", "L", "C")}
    else:
        bars, _ = load_window(EPOCH, RESERVE, SOURCES)
        A = {"T": np.array([int((b.dt - EPOCH).total_seconds() // 60) for b in bars], dtype=np.int64),
             "O": np.array([b.o for b in bars]), "H": np.array([b.h for b in bars]),
             "L": np.array([b.l for b in bars]), "C": np.array([b.c for b in bars])}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        np.savez(CACHE, **A)
    assert A["T"][-1] < int((RESERVE - EPOCH).total_seconds() // 60), "reserve breached"
    return A


def minute_of(dt) -> int:
    return int((dt - EPOCH).total_seconds() // 60)


def feature_at(A, i: int, side: str):
    """(run_pts, vol24, run_rel) at the close of bar i, reading bars [.. i] only."""
    T, O, H, L, C = A["T"], A["O"], A["H"], A["L"], A["C"]
    hs = T[i] - (T[i] % 60)               # EPOCH is midnight, so minute % 60 = clock minute
    j = i
    while j - 1 >= 0 and T[j - 1] >= hs:
        j -= 1
    op = O[j]
    run = (H[j:i + 1].max() - op) if side == "short" else (op - L[j:i + 1].min())
    k0 = max(1, i - VOL_WIN + 1)          # TR needs the previous close
    if i - k0 + 1 < VOL_MIN:
        vol = np.nan
    else:
        h, l, pc = H[k0:i + 1], L[k0:i + 1], C[k0 - 1:i]
        vol = float(np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))).mean())
    return float(run), vol, float(run / vol) if vol and np.isfinite(vol) else np.nan


def all_bars(A):
    """Vectorised over EVERY bar: arrays run_short, run_long, vol24 at each bar's close."""
    T, O, H, L, C = A["T"], A["O"], A["H"], A["L"], A["C"]
    n = len(T)
    hour = T // 60
    new = np.ones(n, bool); new[1:] = hour[1:] != hour[:-1]
    gid = np.cumsum(new) - 1
    starts = np.flatnonzero(new)
    op = O[starts][gid]
    # running max/min inside each hour group
    rmax = np.empty(n); rmin = np.empty(n)
    for s, e in zip(starts, np.append(starts[1:], n)):
        rmax[s:e] = np.maximum.accumulate(H[s:e]); rmin[s:e] = np.minimum.accumulate(L[s:e])
    tr = np.full(n, np.nan)
    tr[1:] = np.maximum(H[1:] - L[1:], np.maximum(np.abs(H[1:] - C[:-1]), np.abs(L[1:] - C[:-1])))
    cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(tr))])
    idx = np.arange(n)
    k0 = np.maximum(1, idx - VOL_WIN + 1)
    cnt = idx - k0 + 1
    vol = (cs[idx + 1] - cs[k0]) / np.maximum(cnt, 1)
    vol[cnt < VOL_MIN] = np.nan
    return rmax - op, op - rmin, vol
