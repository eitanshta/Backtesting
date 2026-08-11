"""L1 LIQUIDITY FILTER (src/sim_engine.py `liq_filter`).

Trader's concept: a swing high holds resting buy-side liquidity. The screened
formulation that held (2026-08-11) skips an entry when our SETUP candle CLOSED
THROUGH the OPPOSING level — a long setup closing above the latest confirmed
swing high, a short closing below the latest swing low.

The contract:
  - DEFAULT OFF -> the +211.0R anchor and every prior result are unchanged
  - the level is CAUSAL: a pivot counts only once its k-th right neighbour TF bar
    has CLOSED, and the level compared against a setup candle predates that candle
  - a blocked entry emits "liq_gated" and leaves us flat (the slot stays free for a
    later setup — that is the substitution the post-hoc screen could not test)
  - a setup that did NOT close through its opposing level is untouched
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.liquidity import LiquidityLevels    # noqa: E402
from src.sim_engine import PaperSimEngine   # noqa: E402


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 1000.0


T0 = datetime(2026, 8, 11, 20, 0)


def _eng(**kw):
    return PaperSimEngine(in_session=lambda dt: True, tick=0.25,
                          min_r_pts=0.0, vol_gate_pts=0.0, **kw)


def _feed(eng, bars):
    """Feed the engine's shared LiquidityLevels tracker directly."""
    for b in bars:
        eng._liq.note(b)


def _tf_run(base, highs_lows, tf=5):
    """One 1m bar per TF period is enough to drive the aggregation deterministically."""
    out = []
    for i, (h, l) in enumerate(highs_lows):
        out.append(Bar(base + timedelta(minutes=i * tf), o=(h + l) / 2, h=h, l=l,
                       c=(h + l) / 2))
    return out


# ------------------------------------------------------------------ default OFF
def test_default_is_off():
    eng = PaperSimEngine(in_session=lambda dt: True)
    assert eng._liq_on is False


def test_off_engine_does_no_level_tracking():
    eng = _eng()
    eng.on_bar(Bar(T0, 100, 101, 99, 100))
    assert eng._liq is None       # no tracker built at all when the filter is off


# ------------------------------------------------------------- pivot confirmation
def test_pivot_high_is_confirmed_only_after_k_right_neighbours_close():
    eng = _eng(liq_filter=True, liq_tf_min=5, liq_pivot_k=1)
    # TF highs: 10, 30 (pivot), 20, 15  -> pivot at index 1 needs index 2 closed
    bars = _tf_run(T0, [(10, 1), (30, 20), (20, 5), (15, 4)])
    _feed(eng, bars[:2])
    assert eng._liq.hi is None, "pivot cannot be known while it is still forming"
    _feed(eng, bars[2:3])
    assert eng._liq.hi is None, "index 2 has not CLOSED yet (only started)"
    _feed(eng, bars[3:4])
    assert eng._liq.hi == 30


def test_k2_needs_two_right_neighbours():
    e1 = _eng(liq_filter=True, liq_pivot_k=1)
    e2 = _eng(liq_filter=True, liq_pivot_k=2)
    bars = _tf_run(T0, [(10, 1), (12, 2), (30, 20), (20, 5), (18, 4), (16, 3)])
    _feed(e1, bars); _feed(e2, bars)
    assert e1._liq.hi == 30 and e2._liq.hi == 30
    # with only one right neighbour closed, k=2 must still be undecided
    e3 = _eng(liq_filter=True, liq_pivot_k=2)
    _feed(e3, bars[:5])
    assert e3._liq.hi is None


def test_a_level_recorded_for_a_bar_predates_that_bar():
    """The close we compare is this bar's; the level must not include it."""
    eng = _eng(liq_filter=True, liq_pivot_k=1)
    bars = _tf_run(T0, [(10, 1), (30, 20), (20, 5), (15, 4)])
    _feed(eng, bars)
    last = bars[-1]
    close, hi, lo = eng._liq._hist[last.dt]
    assert close == last.c
    # the pivot became known only when THIS bar closed, so the level stored
    # against it is the previous (None) state
    assert hi is None


# ------------------------------------------------------------------ the gate
def _armed(side, line, stop, tp, setup_dt):
    return {"side": side, "line": line, "stop": stop, "tp": tp,
            "r": abs(line - stop), "setup_dt": setup_dt,
            "breakout_dt": setup_dt, "stop_dt": setup_dt}


def test_long_setup_closing_above_the_buy_side_level_is_blocked():
    eng = _eng(liq_filter=True)
    eng._liq.hi, eng._liq.lo = 100.0, 50.0
    sdt = T0
    eng._liq._hist[sdt] = (101.0, 100.0, 50.0)      # closed ABOVE the swing high
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, sdt), Bar(sdt, 90, 91, 89, 90),
                  just_closed=False)
    assert eng.positions == []
    assert eng.n_liq_gated == 1


