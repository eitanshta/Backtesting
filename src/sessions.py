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
]
COARSE = {"us_close": "ASIA", "asia": "ASIA", "asia_pm": "ASIA",
          "london": "LONDON", "london_pm": "LONDON"}
FINE_ORDER = [n for n, _, _ in FINE] + ["outside"]
COARSE_ORDER = ["ASIA", "LONDON", "outside"]


def session_of(dt) -> str:
    """Fine-grained session name for a datetime on the ET bar clock.
    Returns "outside" for 09:30-16:00 ET (the strategy does not trade then)."""
    m = dt.hour * 60 + dt.minute
    for name, lo, hi in FINE:
        if lo <= m < hi:
            return name
    return "outside"


def coarse_of(dt) -> str:
    """ASIA (16:00-02:00 ET) / LONDON (02:00-09:30 ET) / outside."""
    return COARSE.get(session_of(dt), "outside")
