"""T46 Wave 1 — bars-only causal states / per-setup features and ext-flag files (PREREG.md §2, binding).

Reads ONLY setup_dt / fill_dt / side / market of the base trade lists (no outcome column is read).
Bars: 2019-12-01 -> 2026-10-02 (exclusive); Dec-2019 is look-back input only. Reserve never loaded.

  .venv/bin/python research/T46_ttrades_playbook/wave1/features.py

Bar codes: 0 = no flag, 1 = short, 2 = long, 3 = both. A flag file row = a run of equal non-zero codes over
consecutive bars inside the market's emit window, interval [t_first, t_last + 1 min).
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

LOAD_FROM = datetime(2019, 12, 1)
RESERVE = datetime(2026, 10, 2)
ENGINE_START = datetime(2020, 1, 1)
SPLIT = datetime(2023, 6, 1)
BASE = ROOT / "research" / "T45_range_used" / "runs"
CACHE = Path("/private/tmp/claude-501/-Users-eitanshtainkort-Documents-Backtesting/"
             "8f1e0341-ba23-4cc3-8c4a-13b68db2adbf/scratchpad/t46/bars.npz")
TICK = 0.25
MIN = np.timedelta64(1, "m")

# market -> (base list, emit window [start_min, end_min) of the clock day)
MARKETS = {"ASIA": ("OFF_asia", 20 * 60, 24 * 60), "LONDON": ("OFF_london", 2 * 60, 9 * 60 + 30),
           "NEWYORK": ("OFF_ny_c2", 9 * 60 + 30, 16 * 60), "NEWYORK_noc2": ("OFF_ny_noc2", 9 * 60 + 30, 16 * 60)}
SHORT, LONG, BOTH = 1, 2, 3


# ---------------------------------------------------------------------------------------------- bars
def load_bars():
    if CACHE.exists():
        z = np.load(CACHE)
        A = {k: z[k] for k in ("dt", "o", "h", "l", "c")}
    else:
        from scripts.bar_window import load_window, SOURCES
        bars, _ = load_window(LOAD_FROM, RESERVE, SOURCES)
        A = {"dt": np.array([b.dt for b in bars], dtype="datetime64[m]"),
             "o": np.array([b.o for b in bars]), "h": np.array([b.h for b in bars]),
             "l": np.array([b.l for b in bars]), "c": np.array([b.c for b in bars])}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        np.savez(CACHE, **A)
    assert A["dt"][-1] < np.datetime64(RESERVE, "m"), "reserve breached"
    return A


def td_of(dt):
    return (dt + np.timedelta64(6, "h")).astype("datetime64[D]")


def week_of(dt):
    """W-FRI week key of dt + 6h: the Friday that ends the week."""
    d = td_of(dt)
    days = d.view("int64")                                      # 1970-01-01 was a Thursday: Fri = 1 (mod 7)
    return d + ((1 - days % 7) % 7).astype("timedelta64[D]")


def minute_of_day(dt):
    return ((dt - dt.astype("datetime64[D]")) // MIN).astype(np.int64)


def groups(key):
    """starts/ends of consecutive runs of equal key (key is sorted in time)."""
    s = np.r_[0, np.flatnonzero(key[1:] != key[:-1]) + 1]
    e = np.r_[s[1:], len(key)]
    return s, e


# ---------------------------------------------------------------------------------------------- B2 / B4
def b2_depth(A, i, side):
    h, l = A["h"], A["l"]
    return int(round((h[i] - h[i - 1]) / TICK)) if side == "short" else int(round((l[i - 1] - l[i]) / TICK))


def b4_run(A, i, side):
    """Engine `_protected_swing` run (src/state_machine.py) on bars <= i: returns (len, body_max, body_first)."""
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    up = (lambda k: c[k] > o[k]) if side == "short" else (lambda k: c[k] < o[k])
    if up(i):
        end = i
    elif up(i - 1):
        end = i - 1
    else:
        return 0, None, None
    k = end
    while k - 1 >= 0 and up(k - 1):
        k -= 1
    ratio = [abs(c[j] - o[j]) / (h[j] - l[j]) if h[j] > l[j] else 0.0 for j in range(k, end + 1)]
    return end - k + 1, max(ratio), ratio[0]


# ---------------------------------------------------------------------------------------------- C3 replica
def c3_replica(A, i_from=None, i_to=None):
    """Replica of StateMachine._fvg_advance / _fvg_feat_from (fvg_side_mode any), fed every bar from the
    engine's first bar. Per bar i (state standing BEFORE bar i): gating gap lo/hi/kind(1 down, 2 up, 0 none)/
    t3 index and its n_ce / n_in counts over bars strictly between candle 3 and i."""
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    N = len(c) if i_to is None else i_to
    i0 = int(np.searchsorted(A["dt"], np.datetime64(ENGINE_START, "m"))) if i_from is None else i_from
    G = {k: np.full(N, np.nan) for k in ("lo", "hi")}
    kind = np.zeros(N, np.int8); t3 = np.full(N, -1, np.int64)
    nce = np.zeros(N, np.int32); nin = np.zeros(N, np.int32)
    # slot = [lo, hi, t3_idx, broken, nce, nin]
    down = up = None
    for i in range(i0, N):
        g = None; gk = 0
        if down is not None and (up is None or down[2] > up[2]):
            g, gk = down, 1
        elif up is not None:
            g, gk = up, 2
        if g is not None and not g[3]:
            G["lo"][i], G["hi"][i] = g[0], g[1]; kind[i] = gk; t3[i] = g[2]; nce[i] = g[4]; nin[i] = g[5]
        ci = c[i]
        if down is not None and not down[3]:
            if ci > down[1]:
                down[3] = True
            else:
                if ci > (down[0] + down[1]) / 2:
                    down[4] += 1
                if down[0] <= ci <= down[1]:
                    down[5] += 1
        if up is not None and not up[3]:
            if ci < up[0]:
                up[3] = True
            else:
                if ci < (up[0] + up[1]) / 2:
                    up[4] += 1
                if up[0] <= ci <= up[1]:
                    up[5] += 1
        if i - i0 >= 2:
            j = i - 2
            if h[i] < l[j]:
                down = [h[i], l[j], i, False, 0, 0]
            elif l[i] > h[j]:
                up = [h[j], l[i], i, False, 0, 0]
    return G["lo"], G["hi"], kind, t3, nce, nin


# ---------------------------------------------------------------------------------------------- day / week tables
def td_table(A):
    td = td_of(A["dt"])
    s, e = groups(td)
    return dict(td=td, s=s, e=e, key=td[s], H=np.maximum.reduceat(A["h"], s), L=np.minimum.reduceat(A["l"], s),
                C=A["c"][e - 1], lab=np.repeat(np.arange(len(s)), e - s))


def week_table(A):
    wk = week_of(A["dt"])
    s, e = groups(wk)
    return dict(wk=wk, s=s, e=e, H=np.maximum.reduceat(A["h"], s), L=np.minimum.reduceat(A["l"], s),
                lab=np.repeat(np.arange(len(s)), e - s))


def running_hl(h, l, s, e):
    rh = np.empty_like(h); rl = np.empty_like(l)
    for a, b in zip(s, e):
        rh[a:b] = np.maximum.accumulate(h[a:b]); rl[a:b] = np.minimum.accumulate(l[a:b])
    return rh, rl


def first_cross(flag, s, e):
    """per bar: index of the first True in its group up to and including the bar (-1 none)."""
    out = np.full(len(flag), -1, np.int64)
    for a, b in zip(s, e):
        f = flag[a:b]
        if f.any():
            k = a + int(np.argmax(f))
            out[k:b] = k
    return out


# ---------------------------------------------------------------------------------------------- A1 / A5 / A2 / A4
def a1_codes(A, D):
    """Per TD bias (+1/-1/0) for primary, cousin (failure-to-displace only), closure-only report row."""
    n = len(D["s"])
    prim = np.zeros(n, np.int8); cou = np.zeros(n, np.int8); clo = np.zeros(n, np.int8)
    for k in range(2, n):
        P, P2 = k - 1, k - 2
        C, HP, LP, H2, L2 = D["C"][P], D["H"][P], D["L"][P], D["H"][P2], D["L"][P2]
        closure = 1 if C > H2 else (-1 if C < L2 else 0)
        fail = 0
        if closure == 0:
            if HP > H2 and LP >= L2:
                fail = -1
            elif LP < L2 and HP <= H2:
                fail = 1
        prim[k] = closure if closure else fail
        cou[k] = fail
        clo[k] = closure
    return prim, cou, clo


def bias_to_code(b):
    return np.where(b == 1, SHORT, np.where(b == -1, LONG, 0)).astype(np.int8)


def a5_codes(A, D, W):
    """Per TD weekly bias from completed TDs of the same week before it (daily-close confirmation)."""
    n = len(D["s"])
    wk_of_td = W["lab"][D["s"]]
    out = np.zeros(n, np.int8)
    PWH = np.r_[np.nan, W["H"][:-1]]; PWL = np.r_[np.nan, W["L"][:-1]]
    for k in range(n):
        w = wk_of_td[k]
        if w == 0:
            continue
        prev = [j for j in range(max(0, k - 7), k) if wk_of_td[j] == w]
        if not prev:
            continue
        WH = max(D["H"][j] for j in prev); WL = min(D["L"][j] for j in prev); C = D["C"][prev[-1]]
        ph, pl = PWH[w], PWL[w]
        th, tl = WH > ph, WL < pl
        if th == tl:
            continue
        if tl:
            out[k] = 1 if C > pl else -1
        else:
            out[k] = -1 if C < ph else 1
    return out


def draw_code(TH, TL, c, Hlev, Llev, last_low=None):
    """A2 rule per bar: +1 / -1 / 0. last_low (report row): when both taken, True if the low was taken last."""
    d = np.zeros(len(c), np.int8)
    tl_only = TL & ~TH; th_only = TH & ~TL
    d[tl_only] = np.where(c[tl_only] > Llev[tl_only], 1, -1)
    d[th_only] = np.where(c[th_only] < Hlev[th_only], -1, 1)
    if last_low is not None:
        both = TH & TL
        bl = both & last_low; bh = both & ~last_low
        d[bl] = np.where(c[bl] > Llev[bl], 1, -1)
        d[bh] = np.where(c[bh] < Hlev[bh], -1, 1)
    return d


def a2_arrays(A, D, W):
    h, l, c = A["h"], A["l"], A["c"]
    lab = D["lab"]
    PDH = np.r_[np.nan, D["H"][:-1]][lab]; PDL = np.r_[np.nan, D["L"][:-1]][lab]
    rh, rl = running_hl(h, l, D["s"], D["e"])
    TH = rh > PDH; TL = rl < PDL                      # NaN -> False on the first TD
    fh = first_cross(TH, D["s"], D["e"]); fl = first_cross(TL, D["s"], D["e"])
    prim = draw_code(TH, TL, c, PDH, PDL)
    last = draw_code(TH, TL, c, PDH, PDL, last_low=fl > fh)
    wl = W["lab"]
    PWH = np.r_[np.nan, W["H"][:-1]][wl]; PWL = np.r_[np.nan, W["L"][:-1]][wl]
    wrh, wrl = running_hl(h, l, W["s"], W["e"])
    pw = draw_code(wrh > PWH, wrl < PWL, c, PWH, PWL)
    return dict(a2=prim, a2_rep_last=last, a2_cousin_pw=pw, PDH=PDH, PDL=PDL, TH=rh, TL=rl)


def anchor_open(A, D, clock_min):
    """per bar: open of the first bar of its TD at/after the anchor clock time (NaN if the bar precedes it)."""
    dt, o = A["dt"], A["o"]
    out = np.full(len(dt), np.nan); aidx = np.full(len(dt), -1, np.int64)
    for k, (a, b) in enumerate(zip(D["s"], D["e"])):
        day = D["key"][k]
        base = (day - np.timedelta64(1, "D")) if clock_min >= 18 * 60 else day
        t = base.astype("datetime64[m]") + np.timedelta64(int(clock_min), "m")
        j = a + int(np.searchsorted(dt[a:b], t))
        if j < b:
            out[j:b] = o[j]; aidx[j:b] = j
    return out, aidx


# ---------------------------------------------------------------------------------------------- A3
A3_RANGES = {   # market -> anchor clock (state start), R primary (offset_from, offset_to) minutes rel. anchor, cousin
    "ASIA": (20 * 60, (-240, 0), "prev_rth"),
    "LONDON": (0, (-240, 0), (-360, 120)),
    "NEWYORK": (9 * 60 + 30, (-450, 0), (-930, 0)),
}


def a3_arrays(A, market, cousin=False):
    """Per bar of the market's emit window: state (0 none, 1 ACC, 2 dir+1, 3 dir-1), first-excursion dir, R."""
    dt, h, l, c = A["dt"], A["h"], A["l"], A["c"]
    N = len(dt)
    anchor_min, rp, rc = A3_RANGES[market]
    mk = "NEWYORK" if market.startswith("NEWYORK") else market
    _, w0, w1 = MARKETS[mk]
    state = np.zeros(N, np.int8); first = np.zeros(N, np.int8)
    Rlo = np.full(N, np.nan); Rhi = np.full(N, np.nan); exdt = np.full(N, -1, np.int64)
    days = np.unique(dt.astype("datetime64[D]"))
    rth_end = None
    if cousin and rc == "prev_rth":
        mod = minute_of_day(dt)
        rth = (mod >= 570) & (mod < 960)
        rdays = np.unique(dt[rth].astype("datetime64[D]"))
    for d in days:
        anchor = d.astype("datetime64[m]") + np.timedelta64(anchor_min, "m")
        ws = d.astype("datetime64[m]") + np.timedelta64(w0, "m")
        we = d.astype("datetime64[m]") + np.timedelta64(w1, "m")
        rng = rp if not cousin else rc
        if rng == "prev_rth":
            k = np.searchsorted(rdays, d, side="right") - 1     # latest RTH day <= d (its RTH ends 16:00 < 20:00)
            if k < 0:
                continue
            rd = rdays[k].astype("datetime64[m]")
            r0, r1 = rd + np.timedelta64(570, "m"), rd + np.timedelta64(960, "m")
            st = anchor
        else:
            r0, r1 = anchor + np.timedelta64(rng[0], "m"), anchor + np.timedelta64(rng[1], "m")
            st = max(anchor, r1)            # London cousin: R runs to 02:00 -> no excursion possible before it
        a, b = np.searchsorted(dt, [r0, r1])
        if b <= a:
            continue
        hi, lo = h[a:b].max(), l[a:b].min()
        s0, s1 = np.searchsorted(dt, [st, we])
        e0 = max(s0, int(np.searchsorted(dt, ws)))
        if s1 <= s0:
            continue
        hh, ll, cc = h[s0:s1], l[s0:s1], c[s0:s1]
        xh, xl = hh > hi, ll < lo
        sd = np.zeros(s1 - s0, np.int8)            # 1 hi, 2 lo
        sd[xh & ~xl] = 1; sd[xl & ~xh] = 2
        bth = xh & xl
        if bth.any():
            eh, el = hh - hi, lo - ll
            mid = (hi + lo) / 2
            sd[bth & (eh > el)] = 1; sd[bth & (el > eh)] = 2
            tie = bth & (eh == el)
            sd[tie & (cc < mid)] = 2; sd[tie & (cc >= mid)] = 1
        idx = np.where(sd > 0, np.arange(s1 - s0), -1)
        last = np.maximum.accumulate(idx)
        lastside = np.where(last >= 0, sd[np.maximum(last, 0)], 0)
        fi = int(np.argmax(sd > 0)) if (sd > 0).any() else -1
        def dirs(side):
            dd = np.zeros(s1 - s0, np.int8)
            m_lo = side == 2; m_hi = side == 1
            dd[m_lo] = np.where(cc[m_lo] > lo, 2, 3)       # 2 = dir +1, 3 = dir -1
            dd[m_hi] = np.where(cc[m_hi] < hi, 3, 2)
            dd[side == 0] = 1                               # ACC
            return dd
        stt = dirs(lastside)
        fside = np.zeros(s1 - s0, np.int8)
        if fi >= 0:
            fside[fi:] = sd[fi]
        fst = dirs(fside)
        sl = slice(e0, s1); off = e0 - s0
        state[sl] = stt[off:]; first[sl] = fst[off:]
        Rlo[sl] = lo; Rhi[sl] = hi
        exdt[sl] = np.where(last[off:] >= 0, s0 + last[off:], -1)
    return dict(state=state, first=first, Rlo=Rlo, Rhi=Rhi, ex=exdt)


