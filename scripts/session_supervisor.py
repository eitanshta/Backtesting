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

It does NOT auto-restart (a silent re-entry after a desync is riskier than an
alert) — it tells you, and you decide.

Usage:
  python scripts/session_supervisor.py --start-et 16:00 --max-minutes 1050
  python scripts/session_supervisor.py --start-now --max-minutes 60   # testing
"""
from __future__ import annotations

import argparse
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/paper_bot.yaml")
    ap.add_argument("--start-et", default="16:00", help="HH:MM ET to launch")
    ap.add_argument("--start-now", action="store_true")
    ap.add_argument("--max-minutes", type=float, default=1050.0)
    ap.add_argument("--stale-min", type=float, default=12.0,
                    help="alert if no new bar for this many minutes")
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
    alert(f"armed — will launch {cfg['instrument']['symbol']} paper session at "
          f"{target:%H:%M} ET / {target.astimezone(IL):%H:%M} IL "
          f"(in ~{wait_min:.0f} min, max {args.max_minutes:.0f} min). "
          f"I alert on process death / stalls the bot can't self-report.")

    while datetime.now(ET) < target:
        time.sleep(min(30.0, max(1.0, (target - datetime.now(ET)).total_seconds())))

    # ---- launch the bot ----
    alert("launching session now.")
    cmd = [sys.executable, str(ROOT / "scripts" / "paper_bot.py"),
           "--config", args.config, "--max-minutes", str(args.max_minutes)]
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1)
    except Exception as e:
        alert(f"🚨 FAILED to launch bot: {type(e).__name__}: {e}")
        return 1

    state = {"last_bar": time.monotonic(), "seen_bar": False,
             "done": False, "stalled": False}

    def watchdog():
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
            print(line, flush=True)          # pass through for the Monitor/log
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
    if state["done"] and code == 0:
        alert("session ended cleanly (BOT DONE). Report was sent by the bot.")
    else:
        alert(f"🚨 bot process ENDED UNEXPECTEDLY (exit={code}, clean_done="
              f"{state['done']}). Session NOT confirmed closed — check TWS for "
              f"open positions/orders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
