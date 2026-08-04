"""A SESSION IS A TRADING DAY (scripts/paper_bot.py).

Before this, a session was a process run: every restart zeroed session_realized_r
/ session_trades / _closed_count, so the running total and every Telegram
"session_total_r out of N" started over. On 2026-08-03/04 the bot was restarted
six times in one night, and a restart after midnight also split the night across
events-20260803.jsonl and events-20260804.jsonl, so the report saw only half of it.

The contract:
  - the trading day is wrap-aware: a 02:00 ET fill belongs to the 16:00 session of
    the PREVIOUS calendar day
  - state/event-log/report paths are keyed on that date, not the process start
  - a restart within the same trading day RESUMES the counters
  - a state file from a different day is ignored, and a corrupt one is harmless
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location(
    "paper_bot_day", ROOT / "scripts" / "paper_bot.py")
paper_bot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paper_bot)

ET = ZoneInfo("America/New_York")
session_date_for = paper_bot.session_date_for


# ----------------------------------------------------- wrap-aware trading day
@pytest.mark.parametrize("when,expected", [
    # the 16:00 -> 09:30 overnight window
    (datetime(2026, 8, 3, 16, 0, tzinfo=ET), date(2026, 8, 3)),   # at the open
    (datetime(2026, 8, 3, 16, 5, tzinfo=ET), date(2026, 8, 3)),
    (datetime(2026, 8, 3, 23, 59, tzinfo=ET), date(2026, 8, 3)),
    (datetime(2026, 8, 4, 0, 9, tzinfo=ET), date(2026, 8, 3)),    # AFTER midnight
    (datetime(2026, 8, 4, 2, 54, tzinfo=ET), date(2026, 8, 3)),   # the 02:54 restart
    (datetime(2026, 8, 4, 9, 29, tzinfo=ET), date(2026, 8, 3)),   # just before close
    (datetime(2026, 8, 4, 15, 59, tzinfo=ET), date(2026, 8, 3)),  # between sessions
    (datetime(2026, 8, 4, 16, 0, tzinfo=ET), date(2026, 8, 4)),   # next session opens
])
def test_overnight_window_buckets_to_the_opening_day(when, expected):
    assert session_date_for(when, "16:00", "09:30") == expected


def test_non_wrapping_window_is_just_the_calendar_date():
    for hh in (0, 9, 13, 23):
        d = datetime(2026, 8, 3, hh, 30, tzinfo=ET)
        assert session_date_for(d, "09:30", "16:00") == date(2026, 8, 3)


def test_unparseable_window_falls_back_to_the_calendar_date():
    d = datetime(2026, 8, 4, 2, 0, tzinfo=ET)
    assert session_date_for(d, "always", "") == date(2026, 8, 4)


# --------------------------------------------------------- resume across restart
def _bot(tmp_path, now):
    """A PaperBot with only the state-persistence collaborators wired up."""
    b = object.__new__(paper_bot.PaperBot)
    b._session_date = session_date_for(now, "16:00", "09:30")
    b.state_path = tmp_path / f"session-{b._session_date:%Y%m%d}.json"
    b.session_realized_r = 0.0
    b.session_trades = 0
    b._closed_count = 0
    b._resumed_from = None
    return b


def test_counters_survive_a_restart_within_the_same_trading_day(tmp_path):
    first = _bot(tmp_path, datetime(2026, 8, 3, 20, 30, tzinfo=ET))
    first.session_realized_r = -3.93
    first.session_trades = 21
    first._closed_count = 21
    first._save_session_state()

    # restarted at 02:54 ET — the NEXT calendar day, the SAME trading day
    second = _bot(tmp_path, datetime(2026, 8, 4, 2, 54, tzinfo=ET))
    assert second._session_date == first._session_date       # same day...
    assert second.state_path == first.state_path             # ...same state file
    second._load_session_state()

    assert second.session_realized_r == pytest.approx(-3.93)
    assert second.session_trades == 21
    assert second._closed_count == 21
    assert second._resumed_from is not None


def test_a_new_trading_day_starts_from_zero(tmp_path):
    prev = _bot(tmp_path, datetime(2026, 8, 3, 20, 0, tzinfo=ET))
    prev.session_realized_r = -3.93
    prev.session_trades = 21
    prev._save_session_state()

    nxt = _bot(tmp_path, datetime(2026, 8, 4, 16, 5, tzinfo=ET))   # next session
    assert nxt.state_path != prev.state_path
    nxt._load_session_state()

    assert nxt.session_realized_r == 0.0
    assert nxt.session_trades == 0
    assert nxt._resumed_from is None


def test_state_file_tagged_with_another_day_is_ignored(tmp_path):
    """Defence against a mis-keyed or hand-edited file: the date inside must match."""
    b = _bot(tmp_path, datetime(2026, 8, 3, 20, 0, tzinfo=ET))
    b.state_path.write_text(json.dumps({
        "session_date": "2026-07-30", "session_realized_r": 99.0,
        "session_trades": 7, "closed_count": 7}))

    b._load_session_state()

    assert b.session_realized_r == 0.0
    assert b.session_trades == 0


def test_corrupt_state_file_never_stops_the_bot(tmp_path):
    b = _bot(tmp_path, datetime(2026, 8, 3, 20, 0, tzinfo=ET))
    b.state_path.write_text("{not json at all")

    b._load_session_state()          # must not raise

    assert b.session_realized_r == 0.0


def test_missing_state_file_is_a_fresh_session(tmp_path):
    b = _bot(tmp_path, datetime(2026, 8, 3, 20, 0, tzinfo=ET))
    b._load_session_state()
    assert b.session_trades == 0
    assert b._resumed_from is None


def test_save_is_readable_and_round_trips(tmp_path):
    b = _bot(tmp_path, datetime(2026, 8, 3, 18, 0, tzinfo=ET))
    b.session_realized_r = 1.234567
    b.session_trades = 3
    b._closed_count = 2
    b._save_session_state()

    d = json.loads(b.state_path.read_text())
    assert d["session_date"] == "2026-08-03"
    assert d["session_realized_r"] == pytest.approx(1.234567)
    assert d["session_trades"] == 3
    assert d["closed_count"] == 2
    assert "updated_et" in d


def test_save_never_raises_on_an_unwritable_path(tmp_path):
    b = _bot(tmp_path, datetime(2026, 8, 3, 18, 0, tzinfo=ET))
    b.state_path = tmp_path / "no_such_dir" / "session.json"
    b._save_session_state()          # bookkeeping must not break trading
