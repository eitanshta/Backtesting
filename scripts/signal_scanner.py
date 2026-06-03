"""Standalone MTLS signal scanner — decoupled from the single-position state machine.

Purpose: measure DETECTION COVERAGE. For every bar, detect sweep setups and their
breakouts, emitting EVERY signal (overlapping ones included) — because the user
trades discretionarily and takes overlapping setups a single-position bot cannot.

Reuses the pure logic from src.logic (detect_setup, is_breakout, invalidation).

Direction modes:
  - "momentum"  (user's confirmed strategy): down-sweep (close<minLow) -> SHORT;
                up-sweep (close>maxHigh) -> LONG. Trigger = the swept extreme.
  - "reversion" (original spec): down-sweep -> LONG; up-sweep -> SHORT.

A "signal" lifecycle:
  setup (sweep candle) -> breakout (price pushes through trigger per breakout_source)
  -> fill (price retests the trigger level).
We record all of setup/breakout/fill so the matcher can test the user's entry
price against multiple candidate levels.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.logic import Candle, detect_setup, is_breakout, is_invalidated_by_age, \
    is_invalidated_by_close_penetration


@dataclass
class Bar:
    dt: datetime
    o: float
    h: float
    l: float
    c: float
    v: float


@dataclass
class Signal:
    side: str                  # momentum side actually traded
    setup_dt: datetime
    setup_o: float
    setup_h: float
    setup_l: float
    setup_c: float
    trigger: float             # the swept extreme (momentum entry reference)
    breakout_dt: datetime | None
    breakout_price: float | None
    fill_dt: datetime | None
    fill_price: float | None
    bars_setup_to_breakout: int | None


def load_bars(path: str) -> list[Bar]:
    bars = []
    with open(path) as f:
        for row in csv.DictReader(f):
            bars.append(Bar(
                dt=datetime.fromisoformat(row["datetime"]),
                o=float(row["open"]), h=float(row["high"]),
                l=float(row["low"]), c=float(row["close"]),
                v=float(row["volume"]),
            ))
    return bars


def _momentum_transform(detect_side: str, candle: Candle) -> tuple[str, float]:
    """Map the reversion-labeled detect_setup output to the momentum trade.

    detect_setup returns 'long' for a DOWN-sweep (close<minLow) and 'short' for an
    UP-sweep (close>maxHigh). Momentum flips the side and uses the swept extreme:
      down-sweep -> SHORT, trigger = candle.low (continuation-down breakout level)
      up-sweep   -> LONG,  trigger = candle.high (continuation-up breakout level)
    """
    if detect_side == "long":        # down-sweep
        return "short", candle.low
    return "long", candle.high       # up-sweep


def scan(
    bars: list[Bar],
    *,
    n: int = 1,
    breakout_source: str = "CLOSE",   # trader-confirmed: breakout on CLOSE only
    max_age_bars: int = 10,
    close_penetration: bool = True,
    direction: str = "reversion",     # trader-confirmed: down-sweep -> LONG, never opposite
    fill_window_bars: int = 20,
    session_reset_hour: int | None = None,   # e.g. 18 to reset at 18:00 ET (futures open)
) -> list[Signal]:
    """Walk bars, emit every setup that reaches breakout. Overlap allowed:
    at most one active LONG-setup and one active SHORT-setup pending at a time
    (same-direction re-sweep replaces; this mirrors the spec's trailing rule
    without the single-position execution constraint)."""
    signals: list[Signal] = []
    # active setups keyed by momentum side
    active: dict[str, dict] = {}
    # signals awaiting fill (post-breakout), need to watch for retest
    awaiting_fill: list[dict] = []
    prev_day = None

    for i, bar in enumerate(bars):
        cur = Candle(bar.o, bar.h, bar.l, bar.c)

        # Optional session reset
        if session_reset_hour is not None:
            day_key = (bar.dt.date(), bar.dt.hour >= session_reset_hour)
            if prev_day is not None and day_key != prev_day:
                pass  # we don't hard-reset lookback for futures; placeholder hook
            prev_day = day_key

        # --- 1. check fills for awaiting-fill signals ---
        still_waiting = []
        for w in awaiting_fill:
            sig = w["sig"]
            age = i - w["breakout_idx"]
            filled = False
            if sig.side == "short":
                # broke below trigger; fill on retest UP to trigger
                if bar.h >= sig.trigger:
                    sig.fill_dt, sig.fill_price = bar.dt, sig.trigger
                    filled = True
            else:  # long
                if bar.l <= sig.trigger:
                    sig.fill_dt, sig.fill_price = bar.dt, sig.trigger
                    filled = True
            if not filled and age < fill_window_bars:
                still_waiting.append(w)
        awaiting_fill = still_waiting

        # --- 2. check breakouts for active setups ---
        for side in ("long", "short"):
            st = active.get(side)
            if st is None:
                continue
            st["age"] += 1
            # breakout?
            if is_breakout(side, cur, st["trigger"], breakout_source):
                bp = bar.c if (
                    (side == "long" and bar.c > st["trigger"]) or
                    (side == "short" and bar.c < st["trigger"])
                ) else bar.o
                sig = Signal(
                    side=side, setup_dt=st["setup_dt"],
                    setup_o=st["o"], setup_h=st["h"], setup_l=st["l"], setup_c=st["c"],
                    trigger=st["trigger"],
                    breakout_dt=bar.dt, breakout_price=bp,
                    fill_dt=None, fill_price=None,
                    bars_setup_to_breakout=st["age"],
                )
                signals.append(sig)
                awaiting_fill.append({"sig": sig, "breakout_idx": i})
                active[side] = None
                continue
            # invalidation
            setup_candle = Candle(st["o"], st["h"], st["l"], st["c"])
            # close-penetration uses the ORIGINAL reversion semantics on the sweep
            # candle: a momentum-short setup came from a down-sweep (detect 'long'),
            # invalidate if close re-penetrates back above? We mirror spec on the
            # reversion side that generated it.
            dead = False
            if is_invalidated_by_age(st["age"], max_age_bars):
                dead = True
            elif close_penetration and is_invalidated_by_close_penetration(
                st["detect_side"], setup_candle, cur
            ):
                dead = True
            if dead:
                active[side] = None

        # clean None entries
        active = {k: v for k, v in active.items() if v is not None}

        # --- 3. detect new sweep on this bar (needs >= n prior bars) ---
        if i >= n:
            lookback = [Candle(b.o, b.h, b.l, b.c) for b in bars[i - n:i]]
            detect_side, _trigger = detect_setup(cur, lookback)
            if detect_side is not None:
                if direction == "momentum":
                    mside, mtrigger = _momentum_transform(detect_side, cur)
                else:
                    mside, mtrigger = detect_side, _trigger
                active[mside] = {
                    "detect_side": detect_side,
                    "setup_dt": bar.dt, "o": bar.o, "h": bar.h, "l": bar.l, "c": bar.c,
                    "trigger": mtrigger, "age": 0,
                }

    return signals


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--breakout", default="BOTH")
    ap.add_argument("--max-age", type=int, default=10)
    ap.add_argument("--no-close-pen", action="store_true")
    ap.add_argument("--direction", default="momentum", choices=["momentum", "reversion"])
    ap.add_argument("--out", default=None, help="write signals JSON")
    args = ap.parse_args()

    bars = load_bars(args.data)
    sigs = scan(bars, n=args.n, breakout_source=args.breakout, max_age_bars=args.max_age,
                close_penetration=not args.no_close_pen, direction=args.direction)
    print(f"{len(bars)} bars -> {len(sigs)} signals "
          f"(n={args.n}, breakout={args.breakout}, max_age={args.max_age}, "
          f"close_pen={not args.no_close_pen}, dir={args.direction})")
    longs = sum(1 for s in sigs if s.side == "long")
    print(f"  {longs} long, {len(sigs)-longs} short | "
          f"{sum(1 for s in sigs if s.fill_dt)} reached fill")
    if args.out:
        with open(args.out, "w") as f:
            json.dump([{**asdict(s),
                        "setup_dt": s.setup_dt.isoformat(),
                        "breakout_dt": s.breakout_dt.isoformat() if s.breakout_dt else None,
                        "fill_dt": s.fill_dt.isoformat() if s.fill_dt else None}
                       for s in sigs], f, indent=2)
        print(f"  wrote {args.out}")


if __name__ == "__main__":
    main()
