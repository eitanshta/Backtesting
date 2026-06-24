"""Empirically demonstrate that a LIVE paper-sim session == an offline backtest
on the SAME bars (trade-for-trade), closing the data-source gap the unit
equivalence test (tests/test_sim_engine.py) does not cover.

Fetches the day's actual IBKR bars (warmup window + session), replays them
through the SAME PaperSimEngine with the SAME config, reproducing the live
warmup boundary (bars before the first live fill are warmup-only), then diffs
the replayed trades against the live trades.csv rows for that date.

Connects on client_id+1 so it does NOT disturb a running live sim.

Usage: python scripts/replay_session.py [2026-06-18] [config/paper_sim_nq.yaml]
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, time as dtime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.sim_engine import PaperSimEngine
from scripts.signal_scanner import load_bars
from scripts.paper_sim import Bar
from ib_async import IB, ContFuture


def fetch_bars(cfg, out_csv):
    ib = IB()
    c = cfg["connection"]
    ib.connect(c["host"], c["port"], clientId=c["client_id"] + 1, timeout=15)
    ib.reqMarketDataType(3)
    inst = cfg["instrument"]
    cont = ContFuture(inst["symbol"], exchange=inst["exchange"])
    ib.qualifyContracts(cont)
    raw = ib.reqHistoricalData(cont, endDateTime="", durationStr="3 D",
                               barSizeSetting="1 min", whatToShow="TRADES",
                               useRTH=False, keepUpToDate=False)
    rows = [Bar(b) for b in raw]
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["datetime", "open", "high", "low", "close", "volume"])
        for b in rows:
            w.writerow([b.dt.isoformat(sep=" "), b.o, b.h, b.l, b.c, b.v])
    ib.disconnect()
    return cont.localSymbol, rows


def window_pred(cfg):
    s = cfg["session"]
    start = dtime(*map(int, s["start_et"].split(":")))
    end = dtime(*map(int, s["end_et"].split(":")))

    def f(dt):
        if s["mode"] == "always":
            return True
        t = dt.time()
        return (start <= t < end) if start <= end else (t >= start or t < end)
    return f


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-06-18"
    cfgpath = sys.argv[2] if len(sys.argv) > 2 else "config/paper_sim_nq.yaml"
    cfg = yaml.safe_load(open(cfgpath))
    out = f"runs/paper_sim/replay_bars_{date.replace('-', '')}.csv"

    sym, rows = fetch_bars(cfg, out)
    print(f"fetched {len(rows)} {sym} bars: {rows[0].dt} -> {rows[-1].dt}\n  -> {out}")

    live = [r for r in csv.DictReader(open("runs/paper_sim/trades.csv"))
            if r["fill_ts_et"][:10] == date]
    if not live:
        print(f"no live trades for {date} in trades.csv — nothing to compare")
        return
    # reproduce the live warmup boundary: bars before the first live fill are warmup
    trade_start = datetime.fromisoformat(min(r["fill_ts_et"] for r in live))

    bars = load_bars(out)
    st = cfg["strategy"]
    eng = PaperSimEngine(in_session=window_pred(cfg), min_r_pts=st["min_r_pts"],
                         max_r_pts=st.get("max_r_pts", 0.0),
                         max_r_vol_mult=st.get("max_r_vol_mult", 0.0),
                         vol_gate_pts=st["vol_gate_pts"])
    for b in bars:
        eng.on_bar(b, warmup=(b.dt < trade_start))
    eng.finalize()
    replay = eng.trades

    print(f"\n  warmup boundary {trade_start} | comparing {len(replay)} replay vs {len(live)} live\n")
    print(f"  {'#':>2} | {'REPLAY (backtest on IBKR bars)':^30} || {'LIVE paper run':^30}")
    match = (len(replay) == len(live))
    for i in range(max(len(replay), len(live))):
        r = replay[i] if i < len(replay) else None
        l = live[i] if i < len(live) else None
        rs = (f"{str(r['fill_dt'])[11:16]} {r['side']:>5} R={r['r']:>5.2f} {r['outcome'][:4]:>4} "
              f"{r['rr']:+.0f}R") if r else " " * 30
        ls = (f"{l['fill_ts_et'][11:16]} {l['side']:>5} R={float(l['r']):>5.2f} "
              f"{l['outcome'][:4]:>4} {float(l['rr']):+.0f}R") if l else " " * 30
        same = bool(r) and bool(l) and r["side"] == l["side"] \
            and abs(r["r"] - float(l["r"])) < 0.01 and r["outcome"] == l["outcome"]
        match = match and same
        print(f"  {i+1:>2} | {rs:<30} || {ls:<30} {'OK' if same else 'DIFF'}")
    rnet = sum(t["rr"] for t in replay)
    lnet = sum(float(r["rr"]) for r in live)
    print(f"\n  replay {rnet:+.2f}R / {len(replay)}   |   live {lnet:+.2f}R / {len(live)}")
    print("  ==> " + ("IDENTICAL — the live paper run reproduces a backtest on the same bars."
                       if match else "MISMATCH — investigate (data revision vs delayed, or warmup)."))


if __name__ == "__main__":
    main()
