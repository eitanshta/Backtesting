"""Full-config backtest via PaperSimEngine — the SAME engine the live paper-sim
runs, so the backtest reflects every live rule (stop_mode, same_side_replace,
R-floor, vol-gate, vol-cap, single-position, overnight window).

Reports win-rate, profit % and friction (commission+slippage) adjustment — gross
and net — via src.perf, stamped with the code version (src.version) so a report
maps to the exact commit. EVERY run is persisted to reports/<ts>__<version>__<label>/:
  report.txt   — header (version, data, config, friction) + perf summary
  events.jsonl — full chronological event stream: setup / armed / open / gated /
                 rejected / skipped / pending_replaced / reset / TRADE  (same
                 vocabulary as the live paper_sim logs, so configs/versions and
                 live-vs-backtest are directly comparable)
  trades.csv   — closed trades (matches the live trades.csv columns)
  config.json  — exact resolved config + friction + version

Usage:
  python scripts/backtest_sim.py data/NQ_1m_12mo.csv
  python scripts/backtest_sim.py data/NQ_1m_12mo.csv --compare      # baseline+attribution, each persisted
  python scripts/backtest_sim.py data/... --point-value 20 --commission 2.86 --label nq_winning
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, time as dtime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.sim_engine import PaperSimEngine
from src.state_machine import VP_COLS, VPB_COLS, VPS_COLS, VPL_COLS, VPX_COLS, vp_vals
from src import perf
from src.sessions import window_pred, flatten_pred  # ONE implementation (RULE 2)
from src.version import code_version
from scripts.signal_scanner import load_bars




def _smt_fn(st):
    """N3 (v0.40.0): aligned ES 1m bars for smt_es_filter — backtest only; the live engines
    have no ES feed yet and refuse the option."""
    import csv as _csv
    from datetime import datetime as _dt
    path = Path(__file__).resolve().parent.parent / st.get("smt_es_file", "data/ES_1m_2020_2026-10.csv")
    es = {}
    for row in _csv.DictReader(open(path)):
        es[_dt.fromisoformat(row["datetime"])] = (float(row["high"]), float(row["low"]))

    def fn(dt, prev_dt):
        a, b = es.get(dt), es.get(prev_dt)
        return None if a is None or b is None else (a[0], a[1], b[0], b[1])
    return fn


def run(bars, cfg, **override):
    """Run one config, capturing the full event stream + trades."""
    on_engine = override.pop("_on_engine", None)      # research hook: callable(engine) after construction
    st = {**cfg["strategy"], **override}
    events, trades, cur, cum = [], [], {"dt": None}, {"r": 0.0}

    def on_event(kind, data):
        e = {k: v for k, v in data.items() if k != "bar"}
        e.setdefault("dt", cur["dt"])
        e["kind"] = kind
        events.append(e)

    def on_trade(t):
        cum["r"] += t["rr"]
        trades.append({**t, "cum_r": round(cum["r"], 3)})
        events.append({"kind": "TRADE", "dt": t.get("exit_dt"),
                       **{k: t.get(k) for k in ("side", "entry", "stop", "tp", "r",
                          "exit_px", "outcome", "exit_kind", "rr", "fill_dt",
                          "setup_dt", "breakout_dt", "stop_dt", "bars_held")}})

    eng = PaperSimEngine(
        in_session=window_pred(cfg), in_day=flatten_pred(cfg), tick=st["tick"],
        min_successive=st["min_successive_sweeps"], min_r_pts=st["min_r_pts"],
        max_r_pts=st.get("max_r_pts", 0.0), max_r_vol_mult=st.get("max_r_vol_mult", 0.0),
        vol_gate_pts=st["vol_gate_pts"], stop_mode=st.get("stop_mode", "extreme"),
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
        fvg_mode=st.get("fvg_mode", "close_in"),   # close_in | test (v0.29.0)
        fvg_side_mode=st.get("fvg_side_mode", "any"),   # any | directional (v0.30.0)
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
        be_r=st.get("be_r", 0.0),   # parity: paper_sim reads this from config too
        same_bar_tp=st.get("same_bar_tp", "allow"),   # Z1 fill-bar TP bound
        same_bar_tp_frac=st.get("same_bar_tp_frac", 0.5),
        liq_filter=st.get("liq_filter", False),       # L1 liquidity-level skip
        liq_tf_min=st.get("liq_tf_min", 5),
        liq_pivot_k=st.get("liq_pivot_k", 2),
        trail_after_r=st.get("trail_after_r", 0.0),
        trail_buffer_r=st.get("trail_buffer_r", 0.0),
        trail_mode=st.get("trail_mode", "adverse"),
        cooldown_loss_rate=st.get("cooldown_loss_rate", 0.0),
        cooldown_window_h=st.get("cooldown_window_h", 6.0),
        cooldown_min_trades=st.get("cooldown_min_trades", 8),
        cooldown_pause_h=st.get("cooldown_pause_h", 6.0),
        sweep_mode=st.get("sweep_mode", "close"),   # setup-candle definition (v0.27.0)
        entry_mode=st.get("entry_mode", "break_retest"),   # when it is traded (v0.28.0)
        setup_wick_rule=st.get("setup_wick_rule", "off"),  # off|longer|beyond (v0.31.0)
        line_mode=st.get("line_mode", "setup_extreme"),   # T46.B1 (v0.48.0)
        fvg_inversion=st.get("fvg_inversion", "off"),   # T46.C2 (v0.49.0)
        fvg_inversion_max_age_min=st.get("fvg_inversion_max_age_min", 240),
        fvg_inversion_side=st.get("fvg_inversion_side", "directional"),
        fvg_inversion_min_age_min=st.get("fvg_inversion_min_age_min", 0),   # T46.C2 (v0.49.1)
        vp_tp_mode=st.get("vp_tp_mode", "off"),   # T47.VP10 (v0.50.0): off | record | node
        vp_tp_min_r=st.get("vp_tp_min_r", 0.7),
        vp_tp_max_r=st.get("vp_tp_max_r", 2.0),
        vp_tp_cands=st.get("vp_tp_cands", "all"),
        vp_bal_band=st.get("vp_bal_band", 0.30),   # T47.VP13 (v0.51.0): strategy_mode vp_balance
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
        vp_lvl_profiles=st.get("vp_lvl_profiles", "prior_rth,prior_on"),   # T47.VP12-E (v0.53.0): strategy_mode vp_level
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
        smt_htf_filter=st.get("smt_htf_filter", False),   # T32.SMT-1h (ES feed, backtest only)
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
        smt_es_filter=st.get("smt_es_filter", False),   # N3: ES feed from data/ (backtest only)
        smt_fn=_smt_fn(st) if (st.get("smt_es_filter", False) or st.get("smt_htf_filter", False)) else None,
        skip_prob=st.get("skip_prob", 0.0),   # T27 in-engine random-skip null
        skip_seed=st.get("skip_seed", 0),
        filter_action=st.get("filter_action", "skip"),   # T37 (v0.47.0): skip | phantom
        ext_flags_file=st.get("ext_flags_file", None),   # T37: CSV start_et,end_et,side,label
        ext_flags_labels=st.get("ext_flags_labels", None),
        tp_fraction=st.get("tp_fraction", 1.0),   # T37: fraction closed at the target
        vp_exit_mode=st.get("vp_exit_mode", "off"),   # T47.VP-X1 (v0.54.0): off | record | reclaim
        vp_exit_confirm=st.get("vp_exit_confirm", 1),
        vp_exit_wording=st.get("vp_exit_wording", "accept"),
        vp_exit_poc=st.get("vp_exit_poc", "developing"),
        entry_embargo_bars=st.get("entry_embargo_bars", 0),
        embargo_mode=st.get("embargo_mode", "wait"),
        max_concurrent=st.get("max_concurrent", 1),
        on_event=on_event, on_trade=on_trade)
    if on_engine is not None:
        on_engine(eng)
    for b in bars:
        cur["dt"] = b.dt
        eng.on_bar(b)
    eng.finalize()
    return trades, events, st


PHANTOM_COLS = ("side", "entry", "stop", "tp", "r", "exit_px", "outcome", "exit_kind", "rr",
                "fill_dt", "exit_dt", "setup_dt", "breakout_dt", "stop_dt", "bars_held", "vol24", "phantom")


def phantoms_of(events):
    """T37: the phantom trades of a run (events of kind PHANTOM), in exit order — the same
    fields as a trade dict. Phantoms never enter `trades` (RULE 2: trades.csv is unchanged)."""
    return [e for e in events if e.get("kind") == "PHANTOM"]


def persist(reports_dir, label, version, data_file, bars, st, fr, summary_text, events, trades):
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe = version.replace("+", "_").replace("-", "_")
    d = Path(reports_dir) / f"{ts}__{safe}__{label}"
    d.mkdir(parents=True, exist_ok=True)
    header = (
        f"backtest report\n"
        f"  version    : {version}\n"
        f"  generated  : {datetime.now():%Y-%m-%d %H:%M:%S}\n"
        f"  data       : {data_file}  ({bars[0].dt} -> {bars[-1].dt}, {len(bars)} bars)\n"
        f"  config     : stop_mode={st.get('stop_mode')} same_side_replace={st.get('same_side_replace')} "
        f"min_r_pts={st['min_r_pts']} vol_gate_pts={st['vol_gate_pts']} "
        f"max_r_vol_mult={st.get('max_r_vol_mult')}\n"
        f"  friction   : ${fr['commission_rt']}/RT comm, {fr['slippage_ticks']} tick slip, "
        f"{fr['risk_pct']}%/trade, ${fr['point_value']}/pt\n\n")
    (d / "report.txt").write_text(header + summary_text + "\n")
    with (d / "events.jsonl").open("w") as f:
        for e in events:
            f.write(json.dumps(e, default=str) + "\n")
    cols = ["fill_ts_et", "side", "entry", "stop", "tp", "r", "exit_ts_et", "exit_px",
            "outcome", "exit_kind", "rr", "cum_r", "bars_held", "vol24", "setup_dt",
            "breakout_dt", "stop_dt",
            *VP_COLS, *VPB_COLS, *VPS_COLS, *VPL_COLS, *VPX_COLS]   # identical schema to paper_sim's live trades.csv (v0.50.0: + VP_COLS)
    with (d / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for t in trades:
            w.writerow([t.get("fill_dt"), t["side"], t["entry"], t["stop"], t["tp"], t["r"],
                        t.get("exit_dt"), t["exit_px"], t["outcome"], t["exit_kind"],
                        round(t["rr"], 3), t.get("cum_r"), t.get("bars_held"),
                        t.get("vol24"), t.get("setup_dt"), t.get("breakout_dt"),
                        t.get("stop_dt"), *vp_vals(t)])
    ph = phantoms_of(events)
    if ph:          # T37: phantoms get their own file; trades.csv keeps its schema
        with (d / "phantoms.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(PHANTOM_COLS)
            for t in ph:
                w.writerow([round(t["rr"], 3) if k == "rr" else t.get(k) for k in PHANTOM_COLS])
    (d / "config.json").write_text(json.dumps(
        {"version": version, "data": data_file, "strategy": st, "friction": fr},
        indent=2, default=str))
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("--config", default="config/paper_sim.yaml")
    ap.add_argument("--compare", action="store_true",
                    help="also run baseline + per-change attribution, each persisted")
    ap.add_argument("--commission", type=float, default=perf.DEFAULTS["commission_rt"])
    ap.add_argument("--slippage-ticks", type=float, default=perf.DEFAULTS["slippage_ticks"])
    ap.add_argument("--risk-pct", type=float, default=perf.DEFAULTS["risk_pct"])
    ap.add_argument("--point-value", type=float, default=perf.DEFAULTS["point_value"])
    ap.add_argument("--start-balance", type=float, default=10000.0,
                    help="account starting balance for the start->end balance sim (fixed-fractional)")
    ap.add_argument("--risk-per-trade-usd", type=float, default=0.0,
                    help="F1 constant-$ sizing: risk a fixed $ per trade (size contracts to it), "
                         "reporting the realistic integer-contract $-equity + max-$ drawdown; 0=off")
    ap.add_argument("--contract-cap", type=int, default=0,
                    help="cap contracts under --risk-per-trade-usd sizing (0=no cap)")
    ap.add_argument("--label", default=None, help="run label (default derived from config)")
    ap.add_argument("--reports-dir", default="reports")
    ap.add_argument("--no-persist", action="store_true")
    ap.add_argument("--start-date", default=None, help="OOS slice: only bars with dt >= this (YYYY-MM-DD)")
    ap.add_argument("--end-date", default=None, help="OOS slice: only bars with dt < this (YYYY-MM-DD)")
    ap.add_argument("--overext", action="store_true", help="enable the overextension entry filter")
    args = ap.parse_args()

    version = code_version()
    if version.endswith("-dirty"):
        print(f"⚠️  {version}: uncommitted code changes. Per CLAUDE.md, bump "
              f"STRATEGY_VERSION and commit before logging a real run.", file=sys.stderr)
    cfg = yaml.safe_load(open(args.config))
    bars = load_bars(args.data)
    if args.start_date or args.end_date:
        s = datetime.fromisoformat(args.start_date) if args.start_date else datetime.min
        e = datetime.fromisoformat(args.end_date) if args.end_date else datetime.max
        bars = [b for b in bars if s <= b.dt < e]
    fr = dict(point_value=args.point_value, tick=cfg["strategy"]["tick"],
              commission_rt=args.commission, slippage_ticks=args.slippage_ticks,
              risk_pct=args.risk_pct, start_balance=args.start_balance,
              risk_per_trade_usd=args.risk_per_trade_usd, contract_cap=args.contract_cap)
    instr = "NQ" if args.point_value == 20 else ("MNQ" if args.point_value == 2 else f"${args.point_value}pt")
    print(f"=== backtest {version} ===")
    print(f"{len(bars)} bars: {bars[0].dt} -> {bars[-1].dt}   [{instr}]\n")

    suf = "_overext" if args.overext else ""
    base_label = args.label or f"{instr.lower()}_{cfg['strategy'].get('stop_mode','extreme')}{suf}"
    variants = {base_label: {}}
    if args.compare:
        variants = {
            f"{instr.lower()}_baseline_extreme_noss{suf}": dict(stop_mode="extreme", same_side_replace=False),
            f"{instr.lower()}_swing_only{suf}":            dict(stop_mode="swing", same_side_replace=False),
            f"{instr.lower()}_sameside_only{suf}":         dict(stop_mode="extreme", same_side_replace=True),
            f"{instr.lower()}_swing_sameside{suf}":        dict(stop_mode="swing", same_side_replace=True),
        }
    if args.overext:
        for ov in variants.values():
            ov["overext_filter"] = True
    for label, ov in variants.items():
        trades, events, st = run(bars, cfg, **ov)
        summary = perf.format_summary(perf.summarize(trades, **fr), label)
        print(summary)
        if not args.no_persist:
            d = persist(args.reports_dir, label, version, args.data, bars, st, fr, summary, events, trades)
            print(f"  -> persisted: {d}/  ({len(events)} events, {len(trades)} trades)")
        print()


if __name__ == "__main__":
    main()
