"""T45 feature — range used = (trading-day high - low so far) / ADR_N.

Definitions (see PREREG.md):
- Trading day (TD): starts 18:00 ET and ends 17:00 ET the next calendar day; a 1m bar labelled dt
  (bar OPEN time, ET naive) belongs to TD date(dt + 6h). Sunday 18:00 opens Monday's TD.
- Day range so far at bar i = max(high) - min(low) over the bars of i's TD with label <= dt_i
  (bar i included: it has closed when the engine processes it).
- ADR_N(TD) = mean of (high - low) of the N prior COMPLETED trading days that have bars (every such
  day counts, holiday-shortened ones included).
- range_used(i) = day range so far at bar i / ADR_N(TD of i).
- Decision time = the SETUP candle (the engine's bar.dt at setup install = trades.csv setup_dt, the
  same instant the engine's ext_flags_file is matched on). So feature(setup_dt) uses bars with
  label <= setup_dt only.

Bars: 2019-11-01 -> 2026-10-02 (exclusive). Nov-Dec 2019 are read ONLY as ADR look-back input; no
trade before 2020-01-01 exists in the base runs. Bars from 2026-10-02 (reserve) are never loaded.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES   # noqa: E402

LOAD_FROM = datetime(2019, 11, 1)
RESERVE = datetime(2026, 10, 2)
NS = (20, 10)          # primary ADR20, cousin ADR10


def load_bars(hi=RESERVE):
    bars, _ = load_window(LOAD_FROM, hi, SOURCES)
    assert bars[-1].dt < RESERVE, "reserve breached"
    dt = np.array([b.dt for b in bars], dtype="datetime64[m]")
    h = np.array([b.h for b in bars]); l = np.array([b.l for b in bars])
    return dt, h, l


def td_of(dt64):
    return (dt64 + np.timedelta64(6, "h")).astype("datetime64[D]")


def compute(dt, h, l, ns=NS):
    """Per-bar range_used for each N in ns. Vectorised; causal by construction (cummax within TD,
    ADR from strictly earlier TDs)."""
    td = td_of(dt)
    starts = np.r_[0, np.flatnonzero(td[1:] != td[:-1]) + 1]
    ends = np.r_[starts[1:], len(td)]
    ntd = len(starts)
    lab = np.repeat(np.arange(ntd), ends - starts)
    hi = np.maximum.reduceat(h, starts); lo = np.minimum.reduceat(l, starts)
    full = hi - lo                                            # completed range of each TD
    # running high / low within TD
    rh = np.empty_like(h); rl = np.empty_like(l)
    for s, e in zip(starts, ends):
        rh[s:e] = np.maximum.accumulate(h[s:e]); rl[s:e] = np.minimum.accumulate(l[s:e])
    so_far = rh - rl
    out = {"so_far": so_far, "td": td}
    cs = np.r_[0.0, np.cumsum(full)]
    for n in ns:
        adr = np.full(ntd, np.nan)
        k = np.arange(ntd)
        ok = k >= n
        adr[ok] = (cs[k[ok]] - cs[k[ok] - n]) / n             # mean of TDs k-n .. k-1
        out[f"adr{n}"] = adr[lab]
        out[f"ru{n}"] = so_far / adr[lab]
    return out


def naive_at(dt, h, l, t, n):
    """Independent re-implementation on a PREFIX (bars with label <= t only), loop-based."""
    m = dt <= np.datetime64(t, "m")
    dt, h, l = dt[m], h[m], l[m]
    td = td_of(dt)
    cur = td[-1]
    sel = td == cur
    so_far = h[sel].max() - l[sel].min()
    prior = np.unique(td[td < cur])[-n:]
    assert len(prior) == n
    rngs = [h[td == d].max() - l[td == d].min() for d in prior]
    return so_far / (sum(rngs) / n)


def value_at(dt, feat, t):
    i = int(np.searchsorted(dt, np.datetime64(t, "m"), side="right")) - 1
    return feat[i], dt[i]


def flag_intervals(dt, ru, thr):
    """Half-open [start_et, end_et) per TD from the first bar with ru >= thr to the TD end (18:00 ET of
    the TD date; ru is non-decreasing within a TD, so the flag never switches off inside a TD)."""
    td = td_of(dt)
    hit = np.flatnonzero(np.nan_to_num(ru, nan=-1.0) >= thr)
    rows = []
    if not len(hit):
        return rows
    first = np.r_[True, td[hit][1:] != td[hit][:-1]]
    for i in hit[first]:
        end = (td[i].astype("datetime64[m]") + np.timedelta64(18 * 60, "m"))
        rows.append((str(dt[i]).replace("T", " "), str(end).replace("T", " ")))
    return rows
