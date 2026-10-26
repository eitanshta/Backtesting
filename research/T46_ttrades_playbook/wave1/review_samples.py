"""T46 W1 step 4: definition-sample review aid. For each sampled London trade, re-derives the entry's levels by a
SEPARATE direct scan of the raw bars (no code shared with features.py beyond the bar loader), prints them, and
fills `note` + a machine `matches_idea` (y when the direct scan agrees with the flag and the rule reads as the idea).
No outcome column is read."""
import csv, sys
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from features import load_bars
A = load_bars(); dt = A["dt"].astype("datetime64[m]")
o, h, l, c = A["o"], A["h"], A["l"], A["c"]
FE = {r["setup_dt"] + r["side"]: r for r in csv.DictReader(open(HERE / "features_LONDON.csv"))}

def ix(t): return int(np.searchsorted(dt, np.datetime64(t, "m")))
def td_bounds(t):      # TD containing t: [D-1 18:00, D 17:00)
    D = (t + timedelta(hours=6)).date()
    return datetime.combine(D, datetime.min.time()) - timedelta(hours=6), datetime.combine(D, datetime.min.time()) + timedelta(hours=17)
def prev_td(t):
    a, _ = td_bounds(t); j = ix(a) - 1          # last bar before this TD
    return td_bounds(dt[j].astype(datetime))
def hl(a, b, upto=None):
    i, j = ix(a), ix(b) if upto is None else upto
    return h[i:j].max(), l[i:j].min(), c[j - 1], j - i

