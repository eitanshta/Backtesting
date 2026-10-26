"""T47 Wave L (WO#1 step 1-2) — per-setup volume-profile levels, features and ext-flag files (PREREG §1-§2, binding).

Reads ONLY setup_dt / fill_dt / side / market / entry / r of the base trade lists (pandas usecols — no outcome
column is ever loaded). Bars 2019-12-01 -> 2026-10-02 (exclusive); Dec-2019 is look-back input only.

  .venv/bin/python research/T47_volume_profile/battery/features.py

Flag files: one row per flagged base setup, [S, S+1min), written with the trade's own side (PREREG §1.3).
Every feature at S uses bars <= S only (the tool's Levels.at(S) + index-based look-backs ending at S) plus `r`.
"""
from __future__ import annotations

import csv
import json
import sys
import time as _t
from datetime import datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from src import volume_profile as vp       # noqa: E402

LOAD_FROM = datetime(2019, 12, 1)
RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
BASE = ROOT / "research" / "T45_range_used" / "runs"
ALLOWED = ["setup_dt", "fill_dt", "side", "market", "entry", "r"]
MARKETS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
KMAP = {"dev": "dev", "prth": "prev_rth", "pon": "prev_overnight", "pw": "prev_week", "dev4": "dev4"}

# flag stems (file stem -> features column = stem.lower() + "__flag")
STEMS = ["VP2", "VP2_h", "VP2_f", "VP2_a", "VP2_n05", "VP2_rep_devonly", "VP2_rep_x0", "VP3", "VP3_c",
         "VP7", "VP7_c", "VP7_d", "VP7_rep_dev4",
         "VP8", "VP8_c", "VP8_o", "VP8_rep_devpoc_out",
         "VP9", "VP9_w", "VP9_h", "VP9_rep_prth_only",
         "VP4", "VP4_p", "VP4_h", "VP4_rep_vp5",
         "VP6", "VP6_c", "VP6_rep_side",
         "VP12_keep", "VP12_any"]
NY_STEMS = ["VP14_keep", "VP14_any"]


def col(stem):
    return stem.lower() + "__flag"


# ---------------------------------------------------------------------------------------------- bars
def load_bars(until: datetime | None = None):
    bars = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    bars = bars[(bars.index >= LOAD_FROM) & (bars.index < RESERVE)]
    assert bars.index[-1] < RESERVE, "reserve breached"
    return bars


class Ctx:
    """Both Levels objects + plain arrays of the SAME bar frame (full stream, or a prefix for the leak test)."""

    def __init__(self, bars: pd.DataFrame, rolls: pd.Series):
        self.bars = bars
        self.U = vp.Levels(bars, rolls=rolls)
        self.H = vp.Levels(bars, alloc="hlc3", row_pts=1.0, rolls=rolls)
        self.idx = bars.index
        self.h = bars["high"].values
        self.l = bars["low"].values
        self.c = bars["close"].values
        self.cum = self.U.cum
        assert np.array_equal(self.cum, self.H.cum)


def setups(name):
    df = pd.read_csv(BASE / f"{name}.csv", usecols=ALLOWED)          # outcome columns never loaded
    assert list(sorted(df.columns)) == sorted(ALLOWED)
    return df


# ---------------------------------------------------------------------------------------------- helpers
def fmt(x):
    return "" if x is None else x


def hvn_str(nodes):
    return ";".join(f"{n.price}:{n.lower_edge}:{n.upper_edge}:{round(n.strength, 4)}" for n in nodes)


def on_path(p, line, R, side, start_frac=0.25):
    """strictly inside the path of the 1R target, excluding the first start_frac*R."""
    if side == "short":
        return line - R < p < line - start_frac * R
    return line + start_frac * R < p < line + R


def on_path_fixed(p, line, side, a=4.0, b=16.0):
    if side == "short":
        return line - b < p < line - a
    return line + a < p < line + b


def wmap(n):
    return 0.5 if n == 0 else (1.0 if n == 1 else 1.5)