def a3_code(state, part):
    """part: package | dir | acc."""
    code = np.zeros(len(state), np.int8)
    if part in ("package", "acc"):
        code[state == 1] = BOTH
    if part in ("package", "dir"):
        code[state == 2] = SHORT; code[state == 3] = LONG
    return code


# ---------------------------------------------------------------------------------------------- flag files
def write_flags(path, dt, code, mask, label):
    cc = np.where(mask, code, 0)
    s, e = groups(cc)
    side = {SHORT: "short", LONG: "long", BOTH: "both"}
    rows = 0
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["start_et", "end_et", "side", "label"])
        for a, b in zip(s, e):
            if cc[a] == 0:
                continue
            # a run must not jump across a missing stretch of the window: split on gaps > 1 min
            seg = np.r_[a, a + 1 + np.flatnonzero(np.diff(dt[a:b]) > MIN), b]
            for x, y in zip(seg[:-1], seg[1:]):
                w.writerow([str(dt[x].astype(datetime)), str((dt[y - 1] + MIN).astype(datetime)), side[cc[a]], label])
                rows += 1
    return rows


def write_setup_flags(path, rows, label):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["start_et", "end_et", "side", "label"])
        for s, side in rows:
            t = datetime.fromisoformat(s)
            w.writerow([str(t), str((np.datetime64(t, "m") + MIN).astype(datetime)), side, label])