def review(e, r):
    t = datetime.fromisoformat(r["setup_dt"]); i = ix(t); sd = r["side"]; F = FE[r["setup_dt"] + sd]
    flag = r["flagged"] == "1"
    if e == "B2":
        d = (h[i] - h[i-1]) / .25 if sd == "short" else (l[i-1] - l[i]) / .25
        ok = (round(d) <= 1) == flag
        return ok, f"{sd} S.h {h[i]} prev.h {h[i-1]} S.l {l[i]} prev.l {l[i-1]} depth {d:.0f}t"
    if e == "C3":
        lo_, hi_, k = float(F["fvg_lo"]), float(F["fvg_hi"]), F["fvg_kind"]; t3 = ix(datetime.fromisoformat(F["fvg_t3"]))
        ce = (lo_ + hi_) / 2
        between = c[t3 + 1:i]
        n = int((between > ce).sum()) if k == "down" else int((between < ce).sum())
        ok = (n >= 1) == flag and lo_ <= c[i] <= hi_
        return ok, f"{k} gap [{lo_},{hi_}] CE {ce} formed {F['fvg_t3'][5:16]}; closes beyond CE before S: {n}; S.c {c[i]}"
    if e == "A3":
        a = datetime.combine(t.date(), datetime.min.time()) - timedelta(hours=4)
        Rh, Rl, _, nb = hl(a, a + timedelta(hours=4))
        s0 = ix(a + timedelta(hours=4)); last = None
        for j in range(s0, i + 1):
            up, dn = h[j] > Rh, l[j] < Rl
            if up or dn:
                last = ("hi" if (up and not dn) or (up and dn and h[j] - Rh > Rl - l[j]) else "lo", j)
        if last is None: st = "ACC"
        elif last[0] == "lo": st = "+1" if c[i] > Rl else "-1"
        else: st = "-1" if c[i] < Rh else "+1"
        exp = st == "ACC" or (st == "+1" and sd == "short") or (st == "-1" and sd == "long")
        ok = exp == flag and st == F["a3_state"]
        lx = "" if last is None else f"last exc {last[0]} @ {str(dt[last[1]])[11:16]}"
        return ok, f"Asia R [{Rl},{Rh}] ({nb} bars); {lx}; S.c {c[i]}; state {st}; {sd}"
    if e == "A1":
        p0, p1 = prev_td(t); q0, q1 = prev_td(p0 + timedelta(hours=1))
        HP, LP, C, _ = hl(p0, p1); H2, L2, _, _ = hl(q0, q1)
        if C > H2: b = 1
        elif C < L2: b = -1
        elif HP > H2 and LP >= L2: b = -1
        elif LP < L2 and HP <= H2: b = 1
        else: b = 0
        ok = ((b == 1 and sd == "short") or (b == -1 and sd == "long")) == flag and b == int(F["a1_bias"])
        return ok, f"P {p1.date()} H {HP} L {LP} C {C}; P2 H {H2} L {L2}; bias {b:+d}; {sd}"
    if e == "A2":
        a, _ = td_bounds(t); p0, p1 = prev_td(t)
        PH, PL, _, _ = hl(p0, p1); TH, TL = h[ix(a):i + 1].max(), l[ix(a):i + 1].min()
        th, tl = TH > PH, TL < PL
        if th == tl: d = 0
        elif tl: d = 1 if c[i] > PL else -1
        else: d = -1 if c[i] < PH else 1
        ok = ((d == 1 and sd == "short") or (d == -1 and sd == "long")) == flag
        return ok, f"PDH {PH} PDL {PL}; today H {TH} L {TL}; S.c {c[i]}; draw {d:+d}; {sd}"
    if e == "B4":
        up = (lambda k: c[k] > o[k]) if sd == "short" else (lambda k: c[k] < o[k])
        end = i if up(i) else (i - 1 if up(i - 1) else None)
        if end is None:
            ok = flag; return ok, f"{sd}: S and prev not {'up' if sd=='short' else 'down'}-close -> no OB run"
        k = end
        while up(k - 1): k -= 1
        rat = [abs(c[j] - o[j]) / (h[j] - l[j]) if h[j] > l[j] else 0 for j in range(k, end + 1)]
        ok = (max(rat) < .5) == flag
        return ok, f"{sd}: run {str(dt[k])[11:16]}-{str(dt[end])[11:16]} ({end-k+1} bars) body ratios {[round(x,2) for x in rat]}"
    if e == "A5":
        a, _ = td_bounds(t); D = (t + timedelta(hours=6)).date()
        mon = D - timedelta(days=D.weekday()); ws = datetime.combine(mon, datetime.min.time()) - timedelta(hours=6)
        pws = ws - timedelta(days=7)
        PWH, PWL, _, _ = hl(pws, ws)
        if ix(ws) >= ix(a): return (not flag), "first TD of the week -> 0"
        WH, WL, C, _ = hl(ws, a)
        th, tl = WH > PWH, WL < PWL
        if th == tl: b = 0
        elif tl: b = 1 if C > PWL else -1
        else: b = -1 if C < PWH else 1
        ok = ((b == 1 and sd == "short") or (b == -1 and sd == "long")) == flag
        return ok, f"PWH {PWH} PWL {PWL}; week so far H {WH} L {WL} last close {C}; wbias {b:+d}; {sd}"
    if e == "A4":
        a = datetime.combine(t.date(), datetime.min.time()); j = ix(a); O = o[j]
        ok = ((c[i] < O and sd == "short") or (c[i] > O and sd == "long")) == flag
        return ok, f"00:00 open {O} ({str(dt[j])[11:16]}); S.c {c[i]}; {sd}"

tot = {}
for e in ("B2", "C3", "A3", "A1", "A2", "B4", "A5", "A4"):
    p = HERE / "defsample" / f"definition_sample_{e}.csv"
    rows = list(csv.DictReader(open(p)))
    k = 0
    print(f"\n=== {e}")
    for r in rows:
        ok, note = review(e, r)
        r["matches_idea"] = "y" if ok else "n"; r["note"] = note; k += ok
        print(f" {r['flagged']} {r['setup_dt'][:16]} {'y' if ok else 'N'} | {note}")
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    tot[e] = f"{k}/{len(rows)}"
print(tot)