def test_short_setup_closing_below_the_sell_side_level_is_blocked():
    eng = _eng(liq_filter=True)
    sdt = T0
    eng._liq._hist[sdt] = (49.0, 100.0, 50.0)       # closed BELOW the swing low
    eng._on_touch(_armed("short", 60.0, 65.0, 55.0, sdt), Bar(sdt, 60, 61, 59, 60),
                  just_closed=False)
    assert eng.positions == []
    assert eng.n_liq_gated == 1


def test_setup_that_did_not_close_through_is_allowed():
    eng = _eng(liq_filter=True)
    sdt = T0
    eng._liq._hist[sdt] = (99.0, 100.0, 50.0)       # inside the range
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, sdt), Bar(sdt, 90, 91, 89, 90),
                  just_closed=False)
    assert len(eng.positions) == 1
    assert eng.n_liq_gated == 0


def test_missing_level_never_blocks():
    """Early in a run no pivot is confirmed yet — the filter must stand down."""
    eng = _eng(liq_filter=True)
    sdt = T0
    eng._liq._hist[sdt] = (101.0, None, None)
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, sdt), Bar(sdt, 90, 91, 89, 90),
                  just_closed=False)
    assert len(eng.positions) == 1


def test_unknown_setup_dt_never_blocks():
    eng = _eng(liq_filter=True)
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, T0), Bar(T0, 90, 91, 89, 90),
                  just_closed=False)
    assert len(eng.positions) == 1


def test_blocked_entry_emits_liq_gated_and_leaves_the_slot_free():
    seen = []
    eng = _eng(liq_filter=True, on_event=lambda k, d: seen.append((k, d)))
    sdt = T0
    eng._liq._hist[sdt] = (101.0, 100.0, 50.0)
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, sdt), Bar(sdt, 90, 91, 89, 90),
                  just_closed=False)
    assert any(k == "liq_gated" for k, _ in seen)
    # slot free => a later, unflagged setup still fills
    sdt2 = T0 + timedelta(minutes=3)
    eng._liq._hist[sdt2] = (99.0, 100.0, 50.0)
    eng._on_touch(_armed("long", 90.0, 85.0, 95.0, sdt2),
                  Bar(sdt2, 90, 91, 89, 90), just_closed=False)
    assert len(eng.positions) == 1


def test_history_is_pruned_and_never_grows_without_bound():
    lv = LiquidityLevels(5, 2)
    for i in range(3500):
        lv.note(Bar(T0 + timedelta(minutes=i), 100, 101, 99, 100))
    assert len(lv._hist) <= 3000


def test_the_shared_tracker_is_the_same_object_the_bot_uses():
    """RULE 2: one implementation, or the backtest stops predicting live."""
    import scripts.paper_bot as pb
    assert pb.LiquidityLevels is LiquidityLevels


# ------------------------------------------------- live-bot parity (RULE 2)
def test_live_bot_veto_uses_the_shared_tracker_and_blocks_at_arm_time():
    """The engine vetoes at touch, the bot must veto BEFORE placing the resting
    order. Same flag, same code — so the same decision."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "paper_bot_liq", ROOT / "scripts" / "paper_bot.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    assert pb.LiquidityLevels is LiquidityLevels

    bot = object.__new__(pb.PaperBot)
    bot._liq_on = True
    bot._liq = LiquidityLevels(5, 2)
    bot._hb_setups = 0
    bot.vol24 = lambda: 12.0
    bot.logs = []
    bot.log = lambda kind, msg, **kw: bot.logs.append((kind, kw))
    bot.placed = []
    bot._try_place_entry = lambda ev, b: bot.placed.append(ev)

    sdt = T0
    bot._liq._hist[sdt] = (101.0, 100.0, 50.0)        # long setup closed ABOVE 100
    ev = {"type": "armed", "side": "long", "line": 90.0, "stop": 85.0, "tp": 95.0,
          "r": 5.0, "setup_dt": sdt}
    bot._handle_event(ev, Bar(sdt, 90, 91, 89, 90))
    assert bot.placed == [], "flagged setup must not reach the broker"
    assert any(k == "liq_gated" for k, _ in bot.logs)

    # and an unflagged one still places
    sdt2 = T0 + timedelta(minutes=5)
    bot._liq._hist[sdt2] = (99.0, 100.0, 50.0)
    ev2 = {**ev, "setup_dt": sdt2}
    bot._handle_event(ev2, Bar(sdt2, 90, 91, 89, 90))
    assert len(bot.placed) == 1