def code_matches(code, side):
    return code == BOTH or (code == SHORT and side == "short") or (code == LONG and side == "long")


def setups(name):
    return [dict(setup=r["setup_dt"], fill=r["fill_dt"], side=r["side"], market=r["market"])
            for r in csv.DictReader(open(BASE / f"{name}.csv"))]


# ---------------------------------------------------------------------------------------------- main
def compute_all(A):
    """Every bar-level code array (whole stream) + the tables, for the flag files and the leak test."""
    D = td_table(A); W = week_table(A)
    lab = D["lab"]
    p, cou, clo = a1_codes(A, D)
    out = {"D": D, "W": W}
    out["a1_flag"] = bias_to_code(p)[lab]; out["a1_cousin"] = bias_to_code(cou)[lab]
    out["a1_rep_closure"] = bias_to_code(clo)[lab]; out["a1_bias"] = p[lab]
    a5 = a5_codes(A, D, W)
    out["a5_flag"] = bias_to_code(a5)[lab]; out["a5_wbias"] = a5[lab]
    a2 = a2_arrays(A, D, W)
    out["a2"] = a2
    out["a2_flag"] = bias_to_code(a2["a2"]); out["a2_cousin_pw"] = bias_to_code(a2["a2_cousin_pw"])
    out["a2_rep_last"] = bias_to_code(a2["a2_rep_last"])
    c = A["c"]
    for mk, prim, cous in (("ASIA", 18 * 60, 20 * 60), ("LONDON", 0, 2 * 60), ("NEWYORK", 9 * 60 + 30, 8 * 60 + 30)):
        for tag, cm in (("a4", prim), ("a4c", cous)):
            O, _ = anchor_open(A, D, cm)
            code = np.where(c < O, SHORT, np.where(c > O, LONG, 0)).astype(np.int8)
            out[f"{tag}_{mk}"] = code; out[f"{tag}_O_{mk}"] = O
        for tag, cz in (("a3", False), ("a3c1", True)):
            out[f"{tag}_{mk}"] = a3_arrays(A, mk, cousin=cz)
    return out


