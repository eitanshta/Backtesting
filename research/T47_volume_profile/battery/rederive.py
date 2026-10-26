"""T47 WO#1 check 3.3 + step 4 review aid — INDEPENDENT re-derivation (no src.volume_profile call).

For every trade in the 7 definition samples (defsample/definition_sample_<ENTRY>.csv, London), re-derives from the
raw CSV bars with plain Python loops: the profile windows (own calendar code), the roll shift into S's contract
(own loop over the roll calendar, taken as data from counts.json), a per-bar uniform tick-spread histogram, POC
(ties -> row nearest the middle), the 70 % TradingView-style value area, and the 18:00-anchored hlc3 VWAP / sd.
Compares with the features CSV (tool values) and then re-decides each entry's flag from the independent levels
(dev HVN peaks are the one input taken from the tool — Gaussian-smoothed peaks are not brute-forced; declared).
Fills `note` + `matches_idea` in the sample files. No outcome column is read (features + bars only).
"""
from __future__ import annotations

import csv
import json
import math
from fractions import Fraction
from datetime import datetime, time, timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TICK = 0.25
RESERVE = datetime(2026, 10, 2)
ENTRIES = ("VP2", "VP7", "VP8", "VP9", "VP4", "VP6", "VP1")

# ------------------------------------------------------------------ bars (own loader)
fr = [pd.read_csv(ROOT / p, parse_dates=["datetime"], index_col="datetime")
      for p in ("data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv")]
B = pd.concat(fr).sort_index()
B = B[~B.index.duplicated(keep="last")]
B = B[(B.index >= datetime(2019, 12, 1)) & (B.index < RESERVE)]
assert B.index[-1] < RESERVE
print("independent loader: last bar", B.index[-1])
T = [t.to_pydatetime() for t in B.index]
O, H, L, C, V = (B[c].tolist() for c in ("open", "high", "low", "close", "volume"))
POS = {t: i for i, t in enumerate(T)}
ROLLS = sorted((datetime.fromisoformat(k), v) for k, v in json.load(open(HERE / "counts.json"))["_meta"]["rolls"].items())


def first_at_or_after(t):
    lo, hi = 0, len(T)
    while lo < hi:
        m = (lo + hi) // 2
        if T[m] < t: lo = m + 1
        else: hi = m
    return lo


def shift(bar_t, s_t):
    """points to add to a bar at bar_t to move it into the contract trading at s_t."""
    return sum(g for rt, g in ROLLS if bar_t < rt <= s_t)


# ------------------------------------------------------------------ windows (own calendar code)
def gx_start(t):
    d = t.date() if t.time() >= time(17) else t.date() - timedelta(days=1)
    return datetime(d.year, d.month, d.day, 18, 0)


def n_between(a, b):
    return first_at_or_after(b) - first_at_or_after(a)


def win(kind, S):
    if kind == "dev":
        return gx_start(S), S + timedelta(minutes=1)
    if kind == "prth":
        d = S.date() if S.time() >= time(16) else S.date() - timedelta(days=1)
        for _ in range(10):
            a, b = datetime.combine(d, time(9, 30)), datetime.combine(d, time(16))
            if n_between(a, b) >= 60:
                return a, b
            d -= timedelta(days=1)
        return None
    if kind == "pon":
        d = S.date() if S.time() >= time(9, 30) else S.date() - timedelta(days=1)
        for _ in range(10):
            b = datetime.combine(d, time(9, 30))
            a = datetime.combine(d - timedelta(days=1), time(18))
            if n_between(a, b) >= 60 and b <= S + timedelta(minutes=1):
                return a, b
            d -= timedelta(days=1)
        return None
    if kind == "pw":
        d = S.date()
        while d.weekday() != 4:
            d -= timedelta(days=1)
        b = datetime.combine(d, time(17))
        if b > S + timedelta(minutes=1):
            b -= timedelta(days=7)
        return datetime.combine(b.date() - timedelta(days=5), time(18)), b
    raise ValueError(kind)


