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
from collections import deque
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.state_machine import SweepStateMachine

from ib_async import IB, ContFuture, LimitOrder, MarketOrder, Order, util

ET = ZoneInfo("America/New_York")
IL = ZoneInfo("Asia/Jerusalem")
VOL_WIN = 1440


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
        self.cfg = cfg
        self.ib = IB()
        self.sm = SweepStateMachine(
            tick=cfg["strategy"]["tick"],
            min_successive=cfg["strategy"]["min_successive_sweeps"],
            min_r_pts=cfg["strategy"]["min_r_pts"],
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
        logdir = Path(cfg["logging"]["dir"])
        logdir.mkdir(parents=True, exist_ok=True)
        self.events_path = logdir / f"events-{datetime.now(ET):%Y%m%d}.jsonl"
        self.trades_path = logdir / "trades.csv"
        if not self.trades_path.exists():
            with self.trades_path.open("w", newline="") as f:
                csv.writer(f).writerow(
                    ["ts_et", "side", "entry", "stop", "tp", "r",
                     "exit_px", "exit_kind", "realized_r", "vol24"])

    # ------------------------------------------------------------- helpers
    def log(self, kind: str, msg: str, **data):
        now = datetime.now(ET)
        line = f"[{now:%H:%M:%S} ET | {now.astimezone(IL):%H:%M} IL] {kind:>10} | {msg}"
        print(line, flush=True)
        with self.events_path.open("a") as f:
            f.write(json.dumps({"ts": now.isoformat(), "kind": kind,
                                "msg": msg, **data}, default=str) + "\n")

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

    # ------------------------------------------------------------- startup
    def start(self):
        c = self.cfg["connection"]
        self.ib.connect(c["host"], c["port"], clientId=c["client_id"], timeout=15)
        self.log("startup", f"connected to {c['host']}:{c['port']}")

        inst = self.cfg["instrument"]
        cont = ContFuture(inst["symbol"], exchange=inst["exchange"])
        self.ib.qualifyContracts(cont)
        self.contract = cont
        self.log("startup", f"front month: {cont.localSymbol} exp {cont.lastTradeDateOrContractMonth}")

        # clean slate: cancel our contract's open orders, flatten stray position
        for t in self.ib.openTrades():
            if t.contract.conId == cont.conId:
                self.ib.cancelOrder(t.order)
                self.log("startup", f"cancelled leftover order {t.order.orderId}")
        for p in self.ib.positions():
            if p.contract.conId == cont.conId and p.position != 0:
                action = "SELL" if p.position > 0 else "BUY"
                self.ib.placeOrder(cont, MarketOrder(action, abs(int(p.position))))
                self.log("startup", f"flattening leftover position {p.position}")
        self.ib.sleep(1)

        # warmup via historical bars. NOTE: keepUpToDate streaming requires a
        # real-time data subscription, so we POLL for new completed bars instead —
        # works with delayed data today, near-real-time once CME sub is added.
        self.ib.reqMarketDataType(3)   # delayed OK for development
        warm_bars = self.ib.reqHistoricalData(
            cont, endDateTime="", durationStr="2 D", barSizeSetting="1 min",
            whatToShow="TRADES", useRTH=False, keepUpToDate=False)
        warm = [Bar(b) for b in warm_bars[:-1]]
        for b in warm:
            self._update_vol(b)
            self.sm.on_bar(b, in_session=self.in_window(b.dt))
        self.last_bar_dt = warm[-1].dt if warm else None
        self.log("startup", f"warmed up on {len(warm)} bars "
                 f"(last completed {self.last_bar_dt}); "
                 f"machine={self.sm.state[0] if self.sm.state else 'None'}; "
                 f"vol24={self.vol24():.2f}pt")
        self.ib.orderStatusEvent += self._on_order_status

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
            for ev in self.sm.on_bar(b, in_session=in_sess):
                self._handle_event(ev, b)
            self._reconcile(b)

    def _handle_event(self, ev, b: Bar):
        et = ev["type"]
        if et == "setup":
            self.log("setup", f"{ev['side']} line={ev['line']}", **{
                k: ev[k] for k in ("side", "line")})
        elif et == "armed":
            self.log("armed", f"{ev['side']} entry={ev['line']} stop={ev['stop']} "
                     f"tp={ev['tp']} R={ev['r']:.2f} vol24={self.vol24():.2f}",
                     side=ev["side"], line=ev["line"], stop=ev["stop"],
                     tp=ev["tp"], r=ev["r"], vol24=self.vol24())
        elif et == "rejected":
            self.log("rejected", f"{ev['side']} R={ev['r']:.2f} < floor")
        elif et == "touch":
            busy = self.position_side is not None
            self.log("touch", f"{ev['side']} line touched "
                     f"({'BUSY - virtual only' if busy else 'live order should fill'})",
                     side=ev["side"], line=ev["line"], busy=busy)
        elif et == "pending_replaced":
            self.log("replaced", f"pending {ev['old_side']} replaced by newer sweep")
        elif et == "reset":
            self.log("reset", f"state cleared (was {ev['was']})")

    # --------------------------------------------------------- reconcile
    def _reconcile(self, b: Bar):
        """Make broker state match machine state."""
        want_pending = (self.sm.state is not None and self.sm.state[0] == "PENDING"
                        and self.position_side is None
                        and not self.killed
                        and self.in_window(b.dt)
                        and not self.near_window_end(b.dt)
                        and self.session_trades < self.cfg["risk"]["max_trades_per_session"])
        gate = self.cfg["strategy"]["vol_gate_pts"]
        if want_pending and gate > 0 and self.vol24() < gate:
            want_pending = False
            self.log("gated", f"vol24 {self.vol24():.2f} < {gate} — not placing")

        have_pending = (self.entry_trade is not None
                        and self.entry_trade.orderStatus.status
                        in ("Submitted", "PreSubmitted", "PendingSubmit"))

        if want_pending and not have_pending:
            self._place_bracket(self.sm.state[1])
        elif not want_pending and have_pending:
            self.ib.cancelOrder(self.entry_trade.order)
            self.log("cancel", "resting entry cancelled (machine state changed)")
            self.entry_trade = None

        # flatten window
        if self.position_side is not None and (self.near_window_end(b.dt)
                                               or not self.in_window(b.dt)):
            self._flatten("session_end")

    def _place_bracket(self, st):
        side = st["side"]
        action = "BUY" if side == "long" else "SELL"
        qty = self.cfg["instrument"]["contracts"]
        parent = LimitOrder(action, qty, st["line"], tif="GTC",
                            orderRef="mtls-entry", transmit=False)
        rev = "SELL" if action == "BUY" else "BUY"
        tp = LimitOrder(rev, qty, st["tp"], tif="GTC",
                        orderRef="mtls-tp", transmit=False)
        sl = Order(action=rev, orderType="STP", totalQuantity=qty,
                   auxPrice=st["stop"], tif="GTC", orderRef="mtls-sl",
                   transmit=True)
        self.entry_trade = self.ib.placeOrder(self.contract, parent)
        tp.parentId = sl.parentId = parent.orderId
        tp.ocaGroup = sl.ocaGroup = f"mtls-{parent.orderId}"
        t_tp = self.ib.placeOrder(self.contract, tp)
        t_sl = self.ib.placeOrder(self.contract, sl)
        self.bracket_trades = [t_tp, t_sl]
        self.active = dict(st)
        self.log("order", f"bracket placed: {action} {qty} @ {st['line']} "
                 f"(stop {st['stop']}, tp {st['tp']}, R {st['r']:.2f})",
                 **{k: st[k] for k in ("side", "line", "stop", "tp", "r")})

    def _flatten(self, why: str):
        for t in self.ib.openTrades():
            if t.contract.conId == self.contract.conId:
                self.ib.cancelOrder(t.order)
        if self.position_side is not None:
            action = "SELL" if self.position_side == "long" else "BUY"
            qty = self.cfg["instrument"]["contracts"]
            self.ib.placeOrder(self.contract, MarketOrder(action, qty))
            self.log("flatten", f"position flattened ({why})")
        self.entry_trade = None
        self.bracket_trades = []

    # -------------------------------------------------------- order events
    def _on_order_status(self, trade):
        if trade.contract.conId != (self.contract.conId if self.contract else None):
            return
        st = trade.orderStatus
        ref = trade.order.orderRef or ""
        if st.status == "Filled" and ref == "mtls-entry" and self.position_side is None:
            self.position_side = self.active.get("side")
            self.entry_fill_px = st.avgFillPrice
            self.session_trades += 1
            self.log("FILL", f"entry filled @ {st.avgFillPrice} "
                     f"({self.position_side}) — bracket active",
                     fill_px=st.avgFillPrice, side=self.position_side)
        elif st.status == "Filled" and ref in ("mtls-tp", "mtls-sl") \
                and self.position_side is not None:
            kind = "TP" if ref == "mtls-tp" else "SL"
            r = self.active.get("r") or 1
            entry = self.entry_fill_px or self.active.get("line")
            sgn = 1 if self.position_side == "long" else -1
            realized = sgn * (st.avgFillPrice - entry) / r
            self.session_realized_r += realized
            self._record_trade(st.avgFillPrice, kind, realized)
            self.log("EXIT", f"{kind} filled @ {st.avgFillPrice} "
                     f"realized {realized:+.2f}R (session {self.session_realized_r:+.2f}R)",
                     exit_px=st.avgFillPrice, kind=kind, realized_r=realized)
            self.position_side = None
            self.entry_trade = None
            if self.session_realized_r <= -self.cfg["risk"]["max_daily_loss_r"]:
                self.killed = True
                self.log("KILL", f"daily loss limit hit "
                         f"({self.session_realized_r:+.2f}R) — standing down")
                self._flatten("kill_switch")

    def _record_trade(self, exit_px, kind, realized):
        with self.trades_path.open("a", newline="") as f:
            csv.writer(f).writerow(
                [datetime.now(ET).isoformat(), self.active.get("side"),
                 self.entry_fill_px, self.active.get("stop"), self.active.get("tp"),
                 self.active.get("r"), exit_px, kind, round(realized, 3),
                 round(self.vol24(), 2)])

    # ------------------------------------------------------------- main
    def run(self, max_minutes: float | None):
        self.start()
        self.log("run", f"live loop started "
                 f"(window {self.cfg['session']['start_et']}-{self.cfg['session']['end_et']} ET, "
                 f"mode={self.cfg['session']['mode']}, "
                 f"max_minutes={max_minutes or 'unlimited'})")
        t0 = datetime.now(ET)
        last_poll = datetime.min.replace(tzinfo=ET)
        poll_every = timedelta(seconds=20)
        try:
            while True:
                self.ib.sleep(1)
                now = datetime.now(ET)
                if now - last_poll >= poll_every:
                    last_poll = now
                    self._poll_bars()
                if max_minutes and (now - t0) > timedelta(minutes=max_minutes):
                    self.log("run", "max-minutes reached — shutting down")
                    break
        except KeyboardInterrupt:
            self.log("run", "interrupted — shutting down")
        finally:
            self._flatten("shutdown")
            self.ib.sleep(1)
            self.ib.disconnect()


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