def market_mask(dt, mk):
    _, w0, w1 = MARKETS[mk]
    m = minute_of_day(dt)
    return (m >= w0) & (m < w1)


def main():
    A = load_bars()
    dt = A["dt"]
    print("bars", len(dt), dt[0], dt[-1], flush=True)
    # 1m label = OPEN minute: a trading day's first bar is 18:00 (Sunday open)
    sun = [x for x in dt[:20000] if x.astype(datetime).weekday() == 6]
    print("first Sunday bar:", sun[0] if sun else None)
    F = compute_all(A)
    print("states done", flush=True)
    lo, hi, kind, t3, nce, nin = c3_replica(A)
    print("c3 replica done", flush=True)
    np.savez(CACHE.parent / "c3.npz", lo=lo, hi=hi, kind=kind, t3=t3, nce=nce, nin=nin)
    c3code = np.where((kind > 0) & (nce >= 1), BOTH, 0).astype(np.int8)
    c3cou = np.where((kind > 0) & (nce >= 2), BOTH, 0).astype(np.int8)
    c3nin = np.where((kind > 0) & (nin >= 1), BOTH, 0).astype(np.int8)

    fl = HERE / "flags"; fl.mkdir(exist_ok=True)
    counts = {}
    nflag_rows = {}
    for mk, (name, _, _) in MARKETS.items():
        S = setups(name)
        base_mk = "NEWYORK" if mk.startswith("NEWYORK") else mk
        mask = market_mask(dt, mk)
        idx = np.searchsorted(dt, np.array([s["setup"] for s in S], dtype="datetime64[m]"))
        assert all(dt[i] == np.datetime64(s["setup"], "m") for i, s in zip(idx, S))
        a3 = F[f"a3_{base_mk}"]; a3c = F[f"a3c1_{base_mk}"]
        bar_specs = {   # file stem -> (code array, label)
            "C3": (c3code, "c3_nce1"), "C3_cousin": (c3cou, "c3_nce2"), "C3_rep_nin": (c3nin, "c3_nin1"),
            "A3": (a3_code(a3["state"], "package"), "a3_pkg"), "A3_c1": (a3_code(a3c["state"], "package"), "a3_pkg_alt"),
            "A3_c2": (a3_code(a3["state"], "dir"), "a3_dir"), "A3_rep_acc": (a3_code(a3["state"], "acc"), "a3_acc"),
            "A3_rep_first": (a3_code(a3["first"], "package"), "a3_first"),
            "A1": (F["a1_flag"], "a1"), "A1_cousin": (F["a1_cousin"], "a1_fail"), "A1_rep_closure": (F["a1_rep_closure"], "a1_close"),
            "A2": (F["a2_flag"], "a2"), "A2_cousin_pw": (F["a2_cousin_pw"], "a2_pw"), "A2_rep_last": (F["a2_rep_last"], "a2_last"),
            "A5": (F["a5_flag"], "a5"),
            "A4": (F[f"a4_{base_mk}"], "a4"), "A4_cousin": (F[f"a4c_{base_mk}"], "a4_sess"),
        }
        rows = []
        per_setup = {k: [] for k in ("B2", "B2_cousin", "B4", "B4_cousin", "B4_rep_norun", "B4_rep_first")}
        for i, s in zip(idx, S):
            sd = s["side"]
            dep = b2_depth(A, i, sd)
            rl, bmax, bfirst = b4_run(A, i, sd)
            r = dict(setup_dt=s["setup"], fill_dt=s["fill"], market=s["market"], side=sd,
                     half="IS" if datetime.fromisoformat(s["fill"]) < SPLIT else "HO")
            r.update(depth_ticks=dep, b2_flag=int(dep <= 1), b2_cousin=int(dep <= 3))
            r.update(b4_run_len=rl, b4_body_max="" if bmax is None else round(bmax, 4),
                     b4_body_first="" if bfirst is None else round(bfirst, 4),
                     b4_flag=int(rl == 0 or bmax < 0.5), b4_cousin=int(rl == 0 or bmax < 0.6),
                     b4_rep_norun=int(rl == 0), b4_rep_first=int(rl == 0 or bfirst < 0.5))
            for k in per_setup:
                col = {"B2": "b2_flag", "B2_cousin": "b2_cousin", "B4": "b4_flag", "B4_cousin": "b4_cousin",
                       "B4_rep_norun": "b4_rep_norun", "B4_rep_first": "b4_rep_first"}[k]
                if r[col]:
                    per_setup[k].append((s["setup"], sd))
            g = kind[i] > 0
            r.update(fvg_lo="" if not g else lo[i], fvg_hi="" if not g else hi[i],
                     fvg_kind={0: "", 1: "down", 2: "up"}[int(kind[i])],
                     fvg_t3="" if not g else str(dt[t3[i]].astype(datetime)), n_ce=int(nce[i]) if g else "",
                     n_in=int(nin[i]) if g else "",
                     fvg_in=int(g and lo[i] <= A["c"][i] <= hi[i]),
                     c3_flag=int(g and nce[i] >= 1), c3_cousin=int(g and nce[i] >= 2), c3_rep_nin=int(g and nin[i] >= 1))
            st = {0: "", 1: "ACC", 2: "+1", 3: "-1"}
            r.update(a3_R_lo=a3["Rlo"][i], a3_R_hi=a3["Rhi"][i],
                     a3_last_exc_dt="" if a3["ex"][i] < 0 else str(dt[a3["ex"][i]].astype(datetime)),
                     a3_state=st[int(a3["state"][i])], a3_state_c1=st[int(a3c["state"][i])],
                     a3_state_first=st[int(a3["first"][i])])
            k = F["D"]["lab"][i]
            D = F["D"]
            r.update(a1_bias=int(F["a1_bias"][i]), a1_PDC=D["C"][k - 1], a1_HP=D["H"][k - 1], a1_LP=D["L"][k - 1],
                     a1_PD2H=D["H"][k - 2], a1_PD2L=D["L"][k - 2])
            a2 = F["a2"]
            r.update(a2_draw=int(a2["a2"][i]), a2_PDH=a2["PDH"][i], a2_PDL=a2["PDL"][i], a2_TH=a2["TH"][i], a2_TL=a2["TL"][i],
                     a2_pw_draw=int(a2["a2_cousin_pw"][i]))
            r.update(a5_wbias=int(F["a5_wbias"][i]))
            O = F[f"a4_O_{base_mk}"][i]
            r.update(a4_O=O, a4_diff=round(A["c"][i] - O, 2), a4_O_sess=F[f"a4c_O_{base_mk}"][i])
            for stem, (code, _) in bar_specs.items():
                r[stem.lower() + "__flag"] = int(code_matches(code[i], sd))
            rows.append(r)
        # flag files
        for stem, (code, label) in bar_specs.items():
            nflag_rows[f"{stem}_{mk}"] = write_flags(fl / f"{stem}_{mk}.csv", dt, code, mask, label)
        for stem, lst in per_setup.items():
            write_setup_flags(fl / f"{stem}_{mk}.csv", lst, stem.lower())
        with open(HERE / f"features_{mk}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        # counts (flag columns only)
        cm = {}
        flagcols = [k for k in rows[0] if k.endswith("__flag")] + ["b2_flag", "b2_cousin", "b4_flag", "b4_cousin",
                                                                   "b4_rep_norun", "b4_rep_first", "c3_flag", "c3_cousin",
                                                                   "c3_rep_nin"]
        for col in flagcols:
            d = {}
            for h in ("ALL", "IS", "HO"):
                R = [r for r in rows if h == "ALL" or r["half"] == h]
                k = sum(r[col] for r in R)
                d[h] = dict(n=len(R), k=k, share=round(k / max(1, len(R)), 4),
                            long=sum(r[col] for r in R if r["side"] == "long"),
                            short=sum(r[col] for r in R if r["side"] == "short"))
            cm[col] = d
        cm["coverage"] = dict(
            b4_norun_share=round(sum(r["b4_rep_norun"] for r in rows) / len(rows), 4),
            a3_state_share={s_: round(sum(r["a3_state"] == s_ for r in rows) / len(rows), 4) for s_ in ("ACC", "+1", "-1", "")},
            a3_c1_state_share={s_: round(sum(r["a3_state_c1"] == s_ for r in rows) / len(rows), 4) for s_ in ("ACC", "+1", "-1", "")},
            a1_bias_share={str(b): round(sum(r["a1_bias"] == b for r in rows) / len(rows), 4) for b in (-1, 0, 1)},
            a5_bias_share={str(b): round(sum(r["a5_wbias"] == b for r in rows) / len(rows), 4) for b in (-1, 0, 1)},
            fvg_in_share=round(sum(r["fvg_in"] for r in rows) / len(rows), 4),
            depth_hist={str(d_): sum(r["depth_ticks"] == d_ for r in rows) for d_ in range(1, 9)})
        counts[mk] = cm
        print(mk, "done", len(rows), flush=True)
    # TD-level coverage for A1
    D = F["D"]
    p, _, _ = a1_codes(A, D)
    counts["A1_td_share_nonzero"] = round(float((p != 0).mean()), 4)
    # C1 stage-0 slice counts (setup/fill times only)
    def slice_counts(name, t0, t1):
        S = setups(name); out = {}
        for h in ("ALL", "IS", "HO"):
            R = [s for s in S if h == "ALL" or (datetime.fromisoformat(s["fill"]) < SPLIT) == (h == "IS")]
            k = [s for s in R if t0 <= s["setup"][11:16] < t1 and s["fill"][11:16] < t1]
            out[h] = dict(n=len(R), k=len(k), share=round(len(k) / max(1, len(R)), 4),
                          long=sum(s["side"] == "long" for s in k), short=sum(s["side"] == "short" for s in k))
        return out
    counts["C1_s0"] = {"NY_c2_10_11": slice_counts("OFF_ny_c2", "10:00", "11:00"),
                       "NY_c2_1030_1130": slice_counts("OFF_ny_c2", "10:30", "11:30"),
                       "LONDON_03_04": slice_counts("OFF_london", "03:00", "04:00"),
                       "NY_noc2_10_11": slice_counts("OFF_ny_noc2", "10:00", "11:00")}
    counts["flag_file_rows"] = nflag_rows
    (HERE / "counts.json").write_text(json.dumps(counts, indent=1, default=str))
    print("wrote counts.json")


if __name__ == "__main__":
    main()
