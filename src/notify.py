"""Telegram notification interface for the paper-trading bot.

A small, self-contained notifier that routes bot events to a Telegram group so
they show up live on a phone. Deliberately decoupled from the bot (imports
nothing from this repo) so it is unit-testable in isolation and reusable by any
script.

Design goals (see the approved plan):
  - NEVER raise into a caller. Every public method swallows exceptions and
    returns a bool. This mirrors PaperBot.log's own non-raising contract.
  - NEVER block the trading loop: normal events go through a bounded background
    queue (drop-on-full) drained by a daemon worker that throttles to ~1 msg/s.
  - Safety-critical events (KILL / flatten / NAKED / STOP NOT HONORED /
    FLATTEN FAILED) jump the queue, are exempt from the drop-when-full rule, and
    bypass the throttle so they go out ASAP. They are prefixed with a siren.
  - stdlib only (urllib + json) — no new dependency.

Secrets (token, chat_id) are NEVER committed. They are read from, in priority:
  1. explicit constructor args
  2. env vars  TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID  (optionally via ./.env)
  3. git-ignored  config/telegram.local.yaml
Non-secret toggles live in config/paper_bot.yaml under logging.telegram.

CLI (for the user to verify the pipe before any bot wiring):
    python -m src.notify --test               # send a hello message
    python -m src.notify --get-chat-id         # print chat_ids seen in getUpdates
    python -m src.notify --send "some text"    # send an arbitrary message
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

_ET = ZoneInfo("America/New_York")
_ROOT = Path(__file__).resolve().parent.parent
_LOCAL_CFG = _ROOT / "config" / "telegram.local.yaml"
_ENV_FILE = _ROOT / ".env"

# Default set of event kinds that should notify (non-critical). Mirrors the
# logging.telegram.notify_kinds list in config/paper_bot.yaml.
DEFAULT_NOTIFY_KINDS = ("order", "FILL", "EXIT", "warn", "flatten", "KILL", "run")

# Kinds that are ALWAYS safety-critical regardless of notify_kinds.
_CRITICAL_KINDS = {"KILL", "flatten"}
# warn messages containing any of these (case-insensitive) are critical.
_CRITICAL_WARN_MARKERS = ("NAKED", "STOP NOT HONORED", "FLATTEN FAILED")

# One leading emoji per kind (critical always overrides with the siren).
_KIND_EMOJI = {
    "FILL": "✅",       # white check mark
    "EXIT": "\U0001F3AF",   # direct hit / target
    "order": "\U0001F4DD",  # memo
    "warn": "⚠️",  # warning sign
    "error": "❗",      # heavy exclamation
    "KILL": "\U0001F6D1",   # stop sign
    "flatten": "\U0001F53B",  # down triangle
    "run": "▶️",  # play button
    "startup": "\U0001F680",  # rocket
}
_CRITICAL_EMOJI = "\U0001F6A8"  # rotating siren


class TelegramNotifier:
    """Best-effort Telegram sender. See module docstring."""

    def __init__(
        self,
        token: str | None = None,
        chat_id: str | None = None,
        *,
        enabled: bool = True,
        timeout: float = 4.0,
        min_interval: float = 1.1,
        parse_mode: str | None = None,
        notify_kinds=DEFAULT_NOTIFY_KINDS,
        maxsize: int = 100,
        async_send: bool = True,
        start_worker: bool = True,
        dedup_sec: float = 300.0,
    ) -> None:
        self._token = token or None
        self._chat_id = str(chat_id) if chat_id not in (None, "") else None
        # A notifier is only truly enabled if it also has credentials.
        self.enabled = bool(enabled and self._token and self._chat_id)
        self.timeout = float(timeout)
        self._min_interval = float(min_interval)
        self.parse_mode = parse_mode
        self._notify_kinds = set(notify_kinds or ())
        self._maxsize = int(maxsize)
        self._async = bool(async_send)
        self._dedup_window = float(dedup_sec)
        self._dedup: dict[str, float] = {}   # normalized warn/error sig -> last monotonic

        # Background-queue machinery (only used in async mode).
        self._queue: deque[tuple[bool, str]] = deque()
        self._cond = threading.Condition()
        self._stop = False
        self._thread: threading.Thread | None = None
        self._last_send = float("-inf")  # monotonic ts of last delivery

        if self.enabled and self._async and start_worker:
            self._thread = threading.Thread(
                target=self._worker, name="telegram-notifier", daemon=True)
            self._thread.start()

    # ---------------------------------------------------------------- public
    def send(self, text: str, add_time: bool = True) -> bool:
        """Best-effort send of a raw message. Never raises. Returns True if the
        message was delivered (sync) or accepted onto the queue (async); False
        if disabled, dropped, or the send failed.

        The ET timestamp is appended HERE, on the CALLER's thread, so it records
        when the EVENT happened — not when the worker got around to delivering it.
        Sends are queued and rate-limited (min_interval_sec), and critical events
        jump the queue, so a stamp applied at delivery time could be many seconds
        late and would misreport when a fill actually occurred.

        Pass add_time=False when the text already carries its own timestamp.
        """
        if not self.enabled:
            return False
        try:
            if add_time:
                text = f"{text}\n🕐 {datetime.now(_ET).strftime('%H:%M:%S')} ET"
            return self._dispatch(text, critical=False)
        except Exception:
            return False

    def send_event(self, kind: str, msg: str, **data) -> bool:
        """Format a bot event and send it, applying the routing filter.
        Signature mirrors PaperBot.log(kind, msg, **data). Never raises.
        Returns False if not routed / disabled / dropped."""
        if not self.enabled:
            return False
        try:
            critical = self._is_critical(kind, msg)
            # Critical events always notify, even if the kind is not in the
            # configured notify_kinds set.
            if not critical and kind not in self._notify_kinds:
                return False
            # Collapse repeated noisy warn/error alerts (reconnect loops, naked
            # re-detects, KeyError spam) so we never flood the chat. The signature
            # normalizes digits so "attempt 1/2/3" and per-second repeats collapse;
            # a persistent condition re-alerts at most once per dedup window. Trade
            # kinds (order/FILL/EXIT/run/KILL/flatten) are NEVER deduped — each is
            # distinct and must always send.
            if kind in ("warn", "error") and self._dedup_window > 0:
                sig = re.sub(r"\d+", "#", msg or "")[:160]
                nowm = time.monotonic()
                if nowm - self._dedup.get(sig, float("-inf")) < self._dedup_window:
                    return False
                self._dedup[sig] = nowm
            text = self._format(kind, msg, critical)
            return self._dispatch(text, critical=critical)
        except Exception:
            return False

    def close(self) -> None:
        """Stop the background worker after draining. Idempotent. Never raises."""
        try:
            with self._cond:
                self._stop = True
                self._cond.notify_all()
            if self._thread is not None:
                self._thread.join(timeout=self.timeout + 1.0)
        except Exception:
            pass

    # ---------------------------------------------------------------- routing
    @staticmethod
    def _is_critical(kind: str, msg: str) -> bool:
        if kind in _CRITICAL_KINDS:
            return True
        if (kind or "").lower() == "warn":
            up = (msg or "").upper()
            return any(m in up for m in _CRITICAL_WARN_MARKERS)
        return False

    def _format(self, kind: str, msg: str, critical: bool) -> str:
        et = datetime.now(_ET).strftime("%H:%M:%S")
        prefix = _CRITICAL_EMOJI if critical else _KIND_EMOJI.get(kind, "•")
        return f"{prefix} {kind} | {msg}\n🕐 {et} ET"

    # ---------------------------------------------------------------- dispatch
    def _dispatch(self, text: str, critical: bool) -> bool:
        if self._async:
            return self._enqueue(text, critical)
        return self._deliver(text, critical)

    def _enqueue(self, text: str, critical: bool) -> bool:
        with self._cond:
            if critical:
                # Jump the queue and never drop.
                self._queue.appendleft((True, text))
                self._cond.notify()
                return True
            if len(self._queue) >= self._maxsize:
                return False  # drop non-critical on backpressure
            self._queue.append((False, text))
            self._cond.notify()
            return True

    def _worker(self) -> None:
        while True:
            with self._cond:
                while not self._queue and not self._stop:
                    self._cond.wait()
                if self._stop and not self._queue:
                    return
                critical, text = self._queue.popleft()
            try:
                self._deliver(text, critical)
            except Exception:
                pass

    def _deliver(self, text: str, critical: bool = False) -> bool:
        """Throttle (non-critical only) then send. Updates last-send clock."""
        if not critical:
            wait = self._last_send + self._min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
        ok = self._do_send(text)
        self._last_send = time.monotonic()
        return ok

    # ---------------------------------------------------------------- transport
    def _do_send(self, text: str) -> bool:
        """The actual HTTPS POST to sendMessage. Never raises. Tests patch this
        or the module-level urlopen."""
        if not (self._token and self._chat_id):
            return False
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        payload = {"chat_id": self._chat_id, "text": text}
        if self.parse_mode:
            payload["parse_mode"] = self.parse_mode
        data = json.dumps(payload).encode("utf-8")
        for attempt in range(2):
            try:
                req = Request(
                    url, data=data,
                    headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read().decode("utf-8", "replace")
                obj = json.loads(body)
                return bool(obj.get("ok"))
            except HTTPError as e:
                if e.code == 429 and attempt == 0:
                    time.sleep(min(_retry_after(e), 5.0))
                    continue
                return False
            except Exception:
                return False
        return False

    def get_updates(self) -> list[dict]:
        """Return the distinct chats seen in getUpdates (for chat_id discovery).
        Each item: {chat_id, type, title}. Never raises."""
        if not self._token:
            return []
        url = f"https://api.telegram.org/bot{self._token}/getUpdates"
        try:
            with urlopen(url, timeout=self.timeout) as resp:
                obj = json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:
            return []
        seen: dict = {}
        for upd in obj.get("result", []) or []:
            for key in ("message", "channel_post", "edited_message"):
                m = upd.get(key)
                if m and isinstance(m.get("chat"), dict):
                    c = m["chat"]
                    seen[c.get("id")] = {
                        "chat_id": c.get("id"),
                        "type": c.get("type"),
                        "title": (c.get("title") or c.get("username")
                                  or c.get("first_name")),
                    }
        return list(seen.values())

    def send_document(self, path, caption: str | None = None) -> bool:
        """Upload a file (e.g. the end-of-session report) via sendDocument.
        Synchronous + non-raising. Returns True on success. Used for the one-off
        session report at shutdown, so a larger timeout is fine."""
        if not (self._token and self._chat_id):
            return False
        try:
            p = Path(path)
            if not p.exists():
                return False
            blob = p.read_bytes()
            boundary = "----mtlsNotifyBoundary7MA4YWxkTrZu0gW"
            parts: list[bytes] = []

            def _field(name: str, value: str) -> None:
                parts.append(f"--{boundary}\r\n".encode())
                parts.append(
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
                parts.append(f"{value}\r\n".encode())

            _field("chat_id", str(self._chat_id))
            if caption:
                _field("caption", caption[:1000])
            parts.append(f"--{boundary}\r\n".encode())
            parts.append(
                ('Content-Disposition: form-data; name="document"; '
                 f'filename="{p.name}"\r\n').encode())
            parts.append(b"Content-Type: application/octet-stream\r\n\r\n")
            parts.append(blob)
            parts.append(b"\r\n")
            parts.append(f"--{boundary}--\r\n".encode())
            body = b"".join(parts)
            url = f"https://api.telegram.org/bot{self._token}/sendDocument"
            req = Request(
                url, data=body, method="POST",
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
            with urlopen(req, timeout=max(self.timeout, 30.0)) as resp:
                obj = json.loads(resp.read().decode("utf-8", "replace"))
            return bool(obj.get("ok"))
        except Exception:
            return False

    # ---------------------------------------------------------------- builders
    @classmethod
    def from_config(cls, cfg: dict | None = None) -> "TelegramNotifier":
        """Build from a paper_bot config dict's logging.telegram section, with
        env / local-file fallback for the secrets. Returns a disabled no-op
        notifier if not configured. Never raises."""
        try:
            c = load_telegram_config(cfg)
            return cls(
                token=c["token"],
                chat_id=c["chat_id"],
                enabled=c["enabled"],
                timeout=c["timeout"],
                min_interval=c["min_interval"],
                notify_kinds=c["notify_kinds"],
                dedup_sec=c["dedup_sec"],
            )
        except Exception:
            return cls(enabled=False)


# -------------------------------------------------------------------- config
def _parse_env_file(path: Path) -> dict:
    out: dict = {}
    try:
        if not path.exists():
            return out
        for raw in path.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return out


def _read_local_yaml(path: Path) -> dict:
    try:
        if not path.exists():
            return {}
        import yaml  # local import: keep module import stdlib-only
        obj = yaml.safe_load(path.read_text()) or {}
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _read_secrets() -> tuple[str | None, str | None]:
    env = dict(os.environ)
    for k, v in _parse_env_file(_ENV_FILE).items():
        env.setdefault(k, v)  # real env wins over .env
    token = env.get("TELEGRAM_BOT_TOKEN")
    chat_id = env.get("TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        local = _read_local_yaml(_LOCAL_CFG)
        token = token or local.get("token")
        chat_id = chat_id or local.get("chat_id")
    return (token or None,
            str(chat_id) if chat_id not in (None, "") else None)


def _retry_after(err: HTTPError) -> float:
    try:
        h = err.headers.get("Retry-After") if err.headers else None
        if h:
            return float(h)
    except Exception:
        pass
    return 1.0


def load_telegram_config(cfg: dict | None = None) -> dict:
    """Resolve enabled/timeout/min_interval/notify_kinds from the config's
    logging.telegram section, and token/chat_id from env / local file.
    `enabled` in the result already folds in credential presence."""
    tg = {}
    if cfg:
        tg = ((cfg.get("logging") or {}).get("telegram") or {})
    token, chat_id = _read_secrets()
    enabled_flag = bool(tg.get("enabled", False))
    return {
        "token": token,
        "chat_id": chat_id,
        "enabled": enabled_flag and bool(token and chat_id),
        "timeout": float(tg.get("timeout_sec", 4.0)),
        "min_interval": float(tg.get("min_interval_sec", 1.1)),
        "notify_kinds": tuple(tg.get("notify_kinds") or DEFAULT_NOTIFY_KINDS),
        "dedup_sec": float(tg.get("dedup_sec", 300.0)),
    }


# ------------------------------------------------------------------------ CLI
def _cli(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        prog="python -m src.notify",
        description="Telegram notifier — verify the pipe end-to-end.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--test", action="store_true",
                   help="send a hello message and report the result")
    g.add_argument("--get-chat-id", action="store_true",
                   help="print chat_ids seen in getUpdates")
    g.add_argument("--send", metavar="TEXT",
                   help="send an arbitrary message")
    args = ap.parse_args(argv)

    token, chat_id = _read_secrets()
    if not token:
        print("No TELEGRAM_BOT_TOKEN found (env / .env / config/telegram.local.yaml).")
        return 1

    if args.get_chat_id:
        # chat_id not required for discovery.
        n = TelegramNotifier(token=token, chat_id=chat_id or "0",
                             enabled=True, async_send=False, start_worker=False)
        chats = n.get_updates()
        if not chats:
            print("No chats seen. Add the bot to a group, send a message there, "
                  "then re-run. (Check BotFather privacy mode if still empty.)")
            return 1
        print("Chats seen in getUpdates:")
        for c in chats:
            print(f"  chat_id={c['chat_id']}  type={c['type']}  title={c['title']}")
        return 0

    if not chat_id:
        print("No TELEGRAM_CHAT_ID found. Run --get-chat-id first.")
        return 1

    # Synchronous notifier so the CLI can report the real delivery result.
    n = TelegramNotifier(token=token, chat_id=chat_id, enabled=True,
                         async_send=False, start_worker=False)
    if args.test:
        stamp = datetime.now(_ET).strftime("%Y-%m-%d %H:%M:%S")
        # Already carries a full date+time stamp — don't let send() append a second.
        ok = n.send(f"✅ MTLS paper bot — Telegram pipe OK ({stamp} ET)",
                    add_time=False)
    else:
        ok = n.send(args.send)
    print("Sent OK." if ok else "Send FAILED (check token/chat_id/network).")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
