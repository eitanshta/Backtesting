"""T26 screen — the trader's 2026-10-02 chart notes as FEATURES, not gates.

The trader graded six exported trades and named the confluences the bot ignores:
location in a measured range (premium/discount), the 50% level of a big gap
(consequent encroachment), a gap that "is not working", range vs trend, and HTF
"C2" candles. Before any of these becomes an engine option, this script runs ONE
config unchanged, then labels every trade it took with each candidate and reports
the WR / gross R per trade of the ALLOWED vs the FORBIDDEN half — pooled, per
market (RULE 3) and per year.

This is a post-hoc screen: the trade stream is the ungated one, so a gate built
later will also change which later setups get armed (one position at a time,
replace logic). Good enough to kill ideas; a survivor must be re-run in-engine.

Every feature is CAUSAL: it uses only bars that closed at or before the setup
candle, except `gap_intact`, which uses the bars strictly between the setup
candle and the fill candle (all closed before the resting order filled).

Pre-registered definitions (fixed BEFORE the first run, 2026-10-02):
  pd{tf}    dealing range = LiquiditySweeps(tf).liq_hi / liq_lo standing before the
            setup candle (nearest confirmed tf swing high above price / low below;
            it re-brackets on a close through). EQ = midpoint. Allowed: short with
            entry line >= EQ (premium), long with entry line <= EQ (discount).
            No bracket on one side -> "na" (price in expansion).
  pdday     the same, with the trading-day range so far (18:00 ET open -> the bar
            before the setup) as the range.
  ce        the setup candle's wick reached the gating gap's midpoint (short:
            high >= mid; long: low <= mid).
  intact    no candle between setup and fill closed through the gap's far edge.
  c2_{tf}   the forming tf candle that contains the setup candle has swept the
            previous tf candle's extreme in the trade's direction and the setup
            candle closed back inside it (short: htf high > prev high and setup
            close < prev high). Candle Range Theory "C2". 240m aligned to 18:00 ET.
  bos15     trade side agrees with the direction of the last close THROUGH the
            15m bracket (long after a bullish break). A trend gate — expected dead.
Kill rule (pre-registered): a feature survives the screen only if its allowed half
beats its forbidden half by >= 2.0 WR points in >= 70% of years AND is ahead in
both coarse markets. Survivors go in-engine, both halves, vs random skip.

  python scripts/location_features.py --config config/trader_ict_reject_asia.yaml \\
      --start 2016-06-01 --end 2026-07-21 --full-window --output reports/grid_sweep/T26.json
"""
from __future__ import annotations

import argparse
import bisect
import copy
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES, FR   # noqa: E402
from scripts.backtest_sim import run                          # noqa: E402
from scripts.sweep_param import parse_val                     # noqa: E402
from src.liquidity import LiquiditySweeps                     # noqa: E402
from src.sessions import coarse_of                            # noqa: E402
from src.version import code_version                          # noqa: E402

BRACKET_TFS = (15, 60)
C2_TFS = (60, 240)
FEATURES = ["pd15", "pd60", "pdday", "ce", "intact", "c2_60", "c2_240", "bos15"]


