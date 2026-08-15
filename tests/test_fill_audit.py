"""FILL-QUALITY AUDIT (scripts/paper_bot.py `_fa_*`).

IBKR's paper engine fabricates the second lot of a SPLIT multi-lot stop at a fixed
~30pt offset, at prices the market never traded. Measured 2026-08-14 over
2026-08-03..08-13: 12 of 81 stops, -21.74R — 75% of the entire live-vs-backtest
gap — and every one of them was found BY HAND, from an odd-looking decimal. This
makes it automatic.

The contract:
  - when the bar an exit happened in closes, compare the fill against that bar's
    range; a fill outside it is IMPOSSIBLE, therefore broker fiction
  - booked R is NEVER modified — our accounting faithfully reports what the broker
    said, and the broker is what is wrong
  - it is instrumentation: it must never raise into the trading loop, and a bar
    arriving BEFORE the exit minute must not consume the record
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location(
    "paper_bot_fa", ROOT / "scripts" / "paper_bot.py")
paper_bot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paper_bot)


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float


MIN = datetime(2026, 8, 13, 22, 32)


@pytest.fixture()
def bot():
    b = object.__new__(paper_bot.PaperBot)
    b._fa_pending = None
    b.logs = []
    b.log = lambda kind, msg, **kw: b.logs.append((kind, msg, kw))
    return b


def _arm(bot, exit_px, kind, realized, side, entry, r, at=MIN):
    bot._fa_pending = {"min": at, "exit_px": exit_px, "kind": kind,
                       "realized": realized, "side": side, "entry": entry,
                       "r": r, "qty": 2}


def _rec(bot):
    return [kw for k, _m, kw in bot.logs if k == "fill_audit"]


# ------------------------------------------------------------ the real case
def test_the_2026_08_13_fabricated_stop_is_flagged(bot):
    """Booked -2.49R. Stop was 30173.50; the second lot printed 30203.75, and the
    bar high was 30177.00 — 26pt above anything that traded."""
    _arm(bot, 30188.75, "SL", -2.49, "short", 30163.25, 10.25)
    bot._fa_check(Bar(MIN, o=30170.0, h=30177.0, l=30167.25, c=30172.0))

    r = _rec(bot)[0]
    assert r["impossible"] is True
    assert r["outside_by"] == pytest.approx(11.75)
    assert r["booked_r"] == pytest.approx(-2.49)     # booked R untouched
    assert r["true_r_bound"] == pytest.approx(-1.34, abs=0.01)
    assert r["fiction_r"] == pytest.approx(-1.15, abs=0.01)


def test_a_normal_stop_inside_its_bar_is_marked_ok(bot):
    _arm(bot, 30173.25, "SL", -1.00, "long", 30182.5, 9.25)
    bot._fa_check(Bar(MIN, o=30180.0, h=30183.0, l=30172.0, c=30174.0))
    r = _rec(bot)[0]
    assert r["impossible"] is False
    assert r["outside_by"] == 0.0
    assert "fiction_r" not in r


def test_long_side_fabrication_below_the_bar(bot):
    _arm(bot, 29534.25, "SL", -2.56, "long", 29557.25, 9.0)
    bot._fa_check(Bar(MIN, o=29555.25, h=29560.25, l=29548.0, c=29558.25))
    r = _rec(bot)[0]
    assert r["impossible"] is True
    assert r["outside_by"] == pytest.approx(13.75)
    assert r["fiction_r"] < 0          # booked worse than the truthful bound


def test_a_tp_can_be_audited_too(bot):
    _arm(bot, 30211.5, "TP", 1.00, "short", 30221.75, 10.25)
    bot._fa_check(Bar(MIN, o=30220.0, h=30222.0, l=30210.0, c=30212.0))
    assert _rec(bot)[0]["impossible"] is False


# ------------------------------------------------------------------ mechanics
def test_an_earlier_bar_does_not_consume_the_record(bot):
    """A backlog delivered after a 1100 blackout can arrive out of order."""
    _arm(bot, 100.0, "SL", -1.0, "long", 110.0, 10.0)
    bot._fa_check(Bar(MIN - timedelta(minutes=1), 100, 120, 90, 110))
    assert _rec(bot) == []
    assert bot._fa_pending is not None


def test_a_missed_exit_bar_is_dropped(bot):
    _arm(bot, 100.0, "SL", -1.0, "long", 110.0, 10.0)
    bot._fa_check(Bar(MIN + timedelta(minutes=2), 100, 120, 90, 110))
    assert _rec(bot) == []
    assert bot._fa_pending is None


def test_fires_at_most_once(bot):
    _arm(bot, 100.0, "SL", -1.0, "long", 110.0, 10.0)
    bar = Bar(MIN, 100, 120, 90, 110)
    bot._fa_check(bar); bot._fa_check(bar)
    assert len(_rec(bot)) == 1


def test_no_pending_is_a_no_op(bot):
    bot._fa_check(Bar(MIN, 100, 120, 90, 110))
    assert bot.logs == []


def test_never_raises_into_the_trading_loop(bot):
    bot._fa_pending = {"min": MIN, "exit_px": "not-a-number"}   # malformed
    bot._fa_check(Bar(MIN, 100, 120, 90, 110))                  # must not raise
    assert bot._fa_pending is None


def test_missing_entry_or_r_still_reports_the_impossible_fill(bot):
    """We may not always know R; the impossibility is still worth logging."""
    _arm(bot, 200.0, "SL", -3.0, "long", None, None)
    bot._fa_check(Bar(MIN, 100, 120, 90, 110))
    r = _rec(bot)[0]
    assert r["impossible"] is True
    assert r["true_r_bound"] is None and r["fiction_r"] is None
