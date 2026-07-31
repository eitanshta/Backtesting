"""Unit tests for PaperBot._enforce_stop — the stop-enforcement backstop.

Guards against the 2026-07-30 false-positive: ib.positions() is a lagging cache,
so deciding "broker stop did not fire" on the first breaching bar preempted stops
that were about to fill (12/27 trades force-flattened at worse-than-stop prices).
The fix pumps the loop, checks the SL order's own status, and requires a marginal
breach to persist a 2nd bar — while flattening immediately for a genuine non-fire.

No socket/network: PaperBot is built with telegram disabled, self.ib stubbed, and
_flatten spied so no real orders are placed.
"""
import sys
import tempfile
import time
import types
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.paper_bot import PaperBot, ET  # noqa: E402


def _cfg(tmpdir):
    return {
        "connection": {"host": "127.0.0.1", "port": 7497, "client_id": 99},
        "instrument": {"symbol": "MNQ", "exchange": "CME", "contracts": 1},
        "strategy": {"tick": 0.25, "min_successive_sweeps": 1, "min_r_pts": 8.0,
                     "vol_gate_pts": 7.75, "stop_mode": "wick", "wick_stop_ticks": 1,
                     "same_side_replace": True, "max_r_vol_mult": 2.0},
        "session": {"mode": "window", "start_et": "16:00", "end_et": "09:30",
                    "flatten_before_end_min": 5},
        "risk": {"max_daily_loss_r": 3.0, "max_trades_per_session": 60},
        "logging": {"dir": tmpdir, "telegram": {"enabled": False}},
    }


class _Order:
    def __init__(self, ref):
        self.orderRef = ref


class _Trade:
    def __init__(self, ref, status):
        self.order = _Order(ref)
        self.orderStatus = types.SimpleNamespace(status=status)


class _Pos:
    def __init__(self, con_id, qty):
        self.contract = types.SimpleNamespace(conId=con_id)
        self.position = qty


class _StubIB:
    def __init__(self, positions):
        self._positions = positions
    def sleep(self, _):        # no-op; fills are simulated by pre-set trade state
        pass
    def positions(self):
        return self._positions


def _bot(tmpdir, pos_qty, sl_status="Submitted", r=10.0, stop=100.0):
    bot = PaperBot(_cfg(tmpdir))
    bot.contract = types.SimpleNamespace(conId=1, multiplier="2")
    bot.ib = _StubIB([_Pos(1, pos_qty)] if pos_qty else [])
    bot.position_side = "long" if pos_qty > 0 else "short"
    bot.active = {"side": bot.position_side, "stop": stop, "tp": stop + 20, "r": r}
    bot.bracket_trades = [_Trade("mtls-sl", sl_status), _Trade("mtls-tp", "Submitted")]
    bot.entry_trade = None
    bot._flat_calls = []
    bot._flatten = lambda why: bot._flat_calls.append(why)   # spy, no real orders
    bot.log = lambda *a, **k: None                            # silence
    return bot


def _bar(hm_min, c, stop=100.0):
    dt = datetime(2026, 7, 30, 20, hm_min, tzinfo=ET)
    return types.SimpleNamespace(dt=dt, o=c, h=max(c, stop) + 1, l=min(c, stop) - 1, c=c)


@pytest.fixture()
def tmpdir():
    with tempfile.TemporaryDirectory() as d:
        yield d


def test_sl_filled_during_pump_no_flatten(tmpdir):
    # False positive: SL actually filled (status flips to Filled) — must NOT flatten.
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Filled")
    bot._enforce_stop(_bar(31, 101.0))       # short, close 1pt above stop 100
    assert bot._flat_calls == []
    assert bot.position_side is None          # reconciled flat


def test_marginal_breach_only_latches_then_reconciles(tmpdir):
    # Bar1: marginal breach, SL still working, still in position -> latch, no flatten.
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Submitted")
    bot._enforce_stop(_bar(31, 101.0))
    assert bot._flat_calls == []
    assert bot._stop_breach_bar is not None
    # Bar2: positions() now shows flat (fill propagated) -> reconcile, still no flatten.
    bot.ib._positions = []
    bot._enforce_stop(_bar(32, 101.0))
    assert bot._flat_calls == []
    assert bot.position_side is None


def test_far_breach_flattens_immediately(tmpdir):
    # Genuine non-fire: price far past stop, SL working, still in position -> flatten now.
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Submitted", r=10.0, stop=100.0)
    bot._enforce_stop(_bar(31, 115.0))       # 15pt past stop 100 > max(r=10, 8)
    assert bot._flat_calls == ["stop_not_honored"]


def test_data_degraded_flattens_immediately(tmpdir):
    # Marginal breach but data degraded (connectivity event) -> immediate flatten.
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Submitted")
    bot._data_degraded_until = time.monotonic() + 100.0
    bot._enforce_stop(_bar(31, 101.0))
    assert bot._flat_calls == ["stop_not_honored"]


def test_persistence_escalates_on_second_bar(tmpdir):
    # Two consecutive marginal breaches, still open, SL working, data healthy ->
    # flatten only on the 2nd bar.
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Submitted")
    bot._enforce_stop(_bar(31, 101.0))
    assert bot._flat_calls == []              # 1st bar: just armed
    bot._enforce_stop(_bar(32, 101.0))
    assert bot._flat_calls == ["stop_not_honored"]   # 2nd bar: flatten


def test_clean_bar_resets_latch(tmpdir):
    bot = _bot(tmpdir, pos_qty=-2, sl_status="Submitted")
    bot._enforce_stop(_bar(31, 101.0))        # breach -> latch
    assert bot._stop_breach_bar is not None
    bot._enforce_stop(_bar(32, 95.0))         # short, close BELOW stop -> not breached
    assert bot._stop_breach_bar is None
    assert bot._flat_calls == []
