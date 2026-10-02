"""Which market is actually trading — session labels on the bar clock (ET).

The deployed window is 16:00 -> 09:30 ET, which spans Asia, London AND the NY
pre-open. Every result before 2026-09-23 pooled them, so a session that works could
be hidden inside two that do not.

Two granularities, both covering the FULL window so every trade lands in exactly one
bucket (a killzone-only split would silently drop the hours in between and the rows
would not add up to the total):

  FINE                          COARSE
  us_close   16:00-20:00        ASIA    16:00-02:00
  asia       20:00-00:00   <-- ICT Asia killzone
  asia_pm    00:00-02:00
  london     02:00-05:00   <-- ICT London killzone      LONDON  02:00-09:30
  london_pm  05:00-09:30        (runs into the NY pre-open)

`asia` and `london` are exactly the killzones the trader's own ICT indicator marks
(Asia 2000-0000, London 0200-0500, New_York clock), so those two rows are directly
comparable to what he sees on the chart.

Bars are exchange-local ET, so these are fixed wall-clock cuts with no DST maths and
they line up with the chart. Note Tokyo and London shift by an hour relative to ET at
the DST boundaries, so a bucket's real-world market drifts slightly across the year.
"""
from __future__ import annotations

# (name, start_minute_of_day, end_minute_of_day) on the ET clock; wraps midnight.
FINE = [
    ("us_close",  16 * 60,  20 * 60),
    ("asia",      20 * 60,  24 * 60),
    ("asia_pm",        0,    2 * 60),
    ("london",     2 * 60,   5 * 60),
    ("london_pm",  5 * 60,   9 * 60 + 30),
    ("new_york",   9 * 60 + 30, 16 * 60),   # the NY cash session (v0.37.0) — the trader does
]                                          # NOT trade it; reported so every run shows all 3
COARSE = {"us_close": "ASIA", "asia": "ASIA", "asia_pm": "ASIA",
          "london": "LONDON", "london_pm": "LONDON", "new_york": "NEWYORK"}
FINE_ORDER = [n for n, _, _ in FINE] + ["outside"]
COARSE_ORDER = ["ASIA", "LONDON", "NEWYORK", "outside"]


def session_of(dt) -> str:
    """Fine-grained session name for a datetime on the ET bar clock.
    09:30-16:00 ET is "new_york" (v0.37.0); "outside" can no longer occur."""
    m = dt.hour * 60 + dt.minute
    for name, lo, hi in FINE:
        if lo <= m < hi:
            return name
    return "outside"


def coarse_of(dt) -> str:
    """ASIA (16:00-02:00 ET) / LONDON (02:00-09:30 ET) / NEWYORK (09:30-16:00 ET)."""
    return COARSE.get(session_of(dt), "outside")


# ---------------------------------------------------------------------------
# THE in-session predicate. ONE implementation (RULE 2) — scripts/backtest_sim.py,
# scripts/backtest_hybrid.py and scripts/replay_session.py all import this instead
# of keeping their own copy, which is how the three drifted apart in the first place.

def _mins(hhmm) -> int:
    h, m = str(hhmm).split(":")
    return int(h) * 60 + int(m)


def _inside(m: int, lo: int, hi: int) -> bool:
    return (lo <= m < hi) if lo <= hi else (m >= lo or m < hi)


def window_pred(cfg):
    """Build `in_session(dt_et) -> bool` from a config's `session` block.

    mode "always"   every bar.
    mode "window"   ONE start_et -> end_et block; may wrap midnight.
    mode "windows"  SEVERAL DISJOINT blocks (trader, 2026-09-23: "when UK trading
                    hours are over there is a gap until Asia begins, we do not trade
                    those hours"). Each entry is {start_et, end_et} or
                    ["HH:MM", "HH:MM"], and each may wrap midnight. End is EXCLUSIVE,
                    so ["20:00", "00:00"] is 20:00 up to but not including midnight.

    CAUTION with several windows: the engine FLATTENS an open position at the next
    bar's open once it leaves the session, so a trade still running when a window
    closes is marked to market there instead of reaching its stop or target. Count
    the "session_end" exits before reading such a run.
    """
    s = cfg["session"]
    mode = s.get("mode", "window")
    if mode == "always":
        return lambda dt: True
    if mode == "windows":
        wins = [((_mins(w["start_et"]), _mins(w["end_et"])) if isinstance(w, dict)
                 else (_mins(w[0]), _mins(w[1]))) for w in s["windows"]]
        return lambda dt: any(_inside(dt.hour * 60 + dt.minute, lo, hi) for lo, hi in wins)
    lo, hi = _mins(s["start_et"]), _mins(s["end_et"])
    return lambda dt: _inside(dt.hour * 60 + dt.minute, lo, hi)


def day_pred(cfg):
    """The outer TRADING-DAY envelope (start_et -> end_et), ignoring any `windows`."""
    s = cfg["session"]
    if s.get("mode") == "always":
        return lambda dt: True
    lo, hi = _mins(s["start_et"]), _mins(s["end_et"])
    return lambda dt: _inside(dt.hour * 60 + dt.minute, lo, hi)


def flatten_pred(cfg):
    """When an OPEN POSITION is force-flattened — distinct from when it may be OPENED.

    session.flatten "window" (DEFAULT, the engine's historical behaviour): flattened at
        the close of the trading window, so a disjoint window marks a live trade to
        market at its boundary instead of letting it reach stop or target.
    "day" (trader, 2026-09-23): not flattened until the trading DAY ends, so a position
        opened inside a window runs through the dead hours between markets to its stop
        or target. Entries are still confined to the windows either way.
    """
    if str(cfg["session"].get("flatten", "window")) == "day":
        return day_pred(cfg)
    return window_pred(cfg)
