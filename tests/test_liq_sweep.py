"""Liquidity-sweep indicator (trader, 2026-09-02): HTF swing high = liquidity price;
a 1m candle reaching it but closing below = sweep; a close above = break -> replace
with the closest swing high above price."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.liquidity import LiquiditySweeps           # noqa: E402
from src.state_machine import SweepStateMachine     # noqa: E402


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float


T0 = datetime(2026, 9, 1, 20, 0)


def bars_from(rows, start=T0):
    return [Bar(start + timedelta(minutes=i), *r) for i, r in enumerate(rows)]


def feed(tr, bars):
    for b in bars:
        tr.note(b)


# tf_min=1 makes every 1m bar a "timeframe bar", so pivots confirm one bar later.
def test_swing_high_becomes_liquidity_then_sweep_then_break_and_replace():
    tr = LiquiditySweeps(tf_min=1, pivot_k=1)
    rows = [(10, 11, 9, 10.5), (10.5, 13, 10, 12), (12, 12.5, 11, 11.5),   # b1 high 13 = swing high (confirmed at b2 close)
            (11.5, 12, 10.5, 11)]
    feed(tr, bars_from(rows))
    assert tr.liq_hi == 13
    sweep = Bar(T0 + timedelta(minutes=4), 11, 13.2, 10.8, 12.5)              # wick above 13, close below -> sweep
    tr.note(sweep)
    assert tr.hist[sweep.dt][2] is True and tr.last_sweep_hi == sweep.dt and tr.liq_hi == 13
    brk = Bar(T0 + timedelta(minutes=5), 12.5, 13.6, 12.4, 13.5)               # close above 13 -> break
    tr.note(brk)
    assert tr.hist[brk.dt][2] is False
    assert tr.liq_hi is None                                                   # no higher swing high known yet
    # a later, higher swing high above price becomes the new liquidity
    more = [(13.5, 16, 13.4, 15.5), (15.5, 15.8, 14, 14.5), (14.5, 14.8, 13.8, 14.2)]
    feed(tr, bars_from(more, start=T0 + timedelta(minutes=6)))
    assert tr.liq_hi == 16


def test_break_replaces_with_the_closest_swing_high_above_price():
    tr = LiquiditySweeps(tf_min=1, pivot_k=1)
    # two confirmed swing highs: 20 (older) and 15 (newer, the active liquidity), price ~12
    rows = [(12, 13, 11, 12.5), (12.5, 20, 12, 18), (18, 18.5, 14, 14.5),    # swing high 20 at b1
            (14.5, 15, 13, 14), (14, 15.5, 13.5, 14.2), (14.2, 14.4, 12, 12.5),  # swing high 15.5 at b4
            (12.5, 12.8, 11.5, 12)]
    feed(tr, bars_from(rows))
    assert tr.liq_hi == 15.5
    brk = Bar(T0 + timedelta(minutes=7), 12, 16.5, 11.9, 16.2)                 # closes above 15.5
    tr.note(brk)
    assert tr.liq_hi == 20                                                     # closest swing high above 16.2


def test_five_minute_aggregation_confirms_pivot_after_next_tf_bar_closes():
    tr = LiquiditySweeps(tf_min=5, pivot_k=1)
    # 15 one-minute bars = three 5m bars with highs 11, 14, 12 -> middle is the swing high (14)
    rows = [(10, 11, 9, 10)] * 5 + [(10, 14, 9.5, 12)] + [(12, 13, 11, 12)] * 4 + [(12, 12, 10, 11)] * 5
    bars = bars_from(rows)
    feed(tr, bars[:14])
    assert tr.liq_hi is None                     # third 5m bar not complete yet
    tr.note(bars[14])
    assert tr.liq_hi is None                     # completes only when the NEXT 5m bar opens
    tr.note(Bar(T0 + timedelta(minutes=15), 11, 11.5, 10.5, 11))
    assert tr.liq_hi == 14


def test_machine_gate_requires_a_sweep_on_the_setup_candle_or_within_lookback():
    # 1m timeframe for simplicity; swing high 13 confirmed, then a short sweep candle that also sweeps liquidity
    rows = [(10, 11, 9, 10.5), (10.5, 13, 10, 12), (12, 12.5, 11, 11.5), (11.5, 12, 10.5, 11)]
    sweep_setup = (11, 13.2, 10.8, 12.5)        # close 12.5 > prev high 12 -> SHORT setup; high 13.2 >= 13, close < 13 -> liquidity sweep
    sm = SweepStateMachine(tick=0.25, liq_sweep_tf_min=1, liq_sweep_filter=True)
    for b in bars_from(rows + [sweep_setup]):
        sm.on_bar(b, in_session=True)
    assert sm.state is not None and sm.state[1]["side"] == "short"
    assert sm.state[1]["liq_swept"] is True and sm.state[1]["liq_level"] == 13 and sm.state[1]["liq_sweep_age"] == 0
    # a short setup that does NOT reach the liquidity price is filtered
    sm2 = SweepStateMachine(tick=0.25, liq_sweep_tf_min=1, liq_sweep_filter=True)
    evs = []
    for b in bars_from(rows + [(11, 12.6, 10.8, 12.4)]):     # close 12.4 > prev high 12, high 12.6 < 13
        evs += sm2.on_bar(b, in_session=True)
    assert sm2.state is None and evs[-1]["type"] == "setup_filtered" and evs[-1]["why"] == "no_liquidity_sweep"
    # lookback: the sweep happened 1 candle earlier, setup candle itself did not reach the level
    sm3 = SweepStateMachine(tick=0.25, liq_sweep_tf_min=1, liq_sweep_filter=True, liq_sweep_lookback=3)
    for b in bars_from(rows + [(11, 13.2, 10.8, 11.8), (11.8, 12.9, 11.5, 12.8)]):   # sweep, then short setup (12.8 > 13.2? no)
        sm3.on_bar(b, in_session=True)
    # make the second candle a real sweep-setup: close above the previous high 13.2 is impossible without breaking 13,
    # so use a quiet candle between them instead
    sm4 = SweepStateMachine(tick=0.25, liq_sweep_tf_min=1, liq_sweep_filter=True, liq_sweep_lookback=3)
    seq = rows + [(11, 13.2, 10.8, 11.8),        # liquidity sweep (no setup: 11.8 < 13 prev high... 11.8 > 12? no)
                  (11.8, 12.0, 11.2, 11.6),      # quiet
                  (11.6, 12.4, 11.4, 12.3)]      # SHORT setup: close 12.3 > prev high 12.0; did not reach 13
    for b in bars_from(seq):
        sm4.on_bar(b, in_session=True)
    assert sm4.state is not None and sm4.state[1]["side"] == "short"
    assert sm4.state[1]["liq_swept"] is True and sm4.state[1]["liq_sweep_age"] == 2


def test_off_by_default():
    sm = SweepStateMachine(tick=0.25)
    assert sm.liq is None
