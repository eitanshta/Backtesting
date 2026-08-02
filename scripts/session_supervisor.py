#!/usr/bin/env python3
"""Supervised, self-alerting launcher for the paper bot.

Waits until a target ET time, launches scripts/paper_bot.py, and sends Telegram
META alerts for the things the bot itself CANNOT report — because they are about
the bot's own liveness:
  - armed / launching (so you know the schedule took)
  - the bot PROCESS dying unexpectedly (crash / external kill / no clean BOT DONE)
  - a STALL (no new 1m bar for > --stale-min while the bot should be polling)
  - launch failure

The bot's own trade/warn/error/KILL/BOT-DONE events + the session report are
already sent to Telegram by the bot (v0.9.0). This supervisor only fills the
liveness gap, so alerting survives even if the assistant is not watching.

AUTO-RESTART (v0.9.8, --restart): on an UNEXPECTED bot death the supervisor
relaunches for the remainder of the session. This is safe because paper_bot's
start() does a clean slate — it cancels our contract's leftover orders and
market-flattens any stray position before warming up — so a relaunch can never
inherit a half-managed trade. Guards, learned the hard way:
  - never relaunch while the CME is CLOSED (weekend, Fri 17:00+, or the
    Mon-Thu 17:00-18:00 ET maintenance halt): the clean-slate flatten cannot
    fill in a halt and leaves stuck orders. Wait for the reopen instead.
  - never relaunch while TWS is unreachable (that needs a human) — alert once
    and poll the port until it is back.
  - stop on a crash loop (N deaths inside --crash-window-sec of launch).
A clean BOT DONE is still terminal: the session is over, nothing to restart.

Usage:
  python scripts/session_supervisor.py --start-et 16:00 --max-minutes 1050
  python scripts/session_supervisor.py --start-now --max-minutes 60   # testing
  python scripts/session_supervisor.py --start-et 18:00 --max-minutes 935 --restart
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import yaml  # noqa: E402
from src.notify import TelegramNotifier, load_telegram_config  # noqa: E402

ET = ZoneInfo("America/New_York")
IL = ZoneInfo("Asia/Jerusalem")


def _build_notifier(cfg):
    """A SYNCHRONOUS notifier (reliable, no background queue) for meta-alerts."""
    c = load_telegram_config(cfg)
    return TelegramNotifier(
        token=c["token"], chat_id=c["chat_id"], enabled=c["enabled"],
        async_send=False, start_worker=False)


def _stamp():
    now = datetime.now(ET)
    return f"{now:%H:%M:%S} ET / {now.astimezone(IL):%H:%M} IL"


def market_closed(now: datetime | None = None) -> str | None:
    """CME Globex closed? Returns a reason string, or None when open.

    Globex runs Sun 18:00 ET -> Fri 17:00 ET with a daily 17:00-18:00 ET
    maintenance halt. Relaunching into a halt is what left stuck SELL orders on
    2026-07-31: the clean-slate flatten can't fill when there is no market.
    """
    now = now or datetime.now(ET)
    wd, hm = now.weekday(), now.hour * 60 + now.minute   # Mon=0 .. Sun=6
    if wd == 5:
        return "Saturday — market closed"
    if wd == 6 and hm < 18 * 60:
        return "Sunday before the 18:00 ET reopen"
    if wd == 4 and hm >= 17 * 60:
        return "Friday after the 17:00 ET close"
    if wd <= 3 and 17 * 60 <= hm < 18 * 60:
        return "daily 17:00-18:00 ET maintenance halt"
    return None


def tws_up(host: str, port: int, timeout: float = 3.0) -> bool:
    """Is anything listening on the TWS API port? A dead TWS needs a human."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/paper_bot.yaml")
    ap.add_argument("--start-et", default="16:00", help="HH:MM ET to launch")
    ap.add_argument("--start-now", action="store_true")
    ap.add_argument("--max-minutes", type=float, default=1050.0)
    ap.add_argument("--stale-min", type=float, default=12.0,
                    help="alert if no new bar for this many minutes")
    ap.add_argument("--restart", action="store_true",
                    help="relaunch the bot for the remaining session time after "
                         "an UNEXPECTED death (never after a clean BOT DONE)")
    ap.add_argument("--max-restarts", type=int, default=20)
    ap.add_argument("--crash-window-sec", type=float, default=120.0,
                    help="a death sooner than this after launch counts as a crash")
    ap.add_argument("--max-crashes", type=int, default=4,
                    help="give up after this many consecutive fast crashes")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / args.config))
    notifier = _build_notifier(cfg)

    def alert(text: str):
        line = f"[supervisor {_stamp()}] {text}"
        print(line, flush=True)
        try:
            notifier.send(f"🤖 SUPERVISOR — {text}")
        except Exception:
            pass

    # ---- compute target launch time (ET) ----
    if args.start_now:
        target = datetime.now(ET)
    else:
        hh, mm = (int(x) for x in args.start_et.split(":"))
        now = datetime.now(ET)
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)

    wait_min = max(0.0, (target - datetime.now(ET)).total_seconds() / 60.0)
    hard_stop = target + timedelta(minutes=args.max_minutes)
    alert(f"armed — will launch {cfg['instrument']['symbol']} paper session at "
          f"{target:%H:%M} ET / {target.astimezone(IL):%H:%M} IL "
          f"(in ~{wait_min:.0f} min, until {hard_stop:%H:%M} ET). "
          f"auto-restart {'ON' if args.restart else 'OFF'}. "
          f"I alert on process death / stalls the bot can't self-report.")

    while datetime.now(ET) < target:
        time.sleep(min(30.0, max(1.0, (target - datetime.now(ET)).total_seconds())))

    host, port = cfg["connection"]["host"], int(cfg["connection"]["port"])
    launches = crashes = 0

    def wait_until_launchable() -> str:
        """Block until launching is actually safe. Runs before EVERY launch,
        including the first — on 2026-08-02 the first launch went straight into a
        dead TWS and dumped a raw ConnectionRefusedError traceback instead of
        waiting. Returns 'ok', 'over' (out of session), or 'tws' (we waited out a
        TWS outage — a human-fixable stoppage, not a code fault)."""
        warned_tws = warned_closed = waited_tws = False
        while True:
            if datetime.now(ET) >= hard_stop - timedelta(minutes=2):
                return "over"
            why = market_closed()
            if why:
                if not warned_closed:
                    warned_closed = True
                    alert(f"holding off the launch — {why}. A clean-slate flatten "
                          f"cannot fill with no market; I resume at the reopen.")
                time.sleep(60.0)
                continue
            if not tws_up(host, port):
                waited_tws = True
                if not warned_tws:
                    warned_tws = True
                    alert(f"🚨 TWS IS DOWN (nothing on {host}:{port}) — I cannot "
                          f"start the bot until Trader Workstation is back up and "
                          f"logged into the paper account. Polling every 60s; I "
                          f"launch the moment it answers.")
                time.sleep(60.0)
                continue
            if warned_tws:
                alert("TWS is back — launching the session.")
                time.sleep(10.0)   # let TWS settle before the clean-slate connect
            return "tws" if waited_tws else "ok"

    while True:
        gate = wait_until_launchable()
        if gate == "over":
            alert(f"session window is over ({hard_stop:%H:%M} ET) — supervisor exiting.")
            return 0
        if gate == "tws":
            # An outage we waited out is not a crash loop: the previous death was
            # "TWS wasn't there", which says nothing about the bot's own health.
            crashes = 0

        remaining = (hard_stop - datetime.now(ET)).total_seconds() / 60.0
        if remaining <= 2.0:
            alert(f"session window is over ({hard_stop:%H:%M} ET) — supervisor exiting.")
            return 0

        # ---- launch the bot for whatever is left of the session ----
        launches += 1
        alert(f"launching session now (run #{launches}, {remaining:.0f} min left).")
        cmd = [sys.executable, str(ROOT / "scripts" / "paper_bot.py"),
               "--config", args.config, "--max-minutes", f"{remaining:.1f}"]
        launched_at = time.monotonic()
        try:
            proc = subprocess.Popen(
                cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1)
        except Exception as e:
            alert(f"🚨 FAILED to launch bot: {type(e).__name__}: {e}")
            return 1

        state = {"last_bar": time.monotonic(), "seen_bar": False,
                 "done": False, "stalled": False}

        def watchdog(proc=proc, state=state):
            stale_s = args.stale_min * 60.0
            while proc.poll() is None:
                time.sleep(20.0)
                if not state["seen_bar"] or state["done"]:
                    continue
                gap = time.monotonic() - state["last_bar"]
                if gap > stale_s and not state["stalled"]:
                    state["stalled"] = True
                    alert(f"⚠️ STALL: no new 1m bar for {gap/60:.0f} min — the bot may "
                          f"be hung or its data feed stopped. Check TWS.")

        threading.Thread(target=watchdog, name="supervisor-watchdog",
                         daemon=True).start()

        # ---- stream the bot's output; pass through + track liveness ----
        try:
            for raw in proc.stdout:  # type: ignore[union-attr]
                line = raw.rstrip("\n")
                print(line, flush=True)      # pass through for the Monitor/log
                if " bar |" in line or "| bar |" in line:
                    state["last_bar"] = time.monotonic()
                    if not state["seen_bar"]:
                        state["seen_bar"] = True
                    if state["stalled"]:
                        state["stalled"] = False
                        alert("bars resumed — stall cleared.")
                if "BOT DONE" in line:
                    state["done"] = True
        except Exception as e:
            alert(f"⚠️ supervisor read error: {type(e).__name__}: {e}")

        code = proc.wait()
        alive_s = time.monotonic() - launched_at

        if state["done"] and code == 0:
            alert("session ended cleanly (BOT DONE). Report was sent by the bot.")
            return 0

        alert(f"🚨 bot process ENDED UNEXPECTEDLY (exit={code}, clean_done="
              f"{state['done']}, alive {alive_s/60:.1f} min). Session NOT confirmed "
              f"closed — check TWS for open positions/orders.")
        if not args.restart:
            return 0

        # ---- decide whether to relaunch ----
        crashes = crashes + 1 if alive_s < args.crash_window_sec else 0
        if crashes >= args.max_crashes:
            alert(f"🚨 CRASH LOOP: {crashes} deaths within {args.crash_window_sec:.0f}s "
                  f"of launch. NOT restarting — this needs a code fix.")
            return 1
        if launches > args.max_restarts:
            alert(f"🚨 restart budget spent ({args.max_restarts}) — NOT restarting.")
            return 1
        # Loop back to wait_until_launchable(), which holds for a halt/TWS outage.
        time.sleep(5.0)


if __name__ == "__main__":
    raise SystemExit(main())
