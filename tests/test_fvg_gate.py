"""Fair-value-gap tracking + setup gate (trader's indicator, 2026-09-02).
A gap is the zone between the wicks of candles 1 and 3 when they share no price,
regardless of the direction it formed in; a setup qualifies when it CLOSES inside
the LAST unbroken gap without closing through its far side."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.state_machine import SweepStateMachine   # noqa: E402


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float


T0 = datetime(2026, 9, 1, 20, 0)


def bars_from(rows):
    """rows = (o, h, l, c)."""
    return [Bar(T0 + timedelta(minutes=i), *r) for i, r in enumerate(rows)]


def run(sm, bars):
    evs = []
    for b in bars:
        evs += sm.on_bar(b, in_session=True)
    return evs


# Trader's example: candle 1 low 10 / high 15, candle 3 high 9 -> gap [9, 10].
# (candle 2 is shaped so that neither it nor candle 3 is itself a sweep: the FVG
# definition only involves candles 1 and 3.)
DOWN_GAP = [(12, 15, 10, 14), (11, 11.5, 7.5, 10.5), (9, 9, 7, 8)]
QUIET = (8, 8.5, 7.6, 8.2)


def test_traders_example_forms_the_gap_9_to_10():
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(DOWN_GAP))
    g = sm.last_fvg
    assert (g["lo"], g["hi"], g["kind"], g["broken"]) == (9, 10, "down", False)


def test_short_setup_closing_inside_the_gap_is_flagged_with_features():
    rows = DOWN_GAP + [QUIET,
                       (8.2, 9.8, 8.0, 9.5)]          # SHORT sweep: close 9.5 > prev high 8.5, inside [9,10]
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(rows))
    st = sm.state[1]
    assert st["side"] == "short" and st["fvg_in"] is True and st["fvg_kind"] == "down"
    assert st["fvg_size"] == 1.0 and st["fvg_eaten"] == 0.5 and st["fvg_wick_broke"] is False
    assert st["fvg_age_min"] == 2.0


def test_wick_break_vs_close_through():
    rows = DOWN_GAP + [QUIET, (8.2, 10.4, 8.0, 9.9)]   # close inside, wick above 10
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(rows))
    st = sm.state[1]
    assert st["fvg_in"] is True and st["fvg_wick_broke"] is True
    assert sm.last_fvg["broken"] is False          # a wick does not break the gap
    rows2 = DOWN_GAP + [QUIET, (8.2, 10.6, 8.0, 10.5)]  # CLOSE through the top
    sm2 = SweepStateMachine(tick=0.25)
    run(sm2, bars_from(rows2))
    assert sm2.state[1]["fvg_in"] is False          # judged against the gap: not inside
    assert sm2.last_fvg["broken"] is True           # and it is broken from now on


def test_broken_gap_no_longer_qualifies_and_gate_declines():
    rows = DOWN_GAP + [(8, 10.6, 7.6, 10.5),        # closes above -> gap broken
                       (10.5, 10.7, 9.0, 9.2)]
    sm = SweepStateMachine(tick=0.25, fvg_filter=True)
    run(sm, bars_from(rows))
    quiet = Bar(T0 + timedelta(minutes=5), 9.2, 9.4, 9.0, 9.3)
    sm.on_bar(quiet, in_session=True)
    sweep = Bar(T0 + timedelta(minutes=6), 9.3, 9.95, 9.2, 9.9)    # close 9.9 > 9.4 -> short sweep, inside [9,10]
    evs = sm.on_bar(sweep, in_session=True)
    assert [e["type"] for e in evs] == ["setup_filtered"] and evs[0]["why"] == "not_in_fvg"
    assert sm.state is None


def test_gates_eaten_size_and_wick():
    rows = DOWN_GAP + [QUIET, (8.2, 10.4, 8.0, 9.75)]   # inside, eaten .75, size 1, wick broke
    for kw, why in [({"fvg_max_eaten": 0.5}, "eaten_too_much"),
                    ({"fvg_min_size_pts": 2.0}, "gap_too_small"),
                    ({"fvg_reject_wick_break": True}, "wick_broke")]:
        sm = SweepStateMachine(tick=0.25, **kw)
        evs = run(sm, bars_from(rows))
        f = [e for e in evs if e["type"] == "setup_filtered"]
        assert f and f[-1]["why"] == why and sm.state is None, why
    sm = SweepStateMachine(tick=0.25, fvg_filter=True)
    run(sm, bars_from(rows))
    assert sm.state is not None and sm.state[0] == "SETUP"


# up move: c1 high 10, c3 low 11 -> gap [10, 11] ("up"); again no candle is a sweep by itself
UP_GAP = [(8, 10, 7, 9.5), (9.8, 12.5, 9.6, 9.9), (11.5, 13, 11, 12)]


def test_direction_agnostic_long_setup_inside_an_up_gap():
    # up move: c1 high 10, c3 low 11 -> gap [10, 11] ("up" kind); a LONG sweep closing inside qualifies
    rows = UP_GAP + [(12, 13.2, 11.8, 12.6),
                     (12.6, 12.7, 10.2, 10.4)]   # LONG sweep: close 10.4 < prev low 11.8, inside [10, 11]
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(rows))
    st = sm.state[1]
    assert st["side"] == "long" and st["fvg_in"] is True and st["fvg_kind"] == "up"
    assert st["fvg_size"] == 1.0 and abs(st["fvg_eaten"] - 0.6) < 1e-9 and st["fvg_wick_broke"] is False


def test_direction_agnostic_short_setup_inside_an_up_gap():
    # the SAME up gap [10, 11]; price falls below it, then a short sweep closes back up inside it
    rows = UP_GAP + [(12.5, 12.6, 9.4, 9.6),      # close 9.6 < 10 -> gap BROKEN (closed through to the far side)
                     (9.6, 11.2, 9.3, 9.5),       # (high kept >= 11 so no NEW gap forms against candle 3)
                     (9.5, 9.9, 9.3, 9.6),
                     (9.6, 10.7, 9.5, 10.5)]      # short sweep into the zone — but the gap is dead
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(rows))
    assert sm.state[1]["side"] == "short" and sm.state[1]["fvg_in"] is False
    # without the close-through, the short sweep INTO the up gap qualifies
    rows2 = UP_GAP + [(12, 12.2, 10.6, 10.8),    # dips to the gap, closes inside -> not broken
                      (10.8, 11.3, 10.55, 10.7),  # (highs kept >= 11 so no NEW gap forms against candle 3)
                      (10.7, 10.9, 10.5, 10.6),
                      (10.6, 11.0, 10.45, 10.95)]  # short sweep: close 10.95 > prev high 10.9, inside [10, 11]
    sm2 = SweepStateMachine(tick=0.25)
    run(sm2, bars_from(rows2))
    st = sm2.state[1]
    assert st["side"] == "short" and st["fvg_in"] is True and st["fvg_kind"] == "up"
    assert abs(st["fvg_eaten"] - 0.95) < 1e-9


def test_or_mode_passes_when_either_gate_passes():
    # DOWN_GAP + quiet + short sweep INSIDE the gap, but with ZERO qualifying swing highs
    rows = DOWN_GAP + [QUIET, (8.2, 9.8, 8.0, 9.5)]
    sm_and = SweepStateMachine(tick=0.25, fvg_filter=True, swing_count_window_min=10, swing_count_min=3)
    run(sm_and, bars_from(rows))
    assert sm_and.state is None                        # AND: fails the swing gate
    sm_or = SweepStateMachine(tick=0.25, fvg_filter=True, swing_count_window_min=10, swing_count_min=3,
                              setup_gate_mode="or")
    run(sm_or, bars_from(rows))
    assert sm_or.state is not None and sm_or.state[1]["fvg_in"] is True   # OR: FVG alone suffices
    # OR with NEITHER passing: close outside the gap and no swings -> filtered
    rows2 = DOWN_GAP + [QUIET, (8.2, 10.6, 8.0, 10.5)]
    sm_or2 = SweepStateMachine(tick=0.25, fvg_filter=True, swing_count_window_min=10, swing_count_min=3,
                               setup_gate_mode="or")
    evs = run(sm_or2, bars_from(rows2))
    f = [e for e in evs if e["type"] == "setup_filtered"]
    assert sm_or2.state is None and f and f[-1]["gate"] == "swing_or_fvg"


def test_attempts_count_wicks_into_the_zone_but_not_closes_through():
    # gap [9, 10]; then two candles poke into the zone without closing above 10, one stays away
    rows = DOWN_GAP + [(8, 9.4, 7.8, 8.3),        # wick into zone -> attempt 1
                       (8.3, 8.6, 7.9, 8.2),      # stays below -> no attempt
                       (8.2, 9.9, 8.0, 8.4),      # wick into zone -> attempt 2
                       (8.4, 9.8, 8.1, 9.6)]      # short sweep (close 9.6 > prev high 9.9? no) -> make it a sweep below
    sm = SweepStateMachine(tick=0.25)
    run(sm, bars_from(rows[:-1]))
    assert sm.last_fvg["attempts"] == 2 and sm.last_fvg["broken"] is False
    # a setup candle now sees 2 prior attempts (its own touch is not counted for itself)
    sweep = Bar(T0 + timedelta(minutes=6), 8.4, 9.95, 8.1, 9.92)   # close 9.92 > prev high 9.9
    sm.on_bar(sweep, in_session=True)
    st = sm.state[1]
    assert st["side"] == "short" and st["fvg_in"] is True and st["fvg_attempts"] == 2
    assert sm.last_fvg["attempts"] == 3          # and it is counted for whoever comes next


def test_attempt_gates():
    rows = DOWN_GAP + [(8, 9.4, 7.8, 8.3), (8.3, 8.6, 7.9, 8.2), (8.2, 9.9, 8.0, 8.4)]
    sweep = Bar(T0 + timedelta(minutes=6), 8.4, 9.95, 8.1, 9.92)
    for kw, why, blocked in [({"fvg_min_attempts": 3}, "too_few_attempts", True),
                             ({"fvg_max_attempts": 1}, "too_many_attempts", True),
                             ({"fvg_max_attempts": -1}, "too_many_attempts", True),
                             ({"fvg_min_attempts": 2}, None, False),
                             ({"fvg_max_attempts": 2}, None, False)]:
        sm = SweepStateMachine(tick=0.25, **kw)
        evs = run(sm, bars_from(rows)) + sm.on_bar(sweep, in_session=True)
        f = [e for e in evs if e["type"] == "setup_filtered"]
        if blocked:
            assert f and f[-1]["why"] == why and sm.state is None, kw
        else:
            assert sm.state is not None and sm.state[0] == "SETUP", kw
