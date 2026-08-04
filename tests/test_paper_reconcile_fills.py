"""Pull-based fill reconciliation (scripts/paper_bot.py).

Regression cover for the 2026-08-04 incident: a resting entry filled DURING an
IBKR<->TWS 1100 blackout, the orderStatus push event was lost, so position_side
stayed None — which silently disabled _check_protection (it returns early when
flat) — and a genuinely naked short ran unmanaged. _resync() would have caught it
but only runs on a SOCKET reconnect, and the socket never dropped.

The contract:
  - every reconcile_sec, re-read our OWN fills from the broker and finish handling
    anything the push missed (entry -> adopt + protect, exit -> book it)
  - process each fill EXACTLY ONCE, whichever path sees it first
  - never adopt a fill whose stop/TP levels can no longer be identified — flatten
  - never re-adopt a historical fill after the position closes
"""
from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location(
    "paper_bot_rec", ROOT / "scripts" / "paper_bot.py")
paper_bot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paper_bot)


class _Exec:
    def __init__(self, perm_id, ref, avg_price, cum_qty, side):
        self.permId, self.orderRef = perm_id, ref
        self.avgPrice, self.cumQty, self.side = avg_price, cum_qty, side


class _Fill:
    def __init__(self, con_id, execution):
        self.contract = type("C", (), {"conId": con_id})()
        self.execution = execution


class _StubIB:
    """Only what the reconciler touches."""
    def __init__(self, fills=None):
        self._fills = fills or []

    def reqExecutions(self, _filter):
        return self._fills

    def accountValues(self):
        return []


@pytest.fixture()
def bot():
    b = object.__new__(paper_bot.PaperBot)
    b.cfg = {"strategy": {"tick": 0.25}, "risk": {"max_daily_loss_r": 0}}
    b.contract = type("C", (), {"conId": 42, "multiplier": "2"})()
    b.ib = _StubIB()
    b._seen_fills = set()
    b._reconcile_s = 20.0
    b._last_reconcile = time.monotonic() - 999
    b.killed = False
    b._flattening = False
    b.position_side = None
    b.entry_fill_px = None
    b.entry_trade = None
    b.bracket_trades = []
    b.session_trades = 0
    b.session_realized_r = 0.0
    b._closed_count = 0
    b._pv = 2.0
    b._sym = "MNQ"
    b.last_bar_dt = None
    b.active = {}
    b.calls = []
    b.logs = []
    b.log = lambda kind, msg, **kw: b.logs.append((kind, msg))
    b._tg = lambda text: b.calls.append(("tg", text))
    b._place_protection = lambda: b.calls.append(("protect", None))
    b._flatten = lambda why: b.calls.append(("flatten", why))
    b._record_trade = lambda px, kind, r: b.calls.append(("record", (px, kind, r)))
    b._closed_msg = lambda *a: "closed"
    b._init_margin_usd = lambda: 1000.0
    b._notional = lambda px, q: float(px) * q * 2.0
    return b


def _entry_fill(pid=101, px=28978.5, qty=1, side="SLD"):
    return _Fill(42, _Exec(pid, "mtls-entry", px, qty, side))


def _kinds(bot):
    return [c[0] for c in bot.calls]


# --------------------------------------------------------------- the incident
def test_missed_entry_fill_is_adopted_and_protected(bot):
    """THE regression: a fill nobody told us about gets managed."""
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot.ib = _StubIB([_entry_fill()])

    bot._reconcile_fills()

    assert bot.position_side == "short"
    assert bot.entry_fill_px == 28978.5
    assert "protect" in _kinds(bot)                 # protection actually attached
    assert any("MISSED entry fill" in m for _k, m in bot.logs)


def test_missed_entry_beyond_its_stop_is_flattened_not_protected(bot):
    """If price already ran through the stop, there is no valid R to protect."""
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot.ib = _StubIB([_entry_fill(px=29005.0)])   # short filled ABOVE its stop
    # price-match tolerance is small, so use the matching line but a broken fill
    bot.active["line"] = 29005.0
    bot.active["stop"] = 28998.25

    bot._reconcile_fills()

    assert ("flatten", "broken_bracket") in bot.calls
    assert "protect" not in _kinds(bot)


