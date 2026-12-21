"""T50 — "dumb strategy": fade the daily ATR(20) high/low on the 1-hour chart (IPDATrader video KW29P_geCeY).

Rules (from the video): levels = daily open +/- ATR(20) of daily bars, fixed for the day. Price touches the
upper level -> wait for a bearish 1h close -> sell at that close, stop just above the highest price reached,
target 1.25R. Mirror at the lower level. Any market, any time of day.

Mechanical choices (pre-listed in PREREG.md): day = CME session 18:00-17:00 ET; one short + one long max per
day; the touch bar itself may be the bearish close (`touch_ok`); exit walked on 1m bars, a 1m bar touching
both = loss; time cap 5 days. Costs: commission + 1 tick entry, +1 tick on stop exits.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.sessions import coarse_of  # noqa: E402

SPLIT = pd.Timestamp("2023-06-01")
MARKETS = {  # name: (sources, start, tick, commission_pts)
    "NQ": (["data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv"], "2020-01-01", 0.25, 2.86 / 20),
    "ES": (["data/ES_1m_2020_2026-10.csv"], "2020-01-01", 0.25, 2.86 / 50),
    "6E": (["data/6E_1m_12mo.csv"], "2025-05-27", 0.00005, 2.86 / 125000),
    "6J": (["data/6J_1m_12mo.csv"], "2025-05-27", 0.0000005, 2.86 / 12500000),
    "GC": (["data/GC_1m_12mo.csv"], "2025-05-27", 0.1, 2.86 / 100),
    "CL": (["data/CL_1m_12mo.csv"], "2025-05-27", 0.01, 2.86 / 1000),
}
CELLS = [  # (level base, touch bar may be the entry bar, target R)
    ("open", True, 1.25), ("open", False, 1.25), ("open", True, 1.0),
    ("prevclose", True, 1.25), ("prevclose", False, 1.25), ("prevclose", True, 1.0),
]
PRIMARY = ("open", True, 1.25)
MAX_HOLD = timedelta(days=5)


def load(sources, start):
    df = pd.concat([pd.read_csv(ROOT / s, parse_dates=["datetime"]) for s in sources])
    df = df.drop_duplicates("datetime").sort_values("datetime")
    df = df[df.datetime >= start].set_index("datetime")[["open", "high", "low", "close"]]
    df["tday"] = (df.index + pd.Timedelta(hours=6)).normalize()   # 18:00 ET starts the next trade day
    return df


def daily_levels(m1):
    d = m1.groupby("tday").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                               close=("close", "last"))
    tr = np.maximum(d.high - d.low, np.maximum((d.high - d.close.shift()).abs(),
                                               (d.low - d.close.shift()).abs()))
    d["atr"] = tr.rolling(20).mean().shift(1)          # prior 20 completed days only
    d["prevclose"] = d.close.shift(1)
    return d


def signals(m1, d, base, touch_ok):
    h1 = m1.resample("1h").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                               close=("close", "last"), tday=("tday", "first")).dropna()
    out = []
    for tday, bars in h1.groupby("tday"):
        if tday not in d.index or np.isnan(d.at[tday, "atr"]):
            continue
        ref = d.at[tday, base]
        if np.isnan(ref):
            continue
        up, dn = ref + d.at[tday, "atr"], ref - d.at[tday, "atr"]
        for side in (-1, +1):
            touched, ext = False, None
            for t, b in bars.iterrows():
                hit = b.high >= up if side < 0 else b.low <= dn
                if not touched and hit:
                    touched, ext = True, (b.high if side < 0 else b.low)
                    if not touch_ok:
                        continue
                elif touched:
                    ext = max(ext, b.high) if side < 0 else min(ext, b.low)
                if touched and ((b.close < b.open) if side < 0 else (b.close > b.open)):
                    out.append(dict(t=t + timedelta(hours=1), side=side, entry_ref=b.close, ext=ext,
                                    level=up if side < 0 else dn))
                    break
    return out


def simulate(s, m1_t, H, L, C, tick, comm, tgt, flip=False):
    side = -s["side"] if flip else s["side"]
    entry = s["entry_ref"] + side * tick
    R = abs(s["entry_ref"] - s["ext"]) + 2 * tick
    stop, tp = entry - side * R, entry + side * tgt * R
    a = np.searchsorted(m1_t, np.datetime64(s["t"]))
    z = np.searchsorted(m1_t, np.datetime64(s["t"] + MAX_HOLD))
    if z <= a:
        return None
    hi, lo = H[a:z], L[a:z]
    hs = (lo <= stop) if side > 0 else (hi >= stop)
    ht = (hi >= tp) if side > 0 else (lo <= tp)
    i_s = np.argmax(hs) if hs.any() else len(hs)
    i_t = np.argmax(ht) if ht.any() else len(ht)
    if i_s == len(hs) and i_t == len(ht):
        kind, px = "time", C[z - 1]
    elif i_s <= i_t:
        kind, px = "stop", stop
    else:
        kind, px = "tp", tp
    g = (px - entry) * side
    net = (g - comm - (tick if kind != "tp" else 0)) / R
    return dict(t=s["t"], sess=coarse_of(s["t"]), side=side, R=R, kind=kind, gross_R=g / R,
                net_R=net, win=g > 0)


def summ(tr):
    if not tr:
        return dict(n=0)
    df = pd.DataFrame(tr)
    return dict(n=len(df), wr=round(100 * df.win.mean(), 1), net_R=round(df.net_R.sum(), 1),
                per=round(df.net_R.mean(), 3), timeouts=int((df.kind == "time").sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research/T50_atr_daily_reversion/results"))
    out = Path(ap.parse_args().out); out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(50)
    rep = {}
    for mk, (src, start, tick, comm) in MARKETS.items():
        m1 = load(src, start)
        d = daily_levels(m1)
        T, H, L, C = m1.index.to_numpy(), m1.high.to_numpy(), m1.low.to_numpy(), m1.close.to_numpy()
        rep[mk] = {"first": str(m1.index[0]), "last": str(m1.index[-1])}
        for base, tok, tgt in CELLS:
            sigs = signals(m1, d, base, tok)
            tr = [x for x in (simulate(s, T, H, L, C, tick, comm, tgt) for s in sigs) if x]
            key = f"{base}_{'touchok' if tok else 'after'}_{tgt}R"
            cell = {"ALL": summ(tr)}
            if mk in ("NQ", "ES"):
                cell["IS"] = summ([x for x in tr if x["t"] < SPLIT])
                cell["HO"] = summ([x for x in tr if x["t"] >= SPLIT])
                for s_ in ("ASIA", "LONDON", "NEWYORK"):
                    cell[s_] = summ([x for x in tr if x["sess"] == s_])
            if (base, tok, tgt) == PRIMARY:
                null = [x for x in (simulate(s, T, H, L, C, tick, comm, tgt, flip=bool(rng.integers(2)))
                                    for s in sigs) if x]
                cell["null_coinflip"] = summ(null)
                cell["by_year"] = {str(y): summ([x for x in tr if x["t"].year == y])
                                   for y in sorted({x["t"].year for x in tr})}
                pd.DataFrame(tr).to_csv(out / f"{mk}_primary_trades.csv", index=False)
            rep[mk][key] = cell
            a = cell["ALL"]
            print(f"{mk} {key:22} n={a.get('n')} WR={a.get('wr')}% net={a.get('net_R')} per={a.get('per')} "
                  f"| IS {cell.get('IS', {}).get('per')} HO {cell.get('HO', {}).get('per')}", flush=True)
    (out / "results.json").write_text(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    main()