# ------------------------------------------------------------------ brute-force profile
def profile(a, b, S, alloc="uniform"):
    i0, i1 = first_at_or_after(a), first_at_or_after(b)
    vol = {}
    lo_all, hi_all = None, None
    for i in range(i0, i1):
        sh = shift(T[i], S)
        lo_t, hi_t = round((L[i] + sh) / TICK), round((H[i] + sh) / TICK)
        lo_all = lo_t if lo_all is None else min(lo_all, lo_t)
        hi_all = hi_t if hi_all is None else max(hi_all, hi_t)
        if alloc == "uniform":
            per = Fraction(V[i]) / (hi_t - lo_t + 1)          # EXACT rational arithmetic (ties are real ties)
            for t in range(lo_t, hi_t + 1):
                vol[t] = vol.get(t, 0) + per
        else:                                   # hlc3 at 1-pt rows (rows from the lowest LOW tick)
            px = (H[i] + sh + L[i] + sh + C[i] + sh) / 3.0
            t = round(px / TICK)
            vol[t] = vol.get(t, 0) + Fraction(V[i])
    if alloc == "uniform":
        prices = [t * TICK for t in range(lo_all, hi_all + 1)]
        vols = [vol.get(t, Fraction(0)) for t in range(lo_all, hi_all + 1)]
    else:
        nrow = -(-(hi_all - lo_all + 1) // 4)
        vols = [Fraction(0)] * nrow
        for t, v in vol.items():
            r = min(max(t - lo_all, 0), hi_all - lo_all) // 4
            vols[r] += v
        prices = [lo_all * TICK + r * 1.0 for r in range(nrow)]
    n = len(vols)
    mx = max(vols)
    best = None
    for r in range(n):                          # POC: max volume, tie -> nearest the middle
        if vols[r] == mx and (best is None or abs(r - (n - 1) / 2) < abs(best - (n - 1) / 2)):
            best = r
    target, acc, lo, hi = Fraction(7, 10) * sum(vols), vols[best], best, best     # exact 70 %
    while acc < target and (lo > 0 or hi < n - 1):
        up = vols[hi + 1] if hi < n - 1 else -1
        dn = vols[lo - 1] if lo > 0 else -1
        if up > dn:
            hi += 1; acc += up
        elif dn > up:
            lo -= 1; acc += dn
        else:
            if hi < n - 1: hi += 1; acc += up
            if lo > 0: lo -= 1; acc += dn
    return dict(poc=prices[best], vah=prices[hi], val=prices[lo], high=prices[-1], low=prices[0], nbars=i1 - i0)


def vwap(S):
    a, b = win("dev", S)
    sv = spv = 0.0
    pts = []
    for i in range(first_at_or_after(a), first_at_or_after(b)):
        sh = shift(T[i], S)
        px = (H[i] + L[i] + C[i] + 3 * sh) / 3.0
        pts.append((px, V[i])); sv += V[i]; spv += px * V[i]
    vw = spv / sv
    sd = math.sqrt(sum(v * (p - vw) ** 2 for p, v in pts) / sv)
    return vw, sd


CACHE = {}


def levels(S):
    if S in CACHE:
        return CACHE[S]
    out = {}
    for k in ("dev", "prth", "pon", "pw"):
        w = win(k, S)
        out[k] = profile(*w, S) if w else None
    for k in ("dev", "prth"):
        out["h_" + k] = profile(*win(k, S), S, alloc="hlc3")
    out["vwap"], out["vsd"] = vwap(S)
    CACHE[S] = out
    return out


# ------------------------------------------------------------------ compare + review
FE = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / "features_LONDON.csv"))}
CMP = [("dev", "poc"), ("dev", "vah"), ("dev", "val"), ("dev", "high"), ("dev", "low"), ("prth", "poc"), ("prth", "vah"),
       ("prth", "val"), ("pon", "poc"), ("pon", "vah"), ("pon", "val"), ("pw", "poc"), ("pw", "vah"), ("pw", "val"),
       ("h_dev", "poc"), ("h_prth", "poc")]


def compare(S, F):
    lv = levels(S)
    diffs = {}
    for k, nm in CMP:
        diffs[f"{k}_{nm}"] = abs(lv[k][nm] - float(F[f"{k}_{nm}"]))
    diffs["vwap"] = abs(lv["vwap"] - float(F["vwap"]))
    diffs["vsd"] = abs(lv["vsd"] - float(F["vsd"]))
    # dev bar count
    diffs["n_bars_dev"] = abs(lv["dev"]["nbars"] - int(F["n_bars_dev"]))
    return lv, diffs


