"""Volume profile levels from 1-minute bars (T47) — research tool, not used by the engine.

Builds the profiles the T47 source (the Volume Profile playlist, research/T47_volume_profile/)
trades from, with his time windows (ET, the bar clock):

  prev_rth        09:30-15:59 of the most recent completed cash session; valid to the next 16:00
  prev_overnight  18:00 -> 09:29 of the most recent completed Globex night
  prev_week       Sunday 18:00 -> Friday 16:59 of the most recent completed week
  dev             developing profile from 18:00 (the overnight trader's), up to the asked bar
  dev4            developing profile from 16:00 (his "CVP" variant that keeps the post-close volume)
  dev_rth         developing profile from 09:30 (a New York trader's)

Each profile gives POC (most-traded price = "fair value"), VAH / VAL (edges of the 70 % value
area = "premium" / "discount"), high-volume nodes with their hard edges, low-volume nodes and a
shape label. `vwap_bands` gives the session VWAP and its standard-deviation bands.

Approximation (the one that matters): a 1m bar says how much traded, not at which prices. Each
bar's volume is spread evenly over the ticks from its low to its high (`alloc="uniform"`, what
TradingView does when it has no finer data). `alloc="close"` / `"hlc3"` put it all on one price;
comparing them shows how much a level depends on the assumption (sample_levels.py does this).
Tick data would make it exact; we have none on disk (the bought months are lost).

Causality: `levels_at(bars, ts)` uses only bars at or before `ts` (bar timestamps are the bar's
OPEN minute, so the bar stamped `ts` is included = state at that bar's close). Completed profiles
are used only after their last bar.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks

TICK = 0.25          # NQ / ES tick
VA_PCT = 0.70        # value-area share; the source's TradingView setting


# ---------------------------------------------------------------------------------------------
# Histogram + value area
# ---------------------------------------------------------------------------------------------

def histogram(high, low, close, volume, tick: float = TICK, alloc: str = "uniform",
              row_pts: float | None = None):
    """Volume at each price row. Returns (prices, vols), prices ascending; one row per tick, or
    per `row_pts` points when given (TradingView's 'row size')."""
    high = np.asarray(high, float); low = np.asarray(low, float)
    close = np.asarray(close, float); volume = np.asarray(volume, float)
    if len(high) == 0:
        return np.array([]), np.array([])
    lo_i = np.rint(low / tick).astype(np.int64)
    hi_i = np.rint(high / tick).astype(np.int64)
    base = lo_i.min()
    n = hi_i.max() - base + 1
    if alloc == "uniform":
        width = hi_i - lo_i + 1
        per = volume / width
        diff = np.zeros(n + 1)
        np.add.at(diff, lo_i - base, per)
        np.add.at(diff, hi_i - base + 1, -per)
        vols = np.cumsum(diff)[:n]
    elif alloc in ("close", "hlc3"):
        px = close if alloc == "close" else (high + low + close) / 3.0
        idx = np.clip(np.rint(px / tick).astype(np.int64) - base, 0, n - 1)
        vols = np.zeros(n)
        np.add.at(vols, idx, volume)
    else:
        raise ValueError(f"alloc {alloc!r}")
    prices = (base + np.arange(n)) * tick
    vols = np.maximum(vols, 0.0)
    k = int(round(row_pts / tick)) if row_pts else 1
    if k > 1:                                   # group ticks into rows of row_pts (row price = row low)
        pad = (-n) % k
        vols = np.concatenate([vols, np.zeros(pad)]).reshape(-1, k).sum(axis=1)
        prices = prices[0] + np.arange(len(vols)) * k * tick
    return prices, vols


def value_area(vols, pct: float = VA_PCT, method: str = "tv"):
    """(poc_i, val_i, vah_i) indices into the histogram.

    POC = the row with the most volume; ties go to the row nearest the middle of the range.
    Value area grows from the POC until it holds `pct` of the volume:
      "tv"   one row at a time, adding the larger neighbour (TradingView-style)
      "cbot" two rows at a time, comparing the pair above vs the pair below (the CBOT rule)
    """
    v = np.asarray(vols, float)
    n = len(v)
    # T47 §7b: cumsum-built histograms carry ~1e-13 float noise, so exact ties (equal rows, equal
    # neighbour sums) must be compared with a tolerance or the tie rules pick a side at random.
    eps = 1e-9 * float(v.max()) if n else 0.0
    top = np.flatnonzero(v >= v.max() - eps)
    poc = int(top[np.argmin(np.abs(top - (n - 1) / 2.0))])
    target = pct * v.sum()
    lo = hi = poc
    acc = v[poc]
    step = 1 if method == "tv" else 2
    while acc < target - eps and (lo > 0 or hi < n - 1):
        up = v[hi + 1: hi + 1 + step].sum() if hi < n - 1 else -1.0
        dn = v[max(lo - step, 0): lo].sum() if lo > 0 else -1.0
        if up > dn + eps:
            hi = min(hi + step, n - 1); acc += up
        elif dn > up + eps:
            lo = max(lo - step, 0); acc += dn
        else:                                   # tie (incl. empty rows): grow both sides
            if hi < n - 1: hi = min(hi + step, n - 1); acc += up
            if lo > 0: lo = max(lo - step, 0); acc += dn
    return poc, lo, hi


# ---------------------------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------------------------

@dataclass
class Node:
    price: float          # peak price
    lower_edge: float     # where volume falls below edge_frac * peak, going down
    upper_edge: float     # same, going up
    strength: float       # peak volume / POC volume


@dataclass
class Profile:
    prices: np.ndarray
    vols: np.ndarray
    start: datetime | None = None
    end: datetime | None = None
    va_pct: float = VA_PCT
    va_method: str = "tv"
    poc: float = field(init=False)
    vah: float = field(init=False)
    val: float = field(init=False)

    def __post_init__(self):
        p, lo, hi = value_area(self.vols, self.va_pct, self.va_method)
        self.poc, self.val, self.vah = (float(self.prices[i]) for i in (p, lo, hi))

    @property
    def high(self) -> float: return float(self.prices[-1])
    @property
    def low(self) -> float: return float(self.prices[0])
    @property
    def total(self) -> float: return float(self.vols.sum())

    def smooth(self, sigma_pts: float = 2.0) -> np.ndarray:
        tick = self.prices[1] - self.prices[0] if len(self.prices) > 1 else TICK
        return gaussian_filter1d(self.vols, max(sigma_pts / tick, 1e-9), mode="constant")

    def hvns(self, sigma_pts: float = 2.0, min_prom: float = 0.15, edge_frac: float = 0.5) -> list[Node]:
        """High-volume nodes: peaks of the smoothed profile whose prominence is >= min_prom x the
        smoothed POC volume. Each node's hard edges are where the smoothed volume first drops
        below edge_frac x the node's peak (the source's 'shelf' / 'edge of the distribution')."""
        s = self.smooth(sigma_pts)
        if s.max() <= 0:
            return []
        peaks, _ = find_peaks(s, prominence=min_prom * s.max())
        out = []
        for i in peaks:
            cut = edge_frac * s[i]
            lo = i
            while lo > 0 and s[lo - 1] >= cut: lo -= 1
            hi = i
            while hi < len(s) - 1 and s[hi + 1] >= cut: hi += 1
            out.append(Node(float(self.prices[i]), float(self.prices[lo]), float(self.prices[hi]),
                            float(s[i] / s.max())))
        return out

    def lvns(self, sigma_pts: float = 2.0, min_prom: float = 0.15) -> list[float]:
        """Low-volume nodes: troughs of the smoothed profile between two HVNs."""
        s = self.smooth(sigma_pts)
        if s.max() <= 0:
            return []
        troughs, _ = find_peaks(-s, prominence=min_prom * s.max())
        return [float(self.prices[i]) for i in troughs]

    def shape(self, mid_band: float = 0.30) -> str:
        """'D' balanced (POC in the middle `mid_band` of the range), 'P' POC in the upper part
        (volume built at the highs), 'b' POC in the lower part. Interpretation, not the source's
        own rule — he reads the shape by eye (videos 12, 29)."""
        rng = self.high - self.low
        if rng <= 0:
            return "D"
        pos = (self.poc - self.low) / rng
        if pos > 0.5 + mid_band / 2: return "P"
        if pos < 0.5 - mid_band / 2: return "b"
        return "D"

    def levels(self) -> dict:
        return {"poc": self.poc, "vah": self.vah, "val": self.val, "high": self.high, "low": self.low}


def build_profile(bars: pd.DataFrame, tick: float = TICK, alloc: str = "uniform",
                  va_pct: float = VA_PCT, va_method: str = "tv", row_pts: float | None = None,
                  shift=0.0) -> Profile | None:
    """Profile of a bar slice (DataFrame with high/low/close/volume, DatetimeIndex). `shift`
    (scalar or per-bar array) moves prices into another contract's space (see roll_offsets)."""
    if len(bars) == 0 or bars["volume"].sum() <= 0:
        return None
    sh = np.asarray(shift, float)
    prices, vols = histogram(bars["high"].values + sh, bars["low"].values + sh,
                             bars["close"].values + sh, bars["volume"].values, tick, alloc, row_pts)
    return Profile(prices, vols, bars.index[0].to_pydatetime(), bars.index[-1].to_pydatetime(),
                   va_pct, va_method)


# ---------------------------------------------------------------------------------------------
# Contract rolls — the stitched NQ series is NOT back-adjusted
# ---------------------------------------------------------------------------------------------

def detect_rolls(bars: pd.DataFrame, min_gap: float = 8.0, ratio: float = 4.0) -> pd.Series:
    """Roll jumps: in each Mar/Jun/Sep/Dec, days 5-22, the largest bar-to-bar gap (open - previous
    close) that is >= min_gap points and >= `ratio` x the larger of the two bars' own ranges (a
    roll jumps between bars; a real move travels inside them). Returns gap (new - old) by bar time."""
    o, c = bars["open"], bars["close"]
    rng = (bars["high"] - bars["low"]).values
    gap = (o - c.shift()).values
    big_rng = np.maximum(rng, np.roll(rng, 1))
    ok = (np.abs(gap) >= min_gap) & (np.abs(gap) >= ratio * big_rng)
    idx = bars.index
    mins = idx.hour * 60 + idx.minute
    off_rth = (mins < 9 * 60 + 30) | (mins >= 16 * 60)     # the vendor rolls in the evening; the
    cand = pd.Series(gap, index=idx)[ok & off_rth            # 2020-03-16 09:30 halt reopen is not one
                                     & idx.month.isin([3, 6, 9, 12]) & (idx.day >= 5) & (idx.day <= 22)]
    if cand.empty:
        return cand
    keep = cand.abs().groupby(cand.index.to_period("M")).idxmax()
    return cand.loc[keep.values].sort_index()


def roll_offsets(bars: pd.DataFrame, rolls: pd.Series) -> np.ndarray:
    """Cumulative roll gap per bar (the sum of every roll at or before the bar). A bar seen from
    time ts is moved into ts's contract by adding cum[ts] - cum[bar]."""
    cum = np.zeros(len(bars))
    if len(rolls):
        pos = bars.index.searchsorted(rolls.index)
        np.add.at(cum, pos, rolls.values)
        cum = np.cumsum(cum)
    return cum


def vwap_bands(bars: pd.DataFrame, k=(1.0, 2.0)) -> dict:
    """Session VWAP on hlc3 with volume-weighted standard-deviation bands at the last bar."""
    if len(bars) == 0 or bars["volume"].sum() <= 0:
        return {}
    px = (bars["high"] + bars["low"] + bars["close"]).values / 3.0
    v = bars["volume"].values.astype(float)
    vw = float((px * v).sum() / v.sum())
    sd = float(np.sqrt((v * (px - vw) ** 2).sum() / v.sum()))
    out = {"vwap": vw, "sd": sd}
    for m in k:
        out[f"up{m:g}"] = vw + m * sd
        out[f"dn{m:g}"] = vw - m * sd
    return out


# ---------------------------------------------------------------------------------------------
# Time windows (ET wall clock, the bar clock)
# ---------------------------------------------------------------------------------------------

RTH_START, RTH_END = time(9, 30), time(16, 0)        # half-open: 09:30 .. 15:59
GLOBEX_START = time(18, 0)
POST_CLOSE = time(16, 0)


def globex_day_start(ts: datetime) -> datetime:
    """18:00 ET that opened the Globex day containing ts (bars 17:00-17:59 belong to the next)."""
    d = ts.date() if ts.time() >= time(17, 0) else ts.date() - timedelta(days=1)
    return datetime.combine(d, GLOBEX_START)


def window(kind: str, ts: datetime, idx: pd.DatetimeIndex) -> tuple[datetime, datetime] | None:
    """[start, end) of the profile `kind` as known at the close of bar ts. None if not available."""
    if kind == "dev":
        return globex_day_start(ts), ts + timedelta(minutes=1)
    if kind == "dev4":
        s = globex_day_start(ts) - timedelta(hours=2)
        return s, ts + timedelta(minutes=1)
    if kind == "dev_rth":
        if not (RTH_START <= ts.time() < RTH_END):
            return None
        return datetime.combine(ts.date(), RTH_START), ts + timedelta(minutes=1)
    if kind == "prev_rth":
        # last 15:59 bar at or before ts -> its day's 09:30-16:00
        d = ts.date() if ts.time() >= RTH_END else ts.date() - timedelta(days=1)
        for _ in range(10):
            s, e = datetime.combine(d, RTH_START), datetime.combine(d, RTH_END)
            i, j = idx.searchsorted(s), idx.searchsorted(e)
            if j - i >= 60:                     # skip weekends / holidays with no real session
                return s, e
            d -= timedelta(days=1)
        return None
    if kind == "prev_overnight":
        d = ts.date() if ts.time() >= time(9, 30) else ts.date() - timedelta(days=1)
        for _ in range(10):
            e = datetime.combine(d, RTH_START)
            s = globex_day_start(e - timedelta(minutes=1))
            i, j = idx.searchsorted(s), idx.searchsorted(e)
            if j - i >= 60 and e <= ts + timedelta(minutes=1):
                return s, e
            d -= timedelta(days=1)
        return None
    if kind == "prev_week":
        # most recent Friday 17:00 at or before ts, back to the Sunday 18:00 before it
        d = ts.date()
        fri = d - timedelta(days=(d.weekday() - 4) % 7)
        e = datetime.combine(fri, time(17, 0))
        if e > ts + timedelta(minutes=1):
            e -= timedelta(days=7)
        s = datetime.combine(e.date() - timedelta(days=5), GLOBEX_START)
        return s, e
    raise ValueError(kind)


KINDS = ("prev_week", "prev_rth", "prev_overnight", "dev", "dev4")


class Levels:
    """Caches completed profiles; `at(ts)` returns every reference level known at bar ts's close."""

    def __init__(self, bars: pd.DataFrame, tick: float = TICK, alloc: str = "uniform",
                 va_pct: float = VA_PCT, va_method: str = "tv", row_pts: float | None = None,
                 rolls: pd.Series | None = None):
        """rolls: roll gaps by bar time (default: detect_rolls(bars)); pass an empty Series for a
        back-adjusted series."""
        self.bars = bars
        self.idx = bars.index
        self.kw = dict(tick=tick, alloc=alloc, va_pct=va_pct, va_method=va_method, row_pts=row_pts)
        self.rolls = detect_rolls(bars) if rolls is None else rolls
        self.cum = roll_offsets(bars, self.rolls)
        self._cache: dict = {}

    def profile(self, kind: str, ts: datetime) -> Profile | None:
        w = window(kind, ts, self.idx)
        if w is None:
            return None
        s, e = w
        i, j = self.idx.searchsorted(s), self.idx.searchsorted(e)
        if j <= i:
            return None
        k = min(self.idx.searchsorted(ts, side="right") - 1, len(self.idx) - 1)
        shift = self.cum[k] - self.cum[i:j]                # into the contract trading at ts
        key = (kind, s, e, self.cum[k])
        if kind.startswith("prev"):
            if key not in self._cache:
                self._cache[key] = build_profile(self.bars.iloc[i:j], shift=shift, **self.kw)
            return self._cache[key]
        return build_profile(self.bars.iloc[i:j], shift=shift, **self.kw)

    def at(self, ts: datetime, kinds=KINDS, with_vwap: bool = True) -> dict:
        out = {}
        for k in kinds:
            p = self.profile(k, ts)
            if p is not None:
                out[k] = p
        if with_vwap:
            s, e = window("dev", ts, self.idx)
            i, j = self.idx.searchsorted(s), self.idx.searchsorted(e)
            sl = self.bars.iloc[i:j]
            if len(sl):
                sh = (self.cum[j - 1] - self.cum[i:j])[:, None]
                sl = sl.copy()
                sl[["high", "low", "close"]] = sl[["high", "low", "close"]].values + sh
            out["vwap"] = vwap_bands(sl)
        return out


def reference_prices(lv: dict, kinds=("prev_week", "prev_rth", "prev_overnight", "dev")) -> list[tuple[str, float]]:
    """Flat list of (name, price) for the value levels the source stacks into confluence."""
    out = []
    for k in kinds:
        p = lv.get(k)
        if p is None:
            continue
        for name in ("vah", "poc", "val"):
            out.append((f"{k}.{name}", getattr(p, name)))
    return out


def confluence(lv: dict, price: float, tol: float, kinds=("prev_week", "prev_rth", "prev_overnight", "dev")) -> list[str]:
    """Names of the value levels within `tol` points of price. The source grades a setup
    C / B / A for 1 / 2 / 3+ of them (video 14) and sizes 25 / 50 / 100 %."""
    return [n for n, px in reference_prices(lv, kinds) if abs(px - price) <= tol]


def load_bars(paths) -> pd.DataFrame:
    """Stitch 1m CSVs (datetime, open, high, low, close, volume) into one ET-indexed frame."""
    if isinstance(paths, (str, bytes)) or hasattr(paths, "__fspath__"):
        paths = [paths]
    frames = [pd.read_csv(p, parse_dates=["datetime"], index_col="datetime") for p in paths]
    df = pd.concat(frames).sort_index()
    return df[~df.index.duplicated(keep="last")]