def test_missed_entry_with_unidentifiable_levels_is_flattened(bot):
    """active has moved on to a newer sweep, so this fill's stop/TP are unknowable.
    Guessing them is how a position ends up mis-protected — flatten instead."""
    bot.active = {"side": "short", "line": 28800.0, "stop": 28820.0,
                  "tp": 28780.0, "r": 20.0, "qty": 1}
    bot.ib = _StubIB([_entry_fill(px=28978.5)])   # nowhere near line 28800

    bot._reconcile_fills()

    assert ("flatten", "missed_fill_unknown_levels") in bot.calls
    assert "protect" not in _kinds(bot)
    assert any("levels unknowable" in m for _k, m in bot.logs)


def test_missed_exit_fill_is_booked(bot):
    """The mirror bug: a lost TP/SL push would leave us defending nothing."""
    bot.position_side = "short"
    bot.entry_fill_px = 28978.5
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot.ib = _StubIB([_Fill(42, _Exec(202, "mtls-tp", 28958.75, 1, "BOT"))])

    bot._reconcile_fills()

    assert bot.position_side is None            # reconciled flat
    assert bot._closed_count == 1
    assert ("record", (28958.75, "TP", 1.0)) in bot.calls


# ------------------------------------------------------------ exactly-once
def test_a_fill_is_never_processed_twice(bot):
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot.ib = _StubIB([_entry_fill()])

    bot._reconcile_fills()
    bot._last_reconcile = time.monotonic() - 999   # allow another cycle
    bot.calls.clear()
    bot._reconcile_fills()

    assert bot.calls == []                        # nothing re-done


def test_historical_fill_is_not_re_adopted_after_the_position_closes(bot):
    """Once flat again, an old filled entry must not look like a new one."""
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot.ib = _StubIB([_entry_fill()])
    bot._reconcile_fills()
    # position closes by any route
    bot.position_side = None
    bot._last_reconcile = time.monotonic() - 999
    bot.calls.clear()

    bot._reconcile_fills()

    assert bot.position_side is None
    assert bot.calls == []


def test_priming_marks_existing_fills_as_history(bot):
    """A fresh start must not adopt the whole day's earlier trades."""
    bot.ib = _StubIB([_entry_fill(pid=1), _entry_fill(pid=2)])
    bot._prime_seen_fills()
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 1}
    bot._last_reconcile = time.monotonic() - 999

    bot._reconcile_fills()

    assert bot.position_side is None
    assert bot.calls == []


# ------------------------------------------------------------------- guards
def test_multi_execution_fill_uses_the_order_average(bot):
    """A split fill must report the ORDER average, not the first slice."""
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25,
                  "tp": 28958.75, "r": 19.75, "qty": 2}
    bot.ib = _StubIB([
        _Fill(42, _Exec(303, "mtls-entry", 28978.5, 1, "SLD")),
        _Fill(42, _Exec(303, "mtls-entry", 28979.0, 2, "SLD")),   # higher cumQty
    ])

    bot._reconcile_fills()

    assert bot.entry_fill_px == 28979.0


def test_other_contracts_are_ignored(bot):
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25, "r": 19.75}
    bot.ib = _StubIB([_Fill(999, _Exec(404, "mtls-entry", 28978.5, 1, "SLD"))])

    bot._reconcile_fills()

    assert bot.position_side is None
    assert bot.calls == []


def test_respects_the_interval(bot):
    bot.active = {"side": "short", "line": 28978.5, "stop": 28998.25, "r": 19.75}
    bot.ib = _StubIB([_entry_fill()])
    bot._last_reconcile = time.monotonic()        # just ran

    bot._reconcile_fills()

    assert bot.calls == []


def test_disabled_when_interval_is_zero(bot):
    bot._reconcile_s = 0
    bot.ib = _StubIB([_entry_fill()])
    bot._last_reconcile = time.monotonic() - 999

    bot._reconcile_fills()

    assert bot.calls == []


def test_stands_down_during_an_inflight_flatten(bot):
    bot._flattening = True
    bot.ib = _StubIB([_entry_fill()])
    bot._last_reconcile = time.monotonic() - 999

    bot._reconcile_fills()

    assert bot.calls == []


def test_broker_error_is_swallowed(bot):
    class _Boom(_StubIB):
        def reqExecutions(self, _f):
            raise RuntimeError("timed out")
    bot.ib = _Boom()
    bot._last_reconcile = time.monotonic() - 999

    bot._reconcile_fills()          # must not raise into the trading loop

    assert bot.calls == []
