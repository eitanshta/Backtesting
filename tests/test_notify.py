"""Unit tests for src/notify.py — no network. The HTTP call (_do_send or the
module-level urlopen) is always mocked, so nothing ever leaves the machine."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import notify
from src.notify import TelegramNotifier, load_telegram_config


def _n(**kw):
    """Enabled notifier with fake creds, synchronous, no background thread."""
    defaults = dict(token="TOKEN", chat_id="-100123", enabled=True,
                    async_send=False, start_worker=False)
    defaults.update(kw)
    return TelegramNotifier(**defaults)


# ----------------------------------------------------------------- disabled
def test_disabled_is_noop():
    n = TelegramNotifier(enabled=False)
    assert n.enabled is False
    assert n.send("hi") is False
    assert n.send_event("FILL", "x") is False


def test_missing_creds_forces_disabled():
    # enabled=True but no token/chat_id -> not actually enabled.
    n = TelegramNotifier(token=None, chat_id=None, enabled=True)
    assert n.enabled is False
    assert n.send("hi") is False


def test_from_config_unconfigured_is_disabled(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    # Point secret sources at nonexistent paths so nothing is found.
    monkeypatch.setattr(notify, "_ENV_FILE", ROOT / "no-such.env")
    monkeypatch.setattr(notify, "_LOCAL_CFG", ROOT / "no-such.local.yaml")
    n = TelegramNotifier.from_config({"logging": {"telegram": {"enabled": True}}})
    assert n.enabled is False


# ----------------------------------------------------------------- sending
def test_send_calls_do_send(monkeypatch):
    n = _n()
    sent = []
    monkeypatch.setattr(n, "_do_send", lambda t: sent.append(t) or True)
    assert n.send("hello") is True
    # send() stamps the ET time of the event onto every raw message.
    assert len(sent) == 1
    assert sent[0].startswith("hello\n🕐 ")
    assert re.search(r"🕐 \d{2}:\d{2}:\d{2} ET$", sent[0])


def test_send_add_time_false_leaves_text_untouched(monkeypatch):
    """Callers that already carry their own stamp (e.g. the --test CLI message)
    must not get a second one appended."""
    n = _n()
    sent = []
    monkeypatch.setattr(n, "_do_send", lambda t: sent.append(t) or True)
    assert n.send("already 2026-08-03 16:00:00 ET", add_time=False) is True
    assert sent == ["already 2026-08-03 16:00:00 ET"]


def test_send_stamps_at_call_time_not_delivery(monkeypatch):
    """The stamp must be applied when the EVENT happens, not when the throttled
    worker delivers it — otherwise a queued fill alert misreports its own time."""
    n = _n()
    captured = {}

    def _fake_dispatch(text, critical):
        captured["text"] = text
        return True

    monkeypatch.setattr(n, "_dispatch", _fake_dispatch)
    n.send("fill happened")
    # The text handed to the dispatch/queue layer ALREADY contains the stamp,
    # so the worker cannot influence it later.
    assert re.search(r"🕐 \d{2}:\d{2}:\d{2} ET$", captured["text"])


def test_send_returns_false_when_do_send_fails(monkeypatch):
    n = _n()
    monkeypatch.setattr(n, "_do_send", lambda t: False)
    assert n.send("hello") is False


def test_do_send_never_raises_on_http_error(monkeypatch):
    n = _n()

    def boom(*a, **k):
        raise OSError("network down")

    monkeypatch.setattr(notify, "urlopen", boom)
    # _do_send swallows, and so send returns False without raising.
    assert n._do_send("x") is False
    assert n.send("x") is False


# ----------------------------------------------------------------- routing
def test_send_event_filters_unrouted_kinds(monkeypatch):
    n = _n(notify_kinds=("FILL", "EXIT"))
    calls = []
    monkeypatch.setattr(n, "_do_send", lambda t: calls.append(t) or True)
    assert n.send_event("bar", "noise") is False   # not routed
    assert n.send_event("setup", "noise") is False  # not routed
    assert calls == []
    assert n.send_event("FILL", "filled @ 100") is True
    assert len(calls) == 1


def test_critical_bypasses_routing_filter(monkeypatch):
    # warn is NOT in notify_kinds, but a NAKED warn is critical -> still sent.
    n = _n(notify_kinds=("FILL",))
    calls = []
    monkeypatch.setattr(n, "_do_send", lambda t: calls.append(t) or True)
    assert n.send_event("warn", "NAKED position detected") is True
    assert len(calls) == 1
    assert calls[0].startswith(notify._CRITICAL_EMOJI)


@pytest.mark.parametrize("kind,msg,expect", [
    ("KILL", "daily loss limit hit", True),
    ("flatten", "position flattened", True),
    ("warn", "NAKED position detected", True),
    ("warn", "FLATTEN FAILED — broker still holds", True),
    ("warn", "stop not honored on this fill", True),  # case-insensitive
    ("warn", "socket disconnected", False),
    ("FILL", "entry filled", False),
])
def test_is_critical(kind, msg, expect):
    assert TelegramNotifier._is_critical(kind, msg) is expect


# ----------------------------------------------------------------- format
def test_format_shape():
    n = _n()
    text = n._format("FILL", "entry filled @ 100.25", critical=False)
    assert text.startswith(notify._KIND_EMOJI["FILL"])
    assert "FILL" in text and "entry filled @ 100.25" in text
    assert text.rstrip().endswith("ET")


def test_format_critical_uses_siren():
    n = _n()
    text = n._format("warn", "NAKED", critical=True)
    assert text.startswith(notify._CRITICAL_EMOJI)


# ----------------------------------------------------------------- throttle
def test_throttle_non_critical(monkeypatch):
    n = _n(min_interval=1.0)
    monkeypatch.setattr(n, "_do_send", lambda t: True)
    sleeps = []
    monkeypatch.setattr(notify.time, "sleep", lambda s: sleeps.append(s))
    # monotonic is read twice per _deliver (wait calc + last_send update).
    ticks = iter([100.0, 100.0, 100.5, 100.5])
    monkeypatch.setattr(notify.time, "monotonic", lambda: next(ticks))
    n._deliver("a", critical=False)  # first: last_send=-inf -> no sleep
    n._deliver("b", critical=False)  # 0.5s since last -> sleep 0.5
    assert sleeps == [0.5]


def test_critical_skips_throttle(monkeypatch):
    n = _n(min_interval=10.0)
    monkeypatch.setattr(n, "_do_send", lambda t: True)
    sleeps = []
    monkeypatch.setattr(notify.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(notify.time, "monotonic", lambda: 100.0)
    n._deliver("crit", critical=True)
    assert sleeps == []


# ----------------------------------------------------------------- queue
def test_queue_drop_on_full_and_critical_jumps():
    # async, worker NOT started so nothing drains -> we inspect the queue.
    n = TelegramNotifier(token="T", chat_id="-1", enabled=True,
                         async_send=True, start_worker=False, maxsize=2)
    assert n.send("a") is True
    assert n.send("b") is True
    assert n.send("c") is False           # full -> dropped
    assert len(n._queue) == 2
    # a critical event is enqueued even when full, at the FRONT.
    assert n.send_event("KILL", "loss limit") is True
    assert len(n._queue) == 3
    critical_flag, _text = n._queue[0]
    assert critical_flag is True


# ----------------------------------------------------------------- config
def test_load_telegram_config_reads_section(monkeypatch):
    monkeypatch.setattr(notify, "_read_secrets", lambda: ("TOK", "-100"))
    cfg = {"logging": {"telegram": {
        "enabled": True, "timeout_sec": 2.0, "min_interval_sec": 0.5,
        "notify_kinds": ["FILL", "EXIT"]}}}
    c = load_telegram_config(cfg)
    assert c["enabled"] is True
    assert c["timeout"] == 2.0
    assert c["min_interval"] == 0.5
    assert c["notify_kinds"] == ("FILL", "EXIT")
    assert c["token"] == "TOK" and c["chat_id"] == "-100"


def test_load_telegram_config_disabled_without_creds(monkeypatch):
    monkeypatch.setattr(notify, "_read_secrets", lambda: (None, None))
    c = load_telegram_config({"logging": {"telegram": {"enabled": True}}})
    assert c["enabled"] is False
