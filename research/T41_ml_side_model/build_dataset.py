"""T41 Phase 0 — build the side-model dataset from fresh engine runs (no engine change).

One row = one S6 trade (Tier A: Asia + London from config/current.yaml) or one S6-rules trade in
New York (Tier A-NY: config/t31_ny_c2.yaml). Label y = 1 if the trade's side reached its 1R target
first (outcome win), 0 if the stop printed first (loss), NaN for flats (session-end flatten,
data end) — the engine's own outcome, never re-derived (PLAN §3.1).

DECISION POINT (deviation from PLAN §1.2, documented in prereg_phase1.md): the close of the LAST
COMPLETED BAR BEFORE THE FILL BAR (index d = fill_idx - 1). Everything about the setup, breakout and
the exact swing stop is known there: the engine resolves the stop at the touch from
recent[:-1] = bars <= d. Live this is "re-score the resting order at every bar close while it is
pending" (no intrabar scoring). No feature reads the fill bar or anything later.

Group B (shadow-ledger flow, 120-min window) is read from a second engine run with
`setup_flow_source: setups` (gate off), which must reproduce the OFF run trade for trade.

Usage:
  .venv/bin/python research/T41_ml_side_model/build_dataset.py              # real bars, 2020 -> reserve
  .venv/bin/python research/T41_ml_side_model/build_dataset.py --synthetic 1  # sign-randomised (martingale)
                                                                                # bars, IS window only
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timedelta, date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES      # noqa: E402
from scripts.signal_scanner import Bar                    # noqa: E402
from scripts.backtest_sim import run                      # noqa: E402
from scripts.version_report import RESERVE, SPLIT         # noqa: E402
from src.version import code_version                      # noqa: E402

EPOCH = datetime(2020, 1, 1)
EXT = ROOT / "research/brainstorm_2026-10-05/work/regime/ext"
CAL = ROOT / "research/T37/D_events/data/calendar_days.csv"
YEN = ROOT / "research/T37/E_yen/data/DEXJPUS_raw.csv"
FLOW_WIN = 120
CELLS = [("S6", "config/current.yaml"), ("NY", "config/t31_ny_c2.yaml")]
WIN_START = {"ASIA": 20 * 60, "LONDON": 2 * 60, "NEWYORK": 9 * 60 + 30}

GROUP_A = ["side", "mkt_asia", "mkt_london", "mkt_ny", "min_into_win", "dow",
           "R_pts", "R_v", "v_rel", "setup_rng_v", "setup_body", "setup_wick", "setup_closepos",
           "setup_vol_rel", "depth20_v", "depth60_v", "brk_rng_v", "brk_body", "brk_disp_v",
           "brk_vol_rel", "bars_setup_brk", "bars_brk_dec", "run_since_brk_R",
           "fvg_size_v", "fvg_eaten", "fvg_age", "fvg_attempts", "fvg_kind_s",
           "mom15_v", "mom60_v", "mom240_v", "rv_ratio", "vol_asym30_s", "amihud_ratio",
           "night_ret_v", "night_pos_s", "prior_pos_s", "prior_close_dist_d",
           "sma20_dist_d", "sma150_dist_d", "sma20_slope_d", "prior_rth_ret_d", "prior_rng_rel"]
GROUP_B = ["flow_n_same", "flow_n_opp", "flow_wr_same", "flow_wr_opp", "flow_res_same", "flow_res_opp"]
GROUP_D = ["vix", "vix9d_vix", "vix_vix3m", "vxn_vix", "vvix", "skew", "dix", "gex_pct",
           "d2s10s_5d", "dxy_20d", "jpy_5d", "ev_any", "ev_cpi_nfp", "ev_fomc", "ev_earn",
           "days_to_opex", "month"]


# ----------------------------------------------------------------------------- bars
def to_arrays(bars):
    T = np.array([int((b.dt - EPOCH).total_seconds() // 60) for b in bars], dtype=np.int64)
    O = np.array([b.o for b in bars]); H = np.array([b.h for b in bars])
    L = np.array([b.l for b in bars]); C = np.array([b.c for b in bars]); V = np.array([b.v for b in bars])
    return T, O, H, L, C, V


def synthetic_bars(bars, seed):
    """Martingale bars: each bar's moves relative to the previous close get a random sign
    (high/low swapped on a flip). Ranges, gaps, volume and timestamps are kept; any directional
    dependence (and therefore any real side signal) is destroyed."""
    rng = np.random.default_rng(seed)
    out, prev_real, prev_new = [], bars[0].o, bars[0].o
    for b in bars:
        s = 1.0 if rng.random() < 0.5 else -1.0
        o, h, l, c = (b.o - prev_real, b.h - prev_real, b.l - prev_real, b.c - prev_real)
        if s < 0:
            o, h, l, c = -o, -l, -h, -c
        q = lambda x: round((prev_new + x) * 4) / 4
        nb = Bar(dt=b.dt, o=q(o), h=q(h), l=q(l), c=q(c), v=b.v)
        out.append(nb)
        prev_real, prev_new = b.c, nb.c
    return out


# ----------------------------------------------------------------------------- daily context
def _series(path, col, datecol, fmt=None):
    df = pd.read_csv(path)
    d = pd.to_datetime(df[datecol], format=fmt)
    s = pd.to_numeric(df[col], errors="coerce")
    return pd.Series(s.values, index=d.dt.date).dropna().sort_index()


def daily_context():
    S = {
        "vix": _series(EXT / "VIXCLS.csv", "VIXCLS", "observation_date"),
        "vix9d": _series(EXT / "VIX9D.csv", "CLOSE", "DATE", "%m/%d/%Y"),
        "vix3m": _series(EXT / "VIX3M.csv", "CLOSE", "DATE", "%m/%d/%Y"),
        "vxn": _series(EXT / "VXNCLS.csv", "VXNCLS", "observation_date"),
        "vvix": _series(EXT / "VVIX.csv", "VVIX", "DATE", "%m/%d/%Y"),
        "skew": _series(EXT / "SKEW.csv", "SKEW", "DATE", "%m/%d/%Y"),
        "dix": _series(EXT / "DIX.csv", "dix", "date"),
        "gex": _series(EXT / "DIX.csv", "gex", "date"),
        "t10y2y": _series(EXT / "T10Y2Y.csv", "T10Y2Y", "observation_date"),
        "dxy": _series(EXT / "DTWEXBGS.csv", "DTWEXBGS", "observation_date"),
        "jpy": _series(YEN, "DEXJPUS", "observation_date"),
    }
    cal = pd.read_csv(CAL)
    cal["date"] = pd.to_datetime(cal["date"]).dt.date
    return S, cal


_DCACHE = {}


def last_le(s: pd.Series, d: date, strict=False):
    """Last value dated <= d (or < d when strict). Index is sorted dates."""
    arr = _DCACHE.get(id(s))
    if arr is None:
        arr = _DCACHE[id(s)] = np.array(s.index, dtype="datetime64[D]")
    pos = np.searchsorted(arr, np.datetime64(d, "D"),
                          side="left" if strict else "right") - 1
    return (float(s.iloc[pos]), pos) if pos >= 0 else (np.nan, -1)


def daily_features(S, cal, sd: date):
    """Daily context for the session that ENDS on CME session day sd (18:00 on sd-1 -> 17:00 sd).
    Index closes (VIX family, SKEW, VVIX) at the close of calendar day c = sd-1 (16:15 ET, before
    the 18:00 session start); next-day-published series (DIX/GEX, FRED rates, DXY, USDJPY) strictly
    before c (one extra day of lag; GEX at lag 2 as in T37)."""
    c = sd - timedelta(days=1)
    f = {}
    vix, _ = last_le(S["vix"], c); v9, _ = last_le(S["vix9d"], c); v3, _ = last_le(S["vix3m"], c)
    vxn, _ = last_le(S["vxn"], c)
    f["vix"] = vix
    f["vix9d_vix"] = v9 / vix if vix else np.nan
    f["vix_vix3m"] = vix / v3 if v3 else np.nan
    f["vxn_vix"] = vxn / vix if vix else np.nan
    f["vvix"], _ = last_le(S["vvix"], c)
    f["skew"], _ = last_le(S["skew"], c)
    f["dix"], _ = last_le(S["dix"], c, strict=True)
    g, pos = last_le(S["gex"], c, strict=True)
    if pos >= 252:
        hist = S["gex"].iloc[pos - 252:pos + 1].values
        f["gex_pct"] = float((hist < g).mean())
    else:
        f["gex_pct"] = np.nan

    def chg(key, days, pct):
        x, p = last_le(S[key], c, strict=True)
        if p - days < 0:
            return np.nan
        x0 = float(S[key].iloc[p - days])
        return (x / x0 - 1.0) * 100 if pct else x - x0
    f["d2s10s_5d"] = chg("t10y2y", 5, False)
    f["dxy_20d"] = chg("dxy", 20, True)
    f["jpy_5d"] = chg("jpy", 5, True)
    ev = set(cal.loc[cal["date"] == sd, "type"])
    f["ev_any"] = float(bool(ev - {"OPEX"}))
    f["ev_cpi_nfp"] = float(bool(ev & {"CPI", "NFP"}))
    f["ev_fomc"] = float("FOMC" in ev)
    f["ev_earn"] = float("EARN" in ev)
    opex = sorted(d for d in cal.loc[cal["type"] == "OPEX", "date"] if d >= sd)
    f["days_to_opex"] = float((opex[0] - sd).days) if opex else np.nan
    f["month"] = float(sd.month)
    return f


# ----------------------------------------------------------------------------- sessions
def session_table(T):
    """Per CME session day (bar dt + 6h): first/last bar index. Returns dict sd -> (i0, i1)."""
    sdays = ((T + 6 * 60) // 1440).astype(np.int64)        # days since EPOCH
    change = np.flatnonzero(np.diff(sdays)) + 1
    starts = np.concatenate([[0], change]); ends = np.concatenate([change - 1, [len(T) - 1]])
    return sdays[starts], starts, ends


# ----------------------------------------------------------------------------- engine
def run_cell(bars, cfgp, flow):
    cfg = yaml.safe_load(open(ROOT / cfgp))
    if flow:
        cfg["strategy"].update(setup_flow_source="setups", setup_flow_gate="off",
                               setup_flow_window_min=FLOW_WIN)
    trades, _, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
    return trades


def key(t):
    return (t["fill_dt"], t["side"], t["outcome"], round(t["entry"], 2), round(t["stop"], 2))


# ----------------------------------------------------------------------------- features
def build_rows(trades, arrays, sess, S, cal, cell):
    T, O, H, L, C, V = arrays
    sd_arr, s_start, s_end = sess
    # completed-session stats (index = position in the session list)
    n_s = len(sd_arr)
    s_hi = np.array([H[a:b + 1].max() for a, b in zip(s_start, s_end)])
    s_lo = np.array([L[a:b + 1].min() for a, b in zip(s_start, s_end)])
    s_cl = C[s_end]
    rth_ret = np.full(n_s, np.nan)
    for k, (a, b) in enumerate(zip(s_start, s_end)):
        mod = (T[a:b + 1] % 1440)
        m = (mod >= 9 * 60 + 30) & (mod < 16 * 60)
        if m.any():
            idx = np.flatnonzero(m) + a
            rth_ret[k] = C[idx[-1]] - O[idx[0]]
    s_rng = s_hi - s_lo
    rows = []
    for t in trades:
        s = 1.0 if t["side"] == "long" else -1.0
        fm = int((t["fill_dt"] - EPOCH).total_seconds() // 60)
        fi = int(np.searchsorted(T, fm)); assert T[fi] == fm, "fill bar missing"
        d = fi - 1
        bi = int(np.searchsorted(T, int((t["breakout_dt"] - EPOCH).total_seconds() // 60)))
        si = int(np.searchsorted(T, int((t["setup_dt"] - EPOCH).total_seconds() // 60)))
        assert si <= bi <= d < fi, (t["setup_dt"], t["breakout_dt"], t["fill_dt"])
        k_s = int(np.searchsorted(s_start, d, side="right") - 1)    # session of the decision bar
        sd = (EPOCH + timedelta(days=int(sd_arr[k_s]))).date()
        v = float(np.mean(H[max(0, d - 1439):d + 1] - L[max(0, d - 1439):d + 1]))   # 24h mean bar range
        prev = list(range(max(0, k_s - 150), k_s))                   # completed sessions only
        dr = float(np.mean(s_rng[prev[-20:]])) if prev else np.nan    # 20-session mean daily range
        entry, R = t["entry"], t["r"]
        r = {"cell": cell, "fill_dt": t["fill_dt"], "setup_dt": t["setup_dt"], "dec_dt": EPOCH + timedelta(minutes=int(T[d])),
             "session_day": sd, "side_str": t["side"], "outcome": t["outcome"], "exit_kind": t.get("exit_kind"),
             "rr": t["rr"], "entry": entry, "stop": t["stop"], "tp": t["tp"], "bars_held": t.get("bars_held"),
             "y": 1.0 if t["outcome"] == "win" else (0.0 if t["outcome"] == "loss" else np.nan)}
        # market / time
        hm = t["fill_dt"].hour * 60 + t["fill_dt"].minute
        mkt = "ASIA" if (hm >= 18 * 60 or hm < 2 * 60) else ("LONDON" if hm < 9 * 60 + 30 else "NEWYORK")
        r["market"] = mkt
        r["side"] = s
        r["mkt_asia"], r["mkt_london"], r["mkt_ny"] = float(mkt == "ASIA"), float(mkt == "LONDON"), float(mkt == "NEWYORK")
        dm = int(T[d] % 1440)
        r["min_into_win"] = float((dm - WIN_START[mkt]) % 1440)
        r["dow"] = float((EPOCH + timedelta(minutes=int(T[d]))).weekday())
        # stop / volatility
        r["R_pts"] = R; r["R_v"] = R / v; r["v_rel"] = v / C[d] * 1e4
        # setup candle
        rng = H[si] - L[si]
        r["setup_rng_v"] = rng / v
        r["setup_body"] = abs(C[si] - O[si]) / rng if rng else 0.0
        if s > 0:
            r["setup_wick"] = (min(O[si], C[si]) - L[si]) / rng if rng else 0.0
            r["setup_closepos"] = (C[si] - L[si]) / rng if rng else 0.5
            r["depth20_v"] = (L[max(0, si - 20):si].min() - L[si]) / v
            r["depth60_v"] = (L[max(0, si - 60):si].min() - L[si]) / v
        else:
            r["setup_wick"] = (H[si] - max(O[si], C[si])) / rng if rng else 0.0
            r["setup_closepos"] = (H[si] - C[si]) / rng if rng else 0.5
            r["depth20_v"] = (H[si] - H[max(0, si - 20):si].max()) / v
            r["depth60_v"] = (H[si] - H[max(0, si - 60):si].max()) / v
        med120 = np.median(V[max(0, si - 120):si]) if si > 0 else np.nan
        r["setup_vol_rel"] = V[si] / med120 if med120 else np.nan
        # breakout candle
        brng = H[bi] - L[bi]
        r["brk_rng_v"] = brng / v
        r["brk_body"] = abs(C[bi] - O[bi]) / brng if brng else 0.0
        r["brk_disp_v"] = s * (C[bi] - entry) / v
        medb = np.median(V[max(0, bi - 120):bi])
        r["brk_vol_rel"] = V[bi] / medb if medb else np.nan
        r["bars_setup_brk"] = float(bi - si); r["bars_brk_dec"] = float(d - bi)
        r["run_since_brk_R"] = s * (C[d] - entry) / R
        # FVG (engine fields, all known at the setup)
        r["fvg_size_v"] = (t.get("fvg_size") or np.nan) / v
        r["fvg_eaten"] = t.get("fvg_eaten") if t.get("fvg_eaten") is not None else np.nan
        r["fvg_age"] = t.get("fvg_age_min") if t.get("fvg_age_min") is not None else np.nan
        r["fvg_attempts"] = t.get("fvg_attempts") if t.get("fvg_attempts") is not None else np.nan
        fk = t.get("fvg_kind")
        r["fvg_kind_s"] = s * (1.0 if fk == "up" else (-1.0 if fk == "down" else 0.0))
        # short-term price action up to the decision bar (signed into the trade's direction)
        for k in (15, 60, 240):
            r[f"mom{k}_v"] = s * (C[d] - C[max(0, d - k)]) / v
        rets = np.diff(C[max(0, d - 1440):d + 1])
        r["rv_ratio"] = (np.std(rets[-30:]) / np.std(rets)) if len(rets) > 60 and np.std(rets) else np.nan
        a = max(0, d - 29)
        sv = np.sign(C[a:d + 1] - O[a:d + 1]) * V[a:d + 1]
        r["vol_asym30_s"] = s * sv.sum() / V[a:d + 1].sum() if V[a:d + 1].sum() else 0.0
        am = np.abs(rets) / np.maximum(V[max(0, d - 1440) + 1:d + 1], 1.0)
        r["amihud_ratio"] = (am[-30:].mean() / am.mean()) if len(am) > 60 and am.mean() else np.nan
        # the night so far
        i0 = s_start[k_s]
        r["night_ret_v"] = s * (C[d] - O[i0]) / v
        nh, nl = H[i0:d + 1].max(), L[i0:d + 1].min()
        r["night_pos_s"] = s * (((C[d] - nl) / (nh - nl)) - 0.5) if nh > nl else 0.0
        # prior completed session + daily SMAs of completed session closes
        if prev:
            kp = prev[-1]
            ph, pl, pc = s_hi[kp], s_lo[kp], s_cl[kp]
            r["prior_pos_s"] = s * (((entry - pl) / (ph - pl)) - 0.5) if ph > pl else 0.0
            r["prior_close_dist_d"] = s * (entry - pc) / dr
            closes = s_cl[prev]
            r["sma20_dist_d"] = s * (entry - closes[-20:].mean()) / dr if len(closes) >= 20 else np.nan
            r["sma150_dist_d"] = s * (entry - closes.mean()) / dr if len(closes) >= 150 else np.nan
            r["sma20_slope_d"] = (s * (closes[-20:].mean() - closes[-25:-5].mean()) / dr) if len(closes) >= 25 else np.nan
            r["prior_rth_ret_d"] = s * rth_ret[kp] / dr if not np.isnan(rth_ret[kp]) else np.nan
            r["prior_rng_rel"] = s_rng[kp] / dr
        else:
            for kk in ("prior_pos_s", "prior_close_dist_d", "sma20_dist_d", "sma150_dist_d",
                       "sma20_slope_d", "prior_rth_ret_d", "prior_rng_rel"):
                r[kk] = np.nan
        # Group B — shadow flow at the setup (filled from the flow run, see main)
        for kk in ("flow_n_same", "flow_n_opp", "flow_w_same", "flow_l_same", "flow_w_opp", "flow_l_opp"):
            r[kk] = t.get(kk)
        # Group D
        r.update(daily_features(S, cal, sd))
        rows.append(r)
    df = pd.DataFrame(rows)
    for side in ("same", "opp"):
        w, l = df[f"flow_w_{side}"].astype(float), df[f"flow_l_{side}"].astype(float)
        df[f"flow_wr_{side}"] = (w + 1) / (w + l + 2)
        df[f"flow_res_{side}"] = w + l
    df["flow_n_same"] = df["flow_n_same"].astype(float); df["flow_n_opp"] = df["flow_n_opp"].astype(float)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", type=int, default=0, help="seed for martingale bars (IS window only)")
    a = ap.parse_args()
    hi = SPLIT if a.synthetic else RESERVE
    bars, _ = load_window(EPOCH, hi, SOURCES)
    assert bars[-1].dt < RESERVE, "reserve breached"
    tag = "real"
    if a.synthetic:
        bars = synthetic_bars(bars, a.synthetic); tag = f"synth{a.synthetic}"
    arrays = to_arrays(bars)
    sess = session_table(arrays[0])
    S, cal = daily_context()
    audit = {"code_version": code_version(), "built": datetime.now().isoformat(timespec="seconds"),
             "window": [str(EPOCH), str(bars[-1].dt)], "tag": tag, "cells": {}}
    frames = []
    for cell, cfgp in CELLS:
        off = run_cell(bars, cfgp, flow=False)
        flo = run_cell(bars, cfgp, flow=True)
        same = [key(x) for x in off] == [key(x) for x in flo]
        print(f"{cell}: OFF {len(off)} trades, flow run {len(flo)}, identical={same}", flush=True)
        assert same, "flow ledger changed trades"
        c = {"n_trades": len(off), "flow_identical": same}
        if tag == "real" and cell == "S6":   # identity vs the dashboard projection (PLAN §3.3-9)
            F = json.loads((ROOT / "dashboard/data/versions.json").read_text())["trade_fields"]
            js = [dict(zip(F, r)) for r in json.loads((ROOT / "dashboard/data/trades_S6.json").read_text())]
            mine = [(int((t["fill_dt"] - EPOCH).total_seconds() // 60), 1 if t["side"] == "short" else -1,
                     ["win", "loss", "flatten"].index(t["outcome"])) for t in off]
            theirs = [(r["fill"], r["side"], r["outcome"]) for r in js]
            mism = sum(x != y for x, y in zip(mine, theirs)) + abs(len(mine) - len(theirs))
            c["dashboard_identity_mismatches"] = mism
            print(f"  identity vs dashboard/data/trades_S6.json: {len(mine)} vs {len(theirs)}, mismatches {mism}")
            assert mism == 0
        audit["cells"][cell] = c
        frames.append(build_rows(flo, arrays, sess, S, cal, cell))
    df = pd.concat(frames, ignore_index=True)
    df["half"] = np.where(df["fill_dt"] < SPLIT, "IS", "HO")
    out = HERE / "features"; out.mkdir(exist_ok=True)
    df.to_parquet(out / f"dataset_{tag}.parquet", index=False)
    # audit: counts and feature completeness (labels are counted for IS only; HO labels untouched here)
    feats = GROUP_A + GROUP_B + GROUP_D
    audit["rows"] = {f"{cell}/{m}/{h}": int(n) for (cell, m, h), n in df.groupby(["cell", "market", "half"]).size().items()}
    isd = df[df["half"] == "IS"]
    audit["is_resolved"] = {m: int(g["y"].notna().sum()) for m, g in isd.groupby("market")}
    audit["is_win_rate"] = {m: round(float(g["y"].mean()), 4) for m, g in isd.groupby("market")}
    audit["nan_share"] = {f: round(float(df[f].isna().mean()), 4) for f in feats if df[f].isna().any()}
    (out / f"audit_{tag}.json").write_text(json.dumps(audit, indent=1, default=str))
    print(json.dumps(audit, indent=1, default=str))


if __name__ == "__main__":
    main()