def review(e, r, F, lv, S):
    side, line, R = r["side"], float(F["line"]), float(F["R"])
    flag = r["flagged"] == "1"
    dev, prth, pon, pw = lv["dev"], lv["prth"], lv["pon"], lv["pw"]
    if e == "VP2":
        a, b = (line - R, line - 0.25 * R) if side == "short" else (line + 0.25 * R, line + R)
        nodes = []
        for tok in filter(None, F["dev_hvns"].split(";")):
            pk, le, ue, st = (float(x) for x in tok.split(":"))
            nodes.append((pk, f"devHVN s={st:.2f}"))
        nodes += [(prth["poc"], "pRTH.poc"), (pon["poc"], "pON.poc")]
        hit = sorted([x for x in nodes if a < x[0] < b], key=lambda x: abs(line - x[0]))
        dec = bool(hit)
        note = (f"{side} line {line} R {R} path ({a:.2f},{b:.2f}) [strict]; nodes on path: "
                + (", ".join(f"{p}({k})" for p, k in hit) if hit else "none")
                + f"; all nodes {sorted(round(p, 2) for p, _ in nodes)}")
    elif e == "VP7":
        rng = dev["high"] - dev["low"]; pos = (dev["poc"] - dev["low"]) / rng
        shp = "P" if pos > 0.65 else ("b" if pos < 0.35 else "D")
        dec = shp != "D"
        note = f"dev range [{dev['low']},{dev['high']}] POC {dev['poc']} pos {pos:.3f} shape30 {shp}; {side}"
    elif e == "VP8":
        k = POS[S]
        cs = [C[j] + shift(T[j], S) for j in range(max(0, k - 119), k + 1)]
        na = sum(x > prth["vah"] for x in cs); nb = sum(x < prth["val"] for x in cs)
        dec = (na >= 60) if side == "short" else (nb >= 60)
        note = f"pRTH VAH {prth['vah']} VAL {prth['val']}; last {len(cs)} closes: above {na} below {nb}; {side} (flag {'short n_above' if side == 'short' else 'long n_below'} >= 60)"
    elif e == "VP9":
        dec = (line > prth["poc"] and line > dev["poc"]) if side == "short" else (line < prth["poc"] and line < dev["poc"])
        note = f"{side} line {line}; pRTH POC {prth['poc']} ({'above' if line > prth['poc'] else 'below' if line < prth['poc'] else 'at'}); dev POC {dev['poc']} ({'above' if line > dev['poc'] else 'below' if line < dev['poc'] else 'at'})"
    elif e == "VP4":
        d = line - dev["poc"]
        dec = (d < 0) if side == "short" else (d > 0)
        note = f"{side} line {line} - dev POC {dev['poc']} = {d:+.2f}; dev VA [{dev['val']},{dev['vah']}]"
    elif e == "VP6":
        z = (line - lv["vwap"]) / lv["vsd"]
        dec = (line < lv["vwap"] + lv["vsd"]) if side == "short" else (line > lv["vwap"] - lv["vsd"])
        note = f"{side} line {line}; vwap {lv['vwap']:.2f} sd {lv['vsd']:.2f}; z {z:+.3f} (flag {'short z<+1' if side == 'short' else 'long z>-1'})"
    elif e == "VP1":
        names = [f"{k}.{nm}={lv[k][nm]}" for k in ("pw", "prth", "pon", "dev") for nm in ("vah", "poc", "val")
                 if abs(lv[k][nm] - line) <= 2.0]
        dec = len(names) >= 1
        note = f"line {line}; levels within 2pt: {', '.join(names) if names else 'none'} (n={len(names)})"
    return dec == flag, dec, note


def main():
    allmax, per_entry, worst = {}, {}, []
    tally = {}
    log = []
    for e in ENTRIES:
        p = HERE / "defsample" / f"definition_sample_{e}.csv"
        rows = list(csv.DictReader(open(p)))
        k = 0
        log.append(f"\n=== {e}")
        emax = 0.0
        for r in rows:
            F = FE[(r["setup_dt"], r["side"])]
            S = datetime.fromisoformat(r["setup_dt"])
            lv, diffs = compare(S, F)
            for kk, v in diffs.items():
                allmax[kk] = max(allmax.get(kk, 0.0), v)
                if v > 1e-6 and kk not in ("vwap", "vsd"):
                    worst.append((e, r["setup_dt"], kk, v))
            emax = max(emax, max(v for kk, v in diffs.items() if kk not in ("vwap", "vsd")))
            ok, dec, note = review(e, r, F, lv, S)
            r["matches_idea"] = "y" if ok else "n"; r["note"] = note; k += ok
            log.append(f" {r['flagged']} {r['setup_dt'][:16]} {'y' if ok else 'N'} | {note}")
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        tally[e] = f"{k}/{len(rows)}"
        per_entry[e] = dict(trades=len(rows), max_abs_level_diff=emax, matched=k,
                            flagged_n=sum(1 for r in rows if r["flagged"] == "1" and r["matches_idea"] == "n"))
    res = dict(trades_rederived=len(CACHE), profiles_per_trade="dev, pRTH, pON, pW (uniform) + dev, pRTH POC (hlc3) + vwap/sd",
               max_abs_diff=allmax, level_mismatches_gt_1e6=worst[:20], n_level_mismatches=len(worst),
               per_entry=per_entry, review_tally=tally)
    (HERE / "rederive.json").write_text(json.dumps(res, indent=1, default=str))
    (HERE / "defsample" / "review.log").write_text("\n".join(log) + "\n")
    print("\n".join(log))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