def first_tap(ctx, i0, k, level, tol=2.0):
    """1 when no bar in [i0, k) (shifted into bar k's contract) had low - tol <= level <= high + tol."""
    if k <= i0:
        return 1
    sh = ctx.cum[k] - ctx.cum[i0:k]
    hh = ctx.h[i0:k] + sh
    ll = ctx.l[i0:k] + sh
    return int(not np.any((ll - tol <= level) & (level <= hh + tol)))


# ---------------------------------------------------------------------------------------------- one setup
def compute(ctx: Ctx, S: datetime, side: str, line: float, R: float, ny: bool) -> dict:
    """Every level / feature / flag of one base setup at S. Uses ctx's bars <= S only."""
    k = int(ctx.idx.searchsorted(S, side="right")) - 1
    assert ctx.idx[k] == S, f"setup bar {S} not in bars"
    lu = ctx.U.at(S)
    lh = ctx.H.at(S, with_vwap=False)
    o: dict = {}
    miss = []
    P = {}
    for pre, lv in (("", lu), ("h_", lh)):
        for short, kind in KMAP.items():
            p = lv.get(kind)
            P[pre + short] = p
            if p is None:
                miss.append(pre + short)
            if short == "dev4":
                continue
            for nm in ("poc", "vah", "val"):
                o[f"{pre}{short}_{nm}"] = fmt(None if p is None else getattr(p, nm))
        d = P[pre + "dev"]
        o[f"{pre}dev_high"] = fmt(None if d is None else d.high)
        o[f"{pre}dev_low"] = fmt(None if d is None else d.low)
        o[f"{pre}dev_shape30"] = "" if d is None else d.shape(0.30)
        o[f"{pre}dev_shape40"] = "" if d is None else d.shape(0.40)
        o[f"{pre}dev_hvns"] = "" if d is None else hvn_str(d.hvns())
    d4 = P["dev4"]
    o["dev4_shape30"] = "" if d4 is None else d4.shape(0.30)
    w = vp.window("dev", S, ctx.idx)
    o["n_bars_dev"] = int(ctx.idx.searchsorted(w[1]) - ctx.idx.searchsorted(w[0]))
    vw = lu.get("vwap") or {}
    o["vwap"] = fmt(vw.get("vwap")); o["vsd"] = fmt(vw.get("sd"))
    o["missing"] = ",".join(miss)

    dev, prth, pon, pw = P["dev"], P["prth"], P["pon"], P["pw"]
    hdev, hprth, hpon = P["h_dev"], P["h_prth"], P["h_pon"]
    sgn = 1 if side == "short" else -1          # short case stated, long mirrors
    F = {}

    # ---------------- VP2 / VP3 (path of the 1R target)
    def nodes(dv, prior, min_strength=None):
        out = []
        if dv is not None:
            out += [(n.price, "dev_hvn", n.strength) for n in dv.hvns()
                    if min_strength is None or n.strength >= min_strength]
        for name, p in prior:
            if p is not None:
                out.append((p.poc, f"{name}.poc", None))
        return out

    ok_u = dev is not None and prth is not None and pon is not None
    ok_h = hdev is not None and hprth is not None and hpon is not None
    Nu = nodes(dev, (("pRTH", prth), ("pON", pon)))
    on = sorted([x for x in Nu if on_path(x[0], line, R, side)], key=lambda x: abs(line - x[0]))
    o["vp2_n_nodes_path"] = len(on) if ok_u else ""
    o["vp2_first_node"] = on[0][0] if (ok_u and on) else ""
    o["vp2_first_kind"] = on[0][1] if (ok_u and on) else ""
    o["vp2_first_strength"] = (round(on[0][2], 4) if on[0][2] is not None else "") if (ok_u and on) else ""
    o["vp2_path"] = f"{line - R}:{line - 0.25 * R}" if side == "short" else f"{line + 0.25 * R}:{line + R}"
    F["VP2"] = int(ok_u and len(on) > 0)
    Nh = nodes(hdev, (("pRTH", hprth), ("pON", hpon)))
    F["VP2_h"] = int(ok_h and any(on_path(x[0], line, R, side) for x in Nh))
    F["VP2_f"] = int(ok_u and any(on_path_fixed(x[0], line, side) for x in Nu))
    Na = Nu + [(getattr(p, nm), f"{name}.{nm}", None) for name, p in (("pRTH", prth), ("pON", pon), ("pW", pw))
               if p is not None for nm in ("vah", "val")]
    F["VP2_a"] = int(ok_u and pw is not None and any(on_path(x[0], line, R, side) for x in Na))
    N05 = nodes(dev, (("pRTH", prth), ("pON", pon)), min_strength=0.5)
    F["VP2_n05"] = int(ok_u and any(on_path(x[0], line, R, side) for x in N05))
    Nd = nodes(dev, ())
    F["VP2_rep_devonly"] = int(dev is not None and any(on_path(x[0], line, R, side) for x in Nd))
    F["VP2_rep_x0"] = int(ok_u and any(on_path(x[0], line, R, side, start_frac=0.0) for x in Nu))
    hv = dev.hvns() if dev is not None else []

    def vp3(frac):
        if side == "short":
            return int(any(line - frac * R <= n.upper_edge < line for n in hv))
        return int(any(line < n.lower_edge <= line + frac * R for n in hv))
    F["VP3"] = vp3(0.5) if dev is not None else 0
    F["VP3_c"] = vp3(0.25) if dev is not None else 0

    # ---------------- VP7 (developing-profile shape)
    if dev is not None:
        rng = dev.high - dev.low
        o["vp7_pos"] = round((dev.poc - dev.low) / rng, 6) if rng > 0 else ""
        o["vp7_shape30"] = o["dev_shape30"]; o["vp7_shape40"] = o["dev_shape40"]
    else:
        o["vp7_pos"] = o["vp7_shape30"] = o["vp7_shape40"] = ""
    o["vp7_shape_dev4"] = o["dev4_shape30"]
    F["VP7"] = int(dev is not None and o["dev_shape30"] != "D")
    F["VP7_c"] = int(dev is not None and o["dev_shape40"] != "D")
    F["VP7_d"] = int(dev is not None and ((side == "short" and o["dev_shape30"] == "P")
                                         or (side == "long" and o["dev_shape30"] == "b")))
    F["VP7_rep_dev4"] = int(d4 is not None and o["dev4_shape30"] != "D")

    # ---------------- VP8 (acceptance outside prior value: last 120 loaded bars ending at S, index-based)
    j0 = max(0, k - 119)
    cs = ctx.c[j0:k + 1] + (ctx.cum[k] - ctx.cum[j0:k + 1])
    o["vp8_nbars"] = k + 1 - j0
    if prth is not None:
        o["vp8_n_above"] = int((cs > prth.vah).sum()); o["vp8_n_below"] = int((cs < prth.val).sum())
    else:
        o["vp8_n_above"] = o["vp8_n_below"] = ""
    if pon is not None:
        o["vp8_on_above"] = int((cs > pon.vah).sum()); o["vp8_on_below"] = int((cs < pon.val).sum())
    else:
        o["vp8_on_above"] = o["vp8_on_below"] = ""
    nside = (o["vp8_n_above"] if side == "short" else o["vp8_n_below"]) if prth is not None else ""
    oside = (o["vp8_on_above"] if side == "short" else o["vp8_on_below"]) if pon is not None else ""
    o["vp8_n_side"] = nside
    F["VP8"] = int(prth is not None and nside >= 60)
    F["VP8_c"] = int(prth is not None and nside >= 30)
    F["VP8_o"] = int(pon is not None and oside >= 60)
    F["VP8_rep_devpoc_out"] = int(prth is not None and dev is not None and
                                  ((side == "short" and dev.poc > prth.vah) or (side == "long" and dev.poc < prth.val)))

    # ---------------- VP9 / VP4 (POC side; strict, equality -> 0)
    def s3(a, b):
        return "" if b is None else (1 if a > b else (-1 if a < b else 0))
    o["vp9_line_vs_prth"] = s3(line, None if prth is None else prth.poc)
    o["vp9_line_vs_dev"] = s3(line, None if dev is None else dev.poc)
    o["vp9_line_vs_pw"] = s3(line, None if pw is None else pw.poc)

    def vp9(a, b):          # a, b = the two POCs; short above both, long below both
        if a is None or b is None:
            return 0
        return int((line > a and line > b) if side == "short" else (line < a and line < b))
    F["VP9"] = vp9(None if prth is None else prth.poc, None if dev is None else dev.poc)
    F["VP9_w"] = vp9(None if pw is None else pw.poc, None if dev is None else dev.poc)
    F["VP9_h"] = vp9(None if hprth is None else hprth.poc, None if hdev is None else hdev.poc)
    F["VP9_rep_prth_only"] = int(prth is not None and ((line > prth.poc) if side == "short" else (line < prth.poc)))

    def vp4(poc):           # short below the POC, long above it
        return int(poc is not None and ((line < poc) if side == "short" else (line > poc)))
    o["vp4_d_dev"] = "" if dev is None else line - dev.poc
    o["vp4_d_prth"] = "" if prth is None else line - prth.poc
    o["vp4_va_width"] = "" if dev is None else dev.vah - dev.val
    F["VP4"] = vp4(None if dev is None else dev.poc)
    F["VP4_p"] = vp4(None if prth is None else prth.poc)
    F["VP4_h"] = vp4(None if hdev is None else hdev.poc)
    F["VP4_rep_vp5"] = int(dev is not None and ((line < dev.vah - 0.1 * R) if side == "short"
                                                else (line > dev.val + 0.1 * R)))

    # ---------------- VP6 (VWAP band, 18:00 anchor)
    if vw:
        v, sd = vw["vwap"], vw["sd"]
        o["vp6_z"] = (line - v) / sd if sd > 0 else ""
        F["VP6"] = int((line < v + 1.0 * sd) if side == "short" else (line > v - 1.0 * sd))
        F["VP6_c"] = int((line < v + 0.5 * sd) if side == "short" else (line > v - 0.5 * sd))
        F["VP6_rep_side"] = int((line < v) if side == "short" else (line > v))
    else:
        o["vp6_z"] = ""; F["VP6"] = F["VP6_c"] = F["VP6_rep_side"] = 0

    # ---------------- VP1 (confluence count, with multiplicity, 12 max)
    n2 = vp.confluence(lu, line, 2.0)
    n4 = vp.confluence(lu, line, 4.0)
    n2p = vp.confluence(lu, line, 2.0, kinds=("prev_week", "prev_rth", "prev_overnight"))
    o["vp1_n2"] = len(n2); o["vp1_n4"] = len(n4); o["vp1_n2_prior"] = len(n2p)
    o["vp1_levels"] = "|".join(n2)
    o["vp1_w2"] = wmap(len(n2)); o["vp1_w4"] = wmap(len(n4))
    o["vp1_ge1"] = int(len(n2) >= 1)

    # ---------------- VP12 (first tap of a prior VAH/VAL this Globex day)
    gi0 = int(ctx.idx.searchsorted(vp.globex_day_start(S)))
    lv12 = [(f"{name}.{nm}", getattr(p, nm)) for name, p in (("pRTH", prth), ("pON", pon), ("pW", pw))
            if p is not None for nm in ("vah", "val")]
    near = sorted([(abs(px - line), nm, px) for nm, px in lv12 if abs(px - line) <= 2.0])
    taps = [(dd, nm, px, first_tap(ctx, gi0, k, px)) for dd, nm, px in near]
    firsts = [t for t in taps if t[3] == 1]
    o["vp12_n_near"] = len(near)
    o["vp12_level"] = (firsts[0][1] if firsts else near[0][1]) if near else ""
    o["vp12_first_tap"] = int(bool(firsts))
    o["vp12_first_tap_nearest"] = taps[0][3] if taps else ""      # WO literal (nearest level's own first-tap)
    F["VP12_any"] = int(bool(near))
    F["VP12_keep"] = int(bool(firsts))

    # ---------------- VP14 (NY: pON level first tap since 09:30, setups >= 10:00)
    if ny:
        ok14 = S.time() >= time(10, 0) and pon is not None
        ri0 = int(ctx.idx.searchsorted(datetime.combine(S.date(), time(9, 30))))
        lv14 = [(f"pON.{nm}", getattr(pon, nm)) for nm in ("vah", "poc", "val")] if ok14 else []
        near = sorted([(abs(px - line), nm, px) for nm, px in lv14 if abs(px - line) <= 2.0])
        taps = [(dd, nm, px, first_tap(ctx, ri0, k, px)) for dd, nm, px in near]
        firsts = [t for t in taps if t[3] == 1]
        o["vp14_level"] = (firsts[0][1] if firsts else near[0][1]) if near else ""
        o["vp14_first_tap"] = int(bool(firsts))
        o["vp14_first_tap_nearest"] = taps[0][3] if taps else ""
        F["VP14_any"] = int(bool(near))
        F["VP14_keep"] = int(bool(firsts))
    for s, v in F.items():
        o[col(s)] = v
    return o


