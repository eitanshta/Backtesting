"""T47 Wave E, WO#9 step 2c + step 3 — VP10 mechanics from the v0.50.0 `record` runs (no outcome is read).

  .venv/bin/python research/T47_volume_profile/battery/e1_mechanics.py

Reads ONLY the non-outcome columns of runs/E1/REC_<m>.csv (fill_dt, side, market, entry, stop, tp, r, setup_dt,
vp_*) — never rr / outcome / exit_* / net_rr. Bars 2019-12-01 -> 2026-10-02 (exclusive), reserve never loaded.

  1. engine consistency: for every base fill the engine's own SweepStateMachine.vp_candidates on the bars before
     the entry candle (<= 4095, the `recent` the engine handed in) reproduces the recorded vp_* fields;
     counts the fills with a candidate exactly at 1R (the band-[1,1] identity's node cases).
  2. 20 fills (5 node + 5 out-of-band per Asia / London, seed 1): printed with line, stop, R, dev POC, HVN list,
     candidates, would-be target; re-derived with an INDEPENDENT brute-force exact-Fraction histogram (POC / VA)
     and a pure-Python Gaussian smoothing + peak/prominence/edge search (HVN peaks and edges) -> max |diff|;
     the target re-decided from the independent levels -> matches_idea (by code, on the user's behalf).
     -> defsample/definition_sample_VP10.csv (no outcome columns).
  3. firing tables per market x half -> results/E1/firing.json
  4. engine (unadjusted, at the fill) vs Wave-L Levels (roll-adjusted, dev at fill_dt - 1 min): dev POC |diff|,
     candidate-set equality; roll evenings separately -> results/E1/engine_vs_levels.json
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import Counter, namedtuple
from datetime import datetime, time, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from src import volume_profile as vp                     # noqa: E402
from src.state_machine import SweepStateMachine          # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
TICK = 0.25
RUNS = HERE / "runs" / "E1"
RES = HERE / "results" / "E1"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
READ = ["fill_dt", "side", "market", "entry", "stop", "tp", "r", "setup_dt",
        "vp_tp_src", "vp_tp_px", "vp_tp_r", "vp_cand_r", "vp_n_cand"]       # no outcome column
Bar = namedtuple("Bar", "dt o h l c v")


def load_rec(m):
    df = pd.read_csv(RUNS / f"REC_{MKTS[m]}.csv", usecols=READ, keep_default_na=False)
    assert sorted(df.columns) == sorted(READ)
    out = []
    for r in df.to_dict("records"):
        r["fill"] = datetime.fromisoformat(r["fill_dt"])
        for k in ("entry", "stop", "tp", "r"):
            r[k] = float(r[k])
        for k in ("vp_tp_px", "vp_tp_r", "vp_cand_r"):
            r[k] = None if r[k] == "" else float(r[k])
        r["vp_n_cand"] = int(r["vp_n_cand"])
        r["half"] = "IS" if r["fill"] < SPLIT else "HO"
        out.append(r)
    return out


# ------------------------------------------------------------------ independent re-derivation
def brute_profile(sl):
    """exact-Fraction uniform tick histogram (Wave-L WO#1 rederive.py, unadjusted bars) -> POC / VA and the
    float histogram for the HVN search."""
    vol = {}
    lo_all = hi_all = None
    for b in sl:
        lo_t, hi_t = round(b.l / TICK), round(b.h / TICK)
        lo_all = lo_t if lo_all is None else min(lo_all, lo_t)
        hi_all = hi_t if hi_all is None else max(hi_all, hi_t)
        per = Fraction(int(b.v)) / (hi_t - lo_t + 1)
        for t in range(lo_t, hi_t + 1):
            vol[t] = vol.get(t, 0) + per
    prices = [t * TICK for t in range(lo_all, hi_all + 1)]
    vols = [vol.get(t, Fraction(0)) for t in range(lo_all, hi_all + 1)]
    n, mx, best = len(vols), max(vols), None
    for r in range(n):
        if vols[r] == mx and (best is None or abs(r - (n - 1) / 2) < abs(best - (n - 1) / 2)):
            best = r
    target, acc, lo, hi = Fraction(7, 10) * sum(vols), vols[best], best, best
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
    return dict(poc=prices[best], vah=prices[hi], val=prices[lo], prices=prices, vols=[float(v) for v in vols])


def gauss_smooth(x, sigma, truncate=4.0):
    """scipy.ndimage.gaussian_filter1d(mode='constant', cval=0) re-implemented in plain Python."""
    rad = int(truncate * sigma + 0.5)
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-rad, rad + 1)]
    s = sum(w)
    w = [v / s for v in w]
    n = len(x)
    return [sum(w[k + rad] * x[i + k] for k in range(-rad, rad + 1) if 0 <= i + k < n) for i in range(n)]


def brute_hvns(prices, vols, sigma_pts=2.0, min_prom=0.15, edge_frac=0.5):
    s = gauss_smooth(vols, sigma_pts / TICK)
    n, smax = len(s), max(s)
    if smax <= 0:
        return []
    peaks, i = [], 1
    while i < n - 1:                           # local maxima incl. flat tops (midpoint), as scipy
        if s[i - 1] < s[i]:
            j = i + 1
            while j < n - 1 and s[j] == s[i]:
                j += 1
            if s[j] < s[i]:
                peaks.append((i + j - 1) // 2)
                i = j
                continue
        i += 1
    out = []
    for p in peaks:
        lm, k = s[p], p
        while k >= 0 and s[k] <= s[p]:
            lm = min(lm, s[k]); k -= 1
        rm, k = s[p], p
        while k <= n - 1 and s[k] <= s[p]:
            rm = min(rm, s[k]); k += 1
        if s[p] - max(lm, rm) < min_prom * smax:
            continue
        cut = edge_frac * s[p]
        lo = p
        while lo > 0 and s[lo - 1] >= cut: lo -= 1
        hi = p
        while hi < n - 1 and s[hi + 1] >= cut: hi += 1
        out.append((prices[p], prices[lo], prices[hi], s[p] / smax))
    return out


def decide(line, r, side, poc, hvns, lo_r=0.7, hi_r=2.0):
    raw = [poc] + [(h[2] if side == "short" else h[1]) for h in hvns]
    c = sorted({p for p in raw if (p < line if side == "short" else p > line)}, key=lambda p: abs(p - line))
    band = [p for p in c if lo_r * r - 1e-9 <= abs(p - line) <= hi_r * r + 1e-9]
    if not c:
        return "none", (line - r if side == "short" else line + r), c
    if band:
        return "node", band[0], c
    return "1R", (line - r if side == "short" else line + r), c


# ------------------------------------------------------------------ main
def main():
    df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
    df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < RESERVE)]
    assert df.index[-1] < RESERVE
    print("last bar", df.index[-1], flush=True)
    idx = df.index
    BARS = [Bar(t.to_pydatetime(), o, h, l, c, v) for t, o, h, l, c, v in
            zip(idx, df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["volume"].values)]
    rolls = pd.Series({pd.Timestamp(k): v for k, v in
                       json.load(open(HERE / "counts.json"))["_meta"]["rolls"].items()}).sort_index()
    LV = vp.Levels(df, rolls=rolls)
    roll_dates = sorted({t.date() for t in rolls.index})
    sm = SweepStateMachine(stop_mode="swing_entry", vp_tp_mode="record", tick=TICK)

    def before(F):
        k = int(idx.searchsorted(F))               # first bar >= F (the entry candle)
        return BARS[max(0, k - 4095):k]

    def roll_evening(F):
        return F.date() in roll_dates and F.time() >= time(18, 0)

    def roll_group(F):
        """'roll_evening' (fill on a roll date >= 18:00), 'roll_day_after' (a later fill of a Globex day whose
        dev window [18:00, fill) contains a roll jump: London / NY the next morning), else 'non_roll'."""
        gx = vp.globex_day_start(F - timedelta(minutes=1))
        if any(gx < pd.Timestamp(rt).to_pydatetime() <= F for rt in rolls.index):
            return "roll_evening" if roll_evening(F) else "roll_day_after"
        return "non_roll"

    REC = {m: load_rec(m) for m in MKTS}
    cons = {}
    agree = {}
    exact1r = {}
    store = {}
    for m, T in REC.items():
        bad, n1r = [], 0
        groups = {"non_roll": [], "roll_evening": [], "roll_day_after": []}
        for t in T:
            bb = before(t["fill"])
            prof, cands = sm.vp_candidates(t["entry"], t["side"], bb)
            out = sm._vp_target(t["entry"], t["r"], t["side"], bb)
            rec = (t["vp_tp_src"], t["vp_tp_px"], None if t["vp_tp_r"] is None else round(t["vp_tp_r"], 4),
                   None if t["vp_cand_r"] is None else round(t["vp_cand_r"], 4), t["vp_n_cand"])
            eng = (out["vp_tp_src"], out["vp_tp_px"], None if out["vp_tp_r"] is None else round(out["vp_tp_r"], 4),
                   None if out["vp_cand_r"] is None else round(out["vp_cand_r"], 4), out["vp_n_cand"])
            if rec != eng:
                bad.append((t["fill_dt"], rec, eng))
            if any(abs(abs(p - t["entry"]) - t["r"]) < 1e-9 for p in cands):
                n1r += 1
            # Wave-L Levels, roll-adjusted, dev at fill - 1 min
            lp = LV.profile("dev", t["fill"] - timedelta(minutes=1))
            lc = [] if lp is None else sorted(
                {p for p in [lp.poc] + [(n.upper_edge if t["side"] == "short" else n.lower_edge) for n in lp.hvns()]
                 if (p < t["entry"] if t["side"] == "short" else p > t["entry"])})
            dpoc = None if (prof is None or lp is None) else abs(prof.poc - lp.poc)
            eq = sorted(cands) == lc
            row = dict(fill_dt=t["fill_dt"], side=t["side"], engine_poc=None if prof is None else prof.poc,
                       levels_poc=None if lp is None else lp.poc, poc_diff=dpoc, cand_equal=eq,
                       engine_cands=sorted(cands), levels_cands=lc, src=t["vp_tp_src"])
            row["roll_group"] = roll_group(t["fill"])
            groups[row["roll_group"]].append(row)
            store[(m, t["fill_dt"])] = (bb, prof, cands, out)
        cons[m] = dict(n=len(T), mismatches=len(bad), first=bad[:5])
        exact1r[m] = n1r

        def summ(R):
            d = [x["poc_diff"] for x in R if x["poc_diff"] is not None]
            return dict(n=len(R), n_poc=len(d), poc_exact=sum(1 for x in d if x == 0),
                        poc_diff_q=dict(zip(("p50", "p90", "p99", "max"),
                                            [float(np.quantile(d, q)) for q in (.5, .9, .99)] + [max(d)])) if d else None,
                        poc_diff_gt_1pt=sum(1 for x in d if x > 1.0), poc_diff_gt_10pt=sum(1 for x in d if x > 10.0),
                        cand_set_equal_share=round(sum(x["cand_equal"] for x in R) / max(1, len(R)), 4),
                        src_split=dict(Counter(x["src"] for x in R)))
        agree[m] = {g: summ(R) for g, R in groups.items()}
        agree[m]["roll_fills"] = groups["roll_evening"] + groups["roll_day_after"]
        agree[m]["non_roll_unequal_sets"] = [x for x in groups["non_roll"] if not x["cand_equal"]][:20]
        print(m, "consistency", cons[m]["n"], "mismatch", cons[m]["mismatches"], "exact-1R", n1r, flush=True)
        for g in groups:
            print("   ", g, {k: v for k, v in agree[m][g].items()}, flush=True)

    # ---------------------------------------------------------------- firing tables (step 3.2)
    def hist(vals, edges, labels):
        c = Counter()
        for v in vals:
            for (a, b), lab in zip(edges, labels):
                if a <= v < b:
                    c[lab] += 1
                    break
        return {lab: c.get(lab, 0) for lab in labels}

    TPR = ([(0.7 - 1e-9, 0.8), (0.8, 1.0), (1.0, 1.5), (1.5, 2.0 + 1e-9)], ["0.7-0.8", "0.8-1.0", "1.0-1.5", "1.5-2.0"])
    CR = ([(0, 0.5), (0.5, 0.6), (0.6, 0.7 - 1e-9), (0.7 - 1e-9, 0.8), (0.8, 1.0), (1.0, 1.5), (1.5, 2.0 + 1e-9),
           (2.0 + 1e-9, 2.5), (2.5, 1e9)],
          ["<0.5", "0.5-0.6", "0.6-0.7", "0.7-0.8", "0.8-1.0", "1.0-1.5", "1.5-2.0", "2.0-2.5", ">2.5"])
    firing = {}
    for m, T in REC.items():
        for h in ("ALL", "IS", "HO"):
            S = [t for t in T if h == "ALL" or t["half"] == h]
            nd = [t for t in S if t["vp_tp_src"] == "node"]
            firing[f"{m}_{h}"] = dict(
                n=len(S), src=dict(Counter(t["vp_tp_src"] for t in S)),
                src_by_side={sd: dict(Counter(t["vp_tp_src"] for t in S if t["side"] == sd)) for sd in ("long", "short")},
                node_share=round(len(nd) / max(1, len(S)), 4),
                vp_tp_r_hist_node=hist([t["vp_tp_r"] for t in nd], *TPR),
                vp_tp_r_node_mean=round(float(np.mean([t["vp_tp_r"] for t in nd])), 4) if nd else None,
                vp_cand_r_hist=hist([t["vp_cand_r"] for t in S if t["vp_cand_r"] is not None], *CR),
                vp_n_cand=dict(sorted(Counter(min(t["vp_n_cand"], 6) for t in S).items())),
                vp_n_cand_mean=round(float(np.mean([t["vp_n_cand"] for t in S])), 3),
                node_lt12pt=sum(1 for t in nd if abs(t["vp_tp_px"] - t["entry"]) < 12.0),
                node_lt12pt_share=round(sum(1 for t in nd if abs(t["vp_tp_px"] - t["entry"]) < 12.0) / max(1, len(nd)), 4),
                band_boundary=dict(cand_0p6_0p7=sum(1 for t in S if t["vp_cand_r"] is not None and 0.6 <= t["vp_cand_r"] < 0.7 - 1e-9),
                                   cand_2p0_2p5=sum(1 for t in S if t["vp_cand_r"] is not None and 2.0 + 1e-9 < t["vp_cand_r"] <= 2.5)),
                roll_evening=dict(n=sum(1 for t in S if roll_evening(t["fill"])),
                                  src=dict(Counter(t["vp_tp_src"] for t in S if roll_evening(t["fill"])))),
                roll_globex_day=dict(n=sum(1 for t in S if roll_group(t["fill"]) != "non_roll"),
                                     src=dict(Counter(t["vp_tp_src"] for t in S if roll_group(t["fill"]) != "non_roll"))),
                by_year={y: dict(Counter(t["vp_tp_src"] for t in S if t["fill"].year == y)) for y in range(2020, 2027)}
                if h == "ALL" else None)
    (RES / "firing.json").write_text(json.dumps(firing, indent=1, default=str))
    (RES / "engine_vs_levels.json").write_text(json.dumps(dict(
        note="engine = in-engine dev profile at the fill from the bars before the entry candle (NOT roll-adjusted); "
             "levels = Wave-L Levels(bars, rolls from counts.json).profile('dev', fill_dt - 1 min) (roll-adjusted). "
             "Candidates = dev POC + near HVN edges strictly beyond the line. Groups: roll_evening = a fill on one of "
             "the 17 roll dates at/after 18:00; roll_day_after = a later fill whose dev window [18:00, fill) contains "
             "the roll jump (London / NY next morning); non_roll = the rest (shift 0, must agree exactly).",
        roll_dates=[str(d) for d in roll_dates], engine_consistency=cons, fills_with_candidate_exactly_at_1R=exact1r,
        markets=agree), indent=1, default=str))

    # ---------------------------------------------------------------- 20-fill mechanics + definition sample (3.1)
    rng = random.Random(1)
    pick = []
    for m in ("ASIA", "LONDON"):
        for src in ("node", "1R"):
            pool = [t for t in REC[m] if t["vp_tp_src"] == src]
            pick += [(m, t) for t in rng.sample(pool, 5)]
    lines, rows, maxd, k_ok = [], [], {}, 0
    for m, t in pick:
        bb, prof, cands, out = store[(m, t["fill_dt"])]
        dev = sm.vp_dev_bars(bb)
        bp = brute_profile(dev)
        bh = brute_hvns(bp["prices"], bp["vols"])
        eh = [(n.price, n.lower_edge, n.upper_edge, n.strength) for n in prof.hvns()]
        d = dict(poc=abs(bp["poc"] - prof.poc), vah=abs(bp["vah"] - prof.vah), val=abs(bp["val"] - prof.val),
                 n_hvn=abs(len(bh) - len(eh)))
        if len(bh) == len(eh):
            d["hvn_peak"] = max([abs(a[0] - b[0]) for a, b in zip(bh, eh)] or [0.0])
            d["hvn_edges"] = max([max(abs(a[1] - b[1]), abs(a[2] - b[2])) for a, b in zip(bh, eh)] or [0.0])
        for kk, v in d.items():
            maxd[kk] = max(maxd.get(kk, 0.0), v)
        src2, tp2, c2 = decide(t["entry"], t["r"], t["side"], bp["poc"], bh)
        ok = (src2 == t["vp_tp_src"] and abs(tp2 - t["vp_tp_px"]) < 1e-9)
        k_ok += ok
        hv = "; ".join(f"{p:.2f}[{lo:.2f}-{hi:.2f}] s={s:.2f}" for p, lo, hi, s in eh)
        note = (f"{t['side']} line {t['entry']} stop {t['stop']} R {t['r']}; dev {dev[0].dt:%m-%d %H:%M}->{dev[-1].dt:%H:%M} "
                f"({len(dev)} bars) POC {prof.poc} VA [{prof.val},{prof.vah}]; HVN {hv}; candidates beyond line "
                f"{[round(x, 2) for x in cands]} (R {[round(abs(x - t['entry']) / t['r'], 3) for x in cands]}); "
                f"band [{0.7 * t['r']:.2f},{2.0 * t['r']:.2f}] pt; would-be {t['vp_tp_src']} tp {t['vp_tp_px']} "
                f"(vp_tp_r {t['vp_tp_r']}); independent: POC {bp['poc']} VA [{bp['val']},{bp['vah']}] "
                f"HVN peaks {[round(h[0], 2) for h in bh]} -> {src2} {tp2}")
        lines.append(f"{m:6s} {t['fill_dt'][:16]} {'y' if ok else 'N'} | {note}")
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market=m, side=t["side"], line=t["entry"],
                         stop=t["stop"], R=t["r"], dev_poc=prof.poc, dev_val=prof.val, dev_vah=prof.vah,
                         hvns=hv, candidates=";".join(f"{x:.2f}" for x in cands), vp_tp_src=t["vp_tp_src"],
                         would_be_tp=t["vp_tp_px"], vp_tp_r=t["vp_tp_r"], vp_cand_r=t["vp_cand_r"],
                         matches_idea="y" if ok else "n",
                         note=note + " | checked by code on the user's behalf; TradingView visual check not done"))
    p = HERE / "defsample" / "definition_sample_VP10.csv"
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    mech = dict(fills=len(pick), selection="5 node + 5 out-of-band (1R) per ASIA / LONDON from the REC lists, random.Random(1)",
                rederive_max_abs_diff=maxd, definition_tally=f"{k_ok}/{len(pick)}",
                tradingview_visual_check="not done", print=lines)
    (RES / "mechanics20.json").write_text(json.dumps(mech, indent=1, default=str))
    print("\n".join(lines))
    print("rederive max |diff|", maxd, "definition tally", f"{k_ok}/{len(pick)}")


if __name__ == "__main__":
    main()
