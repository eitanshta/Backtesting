"""Z1 LIVE FILL-BAR AUDIT (scripts/paper_bot.py `_z1_*`).

The backtest books a TP on the fill bar whenever that bar's range reaches the
target — without knowing whether the extreme printed before or after the entry
filled. Those trades carry 64-70% of all backtest R. This audit measures the real
answer from live fills, for free, with no tick data.

The contract:
  - a fill ARMS the audit for the minute it filled in
  - when THAT bar completes we classify: would the backtest have booked a same-bar
    TP, and did we actually exit at TP inside the bar?
  - it is instrumentation: it must never raise into the trading loop, and never
    change any trading decision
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
    "paper_bot_z1", ROOT / "scripts" / "paper_bot.py")
paper_bot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paper_bot)


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float


@pytest.fixture()
def bot():
    b = object.__new__(paper_bot.PaperBot)
    b._z1_pending = None
    b.logs = []
    b.log = lambda kind, msg, **kw: b.logs.append((kind, msg, kw))
    return b


def _rec(bot):
    return [kw for k, _m, kw in bot.logs if k == "z1"]


MIN = datetime(2026, 8, 11, 19, 36)


def _arm(bot, side, entry, stop, tp, at=MIN):
    """Arm without touching the clock (which _z1_arm reads from datetime.now)."""
    bot._z1_pending = {"fill_min": at, "side": side, "entry": entry, "stop": stop,
                       "tp": tp, "qty": 1, "reconciled": False,
                       "exit_kind": None, "exit_min": None}


# --------------------------------------------------------------- the live case
def test_the_2026_08_05_case_is_recorded_as_illusory(bot):
    """Real bar that exposed the bias: opened ABOVE the long entry, high above the
    TP, but the fill came late in the minute so the TP was never reachable."""
    _arm(bot, "long", 29599.75, 29591.50, 29608.00)
    bot._z1_pending["exit_kind"] = "SL"
    bot._z1_pending["exit_min"] = MIN + timedelta(minutes=1)   # exited a LATER bar
    bot._z1_check(Bar(MIN, o=29604.75, h=29609.50, l=29592.75, c=29596.25))

    r = _rec(bot)[0]
    assert r["would_book_tp"] is True          # backtest scores +1R
    assert r["guard_ok"] is False              # opened on the far side
    assert r["actual_exit"] == "still_open"    # not resolved inside the fill bar
    assert r["verdict"] == "ILLUSORY"


def test_a_real_same_bar_tp_is_confirmed(bot):
    _arm(bot, "long", 29599.75, 29591.50, 29608.00)
    bot._z1_pending["exit_kind"] = "TP"
    bot._z1_pending["exit_min"] = MIN                          # exited IN the bar
    bot._z1_check(Bar(MIN, o=29598.00, h=29609.50, l=29597.00, c=29608.00))

    r = _rec(bot)[0]
    assert r["would_book_tp"] is True
    assert r["guard_ok"] is True               # opened below the entry
    assert r["verdict"] == "CONFIRMED"


def test_bar_reaching_both_levels_is_not_a_same_bar_tp_case(bot):
    """SL is checked first, so the backtest would book a LOSS — not a TP claim."""
    _arm(bot, "long", 29599.75, 29591.50, 29608.00)
    bot._z1_check(Bar(MIN, o=29604.75, h=29609.50, l=29585.00, c=29600.00))
    r = _rec(bot)[0]
    assert r["would_book_tp"] is False
    assert r["verdict"] == "n/a"


def test_short_side(bot):
    _arm(bot, "short", 29605.00, 29613.00, 29597.00)
    bot._z1_pending["exit_kind"] = "TP"
    bot._z1_pending["exit_min"] = MIN
    bot._z1_check(Bar(MIN, o=29610.00, h=29611.00, l=29596.00, c=29598.00))
    r = _rec(bot)[0]
    assert r["would_book_tp"] is True and r["guard_ok"] is True
    assert r["verdict"] == "CONFIRMED"


# ------------------------------------------------------------------- mechanics
def test_earlier_bars_do_not_resolve_the_audit(bot):
    _arm(bot, "long", 100.0, 95.0, 105.0)
    bot._z1_check(Bar(MIN - timedelta(minutes=1), 100, 106, 99, 105))
    assert _rec(bot) == []
    assert bot._z1_pending is not None          # still waiting for its own bar


def test_a_missed_fill_bar_is_dropped_not_misattributed(bot):
    _arm(bot, "long", 100.0, 95.0, 105.0)
    bot._z1_check(Bar(MIN + timedelta(minutes=2), 100, 106, 99, 105))
    assert _rec(bot) == []
    assert bot._z1_pending is None


def test_audit_fires_at_most_once(bot):
    _arm(bot, "long", 100.0, 95.0, 105.0)
    bar = Bar(MIN, 100, 106, 99, 105)
    bot._z1_check(bar)
    bot._z1_check(bar)
    assert len(_rec(bot)) == 1


def test_no_pending_is_a_no_op(bot):
    bot._z1_check(Bar(MIN, 100, 106, 99, 105))
    assert bot.logs == []


def test_never_raises_into_the_trading_loop(bot):
    """Instrumentation must not be able to stop trading."""
    bot._z1_pending = {"fill_min": MIN, "side": "long"}     # deliberately malformed
    bot._z1_check(Bar(MIN, 100, 106, 99, 105))              # must not raise
    assert bot._z1_pending is None


def test_note_exit_keeps_the_first_exit_only(bot):
    _arm(bot, "long", 100.0, 95.0, 105.0)
    bot._z1_pending["exit_kind"] = "TP"
    bot._z1_pending["exit_min"] = MIN
    bot._z1_note_exit(99.0, "SL")
    assert bot._z1_pending["exit_kind"] == "TP"

def test_missing_tp_is_never_a_same_bar_claim(bot):
    _arm(bot, "long", 100.0, 95.0, None)
    bot._z1_check(Bar(MIN, 100, 106, 99, 105))
    assert _rec(bot)[0]["would_book_tp"] is False
