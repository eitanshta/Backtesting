"""Self-simulated paper run — forward-test the MTLS strategy on a LIVE candle
feed without a broker in the fill path.

We pull COMPLETED 1m candles from IBKR (delayed is fine — see below) and resolve
the strategy's fills ourselves via src.sim_engine.PaperSimEngine, which mirrors
the validated backtest bar-for-bar. NO orders are ever sent to IBKR; the IBKR
connection is used purely as a candle source.

Why this is valid on delayed data: the bug with IBKR paper trading on a delayed
feed is that IBKR's *fill simulator* runs on stale quotes (instant through-fills,
broken brackets). Here we don't use IBKR's fill simulator at all — we resolve
fills against the candle OHLC, the same assumption the backtest validated. A
late candle just means we log the trade late; the numbers are exact.

What this tests:   real-time, no-lookahead, out-of-sample edge + operational
                   robustness (runs for days, data gaps, reconnects).
What it does NOT:  real broker fills / slippage / does-a-touch-actually-fill —
                   that needs real-time data at IBKR (after the futures cooldown).

Usage:
  .venv/bin/python scripts/paper_sim.py [--config config/paper_sim.yaml] [--max-minutes N]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.sessions import window_pred, flatten_pred  # ONE implementation (RULE 2)
from src.sim_engine import PaperSimEngine
from src.state_machine import reject_msg, VP_COLS, VPB_COLS, VPS_COLS, VPL_COLS, VPX_COLS, vp_vals
from src.version import code_version

from ib_async import IB, ContFuture

ET = ZoneInfo("America/New_York")
IL = ZoneInfo("Asia/Jerusalem")


class Bar:
    """Adapter: ib bar -> the .dt/.o/.h/.l/.c shape the engine expects (naive ET)."""
    __slots__ = ("dt", "o", "h", "l", "c", "v")

    def __init__(self, b):
        d = b.date
        if d.tzinfo is not None:
            d = d.astimezone(ET).replace(tzinfo=None)
        self.dt = d
        self.o, self.h, self.l, self.c = b.open, b.high, b.low, b.close
        self.v = b.volume


class PaperSim:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.ib = IB()
        self.contract = None
        self.last_bar_dt = None
        self.killed = False
        self._in_window = window_pred(cfg)
        self._in_day = flatten_pred(cfg)
        self.engine = PaperSimEngine(
            in_session=self.in_window,
            in_day=self.in_day,
            tick=cfg["strategy"]["tick"],
            min_successive=cfg["strategy"]["min_successive_sweeps"],
            min_r_pts=cfg["strategy"]["min_r_pts"],
            max_r_pts=cfg["strategy"].get("max_r_pts", 0.0),
            max_r_vol_mult=cfg["strategy"].get("max_r_vol_mult", 0.0),
            vol_gate_pts=cfg["strategy"]["vol_gate_pts"],
            stop_mode=cfg["strategy"].get("stop_mode", "extreme"),
            wick_stop_ticks=cfg["strategy"].get("wick_stop_ticks", 1),
            swing_stop_ticks=cfg["strategy"].get("swing_stop_ticks", 1),
            swing_count_window_min=cfg["strategy"].get("swing_count_window_min", 0),
            swing_count_min=cfg["strategy"].get("swing_count_min", 0),
            fvg_filter=cfg["strategy"].get("fvg_filter", False),
            fvg_max_eaten=cfg["strategy"].get("fvg_max_eaten", 0.0),
            fvg_min_size_pts=cfg["strategy"].get("fvg_min_size_pts", 0.0),
            fvg_reject_wick_break=cfg["strategy"].get("fvg_reject_wick_break", False),
            fvg_min_attempts=cfg["strategy"].get("fvg_min_attempts", 0),
            fvg_max_attempts=cfg["strategy"].get("fvg_max_attempts", 0),
            fvg_mode=cfg["strategy"].get("fvg_mode", "close_in"),   # RULE 2 parity (v0.29.0)
            fvg_side_mode=cfg["strategy"].get("fvg_side_mode", "any"),   # RULE 2 parity (v0.30.0)
            trend_ema_len=cfg["strategy"].get("trend_ema_len", 0),
            setup_gate_mode=cfg["strategy"].get("setup_gate_mode", "and"),
            trend_short_rule=cfg["strategy"].get("trend_short_rule", "with"),
            trend_long_rule=cfg["strategy"].get("trend_long_rule", "with"),
            trend_ma_type=cfg["strategy"].get("trend_ma_type", "ema"),
            trend_ma_tf_min=cfg["strategy"].get("trend_ma_tf_min", 1),
            trend2_len=cfg["strategy"].get("trend2_len", 0),
            trend2_ma_type=cfg["strategy"].get("trend2_ma_type", "sma"),
            trend2_tf_min=cfg["strategy"].get("trend2_tf_min", 1),
            trend2_short_rule=cfg["strategy"].get("trend2_short_rule", "any"),
            trend2_long_rule=cfg["strategy"].get("trend2_long_rule", "any"),
            liq_sweep_tf_min=cfg["strategy"].get("liq_sweep_tf_min", 0),
            liq_sweep_filter=cfg["strategy"].get("liq_sweep_filter", False),
            liq_sweep_lookback=cfg["strategy"].get("liq_sweep_lookback", 0),
            same_side_replace=cfg["strategy"].get("same_side_replace", False),
            # parity: every engine option backtest_sim reads from config must also
            # be read here, or backtest and live diverge on the same config.
            overext_filter=cfg["strategy"].get("overext_filter", False),
            be_r=cfg["strategy"].get("be_r", 0.0),
            # Z1 fill-bar TP bound. paper_sim SIMULATES fills off completed 1m
            # candles, so it has the same same-bar ambiguity the backtest does and
            # must read the same key. paper_bot.py (real broker fills, real fill
            # times) has no such ambiguity and drives SweepStateMachine directly,
            # so there is nothing to plumb there.
            same_bar_tp=cfg["strategy"].get("same_bar_tp", "allow"),
            same_bar_tp_frac=cfg["strategy"].get("same_bar_tp_frac", 0.5),
            # L1 liquidity-level skip (research, default OFF)
            liq_filter=cfg["strategy"].get("liq_filter", False),
            liq_tf_min=cfg["strategy"].get("liq_tf_min", 5),
            liq_pivot_k=cfg["strategy"].get("liq_pivot_k", 2),
            trail_after_r=cfg["strategy"].get("trail_after_r", 0.0),
            trail_buffer_r=cfg["strategy"].get("trail_buffer_r", 0.0),
            trail_mode=cfg["strategy"].get("trail_mode", "adverse"),
            cooldown_loss_rate=cfg["strategy"].get("cooldown_loss_rate", 0.0),
            cooldown_window_h=cfg["strategy"].get("cooldown_window_h", 6.0),
            cooldown_min_trades=cfg["strategy"].get("cooldown_min_trades", 8),
            cooldown_pause_h=cfg["strategy"].get("cooldown_pause_h", 6.0),
            sweep_mode=cfg["strategy"].get("sweep_mode", "close"),   # RULE 2 parity (v0.27.0)
            entry_mode=cfg["strategy"].get("entry_mode", "break_retest"),   # RULE 2 parity (v0.28.0)
            setup_wick_rule=cfg["strategy"].get("setup_wick_rule", "off"),   # RULE 2 parity (v0.31.0)
            line_mode=cfg["strategy"].get("line_mode", "setup_extreme"),   # RULE 2 parity (T46.B1, v0.48.0)
            fvg_inversion=cfg["strategy"].get("fvg_inversion", "off"),   # T46.C2 (v0.49.0)
            fvg_inversion_max_age_min=cfg["strategy"].get("fvg_inversion_max_age_min", 240),
            fvg_inversion_side=cfg["strategy"].get("fvg_inversion_side", "directional"),
            fvg_inversion_min_age_min=cfg["strategy"].get("fvg_inversion_min_age_min", 0),   # T46.C2 (v0.49.1)
            vp_tp_mode=cfg["strategy"].get("vp_tp_mode", "off"),   # T47.VP10 (v0.50.0); needs the
            vp_tp_min_r=cfg["strategy"].get("vp_tp_min_r", 0.7),   # warm-up to reach the previous
            vp_tp_max_r=cfg["strategy"].get("vp_tp_max_r", 2.0),   # 18:00 (logged at start-up)
            vp_tp_cands=cfg["strategy"].get("vp_tp_cands", "all"),
            vp_bal_band=cfg["strategy"].get("vp_bal_band", 0.30),   # T47.VP13 (v0.51.0): strategy_mode vp_balance
            vp_bal_min_bars=cfg["strategy"].get("vp_bal_min_bars", 120),
            vp_bal_stop_pts=cfg["strategy"].get("vp_bal_stop_pts", 3.0),
            vp_bal_target=cfg["strategy"].get("vp_bal_target", "edge"),
            vp_bal_orders=cfg["strategy"].get("vp_bal_orders", "refresh"),
            vp_bal_shift_frac=cfg["strategy"].get("vp_bal_shift_frac", 0.0),
            vp_bal_stop_after_loss=cfg["strategy"].get("vp_bal_stop_after_loss", 0),   # T47.VP-F (v0.55.0)
            vp_stop_mode=cfg["strategy"].get("vp_stop_mode", "off"),   # T47.VP11 (v0.52.0): off | record | node
            vp_stop_cap_r=cfg["strategy"].get("vp_stop_cap_r", 2.0),
            vp_stop_pts=cfg["strategy"].get("vp_stop_pts", 3.0),
            vp_stop_only=cfg["strategy"].get("vp_stop_only", "any"),
            vp_stop_floor=cfg["strategy"].get("vp_stop_floor", "reject"),   # T47.VP11 (v0.52.1): reject | fallback
            vp_stop_tp=cfg["strategy"].get("vp_stop_tp", "node"),   # node | swing (report run r)
            vp_lvl_profiles=cfg["strategy"].get("vp_lvl_profiles", "prior_rth,prior_on"),   # T47.VP12-E (v0.53.0): strategy_mode vp_level
            vp_lvl_stop_pts=cfg["strategy"].get("vp_lvl_stop_pts", 12.0),
            vp_lvl_stop_mode=cfg["strategy"].get("vp_lvl_stop_mode", "fixed"),
            vp_lvl_target=cfg["strategy"].get("vp_lvl_target", "1r"),
            vp_lvl_add_poc=cfg["strategy"].get("vp_lvl_add_poc", False),
            vp_lvl_shift_frac=cfg["strategy"].get("vp_lvl_shift_frac", 0.0),
            vp_lvl_first_only=cfg["strategy"].get("vp_lvl_first_only", True),
            vp_lvl_ny_from=cfg["strategy"].get("vp_lvl_ny_from", "10:00"),
            htf_c2_tf_min=cfg["strategy"].get("htf_c2_tf_min", 0),   # T27.C1 (v0.35.0)
            htf_c2_filter=cfg["strategy"].get("htf_c2_filter", False),
            htf_c2_windows=cfg["strategy"].get("htf_c2_windows", None),   # T29 (v0.38.0)
            htf_c2_anchor_min=cfg["strategy"].get("htf_c2_anchor_min", 0),   # T31 (v0.39.0)
            trig_body_min=cfg["strategy"].get("trig_body_min", 0.0),
            setup_wick_ratio_max=cfg["strategy"].get("setup_wick_ratio_max", 0.0),
            trig_late_skip_min=cfg["strategy"].get("trig_late_skip_min", 0),
            pdh_sweep_filter=cfg["strategy"].get("pdh_sweep_filter", False),
            cancel_on_close_back=cfg["strategy"].get("cancel_on_close_back", False),
            strategy_mode=cfg["strategy"].get("strategy_mode", "default"),   # T31.K1 (v0.41.0)
            tp_r_mult=cfg["strategy"].get("tp_r_mult", 1.0),   # T31.X1 (v0.42.0): 0 = no target
            setup_wick_max_pts=cfg["strategy"].get("setup_wick_max_pts", 0.0),   # T31.N2c
            max_hold_bars=cfg["strategy"].get("max_hold_bars", 480),   # the engine hold cap (was fixed)
            min_r_vol_mult=cfg["strategy"].get("min_r_vol_mult", 0.0),   # T32.V1 (v0.43.0)
            tp_vol_mult=cfg["strategy"].get("tp_vol_mult", 0.0),   # T32.V2
            setup_wick_max_vol_mult=cfg["strategy"].get("setup_wick_max_vol_mult", 0.0),   # T32.V3
            iccisd_ltf_min=cfg["strategy"].get("iccisd_ltf_min", 0),   # T32.K1-5m
            sweep_ref=cfg["strategy"].get("sweep_ref", "prev_candle"),   # T32.A3
            smt_htf_filter=_no_live_es(cfg["strategy"].get("smt_htf_filter", False)),   # T32 SMT-1h needs an ES feed
            smt_htf_tf_min=cfg["strategy"].get("smt_htf_tf_min", 0),
            side_mode=cfg["strategy"].get("side_mode", "both"),   # T33 (v0.44.0)
            setup_wick_windows=cfg["strategy"].get("setup_wick_windows", None),   # T33: scope of the wick gates
            key_level_filter=cfg["strategy"].get("key_level_filter", "off"),   # T33.A3o
            vol_measure=cfg["strategy"].get("vol_measure", "vol24"),   # T33: vol24 | tr120 | pdr
            iccisd_ltf_fvg=cfg["strategy"].get("iccisd_ltf_fvg", "ltf"),   # T34.B12: ltf | 1m
            setup_flow_source=cfg["strategy"].get("setup_flow_source", "off"),   # T36 (v0.46.0): shadow ledger
            setup_flow_gate=cfg["strategy"].get("setup_flow_gate", "off"),   # T36: opp_flow | same_flow | same_loss | opp_win
            setup_flow_window_min=cfg["strategy"].get("setup_flow_window_min", 0),
            setup_flow_min=cfg["strategy"].get("setup_flow_min", 1),
            smt_es_filter=_no_live_es(cfg["strategy"].get("smt_es_filter", False)),   # N3 needs an ES feed
            skip_prob=cfg["strategy"].get("skip_prob", 0.0),   # T27 in-engine random-skip null
            skip_seed=cfg["strategy"].get("skip_seed", 0),
            # T37 (v0.47.0). ext_flags_file is read ONCE at start-up: prepare it BEFORE the
            # session (e.g. the prior close's VIX9D/VIX row for tonight); a row added while the
            # sim runs is not seen until restart. Phantoms are logged (PHANTOM) and written to
            # phantoms.csv; trades.csv / session R exclude them, exactly as in backtest_sim.
            filter_action=cfg["strategy"].get("filter_action", "skip"),
            ext_flags_file=cfg["strategy"].get("ext_flags_file", None),
            ext_flags_labels=cfg["strategy"].get("ext_flags_labels", None),
            tp_fraction=cfg["strategy"].get("tp_fraction", 1.0),
            vp_exit_mode=cfg["strategy"].get("vp_exit_mode", "off"),   # T47.VP-X1 (v0.54.0): off | record | reclaim
            vp_exit_confirm=cfg["strategy"].get("vp_exit_confirm", 1),
            vp_exit_wording=cfg["strategy"].get("vp_exit_wording", "accept"),
            vp_exit_poc=cfg["strategy"].get("vp_exit_poc", "developing"),
            entry_embargo_bars=cfg["strategy"].get("entry_embargo_bars", 0),
            embargo_mode=cfg["strategy"].get("embargo_mode", "wait"),
            max_concurrent=cfg["strategy"].get("max_concurrent", 1),
            on_trade=self._on_trade,
            on_event=self._on_event,
        )
        logdir = Path(cfg["logging"]["dir"])
        logdir.mkdir(parents=True, exist_ok=True)
        self.events_path = logdir / f"events-{datetime.now(ET):%Y%m%d}.jsonl"
        self.trades_path = logdir / "trades.csv"
        cols = ["fill_ts_et", "side", "entry", "stop", "tp", "r",
                "exit_ts_et", "exit_px", "outcome", "exit_kind", "rr",
                "cum_r", "bars_held", "vol24", "setup_dt", "breakout_dt",
                "stop_dt", *VP_COLS, *VPB_COLS, *VPS_COLS, *VPL_COLS, *VPX_COLS]   # schema kept identical to backtest_sim's trades.csv
        if self.trades_path.exists():
            with self.trades_path.open() as f:
                head = f.readline().strip()
            if head != ",".join(cols):
                # v0.50.0 added VP_COLS: never append rows of a new schema under an old header —
                # the old file is kept intact under a dated name and a fresh one is started.
                self.trades_path.rename(self.trades_path.with_name(
                    f"trades.oldschema-{datetime.now(ET):%Y%m%d-%H%M%S}.csv"))
        if not self.trades_path.exists():
            with self.trades_path.open("w", newline="") as f:
                csv.writer(f).writerow(cols)
        # Per-session bars in load_bars() schema, so scripts/analyze_missed.py can
        # walk the tree of replaced/skipped opportunities for THIS exact session.
        self.bars_path = logdir / f"bars-{datetime.now(ET):%Y%m%d}.csv"
        if not self.bars_path.exists():
            with self.bars_path.open("w", newline="") as f:
                csv.writer(f).writerow(
                    ["datetime", "open", "high", "low", "close", "volume"])
        # Tie this live run to a code version + the exact config (one line per run),
        # so its logged events can be traced to the commit that produced them.
        self.version = code_version()
        with (logdir / "run_meta.jsonl").open("a") as f:
            f.write(json.dumps({"ts": datetime.now(ET).isoformat(),
                                "version": self.version, "config": cfg}, default=str) + "\n")

    # --------------------------------------------------------------- logging
    def log(self, kind: str, msg: str, **data) -> None:
        try:
            now = datetime.now(ET)
            print(f"[{now:%m-%d %H:%M:%S} ET | {now.astimezone(IL):%H:%M} IL] "
                  f"{kind:>9} | {msg}", flush=True)
            with self.events_path.open("a") as f:
                f.write(json.dumps({"ts": now.isoformat(), "kind": kind,
                                    "msg": msg, **data}, default=str) + "\n")
        except Exception as e:
            try:
                print(f"[log-error] {kind}: {e}", flush=True)
            except Exception:
                pass

    def _on_event(self, kind: str, data: dict) -> None:
        if kind == "setup":
            self.log("setup", f"{data['side']} line={data['line']}", **data)
        elif kind == "armed":
            self.log("armed", f"{data['side']} entry={data['line']} "
                     f"stop={data['stop']} tp={data['tp']} R={data['r']:.2f}", **data)
        elif kind == "open":
            self.log("OPEN", f"{data['side']} @ {data['entry']} "
                     f"stop={data['stop']} tp={data['tp']} R={data['r']:.2f} "
                     f"vol24={self.engine.vol24():.2f}", **data)
        elif kind == "gated":
            self.log("gated", f"{data['side']} skipped: vol24 {data['vol24']} "
                     f"< {data['gate']}", **data)
        elif kind == "rejected":
            self.log("rejected", reject_msg(data.get("side"), data.get("r", 0),
                                            data.get("reason")), **data)
        # 'skipped' (overlap) and 'reset'/'pending_replaced' are routine; JSONL only
        elif kind in ("skipped", "reset", "pending_replaced"):
            self.log(kind, data.get("reason", kind), **data)
        elif kind == "phantom_open":     # T37: a phantom holds the slot, no P&L
            self.log("PH-OPEN", f"{data['side']} @ {data['entry']} stop={data['stop']} "
                     f"tp={data['tp']} ({data.get('phantom')})", **data)
        elif kind == "partial_tp":
            self.log("PARTIAL", f"{data['side']} {data['fraction']:.2f} out @ {data['tp']}", **data)
        elif kind == "PHANTOM":
            self.log("PHANTOM", f"{data['side']} {data['exit_kind']} @ {data['exit_px']} -> "
                     f"{data['rr']:+.2f}R not booked ({data.get('phantom')})",
                     **{k: data.get(k) for k in ("side", "entry", "stop", "tp", "r", "exit_px",
                                                 "outcome", "exit_kind", "rr", "setup_dt",
                                                 "fill_dt", "exit_dt", "phantom")})
            path = self.trades_path.with_name("phantoms.csv")
            new = not path.exists()
            with path.open("a", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["fill_ts_et", "side", "entry", "stop", "tp", "r", "exit_ts_et",
                                "exit_px", "outcome", "exit_kind", "rr", "bars_held", "vol24",
                                "setup_dt", "breakout_dt", "stop_dt", "phantom"])
                w.writerow([data.get("fill_dt"), data["side"], data["entry"], data["stop"],
                            data["tp"], data["r"], data.get("exit_dt"), data["exit_px"],
                            data["outcome"], data["exit_kind"], round(data["rr"], 3),
                            data.get("bars_held"), data.get("vol24"), data.get("setup_dt"),
                            data.get("breakout_dt"), data.get("stop_dt"), data.get("phantom")])

    def _on_trade(self, t: dict) -> None:
        e = self.engine
        wr = e.n_win / (e.n_win + e.n_loss) * 100 if (e.n_win + e.n_loss) else 0
        self.log("TRADE", f"{t['outcome'].upper()} {t['side']} {t['exit_kind']} "
                 f"@ {t['exit_px']} -> {t['rr']:+.2f}R | session {e.realized_r:+.2f}R "
                 f"over {len(e.trades)} ({wr:.0f}% W) | held {t['bars_held']}b",
                 **{k: t[k] for k in ("side", "entry", "stop", "tp", "r",
                                      "exit_px", "outcome", "exit_kind", "rr",
                                      "setup_dt", "breakout_dt", "stop_dt",
                                      "fill_dt", "exit_dt", "bars_held")})
        with self.trades_path.open("a", newline="") as f:
            csv.writer(f).writerow(
                [t["fill_dt"], t["side"], t["entry"], t["stop"], t["tp"], t["r"],
                 t["exit_dt"], t["exit_px"], t["outcome"], t["exit_kind"],
                 round(t["rr"], 3), round(e.realized_r, 3), t["bars_held"],
                 t["vol24"], t["setup_dt"], t["breakout_dt"], t.get("stop_dt"), *vp_vals(t)])

    # ---------------------------------------------------------- session window
    def in_window(self, dt_et: datetime) -> bool:
        """Delegates to src.sessions.window_pred — ONE implementation (RULE 2). The
        local copy this replaced understood only a single start_et->end_et block, so a
        config using disjoint `windows` would have traded the dead hours live while the
        backtest skipped them."""
        return self._in_window(dt_et)

    def in_day(self, dt_et: datetime) -> bool:
        return self._in_day(dt_et)

    # ------------------------------------------------------------- connection
    def _connect(self) -> None:
        c = self.cfg["connection"]
        self.ib.connect(c["host"], c["port"], clientId=c["client_id"], timeout=15)
        self.ib.reqMarketDataType(3)   # delayed OK — we never trust IBKR's fills
        inst = self.cfg["instrument"]
        cont = ContFuture(inst["symbol"], exchange=inst["exchange"])
        self.ib.qualifyContracts(cont)
        self.contract = cont
        self.log("startup", f"connected {c['host']}:{c['port']} (candles only) — "
                 f"{cont.localSymbol} exp {cont.lastTradeDateOrContractMonth}")

    def _ensure_connected(self) -> bool:
        """Reconnect the candle socket if it drops. The engine state is KEPT
        intact across reconnects — when bars resume, the engine's own
        session-gap rule flattens any stale open position correctly."""
        if self.ib.isConnected():
            return True
        self.log("warn", "socket disconnected — reconnecting…")
        backoff = 5
        for attempt in range(1, 100000):
            if self.killed:
                return False
            try:
                self.ib.disconnect()
            except Exception:
                pass
            try:
                self.ib.sleep(backoff)
            except Exception:
                import time
                time.sleep(backoff)
            try:
                self._connect()
                self.log("startup", f"reconnected (attempt {attempt})")
                return True
            except Exception as e:
                self.log("warn", f"reconnect attempt {attempt} failed: {e}")
                backoff = min(backoff * 2, 30)
        return False

    def _warmup(self) -> None:
        """Seed the engine's machine + vol buffer from 2 days of 1m bars so it
        starts live with full context (and a populated vol24)."""
        warm_bars = self.ib.reqHistoricalData(
            self.contract, endDateTime="", durationStr="2 D",
            barSizeSetting="1 min", whatToShow="TRADES", useRTH=False,
            keepUpToDate=False)
        warm = [Bar(b) for b in warm_bars[:-1]]    # last bar may be forming
        for b in warm:
            self.engine.on_bar(b, warmup=True)
        self.last_bar_dt = warm[-1].dt if warm else None
        # T47.VP10 (v0.50.0): the developing volume profile (vp_tp_mode) is built from the
        # machine's `recent` bars since the current Globex day's 18:00 — state how deep the
        # priming reaches. IB "2 D" with useRTH=False = the last two Globex sessions, so a
        # start inside a session reaches its 18:00; a start in the 17:00-18:00 halt primes the
        # two completed sessions and tonight's profile then builds from live bars from 18:00.
        if warm:
            from src.volume_profile import globex_day_start
            need = globex_day_start(warm[-1].dt + timedelta(minutes=1))
            rec = self.engine.sm.recent
            self.log("startup", f"recent primed with {len(rec)} bars ({rec[0].dt} -> {rec[-1].dt}); "
                     f"current Globex day opens {need}: "
                     f"{'COVERED' if rec[0].dt <= need else 'NOT covered - dev profile truncated'}"
                     f" (vp_tp_mode={self.cfg['strategy'].get('vp_tp_mode', 'off')}, "
                     f"strategy_mode={self.cfg['strategy'].get('strategy_mode', 'default')})")
        self.log("startup", f"warmed up on {len(warm)} bars "
                 f"(last {self.last_bar_dt}); "
                 f"machine={self.engine.sm.state[0] if self.engine.sm.state else 'None'}; "
                 f"vol24={self.engine.vol24():.2f}pt")

    # ----------------------------------------------------------- bar loop
    def _poll_bars(self) -> None:
        try:
            recent = self.ib.reqHistoricalData(
                self.contract, endDateTime="", durationStr="3600 S",
                barSizeSetting="1 min", whatToShow="TRADES", useRTH=False,
                keepUpToDate=False)
        except Exception as e:
            self.log("warn", f"bar poll failed: {e}")
            return
        if len(recent) < 2:
            return
        completed = [Bar(b) for b in recent[:-1]]   # final bar may be forming
        new = [b for b in completed
               if self.last_bar_dt is None or b.dt > self.last_bar_dt]
        for b in new:
            self.last_bar_dt = b.dt
            in_sess = self.in_window(b.dt)
            self.log("bar", f"{b.dt:%m-%d %H:%M} O={b.o} H={b.h} L={b.l} C={b.c} "
                     f"{'in' if in_sess else 'OUT-OF'}-session"
                     f"{' [POS ' + self.engine.pos['side'] + ']' if self.engine.pos else ''}")
            with self.bars_path.open("a", newline="") as f:
                csv.writer(f).writerow([b.dt.isoformat(sep=" "), b.o, b.h, b.l, b.c, b.v])
            self.engine.on_bar(b)

    def _heartbeat(self) -> None:
        e = self.engine
        pos = (f"{e.pos['side']} @ {e.pos['entry']} (held {e.span}b)"
               if e.pos else "flat")
        self.log("hb", f"running {e.realized_r:+.2f}R over {len(e.trades)} trades "
                 f"({e.n_win}W/{e.n_loss}L/{e.n_flat}flat) | pos: {pos} "
                 f"| vol24={e.vol24():.2f}")

    # ------------------------------------------------------------- main
    def run(self, max_minutes: float | None) -> None:
        self._connect()
        self._warmup()
        self.log("run", f"sim loop started [{self.version}] (window "
                 f"{self.cfg['session']['start_et']}-{self.cfg['session']['end_et']} ET, "
                 f"stop_mode={self.cfg['strategy'].get('stop_mode','extreme')}, "
                 f"mode={self.cfg['session']['mode']}, NO broker orders, "
                 f"max_minutes={max_minutes or 'unlimited'})")
        t0 = datetime.now(ET)
        last_poll = datetime.min.replace(tzinfo=ET)
        last_hb = datetime.now(ET)
        poll_every = timedelta(seconds=20)
        hb_every = timedelta(minutes=self.cfg["logging"].get("heartbeat_min", 15))
        try:
            while True:
                try:
                    self.ib.sleep(1)
                    now = datetime.now(ET)
                    if max_minutes and (now - t0) > timedelta(minutes=max_minutes):
                        self.log("run", "max-minutes reached — shutting down")
                        break
                    if not self._ensure_connected():
                        continue
                    if now - last_poll >= poll_every:
                        last_poll = now
                        self._poll_bars()
                    if now - last_hb >= hb_every:
                        last_hb = now
                        self._heartbeat()
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    # A socket drop surfaces as ConnectionError raised from
                    # ib.sleep()/reqHistoricalData() BEFORE _ensure_connected() can
                    # observe isConnected()==False, so it bypasses the reconnect
                    # check above. Catch it here and let the reconnect path
                    # re-establish — a transient TWS/network drop must never kill
                    # the run. (This crashed the 2026-06-12 run at 10:30 ET.)
                    self.log("warn", f"loop error ({type(e).__name__}: {e}) — recovering")
                    self._ensure_connected()
        except KeyboardInterrupt:
            self.log("run", "interrupted — shutting down")
        finally:
            e = self.engine
            self.log("run", f"FINAL: {e.realized_r:+.2f}R over {len(e.trades)} trades "
                     f"({e.n_win}W/{e.n_loss}L/{e.n_flat}flat)"
                     + (f"; open {e.pos['side']} position left running" if e.pos else ""))
            try:
                self.ib.disconnect()
            except Exception:
                pass


def _no_live_es(flag):
    if flag:
        raise NotImplementedError("smt_es_filter / smt_htf_filter (T31.N3, T32) need an aligned ES 1m feed; only "
                                  "scripts/backtest_sim.py provides one")
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/paper_sim.yaml")
    ap.add_argument("--max-minutes", type=float, default=None)
    args = ap.parse_args()
    with open(args.config) as f:
        cfg = yaml.safe_load(f)
    PaperSim(cfg).run(args.max_minutes)


if __name__ == "__main__":
    main()
