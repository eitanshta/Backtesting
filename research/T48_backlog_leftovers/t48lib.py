"""T48 shared helpers (WO#1): bars loader (reserve-asserted), base lists (allowed columns ONLY), flag writer.

OUTCOME-FREE: the base lists are read with usecols = ALLOWED; no outcome column (net_rr, rr, outcome, exit_kind,
tp, stop, bars_held) is ever loaded by this module.
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

LOAD_FROM = datetime(2019, 12, 1)
RESERVE = datetime(2026, 10, 2)
SPLIT = pd.Timestamp("2023-06-01")
SCRATCH = Path("/private/tmp/claude-501/-Users-eitanshtainkort-Documents-Backtesting/"
               "8f1e0341-ba23-4cc3-8c4a-13b68db2adbf/scratchpad/t48")
CACHE = SCRATCH / "bars.npz"
BASE = ROOT / "research" / "T45_range_used" / "runs"
MARKETS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2"}
ALLOWED = ["setup_dt", "fill_dt", "exit_dt", "side", "market", "entry", "r", "vol24"]
FORBIDDEN = {"net_rr", "rr", "outcome", "exit_kind", "tp", "stop", "bars_held"}


def load_bars():
    """1m bars 2019-12-01 <= dt < 2026-10-02 from data/NQ_1m_10yr.csv + data/NQ_1m_oos.csv (first-seen wins)."""
    if CACHE.exists():
        z = np.load(CACHE)
        A = {k: z[k] for k in ("dt", "o", "h", "l", "c")}
    else:
        from scripts.bar_window import load_window, SOURCES
        bars, per_file = load_window(LOAD_FROM, RESERVE, SOURCES)
        print("bars per file", per_file)
        A = {"dt": np.array([b.dt for b in bars], dtype="datetime64[m]"),
             "o": np.array([b.o for b in bars]), "h": np.array([b.h for b in bars]),
             "l": np.array([b.l for b in bars]), "c": np.array([b.c for b in bars])}
        SCRATCH.mkdir(parents=True, exist_ok=True)
        np.savez(CACHE, **A)
    assert A["dt"][0] >= np.datetime64(LOAD_FROM, "m")
    assert A["dt"][-1] < np.datetime64(RESERVE, "m"), "RESERVE BREACHED"
    print(f"bars: {len(A['dt'])}  first {A['dt'][0]}  last {A['dt'][-1]}  (< {RESERVE:%Y-%m-%d} asserted)")
    return A


def load_base(mk: str) -> pd.DataFrame:
    p = BASE / f"{MARKETS[mk]}.csv"
    T = pd.read_csv(p, usecols=ALLOWED, parse_dates=["setup_dt", "fill_dt", "exit_dt"])
    assert not (set(T.columns) & FORBIDDEN)
    assert (T.market == mk).all()
    assert T.fill_dt.max() < pd.Timestamp(RESERVE)
    T["half"] = np.where(T.fill_dt < SPLIT, "IS", "HO")
    T["year"] = T.fill_dt.dt.year
    return T


def write_trade_flags(path: Path, T: pd.DataFrame, mask, label: str):
    """One row [S, S+1min) per flagged base trade, side = the trade's side."""
    sub = T.loc[np.asarray(mask, bool)].sort_values("setup_dt")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_et", "end_et", "side", "label"])
        for s, sd in zip(sub.setup_dt, sub.side):
            w.writerow([s.strftime("%Y-%m-%d %H:%M:%S"), (s + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
                        sd, label])
    return len(sub)


def side_half_counts(T: pd.DataFrame, mask) -> dict:
    m = np.asarray(mask, bool)
    out = {}
    for h in ("ALL", "IS", "HO"):
        hm = np.ones(len(T), bool) if h == "ALL" else (T.half == h).values
        out[h] = {"n": int(hm.sum()), "k": int((m & hm).sum()),
                  "k_long": int((m & hm & (T.side == "long").values).sum()),
                  "k_short": int((m & hm & (T.side == "short").values).sum()),
                  "n_long": int((hm & (T.side == "long").values).sum()),
                  "n_short": int((hm & (T.side == "short").values).sum())}
    return out
