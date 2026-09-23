"""Export EVERY trade of one trading session from the purchased tick months:
numbered charts split into win/ loss/ flatten/, plus one review CSV covering all of
them with an empty `notes` column to fill in with the trader.

Charts are numbered chart1..chartN in CHRONOLOGICAL order across the whole set, so
the numbering runs through wins and losses together even though the images are filed
in separate folders. The CSV is the index back: every row names its chart file.

  # the 3 purchased TICK months (exact intrabar order)
  python scripts/export_session_trades.py --config config/trader_ict_reject_asia.yaml \
      --session asia --out reports/session_trades/asia

  # a whole BAR window (--same-bar-tp defer never credits a TP on the entry candle)
  python scripts/export_session_trades.py --config config/trader_ict_reject_asia.yaml \
      --session asia --mode bars --start 2026-01-01 --end 2026-07-22 \
      --out reports/session_trades/asia_2026

`--session` takes a bucket name from src/sessions.py (asia, london, us_close,
asia_pm, london_pm) or "all". Note this filters the RESULT; the config's own
session windows decide what was traded in the first place.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.backtest_hybrid import TradeTickStore, write_trades, summarize  # noqa: E402
from scripts.signal_scanner import load_bars                                 # noqa: E402
from scripts.sweep_swing_count import replay_cell                            # noqa: E402
from scripts.bar_window import load_window, SOURCES                          # noqa: E402
from scripts.backtest_sim import run as run_bars                             # noqa: E402
from src.sessions import session_of, FINE_ORDER                              # noqa: E402
from src.version import code_version                                         # noqa: E402

MONTHS = {
    "sep2022": ("data/NQ_1m_10yr.csv", "data/orderflow/NQ_trades_2022-09.dbn.zst",
                "2022-08-31T20:00:00", "2022-09-30T20:00:00"),
    "mar2026": ("data/NQ_1m_10yr.csv", "data/orderflow/NQ_trades_2026-03.dbn.zst",
                "2026-02-28T19:00:00", "2026-03-31T20:00:00"),
    "jun2026": ("data/NQ_1m_oos.csv", "data/orderflow/NQ_tbbo_2026-06.dbn.zst",
                "2026-05-31T20:00:00", "2026-06-30T20:00:00"),
}
# NQ economics, matching every other report in this repo
POINT_VALUE, COMMISSION_RT, SLIP_TICKS, TICK, RISK_PCT = 20.0, 2.86, 1.0, 0.25, 0.5


def file_coverage():
    """First/last timestamp of each 1m source, so a trade can be charted from a file
    that actually contains it (NQ_1m_10yr.csv stops 2026-05-31; oos runs past it)."""
    out = {}
    for rel in SOURCES:
        path = ROOT / rel
        if not path.exists():
            continue
        with open(path) as fh:
            rows = fh.readlines()
        first = datetime.fromisoformat(rows[1].split(",")[0])
        last = datetime.fromisoformat(rows[-1].split(",")[0])
        out[rel] = (first, last)
    return out


def friction_R(t):
    """Commission + (on a losing/flat exit) one tick of slippage, expressed in R."""
    r_usd = t["r"] * POINT_VALUE
    if not r_usd:
        return 0.0
    slip = SLIP_TICKS * TICK * POINT_VALUE if t["outcome"] in ("loss", "flatten") else 0.0
    return (COMMISSION_RT + slip) / r_usd


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--session", default="all", choices=FINE_ORDER + ["all"])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--months", nargs="*", default=list(MONTHS), choices=list(MONTHS))
    ap.add_argument("--no-charts", action="store_true", help="write the CSV only")
    ap.add_argument("--mode", default="ticks", choices=["ticks", "bars"],
                    help="ticks = the 3 purchased months, exact intrabar order; "
                         "bars = any window from the 1m CSVs")
    ap.add_argument("--start", help="bars mode: window start (inclusive)")
    ap.add_argument("--end", help="bars mode: window end (exclusive)")
    ap.add_argument("--same-bar-tp", default="defer", choices=["defer", "allow", "guard", "frac"],
                    help="bars mode only; defer never credits a TP on the entry candle")
    a = ap.parse_args()

    cfg = yaml.safe_load(Path(a.config).read_text())
    picked = []
    if a.mode == "bars":
        if not (a.start and a.end):
            ap.error("--mode bars needs --start and --end")
        lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
        bars, per_file = load_window(lo, hi, SOURCES)
        print(f"{len(bars)} bars {bars[0].dt} -> {bars[-1].dt}  rows per file: {per_file}")
        trades, _, _ = run_bars(bars, cfg, same_bar_tp=a.same_bar_tp)
        cover = file_coverage()
        for t in trades:
            if a.session != "all" and session_of(t["fill_dt"]) != a.session:
                continue
            t["_month"] = t["fill_dt"].strftime("%Y-%m")
            # chart from the EARLIEST-starting file that covers the setup, so the
            # 3000-bar warm-up the chart replays has the most history available
            t["_bars"] = next(f for f, (f0, f1) in cover.items() if f0 <= t["setup_dt"] <= f1)
            picked.append(t)
        print(f"{len(trades)} trades, {len(picked)} in session '{a.session}'", flush=True)
        del bars
    for m in (a.months if a.mode == "ticks" else []):
        bars_f, ticks_f, start, end = MONTHS[m]
        bars, ticks = load_bars(str(ROOT / bars_f)), TradeTickStore(ROOT / ticks_f)
        trades, _, _ = replay_cell(bars, ticks, cfg, pd.Timestamp(start), pd.Timestamp(end))
        keep = [t for t in trades if a.session == "all" or session_of(t["fill_dt"]) == a.session]
        for t in keep:
            t["_month"], t["_bars"] = m, bars_f
        print(f"{m}: {len(trades)} trades, {len(keep)} in session '{a.session}'", flush=True)
        picked += keep
        del bars, ticks

    picked.sort(key=lambda t: t["fill_dt"])
    for i, t in enumerate(picked, 1):
        t["chart_name"] = f"chart{i}"
    s = summarize(picked)
    print(f"\n{len(picked)} trades  WR {s['win_rate']:.1f}  net {s['net_full_R']:+.1f}R  "
          f"(wins {s['wins']}, losses {s['losses']}, flats {s['flats']})")

    a.out.mkdir(parents=True, exist_ok=True)
    cols = ["chart", "trade_no", "month", "side", "outcome", "exit_kind",
            "setup_et", "trigger_et", "entry_et", "exit_et", "bars_held",
            "entry", "stop", "target", "exit_px", "risk_pts",
            "return_R_gross", "return_R_net", "return_pct_account", "price_move_pct", "notes"]
    with (a.out / "trades_review.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for i, t in enumerate(picked, 1):
            gross = t["rr"]
            net = gross - friction_R(t)
            move = ((t["exit_px"] - t["entry"]) if t["side"] == "long"
                    else (t["entry"] - t["exit_px"])) / t["entry"] * 100.0
            w.writerow({
                "chart": f"{t['outcome']}/chart{i}.png", "trade_no": i, "month": t["_month"],
                "side": t["side"], "outcome": t["outcome"], "exit_kind": t["exit_kind"],
                "setup_et": t["setup_dt"], "trigger_et": t["breakout_dt"],
                "entry_et": t["fill_dt"], "exit_et": t["exit_dt"], "bars_held": t["bars_held"],
                "entry": t["entry"], "stop": t["stop"], "target": t["tp"],
                "exit_px": t["exit_px"], "risk_pts": t["r"],
                "return_R_gross": round(gross, 3), "return_R_net": round(net, 3),
                # account move at the repo's standard 0.5% risk per trade
                "return_pct_account": round(net * RISK_PCT, 4),
                "price_move_pct": round(move, 4), "notes": ""})
    print(f"wrote {a.out / 'trades_review.csv'}")

    if a.no_charts:
        return
    for bars_f in sorted({t["_bars"] for t in picked}):
        rows = [t for t in picked if t["_bars"] == bars_f]
        tmp = a.out / f"_trades_{Path(bars_f).stem}.csv"
        write_trades(tmp, rows)
        # write_trades uses a fixed column list, so append chart_name ourselves
        data = list(csv.DictReader(open(tmp)))
        for d, t in zip(data, rows):
            d["chart_name"] = t["chart_name"]
        with tmp.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0].keys()))
            w.writeheader(); w.writerows(data)
        print(f"\nrendering {len(rows)} charts from {bars_f} ...", flush=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/export_setup_charts.py"),
                        "--bars", str(ROOT / bars_f), "--trades", str(tmp),
                        "--config", a.config, "--outcome", "all", "--n", str(len(rows)),
                        "--subdir-by-outcome", "--out", str(a.out)], check=True)
        tmp.unlink()
    print(f"\ndone -> {a.out}  (code {code_version()})")


if __name__ == "__main__":
    main()
