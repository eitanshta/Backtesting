"""oos_update.py — the OOS forward-validation harness.

PURPOSE: build a REAL out-of-sample track record by backtesting ONLY new,
never-seen NQ days with the DEPLOYED config (config/paper_sim_nq.yaml), and
accumulating the results over time into reports/oos_log.jsonl. This is the agreed
forward-test: the live self-sim resolves fills on CLOSED candles exactly like the
backtest, so it adds nothing on EDGE — what we actually need is a steady stream of
unseen days scored by the same shared engine. Each new window is appended to the
log and the CUMULATIVE OOS totals are printed.

It does NOT reimplement strategy logic. It drives the SAME engine the backtest and
live runner use (src.sim_engine.PaperSimEngine), constructed EXACTLY as
scripts.backtest_sim.run() builds it (every config key), so its numbers match a
plain `python scripts/backtest_sim.py` run over the same bars.

WARMUP IS CRITICAL. The engine needs prior context before it can trade the new
days correctly: vol24 needs ~200+ 1m bars (~a day) before the vol-gate/vol-cap are
live, and the state machine needs prior bars to be mid-setup at the window edge.
So we prepend a warmup tail (the last `--warmup-days` days BEFORE the new window)
and feed it via `engine.on_bar(bar, warmup=True)`, which seeds vol + state machine
WITHOUT trading or logging. Then the new days run for real. Because warmup bars
never trade, every trade the engine books is, by construction, in the new window.

Normal (Databento) mode:
  - Reads the last-processed timestamp from reports/oos_state.json (or, on first
    run, derives it from the existing data file's last datetime).
  - Pulls NQ.v.0 1m candles (GLBX.MDP3, continuous, schema ohlcv-1m) from that
    point to now, tz-converted UTC -> America/New_York naive, columns exactly
    datetime,open,high,low,close,volume (matches scripts.signal_scanner.load_bars).
  - Appends the new bars to the base data file, runs the new window with a warmup
    tail, logs the record, advances the state file.

Dry-run / local mode (--dry-run, spends NO Databento budget):
  - Treats a slice of an EXISTING local file as the "new days" and an earlier
    slice as the warmup tail, then runs the harness logic. Used to PROVE the
    warmup/splitting reproduces backtest_sim's net-R for the same exact window
    (see --self-check, which also runs the plain backtest_sim path and compares).

Usage:
  # prove correctness against local data (no Databento spend):
  python scripts/oos_update.py --dry-run --data data/NQ_1m_12mo.csv \
      --window-start 2026-05-01 --self-check
  # real forward update (pulls new NQ days from Databento):
  python scripts/oos_update.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, time as dtime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.sim_engine import PaperSimEngine
from src import perf
from src.version import code_version
from scripts.backtest_sim import window_pred
from scripts.signal_scanner import load_bars

LOG_PATH = ROOT / "reports" / "oos_log.jsonl"
STATE_PATH = ROOT / "reports" / "oos_state.json"
DEFAULT_DATA = ROOT / "data" / "NQ_1m_12mo.csv"
DEFAULT_CONFIG = ROOT / "config" / "paper_sim_nq.yaml"
DB_SYMBOL = "NQ.v.0"


# --------------------------------------------------------------------- engine
def build_engine(cfg, on_event=None, on_trade=None):
    """Construct PaperSimEngine EXACTLY as scripts.backtest_sim.run() does —
    every config key read identically, so results match the backtest/live engine.
    (No overrides: the OOS track record is the DEPLOYED config verbatim.)"""
    st = cfg["strategy"]
    return PaperSimEngine(
        in_session=window_pred(cfg), tick=st["tick"],
        min_successive=st["min_successive_sweeps"], min_r_pts=st["min_r_pts"],
        max_r_pts=st.get("max_r_pts", 0.0), max_r_vol_mult=st.get("max_r_vol_mult", 0.0),
        vol_gate_pts=st["vol_gate_pts"], stop_mode=st.get("stop_mode", "extreme"),
        wick_stop_ticks=st.get("wick_stop_ticks", 1),
        same_side_replace=st.get("same_side_replace", False),
        overext_filter=st.get("overext_filter", False),
        be_r=st.get("be_r", 0.0),
        trail_after_r=st.get("trail_after_r", 0.0),
        trail_buffer_r=st.get("trail_buffer_r", 0.0),
        trail_mode=st.get("trail_mode", "adverse"),
        cooldown_loss_rate=st.get("cooldown_loss_rate", 0.0),
        cooldown_window_h=st.get("cooldown_window_h", 6.0),
        cooldown_min_trades=st.get("cooldown_min_trades", 8),
        cooldown_pause_h=st.get("cooldown_pause_h", 6.0),
        entry_embargo_bars=st.get("entry_embargo_bars", 0),
        embargo_mode=st.get("embargo_mode", "wait"),
        max_concurrent=st.get("max_concurrent", 1),
        on_event=on_event, on_trade=on_trade)


def run_window(bars, cfg, window_start: datetime, warmup_days: int):
    """Feed `bars` (which must include a warmup TAIL ending at window_start) to the
    engine, seeding everything < window_start via warmup=True (no trading), then
    trading bars >= window_start for real. Returns (trades, warmup_n, live_n).

    Because warmup bars never open a position, every booked trade's fill is in the
    new window by construction. We also assert this on fill_dt as a belt-and-braces
    guard."""
    eng = build_engine(cfg)
    warmup_n = live_n = 0
    for b in bars:
        if b.dt < window_start:
            eng.on_bar(b, warmup=True)
            warmup_n += 1
        else:
            eng.on_bar(b)
            live_n += 1
    eng.finalize()
    # guard: no booked trade may have filled before the window opened.
    stray = [t for t in eng.trades if t.get("fill_dt") and t["fill_dt"] < window_start]
    if stray:
        raise AssertionError(
            f"{len(stray)} trade(s) filled before window_start={window_start} "
            f"(warmup leaked into live) — first fill {stray[0]['fill_dt']}")
    _ = warmup_days  # documented; the split is by timestamp, not by count
    return eng.trades, warmup_n, live_n


def record(trades, fr, *, window_start, window_end, version, warmup_n, live_n):
    s = perf.summarize(trades, **fr)
    base = dict(
        run_ts=datetime.now().isoformat(timespec="seconds"),
        window_start=str(window_start), window_end=str(window_end),
        version=version, warmup_bars=warmup_n, live_bars=live_n)
    if s is None:
        base.update(trades=0, net_full_R=0.0, net_pct=0.0,
                    win_rate=0.0, net_dd_R=0.0)
    else:
        base.update(
            trades=s["trades"],
            net_full_R=round(s["net_full_R"], 3),
            net_pct=round(s["net_pct"], 3),
            win_rate=round(s["win_rate"], 2),
            net_dd_R=round(s["net_dd_R"], 3))
    return base


def append_log(rec):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def read_log():
    if not LOG_PATH.exists():
        return []
    out = []
    with LOG_PATH.open() as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def print_cumulative(fr):
    recs = read_log()
    if not recs:
        print("  (oos_log.jsonl is empty)")
        return
    tot_R = sum(r["net_full_R"] for r in recs)
    tot_trades = sum(r["trades"] for r in recs)
    # overall WR is reconstructed from per-run WR*trades (we log only summaries).
    wr_num = sum(r["win_rate"] / 100.0 * r["trades"] for r in recs)
    overall_wr = (wr_num / tot_trades * 100.0) if tot_trades else 0.0
    span0 = min(r["window_start"] for r in recs)
    span1 = max(r["window_end"] for r in recs)
    print("=== CUMULATIVE OOS track record ===")
    print(f"  runs        : {len(recs)}")
    print(f"  span        : {span0}  ->  {span1}")
    print(f"  trades      : {tot_trades}")
    print(f"  net R       : {tot_R:+.1f}R   (after comm+slippage)")
    print(f"  net %       : {tot_R * fr['risk_pct']:+.1f}%   "
          f"(at {fr['risk_pct']:.2f}% risk/trade, no compounding)")
    print(f"  overall WR  : {overall_wr:.1f}%   (trade-weighted across runs)")
    print(f"  worst run DD: {max((r['net_dd_R'] for r in recs), default=0.0):.1f}R")


# ------------------------------------------------------------------- databento
def _state_last_ts(data_file: Path) -> datetime:
    """The last-processed timestamp: from the state file if present, else the last
    datetime in the existing data file."""
    if STATE_PATH.exists():
        s = json.loads(STATE_PATH.read_text())
        return datetime.fromisoformat(s["last_ts"])
    bars = load_bars(str(data_file))
    if not bars:
        raise SystemExit(f"no state file and {data_file} is empty — cannot derive start")
    return bars[-1].dt


def _pull_databento(start_utc_iso: str, end_utc_iso: str):
    import re
    from dotenv import load_dotenv
    import databento as db
    from databento.common.error import BentoClientError
    import pandas as pd
    load_dotenv(ROOT / ".env")
    key = os.getenv("DATABENTO")
    if not key:
        raise SystemExit("DATABENTO key not in .env")
    client = db.Historical(key)

    def _get(end):
        return client.timeseries.get_range(
            dataset="GLBX.MDP3", symbols=[DB_SYMBOL], stype_in="continuous",
            schema="ohlcv-1m", start=start_utc_iso, end=end)

    # utcnow() can exceed the end Databento will serve us, for TWO reasons:
    #   422 data_end_after_available_end  -> publishing lag (data only up to ~now-10m)
    #   422 dataset_unavailable_range     -> license embargo (recent ~hours need a
    #                                        higher tier; serves up to ~now-8h)
    # Both errors state the allowed end; parse it, clamp, and retry (a few hops, since
    # clamping past the lag can then reveal the license bound).
    end = end_utc_iso
    for _ in range(4):
        try:
            data = _get(end)
            break
        except BentoClientError as e:
            s = str(e)
            m = re.search(r"available up to '([^']+)'", s)
            if m:
                new_end = m.group(1).replace(" ", "T")   # API wants ISO-8601 ('T', not a space)
            else:
                m = re.search(r"end time before ([0-9T:.\-]+Z)", s)
                if not m:
                    raise
                new_end = m.group(1)
            if new_end == end:
                raise
            print(f"  end {end} not served; clamping to {new_end} and retrying")
            end = new_end
    else:
        raise SystemExit("oos_update: no acceptable Databento end found after retries")
    df = data.to_df().reset_index()
    if df.empty:
        return df
    df["datetime"] = (pd.to_datetime(df["ts_event"], utc=True)
                      .dt.tz_convert("America/New_York").dt.tz_localize(None))
    out = df[["datetime", "open", "high", "low", "close", "volume"]].copy()
    out = out.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)
    return out


def do_databento_update(args, cfg, fr, version):
    import pandas as pd
    data_file = Path(args.data)
    last_ts = _state_last_ts(data_file)
    # pull from just after the last processed ET minute, to "now" (ET -> UTC by
    # treating the naive ET stamp as ET; Databento wants UTC bounds, so we widen
    # the start by a day to be safe and rely on the timestamp split for the window).
    new_window_start = last_ts + timedelta(minutes=1)
    # start the PULL warmup_days before the window so we have a warmup tail even if
    # the base file doesn't overlap (it always will here, but this is robust).
    pull_start_et = new_window_start - timedelta(days=args.warmup_days + 1)
    # ET-naive -> UTC iso (ET is UTC-4/-5; over-pull by treating as UTC is fine
    # because we re-localize and split by ET timestamp below). We add 'Z' bounds
    # generously; duplicates are dropped on merge.
    start_iso = pull_start_et.strftime("%Y-%m-%dT00:00:00") + "Z"
    end_iso = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S") + "Z"
    print(f"pulling {DB_SYMBOL} 1m  {start_iso} -> {end_iso}  (new window from {new_window_start})")
    new_df = _pull_databento(start_iso, end_iso)
    if new_df.empty:
        print("no new bars returned — nothing to do.")
        return
    new_df_after = new_df[new_df["datetime"] > last_ts]
    if new_df_after.empty:
        print(f"no bars after last_ts={last_ts} — already up to date.")
        return

    # merge new bars into the base data file (dedup by datetime), keep it as the
    # growing local NQ history.
    base = pd.read_csv(data_file)
    base["datetime"] = pd.to_datetime(base["datetime"])
    merged = (pd.concat([base, new_df], ignore_index=True)
              .drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True))
    merged_out = merged.copy()
    merged_out["datetime"] = merged_out["datetime"].dt.strftime("%Y-%m-%d %H:%M:%S")
    merged_out.to_csv(data_file, index=False)
    print(f"appended {len(new_df_after)} new bars to {data_file} "
          f"(total {len(merged)})")

    bars = load_bars(str(data_file))
    window_start = new_window_start
    warmup_cut = window_start - timedelta(days=args.warmup_days)
    feed = [b for b in bars if b.dt >= warmup_cut]
    trades, warmup_n, live_n = run_window(feed, cfg, window_start, args.warmup_days)
    window_end = feed[-1].dt
    rec = record(trades, fr, window_start=window_start, window_end=window_end,
                 version=version, warmup_n=warmup_n, live_n=live_n)
    print(_fmt_run(rec))
    append_log(rec)
    STATE_PATH.write_text(json.dumps(
        {"last_ts": str(window_end), "updated": rec["run_ts"], "version": version},
        indent=2))
    print(f"  -> logged to {LOG_PATH}; state advanced to {window_end}\n")
    print_cumulative(fr)


# ----------------------------------------------------------------------- dry
def do_dry_run(args, cfg, fr, version):
    """Treat a slice of an EXISTING local file as the 'new days' with an earlier
    warmup tail. With --self-check, also run the PLAIN backtest_sim path over the
    exact same window and assert the net-R matches (proves the split is correct)."""
    data_file = Path(args.data)
    bars = load_bars(str(data_file))
    if not args.window_start:
        raise SystemExit("--dry-run needs --window-start YYYY-MM-DD")
    window_start = datetime.fromisoformat(args.window_start)
    window_end = (datetime.fromisoformat(args.window_end)
                  if args.window_end else bars[-1].dt + timedelta(minutes=1))
    warmup_cut = window_start - timedelta(days=args.warmup_days)
    feed = [b for b in bars if warmup_cut <= b.dt < window_end]
    if not feed:
        raise SystemExit("empty feed — check --window-start / --warmup-days")

    trades, warmup_n, live_n = run_window(feed, cfg, window_start, args.warmup_days)
    rec = record(trades, fr, window_start=window_start, window_end=window_end,
                 version=version, warmup_n=warmup_n, live_n=live_n)
    print(f"=== DRY-RUN window {window_start} -> {window_end} "
          f"(warmup {warmup_n} bars, live {live_n} bars) ===")
    print(_fmt_run(rec))

    if args.self_check:
        # Plain backtest_sim path: run the engine over ONLY the live window (no
        # warmup) the way `backtest_sim.py --start-date --end-date` would, then
        # subtract trades that DON'T match — but the honest equivalence is: the
        # warmup-split harness must equal a backtest_sim.run over the SAME bars fed
        # to the engine with the same window slicing. We reproduce backtest_sim's
        # own slicing (start-date/end-date) which feeds ALL bars in [start,end)
        # with NO warmup, and compare. Because vol/state need warmup, the apples-
        # to-apples check is: feed backtest_sim.run the warmup+live bars but slice
        # its TRADES to fill_dt >= window_start. That is exactly what the harness
        # does internally, so we re-derive it through the public run() to prove the
        # two engine-construction paths agree.
        from scripts.backtest_sim import run as bt_run
        bt_trades, _ev, _st = bt_run(feed, cfg)            # same bars, no warmup flag
        bt_live = [t for t in bt_trades if t.get("fill_dt") and t["fill_dt"] >= window_start]
        s_bt = perf.summarize(bt_live, **fr)
        bt_R = round(s_bt["net_full_R"], 3) if s_bt else 0.0
        match = abs(bt_R - rec["net_full_R"]) < 1e-6 and len(bt_live) == rec["trades"]
        print("\n  --- self-check vs scripts.backtest_sim.run (same window) ---")
        print(f"  harness (warmup-split) : {rec['net_full_R']:+.3f}R  {rec['trades']} trades")
        print(f"  backtest_sim.run       : {bt_R:+.3f}R  {len(bt_live)} trades  "
              f"(trades sliced to fill_dt >= {window_start})")
        print(f"  >>> {'MATCH ✓' if match else 'MISMATCH ✗'}")
        if not match:
            raise SystemExit("self-check FAILED: harness diverges from backtest_sim")

    if args.log:
        append_log(rec)
        print(f"\n  -> logged to {LOG_PATH}")
        print_cumulative(fr)
    else:
        print("\n  (dry-run: not logged; pass --log to append)")


def _fmt_run(rec):
    return (f"  trades {rec['trades']}  |  net {rec['net_full_R']:+.1f}R  "
            f"|  WR {rec['win_rate']:.1f}%  |  DD {rec['net_dd_R']:.1f}R  "
            f"|  net {rec['net_pct']:+.1f}%  [{rec['version']}]")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(DEFAULT_DATA),
                    help="base/growing NQ 1m history (also the dry-run source)")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG),
                    help="DEPLOYED config; run verbatim (no overrides)")
    ap.add_argument("--warmup-days", type=int, default=2,
                    help="days of warmup tail before the window (seeds vol+state, no trading)")
    ap.add_argument("--dry-run", action="store_true",
                    help="use local data as 'new days' — spends no Databento budget")
    ap.add_argument("--window-start", default=None,
                    help="(dry-run) first day to trade for real, YYYY-MM-DD")
    ap.add_argument("--window-end", default=None,
                    help="(dry-run) end of window (exclusive), YYYY-MM-DD; default = data end")
    ap.add_argument("--self-check", action="store_true",
                    help="(dry-run) assert harness net-R == backtest_sim.run over same window")
    ap.add_argument("--log", action="store_true",
                    help="(dry-run) actually append the record to oos_log.jsonl")
    # NQ friction (we are NQ-only); perf.DEFAULTS are MNQ, so set NQ here.
    ap.add_argument("--point-value", type=float, default=20.0)
    ap.add_argument("--commission", type=float, default=2.86)
    ap.add_argument("--slippage-ticks", type=float, default=1.0)
    ap.add_argument("--risk-pct", type=float, default=0.5)
    ap.add_argument("--cumulative-only", action="store_true",
                    help="just print the cumulative track record from oos_log.jsonl and exit")
    args = ap.parse_args()

    version = code_version()
    cfg = yaml.safe_load(open(args.config))
    fr = dict(point_value=args.point_value, tick=cfg["strategy"]["tick"],
              commission_rt=args.commission, slippage_ticks=args.slippage_ticks,
              risk_pct=args.risk_pct)

    if args.cumulative_only:
        print_cumulative(fr)
        return
    if args.dry_run:
        do_dry_run(args, cfg, fr, version)
    else:
        do_databento_update(args, cfg, fr, version)


if __name__ == "__main__":
    main()