def htf_start(dt, tf):
    """Start of the tf-minute candle containing dt; >=60m candles anchor at 18:00 ET."""
    if tf < 60:
        s = dt.replace(second=0, microsecond=0)
        return s - timedelta(minutes=s.minute % tf)
    anchor = dt.replace(hour=18, minute=0, second=0, microsecond=0)
    if anchor > dt:
        anchor -= timedelta(days=1)
    k = int((dt - anchor).total_seconds() // 60) // tf
    return anchor + timedelta(minutes=k * tf)


def day_start(dt):
    a = dt.replace(hour=18, minute=0, second=0, microsecond=0)
    return a if a <= dt else a - timedelta(days=1)


def snapshot_features(bars, need):
    """One causal pass over every bar. Returns {setup_dt: raw state before/at it}."""
    liq = {tf: LiquiditySweeps(tf_min=tf, pivot_k=1, history=8) for tf in BRACKET_TFS}
    brk = {tf: None for tf in BRACKET_TFS}            # direction of the last bracket break
    htf = {tf: {"start": None, "hi": None, "lo": None, "prev": None} for tf in C2_TFS}
    day = {"start": None, "hi": None, "lo": None}
    out = {}
    for b in bars:
        # day range BEFORE this bar
        ds = day_start(b.dt)
        if day["start"] != ds:
            day.update(start=ds, hi=None, lo=None)
        # HTF candles: roll first so the forming candle includes this bar
        for tf, h in htf.items():
            s = htf_start(b.dt, tf)
            if h["start"] != s:
                if h["start"] is not None:
                    h["prev"] = (h["hi"], h["lo"])
                h.update(start=s, hi=b.h, lo=b.l)
            else:
                h["hi"], h["lo"] = max(h["hi"], b.h), min(h["lo"], b.l)
        if b.dt in need:
            out[b.dt] = {
                "bar": (b.o, b.h, b.l, b.c),
                "bracket": {tf: (liq[tf].liq_hi, liq[tf].liq_lo) for tf in BRACKET_TFS},
                "brk": dict(brk),
                "day": (day["hi"], day["lo"]),
                "htf": {tf: (h["hi"], h["lo"], h["prev"]) for tf, h in htf.items()},
            }
        # now fold this bar in
        for tf in BRACKET_TFS:
            L = liq[tf]
            if L.liq_hi is not None and b.c > L.liq_hi:
                brk[tf] = "bull"
            elif L.liq_lo is not None and b.c < L.liq_lo:
                brk[tf] = "bear"
            L.note(b)
        day["hi"] = b.h if day["hi"] is None else max(day["hi"], b.h)
        day["lo"] = b.l if day["lo"] is None else min(day["lo"], b.l)
    return out


def pd_flag(side, px, hi, lo):
    if hi is None or lo is None or hi <= lo:
        return "na"
    eq = (hi + lo) / 2.0
    return "yes" if (px >= eq if side == "short" else px <= eq) else "no"


def label(t, snap, bars, dts):
    side, px = t["side"], t["entry"]
    o, h, l, c = snap["bar"]
    f = {}
    for tf in BRACKET_TFS:
        hi, lo = snap["bracket"][tf]
        f[f"pd{tf}"] = pd_flag(side, px, hi, lo)
        if tf == 15:
            f["range_pos15"] = (None if hi is None or lo is None or hi <= lo
                                else (px - lo) / (hi - lo))
    f["pdday"] = pd_flag(side, px, *snap["day"])
    glo, ghi = t.get("fvg_lo"), t.get("fvg_hi")
    if glo is None or ghi is None:
        f["ce"] = f["intact"] = "na"
    else:
        mid = (glo + ghi) / 2.0
        f["ce"] = "yes" if (h >= mid if side == "short" else l <= mid) else "no"
        i0 = bisect.bisect_right(dts, t["setup_dt"])
        i1 = bisect.bisect_left(dts, t["fill_dt"].replace(second=0, microsecond=0))
        broke = any((bars[i].c > ghi) if side == "short" else (bars[i].c < glo)
                    for i in range(i0, i1))
        f["intact"] = "no" if broke else "yes"
    for tf in C2_TFS:
        fh, fl, prev = snap["htf"][tf]
        if prev is None:
            f[f"c2_{tf}"] = "na"
        elif side == "short":
            f[f"c2_{tf}"] = "yes" if (fh > prev[0] and c < prev[0]) else "no"
        else:
            f[f"c2_{tf}"] = "yes" if (fl < prev[1] and c > prev[1]) else "no"
    d = snap["brk"][15]
    f["bos15"] = "na" if d is None else ("yes" if (d == "bull") == (side == "long") else "no")
    return f


def wr(ts):
    w = sum(1 for t in ts if t["outcome"] == "win")
    l = sum(1 for t in ts if t["outcome"] == "loss")
    return 100.0 * w / (w + l) if (w + l) else float("nan")


def net_r(t):
    """Per-trade net R after friction — the same formula as src/perf.py with bar_window's FR."""
    r_usd = t["r"] * FR["point_value"]
    slip = (FR["slippage_ticks"] * FR["tick"] * FR["point_value"]
            if t["outcome"] in ("loss", "flatten") else 0.0)
    return t["rr"] - ((FR["commission_rt"] + slip) / r_usd if r_usd else 0.0)


def write_trades_csv(path, trades):
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["fill_dt", "year", "market", "side", "r", "outcome", "rr", "net_r"] + FEATURES + ["range_pos15"]
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for t in trades:
            w.writerow([t["fill_dt"].isoformat(), t["year"], t["mkt"], t["side"], t["r"],
                        t["outcome"], t["rr"], round(net_r(t), 6)]
                       + [t["feat"][f] for f in FEATURES] + [t["feat"]["range_pos15"]])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--same-bar-tp", default="defer", choices=["defer", "allow", "guard", "frac"])
    ap.add_argument("--full-window", action="store_true",
                    help="trade the whole 16:00-09:30 window so every market is measured")
    ap.add_argument("--set", action="append", default=[], metavar="k=v")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--trades-csv", type=Path,
                    help="also write one row per trade (r, rr, net R after friction, labels)")
    a = ap.parse_args()

    cfg = yaml.safe_load(Path(a.config).read_text())
    for kv in a.set:
        k, v = kv.split("=", 1)
        cfg["strategy"][k.strip()] = parse_val(v.strip())
    if a.full_window:
        cfg["session"] = {"mode": "window", "start_et": "16:00", "end_et": "09:30"}

    bars, per_file = load_window(datetime.fromisoformat(a.start), datetime.fromisoformat(a.end), SOURCES)
    version = code_version()
    print(f"=== T26 location features [{version}]  {a.config}  full_window={a.full_window}  "
          f"same_bar_tp={a.same_bar_tp} ===")
    print(f"{len(bars)} bars  {bars[0].dt} -> {bars[-1].dt}  {per_file}", flush=True)
    trades, _, _ = run(bars, copy.deepcopy(cfg), same_bar_tp=a.same_bar_tp)
    trades = [t for t in trades if t.get("setup_dt") is not None]
    snaps = snapshot_features(bars, {t["setup_dt"] for t in trades})
    dts = [b.dt for b in bars]
    for t in trades:
        t["feat"] = label(t, snaps[t["setup_dt"]], bars, dts)
        t["mkt"] = coarse_of(t["fill_dt"])
        t["year"] = t["fill_dt"].year

    base = stats(trades)
    print(f"\nALL: {base['n']} trades  WR {base['wr']}  gross/t {base['gper']:+.4f}  "
          f"net {base['net']:+.1f}  net/t {base['per']:+.4f}  avgR {base['r']}")
    for m in ("ASIA", "LONDON"):
        s = stats([t for t in trades if t["mkt"] == m])
        print(f"  {m:<7} {s['n']:>6}t  WR {s['wr']:5.1f}  gross/t {s['gper']:+.4f}  net {s['net']:+8.1f}")

    years = sorted({t["year"] for t in trades})
    result = {"code_version": version, "config": a.config, "window": [a.start, a.end],
              "full_window": a.full_window, "same_bar_tp": a.same_bar_tp, "set": a.set,
              "all": base, "features": {}}
    print(f"\n{'feature':<8}{'val':>5}{'n':>7}{'share':>7}{'WR':>6}{'g/t':>9}{'net':>8}"
          f"{'ASIA WR':>9}{'n':>6}{'LDN WR':>8}{'n':>6}   years allowed-forbidden WR >= +2")
    for feat in FEATURES:
        row = {}
        for val in ("yes", "no", "na"):
            sub = [t for t in trades if t["feat"][feat] == val]
            if not sub:
                continue
            s = stats(sub)
            asia = [t for t in sub if t["mkt"] == "ASIA"]
            ldn = [t for t in sub if t["mkt"] == "LONDON"]
            row[val] = {**s, "asia_wr": wr(asia), "asia_n": len(asia), "ldn_wr": wr(ldn), "ldn_n": len(ldn)}
        ydiff = {}
        for y in years:
            yy = [t for t in trades if t["year"] == y]
            ya = [t for t in yy if t["feat"][feat] == "yes"]
            yf = [t for t in yy if t["feat"][feat] == "no"]
            if len(ya) >= 20 and len(yf) >= 20:
                ydiff[y] = round(wr(ya) - wr(yf), 1)
        good = sum(1 for d in ydiff.values() if d >= 2.0)
        row["year_wr_diff"] = ydiff
        y_ok = bool(ydiff) and good >= 0.7 * len(ydiff)
        mk_ok = ("yes" in row and "no" in row
                 and row["yes"]["asia_wr"] > row["no"]["asia_wr"]
                 and row["yes"]["ldn_wr"] > row["no"]["ldn_wr"])
        row["survives"] = y_ok and mk_ok
        result["features"][feat] = row
        for val in ("yes", "no", "na"):
            if val not in row:
                continue
            r = row[val]
            tail = (f"   {good}/{len(ydiff)}  {'SURVIVES' if row['survives'] else 'dead'}"
                    if val == "yes" else "")
            print(f"{feat:<8}{val:>5}{r['n']:>7}{r['n'] / base['n']:>7.2f}{r['wr']:>6.1f}"
                  f"{r['gper']:>+9.4f}{r['net']:>+8.1f}{r['asia_wr']:>9.1f}{r['asia_n']:>6}"
                  f"{r['ldn_wr']:>8.1f}{r['ldn_n']:>6}{tail}")
        print(f"{'':<8} per-year WR diff: " + " ".join(f"{y % 100:02d}:{d:+.1f}" for y, d in ydiff.items()))

    print("\nrange position vs the 15m bracket, measured in the trade's favour "
          "(0 = deepest discount for a long / premium for a short)")
    qs = []
    for t in trades:
        rp = t["feat"]["range_pos15"]
        if rp is None:
            continue
        fav = (1.0 - rp) if t["side"] == "short" else rp
        qs.append((fav, t))
    edges = [-1e9, 0.0, 0.25, 0.5, 0.75, 1.0, 1e9]
    names = ["<0", "0-.25", ".25-.5", ".5-.75", ".75-1", ">1"]
    result["range_pos15"] = {}
    for nm, lo, hi in zip(names, edges, edges[1:]):
        sub = [t for f, t in qs if lo <= f < hi]
        if sub:
            s = stats(sub)
            result["range_pos15"][nm] = s
            print(f"  {nm:>7} {s['n']:>6}t  WR {s['wr']:5.1f}  g/t {s['gper']:+.4f}  net {s['net']:+8.1f}")

    if a.trades_csv:
        write_trades_csv(a.trades_csv, trades)
        print(f"wrote {a.trades_csv}")

    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(result, indent=2, default=str) + "\n")
        print(f"\nwrote {a.output}")


if __name__ == "__main__":
    main()