# ---------------------------------------------------------------------------------------------- files
def write_setup_flags(path, rows, label):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["start_et", "end_et", "side", "label"])
        for s, side in rows:
            t = datetime.fromisoformat(s)
            w.writerow([str(t), str(t + timedelta(minutes=1)), side, label])


def main():
    t0 = _t.time()
    bars = load_bars()
    print("bars", len(bars), bars.index[0], "-> last bar", bars.index[-1], flush=True)
    rolls = vp.detect_rolls(bars)
    print(f"rolls ({len(rolls)}):\n{rolls.round(2).to_string()}", flush=True)
    ctx = Ctx(bars, rolls)
    t1 = _t.time(); print(f"step 1 (load + rolls + Levels): {t1 - t0:.1f}s", flush=True)
    cache, line_id, counts = {}, {}, {}
    fl = HERE / "flags"; fl.mkdir(exist_ok=True)
    earliest_window_start = None
    for mk, name in MARKETS.items():
        df = setups(name)
        ny = mk.startswith("NEWYORK")
        rows, bad = [], []
        tm = _t.time()
        for r in df.itertuples(index=False):
            S = datetime.fromisoformat(r.setup_dt)
            i = int(bars.index.searchsorted(S)); assert bars.index[i] == S
            want = bars["low"].values[i] if r.side == "short" else bars["high"].values[i]
            if r.entry != want:
                bad.append(dict(setup_dt=r.setup_dt, side=r.side, entry=r.entry, bar_low=bars["low"].values[i],
                                bar_high=bars["high"].values[i]))
            key = (r.setup_dt, r.side, float(r.entry), float(r.r), ny)
            if key not in cache:
                cache[key] = compute(ctx, S, r.side, float(r.entry), float(r.r), ny)
                ws = vp.window("prev_week", S, bars.index)[0]
                earliest_window_start = ws if earliest_window_start is None else min(earliest_window_start, ws)
            row = dict(setup_dt=r.setup_dt, fill_dt=r.fill_dt, market=r.market, side=r.side,
                       half="IS" if datetime.fromisoformat(r.fill_dt) < SPLIT else "HO",
                       year=datetime.fromisoformat(r.fill_dt).year, line=float(r.entry), R=float(r.r))
            row.update(cache[key])
            rows.append(row)
        line_id[mk] = dict(n=len(df), mismatches=len(bad), examples=bad[:5])
        if bad:
            print(f"LINE IDENTITY FAILED {mk}: {len(bad)}", bad[:5]); (HERE / "line_identity.json").write_text(
                json.dumps(line_id, indent=1)); sys.exit(1)
        print(f"{mk}: {len(rows)} rows in {_t.time() - tm:.1f}s", flush=True)
        with open(HERE / f"features_{mk}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        for stem in STEMS + (NY_STEMS if ny else []):
            lst = [(x["setup_dt"], x["side"]) for x in rows if x[col(stem)]]
            write_setup_flags(fl / f"{stem}_{mk}.csv", lst, stem.lower())
        counts[mk] = market_counts(rows, ny)
    t2 = _t.time()
    line_id["rule"] = "entry == S.low (short) / S.high (long), exact float equality"
    (HERE / "line_identity.json").write_text(json.dumps(line_id, indent=1))
    counts["_meta"] = dict(rolls={str(k): v for k, v in rolls.items()}, n_rolls=len(rolls),
                           last_bar=str(bars.index[-1]), first_bar=str(bars.index[0]),
                           earliest_prev_week_window_start=str(earliest_window_start),
                           timing_s=dict(step1=round(t1 - t0, 1), step2=round(t2 - t1, 1)),
                           unique_setups_computed=len(cache),
                           note_vwap="vwap/vsd are allocation-independent in the tool (hlc3 price, 18:00 anchor); "
                                     "recorded once (no h_vwap)")
    (HERE / "counts.json").write_text(json.dumps(counts, indent=1, default=str))
    print(f"step 2 (features + flags): {t2 - t1:.1f}s; total {t2 - t0:.1f}s; unique setups {len(cache)}")


def market_counts(rows, ny):
    out = {"flags": {}}
    for stem in STEMS + (NY_STEMS if ny else []):
        d = {}
        for h in ("ALL", "IS", "HO"):
            R = [r for r in rows if h == "ALL" or r["half"] == h]
            e = {"n": len(R), "k": sum(r[col(stem)] for r in R)}
            e["share"] = round(e["k"] / max(1, e["n"]), 4)
            for sd in ("long", "short"):
                Rs = [r for r in R if r["side"] == sd]
                ks = sum(r[col(stem)] for r in Rs)
                e[sd] = dict(n=len(Rs), k=ks, share=round(ks / max(1, len(Rs)), 4))
            d[h] = e
        out["flags"][stem] = d
    hist = {}
    for h in ("ALL", "IS", "HO"):
        R = [r for r in rows if h == "ALL" or r["half"] == h]
        hh = {}
        for c_ in ("vp1_n2", "vp1_n4", "vp1_n2_prior"):
            v = np.array([r[c_] for r in R])
            hh[c_] = {"0": int((v == 0).sum()), "1": int((v == 1).sum()), "2": int((v == 2).sum()),
                      "3+": int((v >= 3).sum()), "share_ge2": round(float((v >= 2).mean()), 4),
                      "share_ge1": round(float((v >= 1).mean()), 4)}
        hist[h] = hh
    out["vp1_hist"] = hist
    miss = {}
    for r in rows:
        for m in filter(None, r["missing"].split(",")):
            miss[m] = miss.get(m, 0) + 1
    out["missing_profiles"] = miss
    nb = np.array([r["n_bars_dev"] for r in rows])
    out["n_bars_dev"] = dict(p10=float(np.percentile(nb, 10)), p50=float(np.percentile(nb, 50)),
                             min=int(nb.min()), max=int(nb.max()))
    shp = {}
    for c_ in ("dev_shape30", "dev_shape40", "dev4_shape30", "h_dev_shape30"):
        shp[c_] = {s: sum(r[c_] == s for r in rows) for s in ("D", "P", "b", "")}
    out["shapes"] = shp
    out["vp12_near_multi"] = sum(1 for r in rows if r["vp12_n_near"] >= 2)
    out["vp12_keep_vs_wo_literal_diff"] = sum(1 for r in rows if r["vp12_first_tap_nearest"] != ""
                                              and r["vp12_first_tap_nearest"] != r["vp12_first_tap"])
    if ny:
        out["vp14_keep_vs_wo_literal_diff"] = sum(1 for r in rows if r["vp14_first_tap_nearest"] != ""
                                                  and r["vp14_first_tap_nearest"] != r["vp14_first_tap"])
        out["vp14_eligible_ge_1000"] = {h: sum(1 for r in rows if (h == "ALL" or r["half"] == h)
                                               and r["setup_dt"][11:16] >= "10:00") for h in ("ALL", "IS", "HO")}
    return out


if __name__ == "__main__":
    main()
