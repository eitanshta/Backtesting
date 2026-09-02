"""Z1 — SAME-BAR TP RESOLUTION BOUNDS (src/sim_engine.py `same_bar_tp`).

On the FILL bar the engine has only that bar's OHLC. If the bar's range reaches
the TP it cannot know whether that extreme printed BEFORE or AFTER the entry
filled — and crediting a high that predates the fill books a win that was never
reachable. Live proof (2026-08-05 19:36 ET): bar O=29604.75 H=29609.50 L=29592.75
C=29596.25, long entry 29599.75, TP 29608.00. The bar OPENED ABOVE the entry, so
the fill needed a drop first; live filled at 19:36:53 on the way down and the
high had already happened. The backtest booked +1R; live took the stop.

The contract:
  - "allow" (DEFAULT) keeps legacy behaviour exactly -> the +211R anchor holds
  - "guard" credits the fill-bar TP ONLY when the bar opened at/through the entry
    (fill at the open => the whole bar is post-fill => the TP is reachable)
  - "defer" never credits a fill-bar TP (pessimistic bound)
  - NO mode ever suppresses the fill-bar SL — that would make the model MORE
    optimistic, and on an unobservable path the engine takes the pessimistic side
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.sim_engine import PaperSimEngine   # noqa: E402


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 1000.0


def _engine(mode: str, **kw) -> PaperSimEngine:
    return PaperSimEngine(in_session=lambda dt: True, tick=0.25,
                          min_r_pts=0.0, vol_gate_pts=0.0,
                          same_bar_tp=mode, **kw)


def _fill(eng, side, entry, stop, tp, bar):
    """Drive _open directly: the state machine's path to a fill is covered
    elsewhere; here we pin ONLY the fill-bar resolution."""
    ev = {"side": side, "line": entry, "stop": stop, "tp": tp,
          "r": abs(entry - stop), "setup_dt": bar.dt, "breakout_dt": bar.dt,
          "stop_dt": bar.dt}
    eng._open(ev, bar)
    return eng


T0 = datetime(2026, 8, 5, 19, 36)


# ------------------------------------------------- the live case, all three modes
# The real bar that exposed the bias. Long entry 29599.75, TP 29608.00, SL 29591.50.
LIVE_BAR = Bar(T0, o=29604.75, h=29609.50, l=29592.75, c=29596.25)


def test_allow_books_the_unreachable_tp_legacy_behaviour():
    eng = _fill(_engine("allow"), "long", 29599.75, 29591.50, 29608.00, LIVE_BAR)
    assert len(eng.trades) == 1
    assert eng.trades[0]["exit_kind"] == "TP"
    assert eng.realized_r == pytest.approx(1.0)


def test_guard_refuses_it_because_the_bar_opened_above_the_entry():
    eng = _fill(_engine("guard"), "long", 29599.75, 29591.50, 29608.00, LIVE_BAR)
    assert eng.trades == []            # still open, resolved by later bars
    assert len(eng.positions) == 1


def test_defer_refuses_every_fill_bar_tp():
    eng = _fill(_engine("defer"), "long", 29599.75, 29591.50, 29608.00, LIVE_BAR)
    assert eng.trades == []
    assert len(eng.positions) == 1


# --------------------------------------------- guard ALLOWS the defensible case
def test_guard_credits_a_long_that_opened_at_or_below_its_entry():
    """Opened below the entry => filled at the open => the high is post-fill."""
    bar = Bar(T0, o=29598.00, h=29609.50, l=29597.00, c=29608.00)
    eng = _fill(_engine("guard"), "long", 29599.75, 29591.50, 29608.00, bar)
    assert len(eng.trades) == 1
    assert eng.trades[0]["exit_kind"] == "TP"


def test_guard_credits_a_short_that_opened_at_or_above_its_entry():
    bar = Bar(T0, o=29610.00, h=29611.00, l=29590.00, c=29592.00)
    eng = _fill(_engine("guard"), "short", 29605.00, 29613.00, 29597.00, bar)
    assert len(eng.trades) == 1
    assert eng.trades[0]["exit_kind"] == "TP"


def test_guard_refuses_a_short_that_opened_below_its_entry():
    """Had to rise to the entry first, so the low may predate the fill."""
    bar = Bar(T0, o=29600.00, h=29607.00, l=29590.00, c=29593.00)
    eng = _fill(_engine("guard"), "short", 29605.00, 29613.00, 29597.00, bar)
    assert eng.trades == []


# ------------------------------------------------------- SL is never suppressed
@pytest.mark.parametrize("mode", ["allow", "guard", "defer"])
def test_fill_bar_sl_always_fires_in_every_mode(mode):
    """Suppressing the SL would make the model more optimistic — never do it."""
    bar = Bar(T0, o=29604.75, h=29606.00, l=29585.00, c=29588.00)
    eng = _fill(_engine(mode), "long", 29599.75, 29591.50, 29608.00, bar)
    assert len(eng.trades) == 1
    assert eng.trades[0]["exit_kind"] == "SL"
    assert eng.realized_r == pytest.approx(-1.0)


@pytest.mark.parametrize("mode", ["allow", "guard", "defer"])
def test_sl_wins_when_the_bar_spans_both_levels(mode):
    """SL is checked before TP; the guard must not flip that precedence."""
    bar = Bar(T0, o=29604.75, h=29609.50, l=29585.00, c=29600.00)
    eng = _fill(_engine(mode), "long", 29599.75, 29591.50, 29608.00, bar)
    assert eng.trades[0]["exit_kind"] == "SL"


# ------------------------------------------------ later bars are NOT affected
def test_guard_only_touches_the_fill_bar_not_later_ones():
    """A deferred position must still take its TP on a SUBSEQUENT bar, where the
    whole bar is unambiguously post-fill."""
    eng = _engine("guard")
    eng.last_bar = LIVE_BAR
    _fill(eng, "long", 29599.75, 29591.50, 29608.00, LIVE_BAR)
    assert eng.trades == []                      # deferred on the fill bar
    nxt = Bar(T0 + timedelta(minutes=1), o=29596.25, h=29610.00,
              l=29596.00, c=29609.00)
    eng.on_bar(nxt)
    assert len(eng.trades) == 1
    assert eng.trades[0]["exit_kind"] == "TP"
    assert eng.trades[0]["bars_held"] == 2       # fill bar + this one


def test_default_is_allow_so_existing_results_are_unchanged():
    eng = PaperSimEngine(in_session=lambda dt: True)
    assert eng.same_bar_tp == "allow"


# ------------------------------------------------- "frac": a deterministic share of the ambiguous TPs
def test_frac_credits_exactly_the_configured_share_of_ambiguous_tps():
    for frac, expect in ((0.0, 0), (0.2, 2), (0.5, 5), (1.0, 10)):
        eng = _engine("frac", same_bar_tp_frac=frac)
        wins = 0
        for i in range(10):
            bar = Bar(T0 + timedelta(minutes=i), o=29604.75, h=29609.50, l=29592.75, c=29596.25)
            _fill(eng, "long", 29599.75, 29591.50, 29608.00, bar)
            if eng.trades and eng.trades[-1]["outcome"] == "win" and eng.trades[-1]["exit_dt"] == bar.dt:
                wins += 1
            eng.positions.clear()
        assert wins == expect, (frac, wins)
        assert eng._ambiguous_tp_cases == 10 and eng._ambiguous_tp_credited == expect


def test_frac_still_credits_a_bar_that_opened_through_the_entry_and_never_skips_the_sl():
    eng = _engine("frac", same_bar_tp_frac=0.0)
    bar = Bar(T0, o=29599.00, h=29609.50, l=29598.00, c=29605.00)      # opened below a long entry
    _fill(eng, "long", 29599.75, 29591.50, 29608.00, bar)
    assert eng.trades[-1]["outcome"] == "win"                          # unambiguous -> credited
    eng2 = _engine("frac", same_bar_tp_frac=1.0)
    _fill(eng2, "long", 29599.75, 29591.50, 29608.00, Bar(T0, o=29604.75, h=29609.50, l=29590.00, c=29596.25))
    assert eng2.trades[-1]["outcome"] == "loss"                        # SL in range -> SL first, every mode
