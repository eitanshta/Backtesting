"""Idle-heartbeat semantics for the live bot (scripts/paper_bot.py).

The contract, as specified: send an "alive" ping only after N minutes of TOTAL
Telegram silence, and ANY trade alert restarts the clock — so a heartbeat must
never arrive next to a fill. It exists because submitted entries are no longer
pushed (v0.9.11), which makes a resting order invisible on the phone: without a
heartbeat, "quiet market" and "dead bot" look identical.
"""
from __future__ import annotations

import importlib.util
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location(
    "paper_bot_hb", ROOT / "scripts" / "paper_bot.py")
paper_bot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paper_bot)

ET = ZoneInfo("America/New_York")
HB_MIN = 20


@pytest.fixture()
def bot():
    """A PaperBot with only the heartbeat's collaborators wired up."""
    b = object.__new__(paper_bot.PaperBot)
    b.sent: list[str] = []
    b.notifier = type("N", (), {"send": lambda _s, t: b.sent.append(t)})()
    b._hb_every_s = HB_MIN * 60.0
    b._hb_last = time.monotonic()
    b._hb_setups = 0
    b.killed = False
    b.position_side = None
    b.entry_trade = None
    b.active = {"line": 28935.25}
    b.session_realized_r = 0.0
    b._closed_count = 0
    b.vol24 = lambda: 13.5
    b.in_window = lambda _dt: True
    return b


def _now():
    return datetime.now(ET)


def _age(bot, minutes):
    """Pretend the last message was `minutes` ago."""
    bot._hb_last = time.monotonic() - minutes * 60


def test_silent_before_the_interval(bot):
    bot._hb_setups = 4
    _age(bot, HB_MIN - 1)
    bot._maybe_heartbeat(_now())
    assert bot.sent == []


def test_fires_after_a_quiet_interval_and_reports_setups(bot):
    bot._hb_setups = 4
    _age(bot, HB_MIN)
    bot._maybe_heartbeat(_now())
    assert len(bot.sent) == 1
    assert "setups since last update: 4" in bot.sent[0]
    assert "bot alive" in bot.sent[0]


def test_own_send_resets_clock_and_tally(bot):
    bot._hb_setups = 4
    _age(bot, HB_MIN)
    bot._maybe_heartbeat(_now())
    bot._maybe_heartbeat(_now())          # immediately again
    assert len(bot.sent) == 1             # not twice in a row
    assert bot._hb_setups == 0            # tally restarted


def test_a_fill_restarts_the_clock(bot):
    """THE key requirement: a trade alert at minute 19 must push the heartbeat out
    a full interval, so it never lands beside a fill."""
    bot._hb_setups = 7
    _age(bot, HB_MIN - 1)
    bot._tg("🟢 Position created: long 2 MNQ")   # the fill alert resets _hb_last
    bot._maybe_heartbeat(_now())
    assert len(bot.sent) == 1                    # the fill only — no heartbeat
    assert bot._hb_setups == 0                   # "since last update" restarted

    _age(bot, HB_MIN)                            # quiet again after the fill
    bot._maybe_heartbeat(_now())
    assert len(bot.sent) == 2                    # now it speaks


def test_never_outside_the_trading_window(bot):
    bot.in_window = lambda _dt: False
    _age(bot, HB_MIN * 3)
    bot._maybe_heartbeat(_now())
    assert bot.sent == []


def test_disabled_when_interval_is_zero(bot):
    bot._hb_every_s = 0
    _age(bot, HB_MIN * 3)
    bot._maybe_heartbeat(_now())
    assert bot.sent == []


def test_silent_when_killed(bot):
    bot.killed = True
    _age(bot, HB_MIN * 3)
    bot._maybe_heartbeat(_now())
    assert bot.sent == []


def test_reports_open_position_state(bot):
    bot.position_side = "short"
    _age(bot, HB_MIN)
    bot._maybe_heartbeat(_now())
    assert "in short position" in bot.sent[0]


def test_reports_resting_entry_state(bot):
    class _T:
        orderStatus = type("S", (), {"status": "Submitted"})()
    bot.entry_trade = _T()
    _age(bot, HB_MIN)
    bot._maybe_heartbeat(_now())
    assert "resting entry @ 28935.25" in bot.sent[0]
