"""MTLS paper-trading bot — drives the SAME SweepStateMachine as the backtest.

Flow:
  startup: connect -> resolve front month -> warm up (2 days of 1m bars seed the
           machine + vol24) -> reconcile (clean slate: flatten/cancel leftovers)
  loop:    on every COMPLETED 1m bar: advance machine -> reconcile desired vs
           actual orders:
             machine PENDING + flat + in-window + gates pass -> bracket resting
             machine not PENDING (replaced/touched)          -> cancel resting
           real fills/exits arrive via order events; positions exit via bracket
           (stop @ structural extreme, TP @ 1R) or session flatten.
  logging: every event to runs/paper/events-<date>.jsonl, trades to trades.csv.
           Virtual 'touch' events are logged even while busy -> live fill-rate
           vs backtest touch=fill assumption is measurable from the logs.

Usage:
  python scripts/paper_bot.py [--config config/paper_bot.yaml] [--max-minutes N]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import deque
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.liquidity import LiquidityLevels
from src.state_machine import SweepStateMachine, reject_msg
from src.notify import TelegramNotifier

from ib_async import (IB, ContFuture, ExecutionFilter, LimitOrder, MarketOrder,
                      Order, util)

ET = ZoneInfo("America/New_York")
IL = ZoneInfo("Asia/Jerusalem")
VOL_WIN = 1440
# _enforce_stop: a breach beyond max(R, this) is "far" past the stop => flatten
# immediately (a real non-fire); a smaller breach waits one bar for the SL to fill.
FAR_STOP_PTS = 8.0


def session_date_for(dt_et: datetime, start_et: str, end_et: str) -> date:
    """The TRADING DAY a timestamp belongs to.

    A SESSION IS A TRADING DAY, not a process run. The strategy's window wraps
    midnight (16:00 -> 09:30 ET), so a 02:00 ET fill belongs to the session that
    opened at 16:00 the PREVIOUS calendar day. Keying state, the event log and the
    report on this — rather than on when the process happened to start — is what
    lets a restart RESUME the same session. Before this, every restart zeroed the
    counters, and a restart after midnight split one night across
    events-<day1>.jsonl and events-<day2>.jsonl so the report saw only half of it
    (observed 2026-08-03/04, six restarts in one night).
    """
    try:
        sh, sm = (int(x) for x in str(start_et).split(":"))
        eh, em = (int(x) for x in str(end_et).split(":"))
    except Exception:
        return dt_et.date()
    if (sh, sm) <= (eh, em):
        return dt_et.date()          # non-wrapping window => plain calendar date
    return (dt_et.date() if (dt_et.hour, dt_et.minute) >= (sh, sm)
            else (dt_et - timedelta(days=1)).date())


class Bar:
    """Adapter: ib bar -> the .dt/.o/.h/.l/.c shape the machine expects (ET)."""
    __slots__ = ("dt", "o", "h", "l", "c", "v")

    def __init__(self, b):
        d = b.date
        if d.tzinfo is not None:
            d = d.astimezone(ET).replace(tzinfo=None)
        self.dt = d
        self.o, self.h, self.l, self.c = b.open, b.high, b.low, b.close
        self.v = b.volume


class PaperBot:
    def __init__(self, cfg: dict):
        st = cfg["strategy"]
        if (st.get("filter_action", "skip") != "skip" or st.get("ext_flags_file")
                or st.get("tp_fraction", 1.0) != 1.0):
            # T37 (v0.47.0): this legacy order-sending bot does not implement phantoms, the
            # external-flag gate or the partial-target runner — refuse rather than diverge.
            raise NotImplementedError("filter_action / ext_flags_file / tp_fraction are honoured by "
                                      "PaperSimEngine (backtest_sim, paper_sim) only, not paper_bot")
        self.cfg = cfg
        self.ib = IB()
        self.sm = SweepStateMachine(
            tick=cfg["strategy"]["tick"],
            min_successive=cfg["strategy"]["min_successive_sweeps"],
            min_r_pts=cfg["strategy"]["min_r_pts"],
            max_r_pts=cfg["strategy"].get("max_r_pts", 0.0),
            max_r_vol_mult=cfg["strategy"].get("max_r_vol_mult", 0.0),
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
            vol_fn=self.vol24,
        )
        self.tr_window: deque[float] = deque(maxlen=VOL_WIN)
        self.prev_close: float | None = None
        self.contract = None
        self.bars = None
        self.entry_trade = None        # ib Trade for resting entry
        self.bracket_trades = []       # stop/tp Trades after entry fill
        self.position_side = None      # None | long | short
        self.entry_fill_px = None
        self.active = {}               # machine pending st mirrored when order placed
        self.session_realized_r = 0.0
        self.session_trades = 0
        self.killed = False
        # Z1 AUDIT (instrumentation only — never affects trading). The backtest
        # resolves a trade whose entry and exit fall in the SAME 1m bar using that
        # bar's full high/low, including price action that may PREDATE the fill. That
        # assumption carries 64-70% of all backtest R and cannot be checked on 1m
        # OHLC. It CAN be checked here for free: when a real fill's bar completes we
        # know both whether the bar's range reached the TP and whether we actually
        # exited inside that bar. Every live session therefore pays down the single
        # question that decides the strategy's sign, with no tick data required.
        # Aggregate with scripts/z1_audit.py.
        self._z1_pending = None
        self._fa_pending = None    # fill-quality audit (F2), see _fa_arm
        # L1 LIQUIDITY FILTER (research, default OFF). Uses the SAME
        # src/liquidity.py the backtest does — RULE 2, one implementation, because
        # a drifted filter means the backtest no longer predicts live. Skips an
        # entry whose SETUP candle CLOSED THROUGH the opposing latest confirmed
        # pivot. Evidence + caveats: research/IDEAS.md L1 (in-engine 7/8 cells
        # positive, 4/4 under same_bar_tp=guard; but coverage is only 8-9% and it
        # does NOT restore profitability).
        # The veto POINT differs from the engine by necessity: the engine vetoes at
        # touch, the live bot must decide BEFORE placing the resting order. The flag
        # depends only on the SETUP candle, which is already complete when we arm,
        # so the decision is identical either way.
        _liqcfg = self.cfg.get("strategy", {}) or {}
        self._liq_on = bool(_liqcfg.get("liq_filter", False))
        self._liq = (LiquidityLevels(_liqcfg.get("liq_tf_min", 5),
                                     _liqcfg.get("liq_pivot_k", 2))
                     if self._liq_on else None)
        self._flattening = False   # True while a flatten is in-flight (suppresses watchdog re-entry)
        self._stop_breach_bar = None      # latched bar dt of a marginal close-beyond-stop
        self._data_degraded_until = None  # monotonic ts: within window => stop-enforce fast path
        self._oca_seq = 0                 # monotonic => UNIQUE OCA group per protection
        self._last_flatten_px = None      # fill price of the most recent market-flatten
        self._closed_count = 0            # positions closed this session (for the alert)
        # Idle heartbeat: prove the bot is alive during a quiet stretch. Since
        # submitted entries are no longer pushed (v0.9.11), a resting order is
        # invisible on the phone, so silence is ambiguous — "quiet market" and
        # "dead bot" look identical. _hb_last is the last time the user actually
        # received a message: ANY trade alert resets it, so the heartbeat only ever
        # fires after a genuinely silent stretch (never alongside a fill).
        # PULL-based fill reconciliation. The orderStatus PUSH stream is NOT
        # reliable: an IBKR<->TWS 1100 blackout swallows fill events entirely
        # (2026-08-04, see _reconcile_fills). _seen_fills holds the permIds we have
        # already accounted for — populated by BOTH the push handlers and the
        # reconciler, so a fill is processed exactly once whichever path sees it.
        self._seen_fills: set[int] = set()
        self._reconcile_s = float((cfg.get("safety", {}) or {}).get("reconcile_sec", 20) or 0)
        self._last_reconcile = time.monotonic()
        _tg_cfg = (cfg.get("logging", {}) or {}).get("telegram", {}) or {}
        self._hb_every_s = float(_tg_cfg.get("heartbeat_min", 0) or 0) * 60.0
        self._hb_last = time.monotonic()
        self._hb_setups = 0               # setups seen since the last message sent
        self._start_dt = datetime.now(ET)
        # Telegram notifier (no-op unless logging.telegram.enabled + creds present).
        self.notifier = TelegramNotifier.from_config(cfg)
        self._pv = float(cfg.get("sizing", {}).get("point_value", 2.0))
        self._sym = str(cfg.get("instrument", {}).get("symbol", "MNQ"))
        logdir = Path(cfg["logging"]["dir"])
        logdir.mkdir(parents=True, exist_ok=True)
        # Keyed on the SESSION DATE (the trading day), not the process start, so a
        # restart appends to the same day's log and resumes the same counters.
        self._session_date = session_date_for(
            self._start_dt, cfg["session"]["start_et"], cfg["session"]["end_et"])
        self.events_path = logdir / f"events-{self._session_date:%Y%m%d}.jsonl"
        self.state_path = logdir / f"session-{self._session_date:%Y%m%d}.json"
        self.trades_path = logdir / "trades.csv"
        self._resumed_from = None
        self._load_session_state()
        if not self.trades_path.exists():
            with self.trades_path.open("w", newline="") as f:
                csv.writer(f).writerow(
                    ["ts_et", "side", "entry", "stop", "tp", "r",
                     "exit_px", "exit_kind", "realized_r", "vol24"])

    # ------------------------------------------------------------- helpers
    # ------------------------------------------------ session (= trading day) state
    def _load_session_state(self):
        """Resume this trading day's counters if the bot has already run today.

        Restarting mid-session (crash, redeploy, supervisor auto-restart) must not
        reset realized R / trade count / closed count: otherwise the running total
        and every Telegram "session_total_r out of N" silently start from zero and
        the day's record has to be reassembled by hand. trades.csv is the ledger of
        record; this file just carries the live counters across a restart.
        """
        try:
            if not self.state_path.exists():
                return
            d = json.loads(self.state_path.read_text())
            if d.get("session_date") != self._session_date.isoformat():
                return                      # a stale file from another day
            self.session_realized_r = float(d.get("session_realized_r", 0.0))
            self.session_trades = int(d.get("session_trades", 0))
            self._closed_count = int(d.get("closed_count", 0))
            self._resumed_from = d.get("updated_et")
        except Exception:
            pass    # a corrupt state file must never stop the bot from trading

    def _save_session_state(self):
        """Persist the day's counters after every change. Never raises — bookkeeping
        must not be able to break trading."""
        try:
            self.state_path.write_text(json.dumps({
                "session_date": self._session_date.isoformat(),
                "session_realized_r": round(self.session_realized_r, 6),
                "session_trades": self.session_trades,
                "closed_count": self._closed_count,
                "updated_et": datetime.now(ET).isoformat(),
            }, indent=2))
        except Exception:
            pass

    def log(self, kind: str, msg: str, **data):
        # Logging must NEVER raise into a caller — especially ib_async order/error
        # event handlers, where an exception would silently strand trading state.
        try:
            now = datetime.now(ET)
            line = (f"[{now:%H:%M:%S} ET | {now.astimezone(IL):%H:%M} IL] "
                    f"{kind:>10} | {msg}")
            print(line, flush=True)
            with self.events_path.open("a") as f:
                f.write(json.dumps({"ts": now.isoformat(), "kind": kind,
                                    "msg": msg, **data}, default=str) + "\n")
            n = getattr(self, "notifier", None)
            if n is not None:
                n.send_event(kind, msg, **data)   # routed + throttled; never raises
        except Exception as e:
            try:
                print(f"[log-error] {kind}: {e}", flush=True)
            except Exception:
                pass

    def vol24(self) -> float:
        if len(self.tr_window) < 200:
            return 0.0
        return sum(self.tr_window) / len(self.tr_window)

    def in_window(self, dt_et: datetime) -> bool:
        s = self.cfg["session"]
        if s["mode"] == "always":
            return True
        t = dt_et.time()
        start = dtime(*map(int, s["start_et"].split(":")))
        end = dtime(*map(int, s["end_et"].split(":")))
        if start <= end:
            return start <= t < end
        return t >= start or t < end

    def near_window_end(self, dt_et: datetime) -> bool:
        s = self.cfg["session"]
        if s["mode"] == "always":
            return False
        end = dtime(*map(int, s["end_et"].split(":")))
        end_dt = dt_et.replace(hour=end.hour, minute=end.minute, second=0)
        if end_dt < dt_et:
            end_dt += timedelta(days=1)
        return (end_dt - dt_et) <= timedelta(
            minutes=s["flatten_before_end_min"])

    # ------------------------------------------------------------- connection
    def _connect(self):
        """Open the socket, set delayed-OK data, resolve the front-month contract.
        Used by both initial start() and reconnect."""
        c = self.cfg["connection"]
        self.ib.connect(c["host"], c["port"], clientId=c["client_id"], timeout=15)
        self.ib.reqMarketDataType(3)   # delayed OK for development
        inst = self.cfg["instrument"]
        cont = ContFuture(inst["symbol"], exchange=inst["exchange"])
        self.ib.qualifyContracts(cont)
        self.contract = cont
        self.log("startup", f"connected {c['host']}:{c['port']} — "
                 f"{cont.localSymbol} exp {cont.lastTradeDateOrContractMonth}")

    def _warmup(self):
        """(Re)build the machine + vol buffers from 2 days of 1m bars. Idempotent —
        recreates the machine so a resync gets a clean rebuild. keepUpToDate
        streaming needs a real-time sub, so we POLL completed bars in the loop."""
        self.sm = SweepStateMachine(
            tick=self.cfg["strategy"]["tick"],
            min_successive=self.cfg["strategy"]["min_successive_sweeps"],
            min_r_pts=self.cfg["strategy"]["min_r_pts"],
            max_r_pts=self.cfg["strategy"].get("max_r_pts", 0.0),
            max_r_vol_mult=self.cfg["strategy"].get("max_r_vol_mult", 0.0),
            stop_mode=self.cfg["strategy"].get("stop_mode", "extreme"),
            wick_stop_ticks=self.cfg["strategy"].get("wick_stop_ticks", 1),
            swing_stop_ticks=self.cfg["strategy"].get("swing_stop_ticks", 1),
            swing_count_window_min=self.cfg["strategy"].get("swing_count_window_min", 0),
            swing_count_min=self.cfg["strategy"].get("swing_count_min", 0),
            fvg_filter=self.cfg["strategy"].get("fvg_filter", False),
            fvg_max_eaten=self.cfg["strategy"].get("fvg_max_eaten", 0.0),
            fvg_min_size_pts=self.cfg["strategy"].get("fvg_min_size_pts", 0.0),
            fvg_reject_wick_break=self.cfg["strategy"].get("fvg_reject_wick_break", False),
            fvg_min_attempts=self.cfg["strategy"].get("fvg_min_attempts", 0),
            fvg_max_attempts=self.cfg["strategy"].get("fvg_max_attempts", 0),
            trend_ema_len=self.cfg["strategy"].get("trend_ema_len", 0),
            setup_gate_mode=self.cfg["strategy"].get("setup_gate_mode", "and"),
            trend_short_rule=self.cfg["strategy"].get("trend_short_rule", "with"),
            trend_long_rule=self.cfg["strategy"].get("trend_long_rule", "with"),
            trend_ma_type=self.cfg["strategy"].get("trend_ma_type", "ema"),
            trend_ma_tf_min=self.cfg["strategy"].get("trend_ma_tf_min", 1),
            trend2_len=self.cfg["strategy"].get("trend2_len", 0),
            trend2_ma_type=self.cfg["strategy"].get("trend2_ma_type", "sma"),
            trend2_tf_min=self.cfg["strategy"].get("trend2_tf_min", 1),
            trend2_short_rule=self.cfg["strategy"].get("trend2_short_rule", "any"),
            trend2_long_rule=self.cfg["strategy"].get("trend2_long_rule", "any"),
            liq_sweep_tf_min=self.cfg["strategy"].get("liq_sweep_tf_min", 0),
            liq_sweep_filter=self.cfg["strategy"].get("liq_sweep_filter", False),
            liq_sweep_lookback=self.cfg["strategy"].get("liq_sweep_lookback", 0),
            same_side_replace=self.cfg["strategy"].get("same_side_replace", False),
            vol_fn=self.vol24)
        self.tr_window.clear()
        self.prev_close = None
        warm_bars = self.ib.reqHistoricalData(
            self.contract, endDateTime="", durationStr="2 D", barSizeSetting="1 min",
            whatToShow="TRADES", useRTH=False, keepUpToDate=False)
        warm = [Bar(b) for b in warm_bars[:-1]]
        for b in warm:
            self._update_vol(b)
            self.sm.on_bar(b, in_session=self.in_window(b.dt))
        self.last_bar_dt = warm[-1].dt if warm else None
        self.log("startup", f"warmed up on {len(warm)} bars (last {self.last_bar_dt}); "
                 f"machine={self.sm.state[0] if self.sm.state else 'None'}; "
                 f"vol24={self.vol24():.2f}pt")

    def start(self):
        self._connect()
        self.ib.orderStatusEvent += self._on_order_status   # attach ONCE (persists across reconnect)
        self.ib.errorEvent += self._on_ib_error             # surface real IBKR errors to log+Telegram
        # clean slate: cancel our contract's open orders + verified-flatten any stray
        leftovers = [t for t in self.ib.openTrades() if t.contract.conId == self.contract.conId]
        for t in leftovers:
            self.ib.cancelOrder(t.order)
            self.log("startup", f"cancelled leftover order {t.order.orderId}")
        self.ib.sleep(1)
        if self._broker_position() != 0:
            self.log("startup", f"leftover position {self._broker_position()} — flattening")
            self._market_flatten("startup_clean_slate")
        self._prime_seen_fills()   # the book is clean-slated now: all fills = history
        self._warmup()

    def _ensure_connected(self) -> bool:
        """If the socket dropped (full disconnect / TWS daily restart), reconnect
        with backoff and re-sync state from broker truth. ib_async self-heals a
        transient IBKR-side blip (1100->1102) with the socket up; this handles the
        harder case where the socket itself closes. Returns True when connected."""
        if self.ib.isConnected():
            return True
        # ONE alert going down, ONE coming back up. The per-attempt failures are
        # logged at kind "retry", deliberately NOT in logging.telegram.notify_kinds:
        # a multi-hour TWS outage otherwise pushes a phone alert every 30s (observed
        # 2026-08-03, ~240 retry alerts for a single outage). Retry detail stays in
        # stdout + events.jsonl for forensics; only the transitions are pushed.
        self.log("warn", "socket disconnected — reconnecting… (retries are silent; "
                         "I alert again the moment the link is back)")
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
                import time; time.sleep(backoff)
            try:
                self._connect()
                self.log("run", f"RECONNECTED after {attempt} attempt(s) — "
                                f"resyncing from broker truth")
                self._resync()
                return True
            except Exception as e:
                self.log("retry", f"reconnect attempt {attempt} failed: {e}")
                backoff = min(backoff * 2, 30)
        return False

    def _resync(self):
        """After reconnect: rebuild position_side, order refs, and the active trade
        from BROKER truth (the bracket is GTC broker-side, so it survived the drop),
        then re-warm the machine. Guarantees the bot never resumes blind."""
        self.ib.reqAllOpenOrders()
        self.ib.sleep(1)
        pos = self._broker_position()
        self.position_side = "long" if pos > 0 else ("short" if pos < 0 else None)
        self.entry_trade = None
        self.bracket_trades = []
        active = {}
        for t in self.ib.openTrades():
            if t.contract.conId != self.contract.conId:
                continue
            ref = t.order.orderRef or ""
            working = t.orderStatus.status in ("Submitted", "PreSubmitted", "PendingSubmit")
            if ref == "mtls-entry" and working:
                self.entry_trade = t
            elif ref in ("mtls-tp", "mtls-sl"):
                self.bracket_trades.append(t)
                if ref == "mtls-sl":
                    active["stop"] = t.order.auxPrice
                elif ref == "mtls-tp":
                    active["tp"] = t.order.lmtPrice
        if self.position_side is not None:
            entry = None
            for p in self.ib.positions():
                if p.contract.conId == self.contract.conId and p.position != 0:
                    mult = float(self.contract.multiplier or 1)
                    entry = p.avgCost / mult if mult else p.avgCost
            active["side"] = self.position_side
            if entry is not None:
                self.entry_fill_px = entry
                active.setdefault("line", entry)
                if "stop" in active:
                    active["r"] = abs(entry - active["stop"]) or 1
            self.active = active
        self._prime_seen_fills()   # state now mirrors the broker; older fills = history
        self._warmup()
        self.log("startup", f"resynced: position={self.position_side or 'flat'}, "
                 f"resting_entry={'yes' if self.entry_trade else 'no'}, "
                 f"bracket_legs={len(self.bracket_trades)}")
        # If we reconnect holding a position whose OCA did NOT survive the outage,
        # its TP/SL levels are gone and self.active has no tp/stop — we cannot
        # rebuild valid protection. Holding it (or letting the watchdog re-attach
        # from missing levels, which KeyError'd in a tight loop on 2026-07-30) is
        # unsafe. Flatten once, here, decisively.
        if self.position_side is not None and not self.bracket_trades:
            self.log("warn", "resynced to a NAKED position (protection did not "
                     "survive the outage) — flattening for safety")
            self._flatten("resync_naked")

    def _update_vol(self, b: Bar):
        if self.prev_close is not None:
            tr = max(b.h - b.l, abs(b.h - self.prev_close), abs(b.l - self.prev_close))
            self.tr_window.append(tr)
        self.prev_close = b.c

    # ----------------------------------------------------------- bar loop
    def _poll_bars(self):
        """Fetch the recent 1m bars and process any newly COMPLETED ones."""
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
            self._update_vol(b)
            in_sess = self.in_window(b.dt) and not self.killed
            self.log("bar", f"{b.dt:%H:%M} O={b.o} H={b.h} L={b.l} C={b.c} "
                     f"{'in' if in_sess else 'OUT-OF'}-session")
            if self._liq_on:
                self._liq.note(b)      # L1 levels (causal: records BEFORE folding b in)
            self._z1_check(b)          # Z1 instrumentation (log-only)
            self._fa_check(b)          # fill-quality audit (log-only)
            for ev in self.sm.on_bar(b, in_session=in_sess):
                self._handle_event(ev, b)
            self._reconcile(b)

    def _handle_event(self, ev, b: Bar):
        """Order management is EVENT-DRIVEN (not state-comparison):
          armed            -> place the resting bracket (gated)
          pending_replaced -> cancel the resting entry  ((B) replace-until-filled)
          reset            -> cancel the resting entry  (session gap / out-of-session)
          touch            -> DO NOTHING: the resting limit IS the entry; let the
                              broker fill it. (Cancelling here was the bug.)
        """
        et = ev["type"]
        if et == "setup":
            self._hb_setups += 1
            self.log("setup", f"{ev['side']} line={ev['line']}",
                     side=ev["side"], line=ev["line"])
        elif et == "armed":
            self.log("armed", f"{ev['side']} entry={ev['line']} stop={ev['stop']} "
                     f"tp={ev['tp']} R={ev['r']:.2f} vol24={self.vol24():.2f}",
                     side=ev["side"], line=ev["line"], stop=ev["stop"],
                     tp=ev["tp"], r=ev["r"], vol24=self.vol24())
            if self._liq_on:
                _lvl = self._liq.blocks(ev["side"], ev.get("setup_dt"))
                if _lvl is not None:
                    self.log("liq_gated",
                             f"{ev['side']} skipped: setup candle closed through "
                             f"the opposing liquidity level {_lvl}",
                             side=ev["side"], line=ev["line"], level=_lvl,
                             setup_dt=str(ev.get("setup_dt")))
                    return
            self._try_place_entry(ev, b)
        elif et == "rejected":
            self.log("rejected", reject_msg(ev["side"], ev["r"], ev.get("reason")),
                     side=ev["side"], r=ev["r"], reason=ev.get("reason"))
        elif et == "touch":
            # Say what is ACTUALLY true. The old text claimed "resting limit fills
            # at broker" purely because we were flat, without checking that an entry
            # order existed — which reads in a post-mortem as evidence of a live
            # order that could fill unattended. It never was evidence.
            busy = self.position_side is not None
            resting = self._has_resting_entry()
            where = ("in position" if busy else
                     "resting limit should fill at broker" if resting else
                     "no resting entry — nothing to fill")
            self.log("touch", f"{ev['side']} line touched ({where})",
                     side=ev["side"], line=ev["line"], busy=busy, resting=resting)
        elif et == "pending_replaced":
            self.log("replaced", f"pending {ev['old_side']} replaced by newer sweep")
            self._cancel_resting_entry("replaced")
        elif et == "reset":
            self.log("reset", f"state cleared (was {ev['was']})")
            self._cancel_resting_entry("reset")

    # --------------------------------------------------- order management
    def _has_resting_entry(self) -> bool:
        return (self.entry_trade is not None
                and self.entry_trade.orderStatus.status
                in ("Submitted", "PreSubmitted", "PendingSubmit"))

    def _try_place_entry(self, st, b: Bar):
        """Place the resting bracket for a freshly-armed setup, subject to guards."""
        if self.position_side is not None:
            return                                       # single position only
        if self.killed or not self.in_window(b.dt) or self.near_window_end(b.dt):
            return
        if self.session_trades >= self.cfg["risk"]["max_trades_per_session"]:
            return
        gate = self.cfg["strategy"]["vol_gate_pts"]
        if gate > 0 and self.vol24() < gate:
            self.log("gated", f"vol24 {self.vol24():.2f} < {gate} — entry skipped")
            return
        if self._has_resting_entry():                    # stale unfilled entry -> swap
            self._cancel_resting_entry("superseded")
        self._place_entry(st)

    def _cancel_resting_entry(self, reason: str):
        if self._has_resting_entry():
            self.ib.cancelOrder(self.entry_trade.order)
            self.log("cancel", f"resting entry cancelled ({reason})")
        self.entry_trade = None
        # CRITICAL: only touch bracket_trades when we are FLAT. Once we hold a
        # position, self.bracket_trades are the LIVE TP/SL protection (placed
        # after the entry fill), NOT unfilled entry children — cancelling them
        # here on a pending-replace/reset event leaves the position NAKED. That
        # was the true root cause of the 2026-07-29 naked-short incident: a
        # pending_replaced fired while in the short, this loop cancelled the OCA,
        # and the position ran unprotected. When flat, bracket_trades is normally
        # empty (protection is post-fill), so clearing it is a harmless no-op.
        if self.position_side is not None:
            return
        for t in self.bracket_trades:                    # clear attached children
            try:
                if t.orderStatus.status in ("Submitted", "PreSubmitted", "PendingSubmit"):
                    self.ib.cancelOrder(t.order)
            except Exception:
                pass
        self.bracket_trades = []

    # --------------------------------------------------------- reconcile
    def _reconcile(self, b: Bar):
        """Per-bar SAFETY GUARDS only (placement/cancellation are event-driven):
          - enforce our stop even if the BROKER stop failed to trigger
          - cancel a resting entry that has drifted out of the trading window
          - flatten an open position at the session boundary"""
        self._enforce_stop(b)
        if self._has_resting_entry() and (self.killed or not self.in_window(b.dt)
                                          or self.near_window_end(b.dt)):
            self._cancel_resting_entry("out_of_window")
        if self.position_side is not None and (self.near_window_end(b.dt)
                                               or not self.in_window(b.dt)):
            self._flatten("session_end")

    def _enforce_stop(self, b: Bar):
        """Backstop for a broker stop that GENUINELY fails to trigger — without
        false-firing on the common case. ib.positions() is a LAGGING local cache
        (fed by a push stream that trails the fill by seconds, worse on paper), and
        every normal stop-out is "price closes through the stop"; deciding on the
        first breaching bar off that cache preempts stops that were about to fill
        (2026-07-30: 12/27 trades force-flattened at worse-than-stop prices — the
        market-flatten's own order filled each time, proving the SL was still working
        and about to fire). Fix: on a breach, pump the loop so in-flight fills land,
        re-check our state + the SL order's own status, and for a MARGINAL breach
        wait one more bar to let the resting SL fill — but flatten IMMEDIATELY for the
        genuinely dangerous non-fire (price ran FAR past the stop, or data degraded —
        the real 2026-07-30 data-farm-blip signature)."""
        if self.position_side is None or self.killed:
            return
        stop = self.active.get("stop")
        if stop is None:
            return
        closed_through = ((self.position_side == "long" and b.c <= stop) or
                          (self.position_side == "short" and b.c >= stop))
        if not closed_through:
            self._stop_breach_bar = None   # a clean bar resets the persistence latch
            return
        # positions()/fill events lag — pump the loop so any in-flight orderStatus
        # lands, then re-check: if our exit handler cleared state, the stop DID fire.
        try:
            self.ib.sleep(1.0)
        except Exception:
            pass
        if self.position_side is None:
            self._stop_breach_bar = None
            return
        # Authoritative: did the SL order ITSELF fill? (independent of positions()).
        for t in self.bracket_trades:
            if (t.order.orderRef or "") == "mtls-sl" and \
                    t.orderStatus.status == "Filled":
                self.position_side = None
                self.entry_trade = None
                self.bracket_trades = []
                self._stop_breach_bar = None
                return
        pos = self._broker_position()
        if pos == 0:
            self.log("warn", "position flat at broker (stop/tp filled) but no exit "
                     "event seen — reconciling to flat")
            self.position_side = None
            self.entry_trade = None
            self.bracket_trades = []
            self._stop_breach_bar = None
            return
        # Still holding, SL not filled. Flatten IMMEDIATELY only for the genuinely
        # dangerous non-fire: price ran FAR past the stop, or data is degraded.
        # Otherwise (marginal breach, SL working, data healthy) require the breach to
        # persist to a 2nd consecutive bar so the resting SL can fill at its trigger
        # instead of us preempting it with a worse market exit.
        r_pts = self.active.get("r") or 0.0
        far = abs(b.c - stop) > max(r_pts, FAR_STOP_PTS)
        degraded = (self._data_degraded_until is not None and
                    time.monotonic() < self._data_degraded_until)
        if not (far or degraded):
            if self._stop_breach_bar is None:
                self._stop_breach_bar = b.dt
                # kind "arm" (not in notify_kinds) => logged for the record but not
                # pushed to Telegram — it's routine grace, not an alert.
                self.log("arm", f"bar {b.dt:%H:%M} closed {b.c} just beyond stop "
                         f"{stop} but still {self.position_side} — arming enforcement, "
                         f"re-checking next bar (letting the resting SL fill)")
                return
            # else: 2nd+ consecutive breaching bar -> fall through to flatten
        self.log("warn", f"STOP NOT HONORED: bar {b.dt:%H:%M} closed {b.c} beyond "
                 f"stop {stop} (H={b.h} L={b.l}) but still {self.position_side} "
                 f"{pos} at broker — force-flattening (broker stop did not fire)")
        self._flatten("stop_not_honored")
        self._stop_breach_bar = None

    def _qty_for(self, r_pts: float) -> int:
        """Contracts to trade. sizing.mode 'risk_pct': risk sizing.risk_pct% of
        sizing.account_usd per trade => contracts = risk$ / (R_pts * $/pt), floored,
        capped at sizing.max_contracts (>=1). Any other mode (or no sizing block):
        the fixed instrument.contracts. R accounting is size-independent; this only
        scales $ exposure. NOTE: on a real small account this can exceed available
        margin (MNQ ~$2.2k/contract) — the cap + broker margin are the guardrails."""
        sz = self.cfg.get("sizing", {})
        if sz.get("mode") != "risk_pct" or r_pts <= 0:
            return int(self.cfg["instrument"]["contracts"])
        risk_usd = sz["account_usd"] * sz["risk_pct"] / 100.0
        pv = sz.get("point_value", 2.0)
        qty = int(risk_usd // (r_pts * pv))
        return max(1, min(qty, int(sz.get("max_contracts", 100))))

    def _tv_link(self) -> str:
        """TradingView chart URL for the traded instrument (continuous front month),
        shared ONLY on a closed-position alert so it can be tapped to review."""
        return (f"https://www.tradingview.com/chart/?symbol="
                f"CME_MINI:{self._sym.upper()}1!")

    def _tg(self, text: str) -> None:
        """Send a curated, phone-clean message straight to Telegram (raw, no kind
        prefix). Separate from the verbose log() stream (which feeds the jsonl +
        session report). Best-effort / non-raising."""
        n = getattr(self, "notifier", None)
        if n is not None:
            n.send(text)
        # A real message just went out, so the quiet window restarts here and the
        # setup tally starts over ("setups since the last update").
        self._hb_last = time.monotonic()
        self._hb_setups = 0

    def _init_margin_usd(self):
        """Account initial-margin requirement in USD, straight from IBKR, or None.

        Read at ENTRY-FILL time and stashed in self.active: the strategy holds one
        position at a time, so while it is open the account-level requirement IS
        this position's. Reading it at CLOSE time would return ~0 (the position is
        being liquidated). Best-effort — a missing value just omits the line.
        """
        try:
            for tag in ("FullInitMarginReq", "InitMarginReq"):
                for v in self.ib.accountValues():
                    if v.tag == tag and v.currency in ("USD", ""):
                        return float(v.value)
        except Exception:
            pass
        return None

    def _our_fills(self):
        """Broker-authoritative fills for our contract, one entry per ORDER.

        Uses reqExecutions (a fresh PULL) rather than the cached Trade objects:
        when a push event is missed the local Trade.orderStatus stays stale at
        "Submitted", and reqAllOpenOrders cannot help either because a filled
        order is no longer open. Returns {permId: (ref, avg_price, cum_qty, action)}
        taking the execution with the highest cumQty per order, so a fill split
        across executions reports the ORDER average, not the first slice.
        """
        out: dict[int, tuple] = {}
        cid = self.contract.conId if self.contract else None
        for f in self.ib.reqExecutions(ExecutionFilter()):
            ex = f.execution
            if f.contract.conId != cid or not ex.permId:
                continue
            prev = out.get(ex.permId)
            if prev is not None and prev[2] >= ex.cumQty:
                continue
            out[ex.permId] = (ex.orderRef or "", ex.avgPrice, ex.cumQty, ex.side)
        return out

    def _prime_seen_fills(self):
        """Mark every fill that already exists at the broker as accounted for.

        Without this, a fresh start (or a resync) would see the whole day's
        earlier fills as "missed" and try to adopt a long-closed trade. start()
        has already clean-slated the book by the time this runs, so anything
        visible here is history.
        """
        try:
            self._seen_fills |= set(self._our_fills().keys())
            self.log("startup", f"reconciler primed on {len(self._seen_fills)} "
                                f"existing fill(s)")
        except Exception as e:
            self.log("warn", f"could not prime fill reconciler: {e}")

    def _reconcile_fills(self):
        """Catch fills whose push event never arrived, and finish handling them.

        WHY: on 2026-08-04 a resting entry filled DURING a 1100 IBKR<->TWS
        blackout. The orderStatus event was lost, so position_side stayed None —
        which silently disabled _check_protection (it returns early when flat) —
        and a genuinely naked short ran until a human spotted it. _resync() would
        have caught it but only runs on a SOCKET reconnect, and the socket never
        dropped; only the IBKR link did.

        Keyed on OUR OWN ORDERS, deliberately not on ib.positions(): that cache
        LAGS, so a phantom position there could provoke a market order that OPENS
        an opposite position. An order's fill is authoritative and carries its
        price, which is exactly what we need to manage it.
        """
        if self._reconcile_s <= 0 or self.killed or self._flattening:
            return
        if time.monotonic() - self._last_reconcile < self._reconcile_s:
            return
        self._last_reconcile = time.monotonic()
        try:
            fills = self._our_fills()
        except Exception as e:
            self.log("retry", f"reconcile: reqExecutions failed: {e}")
            return
        for pid, (ref, avg_px, qty, side) in fills.items():
            if pid in self._seen_fills or not avg_px:
                continue
            if ref == "mtls-entry" and self.position_side is None:
                self.log("warn", f"MISSED entry fill (permId {pid}) {side} {qty} "
                                 f"@ {avg_px} — push event lost; reconciling")
                self._adopt_missed_entry(pid, avg_px, qty, side)
            elif ref in ("mtls-tp", "mtls-sl") and self.position_side is not None:
                self.log("warn", f"MISSED exit fill ({ref}, permId {pid}) @ "
                                 f"{avg_px} — push event lost; reconciling")
                self._book_exit(pid, ref, avg_px)
            else:
                # Not actionable in our current state (e.g. an exit fill while we
                # already think we are flat) — mark it so we do not re-examine it
                # every cycle, but leave state alone.
                self._seen_fills.add(pid)

    def _adopt_missed_entry(self, pid, avg_px, qty, side):
        """Bring a missed entry fill under management — or flatten it.

        Only adopt when self.active still describes THIS order, verified by price:
        _cancel_resting_entry() clears entry_trade even when the cancel FAILS
        because the order had already filled (Error 10147, observed 2026-08-04),
        so the handle is not a trustworthy identity. If active has since moved to
        a newer sweep, the stop/TP belonging to this fill are unknowable —
        guessing them is precisely how a position ends up mis-protected, so
        flatten instead and say so.
        """
        line = (self.active or {}).get("line")
        matches = line is not None and abs(float(avg_px) - float(line)) <= max(
            2.0, float(self.cfg["strategy"]["tick"]) * 4)
        self._seen_fills.add(pid)
        self.position_side = "long" if str(side).upper().startswith("B") else "short"
        self.entry_fill_px = avg_px
        if not matches:
            self.log("warn", f"missed fill @ {avg_px} does not match the current "
                             f"setup (line {line}) — levels unknowable, flattening")
            self._flatten("missed_fill_unknown_levels")
            return
        self.session_trades += 1
        self._save_session_state()
        self.active["qty"] = qty or self.active.get("qty") or 1
        if not self._resolve_entry_stop_live():
            return
        self.active["init_margin"] = self._init_margin_usd()
        self._z1_arm(self.position_side, avg_px, self.active.get("stop"),
                     self.active.get("tp"), self.active.get("qty"), reconciled=True)
        self.log("FILL", f"ORDER FILLED (reconciled): {self.position_side} {qty} "
                         f"{self._sym} @ {avg_px}",
                 fill_px=avg_px, side=self.position_side, qty=qty, reconciled=True)
        self._tg(f"🟢 Position created (reconciled after a lost fill event): "
                 f"{self.position_side} {qty} {self._sym}\n"
                 f"position_entry_price: {avg_px}\n"
                 f"tp_price: {self.active.get('tp')}\n"
                 f"sl_price: {self.active.get('stop')}\n"
                 f"expected R: {self.active.get('r')} pts")
        stop = self.active.get("stop")
        broken = stop is not None and (
            (self.position_side == "long" and avg_px <= stop) or
            (self.position_side == "short" and avg_px >= stop))
        if broken:
            self.log("warn", f"reconciled fill {avg_px} is already beyond its stop "
                             f"{stop} — flattening (no valid R)")
            self._flatten("broken_bracket")
        else:
            self._place_protection()

    def _maybe_heartbeat(self, now_et) -> None:
        """Send an 'alive' ping after heartbeat_min minutes of TOTAL Telegram
        silence. Any trade alert resets the clock via _tg(), so this never arrives
        next to a fill — it only appears when there is genuinely nothing to report.
        Only inside the trading window: outside it, quiet is expected, not news."""
        if self._hb_every_s <= 0 or self.killed:
            return
        if not self.in_window(now_et):
            return
        if time.monotonic() - self._hb_last < self._hb_every_s:
            return
        if self.position_side is not None:
            state = f"in {self.position_side} position"
        elif self._has_resting_entry():
            entry = (self.active or {}).get("line")
            state = f"flat · resting entry @ {entry}"
        else:
            state = "flat · no resting entry"
        mins = int(self._hb_every_s // 60)
        self._tg(f"💤 Heartbeat — quiet {mins}m, bot alive\n"
                 f"setups since last update: {self._hb_setups}\n"
                 f"state: {state}\n"
                 f"vol24: {self.vol24():.2f}pt\n"
                 f"session_total_r: {self.session_realized_r:+.2f}R "
                 f"out of {self._closed_count} positions")

    def _closed_msg(self, outcome: str, exit_px, realized_r: float) -> str:
        """Build the closed-position alert.

        Three DIFFERENT dollar figures, kept distinct because conflating them is
        genuinely confusing (it caused a real "why is 3 MNQ worth $173k?" question):
          risk        = what a stop-out costs  = R_pts * qty * $/pt   (e.g. $48)
          init margin = cash IBKR reserves     (broker truth, ~$19k for 3 MNQ)
          notional    = index value controlled = entry * qty * $/pt   (~$174k)
        The old label "margin risked" showed RISK while calling it margin — off by
        ~400x from the real requirement. pnl = realized_R * risk.
        """
        r_pts = self.active.get("r") or 1
        qty = self.active.get("qty") or 1
        entry = self.entry_fill_px or self.active.get("line") or exit_px
        risk = abs(r_pts * qty * self._pv)
        pnl = realized_r * r_pts * qty * self._pv
        notional = abs(float(entry) * qty * self._pv)
        head = "✅ POSITION CLOSED" if realized_r > 0 else "🔴 POSITION CLOSED"
        margin = self.active.get("init_margin")
        margin_line = (f"init margin: ${margin:,.0f}\n"
                       if isinstance(margin, (int, float)) and margin > 0 else "")
        return (f"{head} — {outcome}\n"
                f"R result: {realized_r:+.2f}\n"
                f"risk: ${risk:,.0f} ({r_pts:.2f}pt stop × {qty} contract"
                f"{'s' if qty != 1 else ''})\n"
                f"{margin_line}"
                f"pnl: ${pnl:+,.0f}\n"
                f"total notional: ${notional:,.0f}\n"
                f"session_total_r: {self.session_realized_r:+.2f}R "
                f"out of {self._closed_count} positions\n"
                f"📈 {self._tv_link()}")

    def _notional(self, price, qty) -> float:
        """$ notional exposure = price * contracts * point-value."""
        try:
            return abs(float(price) * int(qty) * self._pv)
        except Exception:
            return 0.0

    # IBKR info/status codes that are benign noise (data-farm up/down, generic
    # info) plus the routine 202 order-cancel — never phone-notify on these.
    _BENIGN_IB_CODES = {2104, 2106, 2158, 2107, 2103, 2119, 2100, 2108, 2109,
                        2110, 2137, 2168, 2169, 2000, 202}

    def _on_ib_error(self, reqId, errorCode, errorString, *rest):
        """Surface REAL IBKR errors (order rejections, connectivity) to the log +
        Telegram; skip benign data-farm/info codes and routine 202 cancels."""
        try:
            if errorCode in (1100, 1102):
                # A connectivity event => the trigger engine may be starved. Mark
                # data degraded for a window so _enforce_stop uses its immediate
                # (no-grace) path — a starved stop is the real non-fire signature.
                self._data_degraded_until = time.monotonic() + 120.0
            if errorCode in self._BENIGN_IB_CODES:
                return
            if errorCode == 1102:
                # Connectivity is back. Fill events that occurred DURING the outage
                # were never delivered, so force the next loop tick to reconcile
                # instead of waiting out the normal interval (2026-08-04: a resting
                # entry filled mid-blackout and went unmanaged). Setting the clock
                # back is safe here; doing the resync inline from an error handler
                # would re-enter the event loop.
                self._last_reconcile = 0.0
                kind = "run"     # connectivity RESTORED — good news, not a warning
            elif errorCode == 1100:
                kind = "warn"    # connectivity LOST
            else:
                kind = "error"
            self.log(kind, f"IBKR {errorCode}: {errorString}")
        except Exception:
            pass

    def _place_entry(self, st):
        """Place ONLY the entry limit. Protection (TP+SL) is attached AFTER the fill
        in _place_protection — bug #4: a parent+children bracket raced the instant
        fill on delayed data and the children intermittently failed to attach,
        leaving a NAKED position. Decoupling entry from protection removes the race;
        _check_protection is the backstop."""
        side = st["side"]
        action = "BUY" if side == "long" else "SELL"
        qty = self._qty_for(st["r"])
        entry = LimitOrder(action, qty, st["line"], tif="GTC",
                           orderRef="mtls-entry", transmit=True, outsideRth=True)
        self.entry_trade = self.ib.placeOrder(self.contract, entry)
        self.bracket_trades = []
        self.active = dict(st)
        self.active["qty"] = qty   # freeze size so protection matches the entry
        candle = f"{self.last_bar_dt:%Y-%m-%d %H:%M}" if self.last_bar_dt else "?"
        notional = self._notional(st["line"], qty)
        self.log("order",
                 f"ORDER PLACED: {action} {qty} {self._sym} @ {st['line']}\n"
                 f"candle {candle} ET · stop {st['stop']} · tp {st['tp']} · "
                 f"R {st['r']:.2f}pt · notional ${notional:,.0f}",
                 **{k: st[k] for k in ("side", "line", "stop", "tp", "r")},
                 qty=qty, candle=candle, notional=round(notional, 2))
        # NO Telegram alert for a submitted entry. Most resting entries never fill —
        # same_side_replace rolls the line to a newer sweep and cancels them (4 of 5
        # on 2026-08-03) — so pushing them buries the two alerts that represent real
        # money: the entry FILL (position created) and the exit fill (position
        # closed). The submission is still logged + persisted to events.jsonl.

    def _resolve_entry_stop_live(self) -> bool:
        """stop_mode="swing_entry": the stop is decided at the ENTRY fill, from the
        first confirmed swing to the left of the (still-forming) entry candle —
        the same SweepStateMachine.entry_stop() the backtest engines call (RULE 2).
        self.sm.recent holds exactly the completed bars before this candle.
        Overwrites the PROVISIONAL stop/r/tp that `armed` carried. Returns False
        (after flattening) when no qualifying swing exists — no protection can be
        built, and the trader has no fallback rule for that case."""
        sm = getattr(self, "sm", None)     # a bare bot under test may have no machine
        if sm is None or sm.stop_mode != "swing_entry" or self.position_side is None:
            return True
        res = sm.entry_stop(self.active, list(sm.recent))
        if res is None:
            self.log("warn", "swing_entry: no confirmed swing beyond the entry — "
                             "no stop can be anchored; flattening")
            self._flatten("no_swing")
            return False
        prov = {k: self.active.get(k) for k in ("stop", "tp", "r")}
        self.active.update(res)
        self.log("stop_resolved",
                 f"swing_entry stop {res['stop']} / tp {res['tp']} / R {res['r']:.2f}pt "
                 f"from swing at {res['stop_dt']:%H:%M} (provisional was {prov})",
                 **{k: res[k] for k in ("stop", "tp", "r")}, stop_dt=str(res["stop_dt"]))
        return True

    def _place_protection(self):
        """After an entry fill, attach the TP (limit) + SL (stop) as an OCA pair of
        closing orders. Both transmit immediately; OCA cancels the survivor."""
        side = self.position_side
        if side is None:
            return
        # No bracket levels (e.g. a position resynced after an outage whose OCA
        # was lost) — self.active has no tp/stop. We can't reconstruct the intended
        # protection; guessing is unsafe and indexing self.active["tp"] would raise
        # (the 2026-07-30 KeyError('tp') tight loop). Flatten decisively instead.
        if "tp" not in self.active or "stop" not in self.active:
            self.log("warn", "no TP/SL levels for the current position — cannot "
                     "reconstruct protection; flattening for safety")
            self._flatten("no_bracket_levels")
            return
        # A protective stop is only placeable while it is on the FAR side of the
        # market: a short's SL is a BUY-STP ABOVE price, a long's SL a SELL-STP
        # BELOW price. If price has already run through the stop level (gap /
        # delayed-data through-fill / a window where the OCA was cancelled), the
        # stop is un-placeable — IBKR cancels a STP that would trigger instantly
        # (Error 202), so re-attaching just loops and the position stays NAKED.
        # In that case the trade premise is already void: flatten at market now.
        stop = self.active.get("stop")
        mkt = self.prev_close
        if stop is not None and mkt is not None and (
                (side == "long" and mkt <= stop) or
                (side == "short" and mkt >= stop)):
            self.log("warn", f"stop {stop} already through market {mkt} "
                     f"— un-placeable STP; flattening instead of re-attaching")
            self._flatten("stop_through_market")
            return
        qty = self.active.get("qty", self.cfg["instrument"]["contracts"])
        rev = "SELL" if side == "long" else "BUY"
        # OCA group MUST be unique per protection: naming it by fill price alone
        # collided when a price repeated (2026-07-31: 28484.5 filled twice reused
        # group mtls-prot-2848450 -> IBKR marked both legs Inactive -> naked ->
        # watchdog flatten). A monotonic seq guarantees a fresh group every time.
        self._oca_seq += 1
        oca = f"mtls-prot-{self._oca_seq}-{int(self.entry_fill_px*100)}"
        # outsideRth=True is REQUIRED: the strategy trades 16:00-09:30 ET, almost
        # entirely OUTSIDE the index-future RTH — and a STP without this flag does
        # not activate/trigger in extended hours, so price sails through the stop
        # and nothing fires (the suspected root cause of the overnight non-fires).
        # triggerMethod=2 = trigger on LAST price (robust in a thin book).
        tp = LimitOrder(rev, qty, self.active["tp"], tif="GTC", orderRef="mtls-tp",
                        transmit=True, ocaGroup=oca, ocaType=1, outsideRth=True)
        sl = Order(action=rev, orderType="STP", totalQuantity=qty,
                   auxPrice=self.active["stop"], tif="GTC", orderRef="mtls-sl",
                   transmit=True, ocaGroup=oca, ocaType=1, triggerMethod=2,
                   outsideRth=True)
        self.bracket_trades = [self.ib.placeOrder(self.contract, tp),
                               self.ib.placeOrder(self.contract, sl)]
        entry_px = self.entry_fill_px or self.active.get("line")
        self.log("order",
                 f"TP + SL PLACED (OCA): TP {self.active['tp']} / SL {self.active['stop']}\n"
                 f"on {side} {qty} {self._sym} @ {entry_px}\n"
                 f"📈 {self._tv_link()}",
                 tp=self.active["tp"], stop=self.active["stop"], qty=qty,
                 side=side, entry=entry_px)

    def _working_protection(self) -> int:
        return sum(1 for t in self.bracket_trades
                   if t.orderStatus.status in ("Submitted", "PreSubmitted", "PendingSubmit"))

    def _check_protection(self):
        """Watchdog (bug #4 backstop): if we hold a position but no protective order
        is working at the broker, the position is NAKED — re-attach protection once;
        if that still fails, flatten immediately. A naked position must never persist."""
        if self.position_side is None or self.killed:
            return
        if self._flattening:
            return  # a flatten is already in-flight (e.g. broken-bracket); its
                    # transient "position with no protection" is NOT naked — do
                    # not race it with a re-attach (2026-07-30 broken-bracket bug).
        if self._broker_position() == 0:
            return  # exit handler will reconcile; nothing to protect
        if self._working_protection() > 0:
            return
        self.log("warn", "NAKED position detected (no working TP/SL) — re-attaching protection")
        self._place_protection()
        if self.position_side is None:
            return  # _place_protection flattened (stop already through market)
        self.ib.sleep(1.5)
        if self._broker_position() == 0:
            # position closed during the re-attach (re-attached SL filled, or a
            # concurrent flatten completed) — nothing to protect; reconcile flat.
            self.position_side = None
            self.entry_trade = None
            self.bracket_trades = []
            return
        if self._working_protection() == 0:
            self.log("warn", "protection re-attach FAILED — flattening for safety")
            self._flatten("naked_position")

    def _broker_position(self) -> int:
        """Net position (signed) in our contract, straight from the broker."""
        for p in self.ib.positions():
            if p.contract.conId == self.contract.conId:
                return int(p.position)
        return 0

    def _market_flatten(self, why: str) -> bool:
        """Cancel working orders, then market-flatten the ACTUAL broker position and
        VERIFY it closed. Returns True if flat. Bug #3: a bare MarketOrder was being
        silently cancelled by an IBKR order preset (Error 10349, TIF forced to DAY),
        leaving the position open. We set TIF explicitly, verify via positions(), and
        warn loudly on failure rather than assume success."""
        for t in self.ib.openTrades():
            if t.contract.conId == self.contract.conId:
                self.ib.cancelOrder(t.order)
        self.ib.sleep(0.5)
        pos = self._broker_position()
        if pos == 0:
            return True
        action = "SELL" if pos > 0 else "BUY"
        for tif in ("GTC", "IOC", "DAY"):
            tr = self.ib.placeOrder(self.contract,
                                    MarketOrder(action, abs(pos), tif=tif,
                                                outsideRth=True))
            self.ib.sleep(3)
            if self._broker_position() == 0:
                self._last_flatten_px = tr.orderStatus.avgFillPrice
                self.log("flatten", f"position flattened ({why}) {action} {abs(pos)} "
                         f"@ {tr.orderStatus.avgFillPrice} [tif={tif}]")
                return True
            self.log("warn", f"flatten via {tif} did not close "
                     f"(status={tr.orderStatus.status}); retrying")
        self.log("warn", f"FLATTEN FAILED ({why}) — broker still holds {self._broker_position()}! "
                 f"Disable the TIF order-preset in Gateway (Config -> Presets).")
        return False

    def _flatten(self, why: str):
        # _flattening suppresses the naked-position watchdog while _market_flatten
        # pumps the event loop (its ib.sleep lets _check_protection run re-entrantly).
        # Without this, a broken-bracket flatten and the watchdog raced, producing a
        # spurious "NAKED -> re-attach -> re-attach FAILED" cascade (2026-07-30).
        self._flattening = True
        self._last_flatten_px = None
        # snapshot the closing context before _market_flatten (defensive)
        side, entry = self.position_side, self.entry_fill_px
        r = self.active.get("r") or 1
        qty = self.active.get("qty") or 1
        try:
            self._market_flatten(why)
        finally:
            # SCORE a forced close of a position we entered — so a force-flatten
            # counts in the session R + trades.csv like any exit (RULE: report
            # exactly what we did), but is marked FORCED, never TP/SL. Skipped when
            # nothing filled (px is None => position was already flat) or there's no
            # entry context (startup clean-slate of a foreign leftover calls
            # _market_flatten directly, not here).
            if side is not None and entry is not None and self._last_flatten_px is not None:
                px = self._last_flatten_px
                sgn = 1 if side == "long" else -1
                realized = sgn * (px - entry) / r
                self.session_realized_r += realized
                self._closed_count += 1
                self._save_session_state()
                self._record_trade(px, f"FORCED:{why}", realized)
                dollar = realized * r * qty * self._pv
                self.log("EXIT",
                         f"POSITION CLOSED (FORCED — {why}) @ {px}  "
                         f"PnL {realized:+.2f}R · ${dollar:+,.0f} · "
                         f"session {self.session_realized_r:+.2f}R",
                         exit_px=px, exit_kind=f"FORCED:{why}",
                         realized_r=realized, pnl_usd=round(dollar, 2), qty=qty)
                self._tg(self._closed_msg(f"FORCED ({why})", px, realized))
            self.position_side = None
            self.entry_trade = None
            self.bracket_trades = []
            self._flattening = False

    # -------------------------------------------------------- order events
    def _on_order_status(self, trade):
        if trade.contract.conId != (self.contract.conId if self.contract else None):
            return
        st = trade.orderStatus
        ref = trade.order.orderRef or ""
        if st.status == "Filled" and ref == "mtls-entry" and self.position_side is None:
            # Mark it accounted for so _reconcile_fills() never re-adopts this fill
            # after the position later closes and we are flat again.
            _pid = trade.order.permId or trade.order.orderId
            if _pid:
                self._seen_fills.add(_pid)
            self.position_side = self.active.get("side")
            self.entry_fill_px = st.avgFillPrice
            self.session_trades += 1
            self._save_session_state()
            _qtyf = self.active.get("qty")
            _candle = f"{self.last_bar_dt:%Y-%m-%d %H:%M}" if self.last_bar_dt else "?"
            _notional = self._notional(st.avgFillPrice, _qtyf or 1)
            # Capture the broker's initial-margin requirement NOW, while this is the
            # only open position — at close time it has already been released.
            if not self._resolve_entry_stop_live():
                return
            self.active["init_margin"] = self._init_margin_usd()
            self._z1_arm(self.position_side, st.avgFillPrice,
                         self.active.get("stop"), self.active.get("tp"), _qtyf)
            self.log("FILL",
                     f"ORDER FILLED: {self.position_side} {_qtyf} {self._sym} "
                     f"@ {st.avgFillPrice}\n"
                     f"candle {_candle} ET · stop {self.active.get('stop')} · "
                     f"tp {self.active.get('tp')} · notional ${_notional:,.0f}",
                     fill_px=st.avgFillPrice, side=self.position_side,
                     qty=_qtyf, candle=_candle, notional=round(_notional, 2))
            # Telegram: entry fill = "position created" (no separate filled alert).
            self._tg(f"🟢 Position created: {self.position_side} {_qtyf} {self._sym}\n"
                     f"position_entry_price: {st.avgFillPrice}\n"
                     f"tp_price: {self.active.get('tp')}\n"
                     f"sl_price: {self.active.get('stop')}\n"
                     f"expected R: {self.active.get('r')} pts")
            stop = self.active.get("stop")
            broken = stop is not None and (
                (self.position_side == "long" and st.avgFillPrice <= stop) or
                (self.position_side == "short" and st.avgFillPrice >= stop))
            if broken:
                # Fill landed beyond its own stop (delayed-data through-fill, or a
                # real-market gap). The trade premise is void and a valid bracket
                # can't be placed (wrong-side stop gets rejected -> OCA cancels the
                # partner -> naked). Flatten immediately instead of holding it.
                self.log("warn", f"fill {st.avgFillPrice} beyond stop {stop} "
                         f"— broken bracket; flattening (no valid R)")
                self._flatten("broken_bracket")
            else:
                self._place_protection()   # attach TP/SL now that we're filled (bug #4 fix)
        elif st.status == "Filled" and ref in ("mtls-tp", "mtls-sl") \
                and self.position_side is not None:
            self._book_exit(trade.order.permId or trade.order.orderId, ref,
                            st.avgFillPrice)
        elif st.status in ("Cancelled", "ApiCancelled", "Inactive") \
                and ref in ("mtls-tp", "mtls-sl") and self.position_side is not None:
            # A protective leg died while we still hold the position. The dominant
            # case is BENIGN: the OCA survivor is cancelled as its partner fills,
            # and the partner's Filled event (sometimes processed a moment LATER)
            # resets us flat. Alerting here fired a false "naked position" push on
            # EVERY closed trade (observed 2026-08-03 on a clean +1R TP), which is
            # exactly how a real naked alert gets ignored — so this is logged at
            # kind "prot", which is NOT in notify_kinds.
            # Coverage is not lost: _check_protection() runs every loop (~1s) and
            # decides NAKED from BROKER truth (_broker_position + working legs),
            # re-attaches, then flattens if that fails — and it DOES alert.
            # Do NOT instead test "did the sibling leg fill?": handler ordering
            # between the fill and the OCA cancel is not guaranteed, so that check
            # is racy. Downgrading the kind is order-independent.
            self.log("prot", f"protective {ref} {st.status} while in "
                     f"{self.position_side} position (orderId {trade.order.orderId})")

    def _book_exit(self, pid, ref: str, exit_px) -> None:
        """Score and record a closed position. Shared by the orderStatus PUSH path
        and by _reconcile_fills() when that push was lost, so an exit is booked
        identically either way (and, via _seen_fills, exactly once)."""
        if self.position_side is None:
            return
        if pid:
            self._seen_fills.add(pid)
        kind = "TP" if ref == "mtls-tp" else "SL"
        r = self.active.get("r") or 1
        entry = self.entry_fill_px or self.active.get("line")
        sgn = 1 if self.position_side == "long" else -1
        realized = sgn * (exit_px - entry) / r
        self.session_realized_r += realized
        self._closed_count += 1
        self._save_session_state()
        self._record_trade(exit_px, kind, realized)
        _qtye = self.active.get("qty") or 1
        _dollar = realized * r * _qtye * self._pv
        # Telegram: curated closed-position alert (built while active/entry are
        # still set) — BEFORE we reset trading state below.
        self._tg(self._closed_msg(kind, exit_px, realized))
        # Reset trading state BEFORE logging: a logging error must never
        # strand position_side (which would freeze further trading and cause
        # a phantom market order at the session-end flatten).
        self.position_side = None
        self.entry_trade = None
        self.bracket_trades = []
        self.log("EXIT",
                 f"POSITION CLOSED via {kind} @ {exit_px}  "
                 f"PnL {realized:+.2f}R · ${_dollar:+,.0f} · "
                 f"session {self.session_realized_r:+.2f}R",
                 exit_px=exit_px, exit_kind=kind, realized_r=realized,
                 pnl_usd=round(_dollar, 2), qty=_qtye)
        _mdl = self.cfg["risk"].get("max_daily_loss_r", 0) or 0
        if _mdl > 0 and self.session_realized_r <= -_mdl:
            self.killed = True
            self.log("KILL", f"daily loss limit hit "
                     f"({self.session_realized_r:+.2f}R) — standing down")
            self._flatten("kill_switch")

    # ------------------------------------------------------------- Z1 audit
    def _z1_arm(self, side, entry, stop, tp, qty, reconciled=False) -> None:
        """An entry just filled. Remember the minute it filled in, so that when that
        1m bar completes we can ask what the backtest would have done with it."""
        try:
            now = datetime.now(ET).replace(tzinfo=None, second=0, microsecond=0)
            self._z1_pending = {
                "fill_min": now, "side": side, "entry": float(entry),
                "stop": None if stop is None else float(stop),
                "tp": None if tp is None else float(tp),
                "qty": qty, "reconciled": bool(reconciled),
                "exit_kind": None, "exit_min": None}
        except Exception:
            self._z1_pending = None          # instrumentation must never break trading

    def _z1_note_exit(self, exit_px, kind) -> None:
        p = self._z1_pending
        if not p or p.get("exit_kind") is not None:
            return
        try:
            p["exit_kind"] = kind
            p["exit_min"] = datetime.now(ET).replace(tzinfo=None, second=0, microsecond=0)
            p["exit_px"] = float(exit_px)
        except Exception:
            pass

    def _z1_check(self, bar) -> None:
        """The fill bar has completed: record what the backtest would have booked
        versus what actually happened. Log-only."""
        p = self._z1_pending
        if not p:
            return
        # A bar BEFORE the fill minute must not consume the audit — a backlog
        # delivered after a 1100 blackout can arrive out of order relative to a
        # reconciled fill, and clearing here would silently lose the record.
        if bar.dt < p["fill_min"]:
            return
        if bar.dt > p["fill_min"]:
            self._z1_pending = None          # never saw the fill bar; drop it
            return
        try:
            long_ = p["side"] == "long"
            tp, stop, entry = p["tp"], p["stop"], p["entry"]
            tp_in = tp is not None and ((bar.h >= tp) if long_ else (bar.l <= tp))
            sl_in = stop is not None and ((bar.l <= stop) if long_ else (bar.h >= stop))
            # the "guard" test: did the bar OPEN at/through the entry, so that the
            # whole bar is post-fill and a TP inside it is genuinely reachable?
            guard_ok = (bar.o <= entry) if long_ else (bar.o >= entry)
            exited_in_bar = p["exit_min"] is not None and p["exit_min"] <= bar.dt
            would_book_tp = bool(tp_in and not sl_in)
            actual = p["exit_kind"] if exited_in_bar else "still_open"
            verdict = ("n/a" if not would_book_tp else
                       "CONFIRMED" if actual == "TP" else "ILLUSORY")
            self.log("z1",
                     f"fill-bar audit {bar.dt:%H:%M} {p['side']} @ {entry} — backtest "
                     f"would book {'TP' if would_book_tp else 'no same-bar TP'}; "
                     f"actual {actual} -> {verdict}",
                     fill_min=p["fill_min"].isoformat(), side=p["side"], entry=entry,
                     stop=stop, tp=tp, qty=p["qty"], reconciled=p["reconciled"],
                     bar_o=bar.o, bar_h=bar.h, bar_l=bar.l, bar_c=bar.c,
                     tp_in_bar=tp_in, sl_in_bar=sl_in, guard_ok=guard_ok,
                     would_book_tp=would_book_tp, exited_in_bar=exited_in_bar,
                     actual_exit=actual, verdict=verdict)
        except Exception as e:
            self.log("warn", f"z1 audit skipped: {e}")
        finally:
            self._z1_pending = None

    # -------------------------------------------------- fill-quality audit (F2)
    def _fa_arm(self, exit_px, kind, realized) -> None:
        """An exit just happened. Remember the minute, so that when THAT 1m bar
        closes we can ask whether the fill was even possible.

        WHY: IBKR's paper engine fabricates the second lot of a SPLIT multi-lot
        stop at a fixed ~30pt offset, at prices the market never traded. Measured
        2026-08-14 over 2026-08-03..08-13: 12 of 81 stops, -21.74R — 75% of the
        entire live-vs-backtest gap, and it was found by hand, one odd decimal at a
        time. This makes it automatic. Booked R is NEVER changed: the bot's
        accounting faithfully reports what the broker said, and the broker is what
        is wrong. We only annotate."""
        try:
            self._fa_pending = {
                "min": datetime.now(ET).replace(tzinfo=None, second=0, microsecond=0),
                "exit_px": float(exit_px), "kind": kind, "realized": float(realized),
                "side": self.active.get("side"), "entry": self.entry_fill_px,
                "r": self.active.get("r"), "qty": self.active.get("qty")}
        except Exception:
            self._fa_pending = None       # instrumentation must never break trading

    def _fa_check(self, bar) -> None:
        p = getattr(self, "_fa_pending", None)
        if not p:
            return
        if bar.dt < p["min"]:
            return                        # a backlog bar can precede it; keep waiting
        if bar.dt > p["min"]:
            self._fa_pending = None       # never saw the exit bar
            return
        try:
            px = p["exit_px"]
            out = (px - bar.h) if px > bar.h else (bar.l - px) if px < bar.l else 0.0
            impossible = out > 1e-9
            fields = dict(exit_px=px, exit_kind=p["kind"], side=p["side"],
                          entry=p["entry"], r=p["r"], qty=p["qty"],
                          booked_r=p["realized"], bar_o=bar.o, bar_h=bar.h,
                          bar_l=bar.l, bar_c=bar.c, outside_by=round(out, 4),
                          impossible=impossible)
            if impossible:
                # truthful bound: clamp the fill back to the bar edge it violated
                edge = bar.h if px > bar.h else bar.l
                e, r = p["entry"], p["r"]
                true_r = None
                if e is not None and r:
                    true_r = ((edge - e) if p["side"] == "long" else (e - edge)) / r
                fields["clamped_px"] = edge
                fields["true_r_bound"] = None if true_r is None else round(true_r, 3)
                fields["fiction_r"] = (None if true_r is None
                                       else round(p["realized"] - true_r, 3))
                self.log("fill_audit",
                         f"IMPOSSIBLE FILL {p['kind']} @ {px} — outside the {bar.dt:%H:%M} "
                         f"bar [{bar.l}, {bar.h}] by {out:.2f}pt. Booked "
                         f"{p['realized']:+.2f}R; truthful bound "
                         f"{'?' if true_r is None else format(true_r, '+.2f')}R. "
                         f"Broker fiction — booked R left unchanged.", **fields)
            else:
                self.log("fill_audit",
                         f"fill ok {p['kind']} @ {px} inside the {bar.dt:%H:%M} bar",
                         **fields)
        except Exception as e:
            self.log("warn", f"fill audit skipped: {e}")
        finally:
            self._fa_pending = None

    def _record_trade(self, exit_px, kind, realized):
        self._z1_note_exit(exit_px, kind)
        self._fa_arm(exit_px, kind, realized)
        with self.trades_path.open("a", newline="") as f:
            csv.writer(f).writerow(
                [datetime.now(ET).isoformat(), self.active.get("side"),
                 self.entry_fill_px, self.active.get("stop"), self.active.get("tp"),
                 self.active.get("r"), exit_px, kind, round(realized, 3),
                 round(self.vol24(), 2)])

    # ------------------------------------------------------------- main
    def run(self, max_minutes: float | None):
        self.start()
        if self._resumed_from:
            self.log("run", f"RESUMED session {self._session_date} — carrying "
                            f"{self.session_trades} entries · "
                            f"{self._closed_count} closed · "
                            f"{self.session_realized_r:+.2f}R "
                            f"(last saved {self._resumed_from})")
        else:
            self.log("startup", f"new session {self._session_date} — counters at zero")
        self.log("run", f"STARTING TRADES — live loop up ({self._sym})\n"
                 f"window {self.cfg['session']['start_et']}-{self.cfg['session']['end_et']} ET"
                 f" · mode {self.cfg['session']['mode']}"
                 f" · max {max_minutes or 'unlimited'} min")
        t0 = datetime.now(ET)
        last_poll = datetime.min.replace(tzinfo=ET)
        poll_every = timedelta(seconds=20)
        try:
            while True:
                try:
                    self.ib.sleep(1)
                    now = datetime.now(ET)
                    if max_minutes and (now - t0) > timedelta(minutes=max_minutes):
                        self.log("run", "max-minutes reached — shutting down")
                        break
                    if not self._ensure_connected():   # reconnect+resync if socket dropped
                        continue
                    self._reconcile_fills()            # catch fills whose push was lost
                    self._check_protection()           # bug #4 backstop: never run naked
                    self._maybe_heartbeat(now)         # alive-ping on a silent stretch
                    if now - last_poll >= poll_every:
                        last_poll = now
                        self._poll_bars()
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    # A full socket drop surfaces as ConnectionError raised from
                    # ib.sleep()/reqHistoricalData() BEFORE _ensure_connected() sees
                    # isConnected()==False, bypassing the reconnect check above.
                    # Catch it and let _ensure_connected() reconnect+resync from
                    # broker truth, so a transient drop never kills the bot.
                    self.log("warn", f"loop error ({type(e).__name__}: {e}) — recovering")
                    self._ensure_connected()
        except KeyboardInterrupt:
            self.log("run", "interrupted — shutting down")
        finally:
            try:
                if self.ib.isConnected():
                    self._flatten("shutdown")
                    self.ib.sleep(1)
            except Exception as e:
                self.log("warn", f"shutdown flatten error: {e}")
            try:
                self.ib.disconnect()
            except Exception:
                pass
            self._finish_session()

    def _finish_session(self):
        """End-of-session: send a 'bot done' summary and attach the day's report
        (setups.csv + positions.pdf + summary.txt, zipped) to Telegram. Fully
        best-effort — never raises out of shutdown."""
        summary = (f"{self.session_trades} entries · "
                   f"realized {self.session_realized_r:+.2f}R")
        try:
            self.log("run", f"BOT DONE — session over. {summary}")
        except Exception:
            pass
        n = getattr(self, "notifier", None)
        if n is None or not getattr(n, "enabled", False):
            return
        try:
            zip_path = self._build_report_zip()
            if zip_path:
                # send_document bypasses send(), so stamp the caption explicitly —
                # every Telegram message carries the ET time of its event.
                _et = datetime.now(ET).strftime("%H:%M:%S")
                n.send_document(zip_path,
                                caption=f"📄 Session report — {summary}\n"
                                        f"🕐 {_et} ET")
            else:
                n.send(f"📄 (session report unavailable) — {summary}")
        except Exception:
            pass
        try:
            n.close()   # drain the queued notifications before we exit
        except Exception:
            pass

    def _build_report_zip(self):
        """Generate today's session report via scripts/session_report.py and zip
        the date folder. Returns the zip path, or None on any failure."""
        import subprocess
        import zipfile
        try:
            root = Path(__file__).resolve().parent.parent
            # SESSION date, not process start: an overnight run that restarted after
            # midnight must still report as ONE trading day.
            day = self._session_date.strftime("%Y%m%d")
            subprocess.run(
                [sys.executable, str(root / "scripts" / "session_report.py"),
                 "--date", day],
                cwd=str(root), timeout=180, capture_output=True)
            date_dir = root / "reports" / "paper" / self._session_date.strftime("%Y-%m-%d")
            if not date_dir.is_dir():
                return None
            zip_path = date_dir.parent / f"session_report_{date_dir.name}.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(date_dir.iterdir()):
                    if f.is_file():
                        z.write(f, f.name)
            return str(zip_path)
        except Exception:
            return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/paper_bot.yaml")
    ap.add_argument("--max-minutes", type=float, default=None)
    args = ap.parse_args()
    with open(args.config) as f:
        cfg = yaml.safe_load(f)
    PaperBot(cfg).run(args.max_minutes)


if __name__ == "__main__":
    main()
