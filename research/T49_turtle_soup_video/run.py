"""T49 — mechanical backtest of the "5m turtle soup + displacement, 1:1" model (see PREREG.md).

Standalone runner (not the S6 engine). NQ 1m 2020-01-01 -> latest on disk, 5m bars on the ET clock.
Usage:  python research/T49_turtle_soup_video/run.py  [--out research/T49_turtle_soup_video/results]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.sessions import coarse_of  # noqa: E402

SOURCES = ["data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv"]
START = "2020-01-01"
SPLIT = pd.Timestamp("2023-06-01")
TICK = 0.25
COMM_PTS = 2.86 / 20.0
K_PEND = 6            # bars a turtle soup may wait for displacement (30 min)
LEVEL_LIFE = 288      # 5m bars a swing level stays alive (24h)
SESSION_END = {"ASIA": (2, 0), "LONDON": (9, 30), "NEWYORK": (16, 0)}
GRID_N = [2, 3, 5, 10]
GRID_D = ["atr1", "atr15", "fvg", "fvg_brk", "self05", "self1", "self05_or_fvg"]
SELF_K = {"self05": 0.5, "self1": 1.0, "self05_or_fvg": 0.5}
PRIMARY = (5, "fvg")
VIDEO_MONTHS = [("2025-06-01", "2025-07-01"), ("2025-08-01", "2025-09-01")]


def load_1m() -> pd.DataFrame:
    frames = [pd.read_csv(ROOT / s, parse_dates=["datetime"]) for s in SOURCES if (ROOT / s).exists()]
    df = pd.concat(frames).drop_duplicates("datetime", keep="first").sort_values("datetime")
    df = df[df.datetime >= START].set_index("datetime")
    return df[["open", "high", "low", "close"]]


def to_5m(m1: pd.DataFrame) -> pd.DataFrame:
    b = m1.resample("5min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    tr = np.maximum(b.high - b.low, np.maximum((b.high - b.close.shift()).abs(), (b.low - b.close.shift()).abs()))
    b["atr"] = tr.rolling(14).mean().shift(1)     # prior 14 bars only — no lookahead
    return b


def swings(h, l, n):
    """Boolean arrays: bar j is a swing high/low of strength n (strict left, >= right)."""
    sz = len(h)
    sh = np.zeros(sz, bool); sl = np.zeros(sz, bool)
    for j in range(n, sz - n):
        if h[j] > h[j - n:j].max() and h[j] >= h[j + 1:j + n + 1].max():
            sh[j] = True
        if l[j] < l[j - n:j].min() and l[j] <= l[j + 1:j + n + 1].min():
            sl[j] = True
    return sh, sl


def is_disp(kind, side, j, o, h, l, c, atr, ts_bar):
    """side=-1 short (bearish displacement), +1 long."""
    body = (c[j] - o[j]) * side
    if body <= 0:
        return False
    if kind.startswith("self"):
        return kind == "self05_or_fvg" and ((h[j] < l[j - 2]) if side < 0 else (l[j] > h[j - 2]))
    if kind in ("atr1", "atr15"):
        k = 1.0 if kind == "atr1" else 1.5
        return not np.isnan(atr[j]) and body >= k * atr[j]
    fvg = (h[j] < l[j - 2]) if side < 0 else (l[j] > h[j - 2])
    if kind == "fvg":
        return fvg
    brk = (c[j] < l[ts_bar]) if side < 0 else (c[j] > h[ts_bar])
    return fvg and brk


def signals(b: pd.DataFrame, n: int, disp: str):
    o, h, l, c, atr = (b[x].to_numpy() for x in ("open", "high", "low", "close", "atr"))
    t = b.index
    sh, sl = swings(h, l, n)
    highs, lows, pend, out = [], [], [], []
    for i in range(len(b)):
        # confirm swings whose right side has closed (bar i-1 was the last right-side bar)
        j = i - 1 - n
        if j >= 0:
            if sh[j]: highs.append((h[j], j))
            if sl[j]: lows.append((l[j], j))
        highs = [x for x in highs if i - x[1] <= LEVEL_LIFE]
        lows = [x for x in lows if i - x[1] <= LEVEL_LIFE]
        # advance pending setups (displacement must come AFTER the turtle-soup bar)
        keep = []
        for p in pend:
            side, lvl, ts_bar, ext = p["side"], p["lvl"], p["ts"], p["ext"]
            if i - ts_bar > K_PEND:
                continue
            ext = max(ext, h[i]) if side < 0 else min(ext, l[i])
            if (side < 0 and c[i] > lvl) or (side > 0 and c[i] < lvl):
                continue                                   # body closed through -> sweep, not soup
            if is_disp(disp, side, i, o, h, l, c, atr, ts_bar):
                out.append(dict(t_sig=t[i] + timedelta(minutes=5), side=side, entry_ref=c[i],
                                stop=ext + side * -TICK if side < 0 else ext - TICK,
                                lvl=lvl, t_ts=t[ts_bar]))
                continue
            p["ext"] = ext
            keep.append(p)
        pend = keep
        # sweeps of highs -> possible bearish turtle soup
        swept = [x for x in highs if h[i] > x[0]]
        if swept:
            top = max(x[0] for x in swept)
            highs = [x for x in highs if h[i] <= x[0]]
            if max(o[i], c[i]) < top:
                if disp in SELF_K and (o[i] - c[i]) >= SELF_K[disp] * (atr[i] if not np.isnan(atr[i]) else 1e9):
                    out.append(dict(t_sig=t[i] + timedelta(minutes=5), side=-1, entry_ref=c[i],
                                    stop=h[i] + TICK, lvl=top, t_ts=t[i]))
                else:
                    pend.append(dict(side=-1, lvl=top, ts=i, ext=h[i]))
        swept = [x for x in lows if l[i] < x[0]]
        if swept:
            bot = min(x[0] for x in swept)
            lows = [x for x in lows if l[i] >= x[0]]
            if min(o[i], c[i]) > bot:
                if disp in SELF_K and (c[i] - o[i]) >= SELF_K[disp] * (atr[i] if not np.isnan(atr[i]) else 1e9):
                    out.append(dict(t_sig=t[i] + timedelta(minutes=5), side=+1, entry_ref=c[i],
                                    stop=l[i] - TICK, lvl=bot, t_ts=t[i]))
                else:
                    pend.append(dict(side=+1, lvl=bot, ts=i, ext=l[i]))
    return out


def session_end(dt: datetime, sess: str) -> datetime:
    hh, mm = SESSION_END[sess]
    end = dt.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return end if end > dt else end + timedelta(days=1)


def simulate(sig, m1_t, m1_h, m1_l, m1_c, be=False, flip=False):
    side = -sig["side"] if flip else sig["side"]
    entry = sig["entry_ref"] + side * TICK
    R = abs(entry - sig["stop"]) if not flip else abs(sig["entry_ref"] - sig["stop"]) + TICK
    stop = entry - side * R
    tp = entry + side * R
    sess = coarse_of(sig["t_sig"])
    end = session_end(sig["t_sig"], sess)
    a = np.searchsorted(m1_t, np.datetime64(sig["t_sig"]))
    z = np.searchsorted(m1_t, np.datetime64(end))
    if z <= a:
        return None
    hi, lo, cl = m1_h[a:z], m1_l[a:z], m1_c[a:z]
    ambiguous = False
    kind, px = "time", cl[-1]
    cur_stop = stop
    armed_at = None
    for k in range(len(hi)):
        if be and armed_at is not None and k > armed_at:
            cur_stop = entry
        hit_s = lo[k] <= cur_stop if side > 0 else hi[k] >= cur_stop
        hit_t = hi[k] >= tp if side > 0 else lo[k] <= tp
        if hit_s and hit_t:
            ambiguous, kind, px = True, "stop", cur_stop
            break
        if hit_s:
            kind, px = "stop", cur_stop
            break
        if hit_t:
            kind, px = "tp", tp
            break
        if be and armed_at is None and ((hi[k] - entry) * side if side > 0 else (entry - lo[k])) >= 0.5 * R:
            armed_at = k
    gross_pts = (px - entry) * side
    cost = COMM_PTS + TICK + (TICK if kind != "tp" else 0.0)   # entry slip already in `entry`
    return dict(t=sig["t_sig"], sess=sess, side=side, R=R, kind=kind, ambiguous=ambiguous,
                gross_R=gross_pts / R, net_R=(gross_pts - COMM_PTS - (TICK if kind != "tp" else 0)) / R,
                win=gross_pts > 0, loss=gross_pts < 0, cost_pts=cost)


def pick(sigs, nyam_only=False):
    """One trade per session per day: the first signal per (session, session-end)."""
    seen, out = set(), []
    for s in sorted(sigs, key=lambda x: x["t_sig"]):
        sess = coarse_of(s["t_sig"])
        if nyam_only:
            m = s["t_sig"].hour * 60 + s["t_sig"].minute
            if not (570 <= m < 690):
                continue
        key = (sess, session_end(s["t_sig"], sess))
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def summ(tr):
    if not tr:
        return dict(n=0)
    df = pd.DataFrame(tr)
    n = len(df)
    return dict(n=n, wr=round(100 * df.win.mean(), 1), loss_rate=round(100 * df.loss.mean(), 1),
                gross_R=round(df.gross_R.sum(), 1), net_R=round(df.net_R.sum(), 1),
                net_per=round(df.net_R.mean(), 3), med_R_pts=round(df.R.median(), 1),
                amb=int(df.ambiguous.sum()), timeouts=int((df.kind == "time").sum()))


def rows(tr):
    df = pd.DataFrame(tr)
    res = {"ALL": summ(tr)}
    if df.empty:
        return res
    for s in ("ASIA", "LONDON", "NEWYORK"):
        res[s] = summ(df[df.sess == s].to_dict("records"))
    return res


def git_hash():
    try:
        h = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = subprocess.call(["git", "diff", "--quiet", "HEAD"], cwd=ROOT) != 0
        return h + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research/T49_turtle_soup_video/results"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    m1 = load_1m()
    b5 = to_5m(m1)
    m1_t = m1.index.to_numpy(); m1_h, m1_l, m1_c = (m1[x].to_numpy() for x in ("high", "low", "close"))
    sim = lambda s, **kw: simulate(s, m1_t, m1_h, m1_l, m1_c, **kw)  # noqa: E731
    report = dict(code=git_hash(), data_first=str(m1.index[0]), data_last=str(m1.index[-1]), cells={})
    rng = np.random.default_rng(49)
    for n in GRID_N:
        for d in GRID_D:
            sigs = signals(b5, n, d)
            sess_tr = [x for x in (sim(s) for s in pick(sigs)) if x]
            nyam_tr = [x for x in (sim(s) for s in pick(sigs, nyam_only=True)) if x]
            cell = dict(sessions=rows(sess_tr), nyam=summ(nyam_tr),
                        nyam_IS=summ([x for x in nyam_tr if x["t"] < SPLIT]),
                        nyam_HO=summ([x for x in nyam_tr if x["t"] >= SPLIT]))
            if (n, d) == PRIMARY:
                be_tr = [x for x in (sim(s, be=True) for s in pick(sigs, nyam_only=True)) if x]
                cell["nyam_BE"] = summ(be_tr)
                # null: same entry times and stop distance, coin-flip direction
                null = []
                for s in pick(sigs, nyam_only=True):
                    x = sim(s, flip=bool(rng.integers(2)))
                    if x: null.append(x)
                cell["nyam_null_coinflip"] = summ(null)
                cell["nyam_by_year"] = {str(y): summ([x for x in nyam_tr if x["t"].year == y])
                                        for y in sorted({x["t"].year for x in nyam_tr})}
                cell["sessions_IS"] = rows([x for x in sess_tr if x["t"] < SPLIT])
                cell["sessions_HO"] = rows([x for x in sess_tr if x["t"] >= SPLIT])
                cell["video_months_nyam"] = {f"{lo[:7]}": summ([x for x in nyam_tr
                                             if pd.Timestamp(lo) <= x["t"] < pd.Timestamp(hi)])
                                             for lo, hi in VIDEO_MONTHS}
                # rolling 1-month windows: how often does a month show >= 70%?
                dfm = pd.DataFrame(nyam_tr)
                dfm["ym"] = dfm.t.dt.to_period("M")
                g = dfm.groupby("ym").win.agg(["mean", "count"])
                cell["months_ge70pct"] = dict(months=int(len(g)), ge70=int((g["mean"] >= 0.70).sum()),
                                              median_month_wr=round(100 * g["mean"].median(), 1))
                pd.DataFrame(nyam_tr).to_csv(out / "primary_nyam_trades.csv", index=False)
                pd.DataFrame(sess_tr).to_csv(out / "primary_session_trades.csv", index=False)
            report["cells"][f"N{n}_{d}"] = cell
            s = cell["nyam"]
            print(f"N={n:<2} {d:8} NY-AM n={s.get('n',0):5} WR={s.get('wr',0):5}% net={s.get('net_R',0):7} "
                  f"per={s.get('net_per',0):6} | IS WR {cell['nyam_IS'].get('wr')} HO WR {cell['nyam_HO'].get('wr')}",
                  flush=True)
    (out / "results.json").write_text(json.dumps(report, indent=1, default=str))
    print("wrote", out / "results.json")


if __name__ == "__main__":
    main()
