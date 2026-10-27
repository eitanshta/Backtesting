"""Replay completed-bar MTLS decisions with exact tick execution ordering.

Three ledgers over the SAME bars and the SAME config, so any difference is
execution and nothing else:
  bar_engine   — PaperSimEngine, same_bar_tp="allow"  (legacy, optimistic)
  guard_bar    — PaperSimEngine, same_bar_tp="guard"  (bar-only pessimistic bound)
  hybrid       — HybridTickEngine, Databento trade order (the measurement)

Usage:
  python scripts/backtest_hybrid.py --bars data/NQ_1m_10yr.csv \
      --ticks data/orderflow/NQ_trades_2026-03.dbn.zst \
      --start "2026-02-28 19:00:00" --end "2026-03-31 20:00:00" \
      --output-dir reports/hybrid_march_2026
Add --liq/--no-liq to force the L1 filter on or off (default: follow the config).
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import time as dtime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from databento import DBNStore

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.backtest_sim import run as run_bar_engine
from scripts.signal_scanner import load_bars
from src.sessions import window_pred, flatten_pred  # ONE implementation (RULE 2)
from src import perf
from src.hybrid_engine import HybridTickEngine


def _no_live_es(flag):
    if flag:
        raise NotImplementedError("smt_es_filter / smt_htf_filter (T31.N3, T32) need an aligned ES 1m feed; only "
                                  "scripts/backtest_sim.py provides one")
    return False


def utc_ns_from_et(value) -> int:
    stamp = pd.Timestamp(value)
    return int(stamp.tz_localize("America/New_York").tz_convert("UTC").value)


class TradeTickStore:
    """Minimal event arrays accepted from either trades or TBBO DBN schemas."""

    def __init__(self, path: Path):
        frame = DBNStore.from_file(path).to_df()
        self.ts = pd.to_datetime(frame["ts_event"], utc=True).astype("int64").to_numpy()
        self.price = frame["price"].to_numpy(dtype="float64")




def summarize(trades):
    keys = ("trades", "wins", "losses", "flats", "win_rate", "gross_R", "net_full_R", "net_dd_R")
    if not trades:                      # an over-constrained gate cell: zero trades, not a crash
        return {k: 0 for k in keys}
    result = perf.summarize(
        trades, point_value=20.0, tick=0.25, commission_rt=2.86,
        slippage_ticks=1.0, risk_pct=0.5,
    )
    return {key: result[key] for key in (
        "trades", "wins", "losses", "flats", "win_rate", "gross_R",
        "net_full_R", "net_dd_R",
    )}


def build_engine(cfg, *, liq: bool | None = None):
    st = cfg["strategy"]
    return HybridTickEngine(
        in_session=window_pred(cfg),
        in_day=flatten_pred(cfg),
        tick=st["tick"],
        min_successive=st["min_successive_sweeps"],
        min_r_pts=st["min_r_pts"],
        max_r_pts=st.get("max_r_pts", 0.0),
        max_r_vol_mult=st.get("max_r_vol_mult", 0.0),
        vol_gate_pts=st["vol_gate_pts"],
        stop_mode=st.get("stop_mode", "extreme"),
        wick_stop_ticks=st.get("wick_stop_ticks", 1),
        swing_stop_ticks=st.get("swing_stop_ticks", 1),
        swing_count_window_min=st.get("swing_count_window_min", 0),
        swing_count_min=st.get("swing_count_min", 0),
        fvg_filter=st.get("fvg_filter", False),
        fvg_max_eaten=st.get("fvg_max_eaten", 0.0),
        fvg_min_size_pts=st.get("fvg_min_size_pts", 0.0),
        fvg_reject_wick_break=st.get("fvg_reject_wick_break", False),
        fvg_min_attempts=st.get("fvg_min_attempts", 0),
        fvg_max_attempts=st.get("fvg_max_attempts", 0),
        fvg_mode=st.get("fvg_mode", "close_in"),
        fvg_side_mode=st.get("fvg_side_mode", "any"),
        trend_ema_len=st.get("trend_ema_len", 0),
        setup_gate_mode=st.get("setup_gate_mode", "and"),
        trend_short_rule=st.get("trend_short_rule", "with"),
        trend_long_rule=st.get("trend_long_rule", "with"),
        trend_ma_type=st.get("trend_ma_type", "ema"),
        trend_ma_tf_min=st.get("trend_ma_tf_min", 1),
        trend2_len=st.get("trend2_len", 0),
        trend2_ma_type=st.get("trend2_ma_type", "sma"),
        trend2_tf_min=st.get("trend2_tf_min", 1),
        trend2_short_rule=st.get("trend2_short_rule", "any"),
        trend2_long_rule=st.get("trend2_long_rule", "any"),
        liq_sweep_tf_min=st.get("liq_sweep_tf_min", 0),
        liq_sweep_filter=st.get("liq_sweep_filter", False),
        liq_sweep_lookback=st.get("liq_sweep_lookback", 0),
        same_side_replace=st.get("same_side_replace", False),
        overext_filter=st.get("overext_filter", False),
        liq_filter=st.get("liq_filter", False) if liq is None else liq,
        liq_tf_min=st.get("liq_tf_min", 5),
        liq_pivot_k=st.get("liq_pivot_k", 2),
        entry_embargo_bars=st.get("entry_embargo_bars", 0),
        embargo_mode=st.get("embargo_mode", "wait"),
        sweep_mode=st.get("sweep_mode", "close"),
        entry_mode=st.get("entry_mode", "break_retest"),
        setup_wick_rule=st.get("setup_wick_rule", "off"),
        line_mode=st.get("line_mode", "setup_extreme"),   # T46.B1 (v0.48.0)
        fvg_inversion=st.get("fvg_inversion", "off"),   # T46.C2 (v0.49.0)
        fvg_inversion_max_age_min=st.get("fvg_inversion_max_age_min", 240),
        fvg_inversion_side=st.get("fvg_inversion_side", "directional"),
        fvg_inversion_min_age_min=st.get("fvg_inversion_min_age_min", 0),   # T46.C2 (v0.49.1)
        vp_tp_mode=st.get("vp_tp_mode", "off"),   # T47.VP10 (v0.50.0): off | record | node
        vp_tp_min_r=st.get("vp_tp_min_r", 0.7),
        vp_tp_max_r=st.get("vp_tp_max_r", 2.0),
        vp_tp_cands=st.get("vp_tp_cands", "all"),
        vp_bal_band=st.get("vp_bal_band", 0.30),   # T47.VP13 (v0.51.0): refused by HybridTickEngine
        vp_bal_min_bars=st.get("vp_bal_min_bars", 120),
        vp_bal_stop_pts=st.get("vp_bal_stop_pts", 3.0),
        vp_bal_target=st.get("vp_bal_target", "edge"),
        vp_bal_orders=st.get("vp_bal_orders", "refresh"),
        vp_bal_shift_frac=st.get("vp_bal_shift_frac", 0.0),
        vp_bal_stop_after_loss=st.get("vp_bal_stop_after_loss", 0),   # T47.VP-F (v0.55.0)
        vp_stop_mode=st.get("vp_stop_mode", "off"),   # T47.VP11 (v0.52.0): off | record | node
        vp_stop_cap_r=st.get("vp_stop_cap_r", 2.0),
        vp_stop_pts=st.get("vp_stop_pts", 3.0),
        vp_stop_only=st.get("vp_stop_only", "any"),
        vp_stop_floor=st.get("vp_stop_floor", "reject"),   # T47.VP11 (v0.52.1): reject | fallback
        vp_stop_tp=st.get("vp_stop_tp", "node"),   # node | swing (report run r)
        vp_lvl_profiles=st.get("vp_lvl_profiles", "prior_rth,prior_on"),   # T47.VP12-E (v0.53.0): refused by HybridTickEngine
        vp_lvl_stop_pts=st.get("vp_lvl_stop_pts", 12.0),
        vp_lvl_stop_mode=st.get("vp_lvl_stop_mode", "fixed"),
        vp_lvl_target=st.get("vp_lvl_target", "1r"),
        vp_lvl_add_poc=st.get("vp_lvl_add_poc", False),
        vp_lvl_shift_frac=st.get("vp_lvl_shift_frac", 0.0),
        vp_lvl_first_only=st.get("vp_lvl_first_only", True),
        vp_lvl_ny_from=st.get("vp_lvl_ny_from", "10:00"),
        htf_c2_tf_min=st.get("htf_c2_tf_min", 0),   # T27.C1 (v0.35.0)
        htf_c2_filter=st.get("htf_c2_filter", False),
        htf_c2_windows=st.get("htf_c2_windows", None),   # T29 (v0.38.0)
        htf_c2_anchor_min=st.get("htf_c2_anchor_min", 0),   # T31 (v0.39.0)
        trig_body_min=st.get("trig_body_min", 0.0),
        setup_wick_ratio_max=st.get("setup_wick_ratio_max", 0.0),
        trig_late_skip_min=st.get("trig_late_skip_min", 0),
        pdh_sweep_filter=st.get("pdh_sweep_filter", False),
        cancel_on_close_back=st.get("cancel_on_close_back", False),
        strategy_mode=st.get("strategy_mode", "default"),   # T31.K1 (v0.41.0)
        tp_r_mult=st.get("tp_r_mult", 1.0),   # T31.X1 (v0.42.0): 0 = no target
        setup_wick_max_pts=st.get("setup_wick_max_pts", 0.0),   # T31.N2c
        max_hold_bars=st.get("max_hold_bars", 480),   # the engine hold cap (was fixed)
        min_r_vol_mult=st.get("min_r_vol_mult", 0.0),   # T32.V1 (v0.43.0)
        tp_vol_mult=st.get("tp_vol_mult", 0.0),   # T32.V2
        setup_wick_max_vol_mult=st.get("setup_wick_max_vol_mult", 0.0),   # T32.V3
        iccisd_ltf_min=st.get("iccisd_ltf_min", 0),   # T32.K1-5m
        sweep_ref=st.get("sweep_ref", "prev_candle"),   # T32.A3
        smt_htf_filter=_no_live_es(st.get("smt_htf_filter", False)),   # T32 SMT-1h needs an ES feed
        smt_htf_tf_min=st.get("smt_htf_tf_min", 0),
        side_mode=st.get("side_mode", "both"),   # T33 (v0.44.0)
        setup_wick_windows=st.get("setup_wick_windows", None),   # T33: scope of the wick gates
        key_level_filter=st.get("key_level_filter", "off"),   # T33.A3o
        vol_measure=st.get("vol_measure", "vol24"),   # T33: vol24 | tr120 | pdr
        iccisd_ltf_fvg=st.get("iccisd_ltf_fvg", "ltf"),   # T34.B12: ltf | 1m
        setup_flow_source=st.get("setup_flow_source", "off"),   # T36 (v0.46.0): shadow ledger
        setup_flow_gate=st.get("setup_flow_gate", "off"),   # T36: opp_flow | same_flow | same_loss | opp_win
        setup_flow_window_min=st.get("setup_flow_window_min", 0),
        setup_flow_min=st.get("setup_flow_min", 1),
        smt_es_filter=_no_live_es(st.get("smt_es_filter", False)),   # N3 needs an ES feed
        skip_prob=st.get("skip_prob", 0.0),   # T27 in-engine random-skip null
        skip_seed=st.get("skip_seed", 0),
        filter_action=st.get("filter_action", "skip"),   # T37 (v0.47.0): phantoms honoured
        ext_flags_file=st.get("ext_flags_file", None),   # T37: CSV start_et,end_et,side,label
        ext_flags_labels=st.get("ext_flags_labels", None),
        tp_fraction=st.get("tp_fraction", 1.0),   # T37: != 1 raises (no tick runner leg)
        vp_exit_mode=st.get("vp_exit_mode", "off"),   # T47.VP-X1 (v0.54.0): refused by HybridTickEngine
        vp_exit_confirm=st.get("vp_exit_confirm", 1),
        vp_exit_wording=st.get("vp_exit_wording", "accept"),
        vp_exit_poc=st.get("vp_exit_poc", "developing"),
    )


def replay(bars, ticks, cfg, start, end, *, liq: bool | None = None):
    engine = build_engine(cfg, liq=liq)
    active_bars = tickless_bars = tick_records = 0
    last_tick_price = last_tick_dt = None
    for bar in bars:
        stamp = pd.Timestamp(bar.dt)
        if stamp < start:
            engine.warmup_bar(bar)
            continue
        if stamp >= end:
            break
        minute_start_ns = utc_ns_from_et(bar.dt)
        lo = int(np.searchsorted(ticks.ts, minute_start_ns, side="left"))
        hi = int(np.searchsorted(ticks.ts, minute_start_ns + 60_000_000_000, side="left"))
        offsets = ticks.ts[lo:hi] - minute_start_ns
        prices = ticks.price[lo:hi]
        active_bars += 1
        tick_records += len(prices)
        if len(prices) == 0:
            tickless_bars += 1
        else:
            last_tick_price = float(prices[-1])
            last_tick_dt = bar.dt + pd.Timedelta(nanoseconds=int(offsets[-1])).to_pytimedelta()
        engine.on_bar(bar, offsets, prices)
    engine.finalize(last_tick_price, last_tick_dt)
    diagnostics = {
        "active_bars": active_bars,
        "tick_records": tick_records,
        "tickless_bars": tickless_bars,
        "unmatched_bar_touches": engine.unmatched_bar_touches,
        "liq_gated": engine.n_liq_gated,
    }
    return engine.trades, diagnostics


def write_trades(path: Path, trades):
    columns = [
        "fill_dt", "side", "entry", "stop", "tp", "r", "exit_dt", "exit_px",
        "outcome", "exit_kind", "rr", "bars_held", "vol24", "setup_dt",
        "breakout_dt", "stop_dt", "touch_offset_ns", "swing_count",
        "fvg_in", "fvg_tested", "fvg_kind", "fvg_lo", "fvg_hi", "fvg_size", "fvg_eaten", "fvg_wick_broke", "fvg_age_min", "fvg_attempts", "ema_dist", "ema2_dist", "liq_swept", "liq_level", "liq_sweep_age",
        "vp_tp_src", "vp_tp_px", "vp_tp_r", "vp_cand_r", "vp_n_cand",   # T47.VP10 (v0.50.0)
        "vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio",   # T47.VP11 (v0.52.0)
    ]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(trades)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--ticks", required=True, type=Path)
    ap.add_argument("--config", default="config/paper_sim_nq.yaml")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--output-dir", required=True, type=Path)
    liq = ap.add_mutually_exclusive_group()
    liq.add_argument("--liq", dest="liq", action="store_true", default=None,
                     help="force the L1 liquidity filter ON")
    liq.add_argument("--no-liq", dest="liq", action="store_false",
                     help="force the L1 liquidity filter OFF")
    args = ap.parse_args()

    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    cfg = yaml.safe_load(Path(args.config).read_text())
    bars = load_bars(args.bars)
    ticks = TradeTickStore(args.ticks)

    hybrid, diagnostics = replay(bars, ticks, cfg, start, end, liq=args.liq)
    override = {} if args.liq is None else {"liq_filter": args.liq}
    legacy, _, _ = run_bar_engine(bars, cfg, same_bar_tp="allow", **override)
    guard, _, _ = run_bar_engine(bars, cfg, same_bar_tp="guard", **override)
    in_window = lambda ts: [t for t in ts if start <= pd.Timestamp(t["fill_dt"]) < end]

    liq_on = cfg["strategy"].get("liq_filter", False) if args.liq is None else args.liq
    result = {
        "status": "hybrid_tick_execution_baseline",
        "window_et": [str(start), str(end)],
        "liq_filter": liq_on,
        "code_version": __import__("src.version", fromlist=["code_version"]).code_version(),
        "bar_engine_allow": summarize(in_window(legacy)),
        "bar_engine_guard": summarize(in_window(guard)),
        "hybrid_engine": summarize(hybrid),
        "diagnostics": diagnostics,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_trades(args.output_dir / "trades.csv", hybrid)
    (args.output_dir / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
