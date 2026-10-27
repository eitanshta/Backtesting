"""T47 Wave G.1 (VP-X2) — reclaim as STOP-TIGHTENING, a re-score screen on the BASE trade lists (PREREG_G §G.1).

  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx2.py identity
  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx2.py partA        # stops, fractions, sample, null
  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx2.py partB        # the re-scores (outcomes)

Walk (rescore_vpx1's, generalised): each OFF trade (runs/F1/OFF_<m>.csv) on the engine's bars by the engine's rules
(stop on the fill bar, fill-bar target deferred; per bar: gap > 90 min -> flatten at the prior close; outside the
flatten window -> flatten at the open; SL; TP (1R of the ORIGINAL R); hold cap 480). Tightening: at the walked bar
whose offset after the fill bar is k (the reclaim bar b), AFTER b's own stop / target checks, the stop becomes
new_stop for bars b+1 onward. A stop exit at the tightened stop books rr = signed move / ORIGINAL R (kind SL_tight;
outcome loss if rr < 0 else flatten). Net R with the t27_c1 friction on the original R.
Rules (fired trades of runs/F1/REC_<m>.csv = accept, confirm 1; RECX_<m>.csv = recross for cousin b):
  primary  new stop = reclaim bar's adverse extreme +/- 1 tick (short b.high + .25, long b.low - .25), never beyond
           the original stop (else unchanged)
  (a)      new stop = poc_b +/- 1 tick (developing POC through b: PaperSimEngine._vpx_dev_poc), capped likewise
  (b)      the RECX fired set with the primary rule
  fast     the primary rule only when bars-to-reclaim <= 5
  buf3     the primary rule with a 3-pt buffer
Null: the primary's (bars-to-reclaim, fraction) pairs reassigned to a random equal-size subset of each half x side
stratum; an assigned trade's stop is moved to entry +/- fraction x R at that offset if still open; 1,000 draws, seed 1.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from scripts.bar_window import load_window, SOURCES, FR      # noqa: E402
from src.sessions import flatten_pred                         # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
GAP = timedelta(minutes=90)
MAX_HOLD = 480
TICK = 0.25
RUNS, RES = HERE / "runs" / "F1", HERE / "results" / "G"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
HALVES = ("ALL", "IS", "HO")


def net_of(rr, outcome, r):
    r_usd = r * FR["point_value"]
    sf = 1.0 if outcome in ("loss", "flatten") else 0.0
    return rr - (FR["commission_rt"] + FR["slippage_ticks"] * FR["tick"] * FR["point_value"] * sf) / r_usd


class Walker:
    def __init__(self):
        bars, _ = load_window(datetime(2020, 1, 1), RESERVE, SOURCES)
        assert bars[-1].dt < RESERVE, "reserve breached"
        self.B = bars
        self.pos = {b.dt: i for i, b in enumerate(bars)}

    def walk(self, t, in_day, k=None, new_stop=None, mkt_fix=False):
        """(outcome, exit_kind, rr, exit_dt); with k / new_stop the stop is moved after the k-th bar after the fill.
        mkt_fix: a new stop that the k-th bar's CLOSE is already at / through (a stop that could not rest) exits at
        the next bar's OPEN (kind SL_tight_mkt) instead of being booked at the stop price."""
        B, k0, e, sd, r = self.B, self.pos[t["fill"]], t["entry"], t["side"], t["r"]
        stop, tp = t["stop"], (e - r if sd == "short" else e + r)
        f = B[k0]
        if (f.h >= stop) if sd == "short" else (f.l <= stop):
            return ("loss", "SL", -1.0, f.dt)
        mv = lambda px: ((e - px) if sd == "short" else (px - e)) / r
        span, kk, tight, mkt = 1, k0, False, False
        while True:
            kk += 1
            if kk >= len(B):
                return ("flatten", "data_end", mv(B[kk - 1].c), B[kk - 1].dt)
            b, pv = B[kk], B[kk - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                return ("flatten", "session_gap", mv(pv.c), pv.dt)
            if not in_day(b.dt):
                return ("flatten", "session_end", mv(b.o), b.dt)
            if mkt:
                rr = mv(b.o)
                return ("loss" if rr < 0 else "flatten", "SL_tight_mkt", rr, b.dt)
            if (b.h >= stop) if sd == "short" else (b.l <= stop):
                if tight:
                    rr = mv(stop)
                    return ("loss" if rr < 0 else "flatten", "SL_tight", rr, b.dt)
                return ("loss", "SL", -1.0, b.dt)
            if (b.l <= tp) if sd == "short" else (b.h >= tp):
                return ("win", "TP", 1.0, b.dt)
            if span >= MAX_HOLD:
                return ("flatten", "max_hold", mv(b.c), b.dt)
            if k is not None and span - 1 == k and new_stop is not None:
                stop, tight = new_stop, True
                if mkt_fix and ((b.c >= new_stop) if sd == "short" else (b.c <= new_stop)):
                    mkt = True


def load_trades(m):
    out = []
    for r in csv.DictReader(open(RUNS / f"OFF_{MKTS[m]}.csv")):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill_dt=r["fill_dt"], setup_dt=r["setup_dt"], fill=f, side=r["side"], entry=float(r["entry"]),
                        stop=float(r["stop"]), r=float(r["r"]), half="IS" if f < SPLIT else "HO",
                        rec=(r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), r["exit_dt"]),
                        net_rec=float(r["net_rr"]), year=f.year))
    return out


def load_rec(m, T, tag):
    R = list(csv.DictReader(open(RUNS / f"{tag}_{MKTS[m]}.csv")))
    assert len(R) == len(T) and all(a["fill_dt"] == b["fill_dt"] and a["side"] == b["side"] for a, b in zip(R, T))
    return R


def in_day_of(m):
    return flatten_pred(yaml.safe_load(open(ROOT / "config" / f"t31_{MKTS[m]}.yaml")))


def fmt(o):
    return (o[0], o[1], round(o[2], 4), str(o[3]))


class Ctx:
    def __init__(self):
        self.W = Walker()
        from src.sim_engine import PaperSimEngine
        self.eng = PaperSimEngine(in_session=lambda d: True, vp_exit_mode="record")

    def poc_through(self, k):
        B = self.W.B
        return self.eng._vpx_dev_poc(B[max(0, k - 4095):k], B[k])


def new_stops(C, t, rec, buf=TICK, rule="extreme"):
    """(k, new_stop or None (unchanged), fraction, extreme, poc_b) for a fired trade."""
    k = int(rec["vpx_bars_to_reclaim"])
    kb = C.W.pos[datetime.fromisoformat(rec["vpx_reclaim_dt"])]
    b = C.W.B[kb]
    poc = C.poc_through(kb)
    sd, e, s0, r = t["side"], t["entry"], t["stop"], t["r"]
    ref = (b.h if sd == "short" else b.l) if rule == "extreme" else poc
    cand = ref + buf if sd == "short" else ref - buf
    beyond = (cand >= s0) if sd == "short" else (cand <= s0)
    ns = None if beyond else cand
    frac = 1.0 if ns is None else (((ns - e) if sd == "short" else (e - ns)) / r)
    return k, ns, frac, (b.h if sd == "short" else b.l), poc, kb


def cmd_identity(C):
    res = {}
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        mm = [t["fill_dt"] for t in T if fmt(C.W.walk(t, idf)) != t["rec"]]
        res[m] = dict(n=len(T), mismatches=len(mm), first=mm[:5])
        print(m, res[m], flush=True)
    (RES / "rescore_identity.json").write_text(json.dumps(res, indent=1))


def hist(fr):
    bins = (("<0 (stop past entry)", -1e9, 0), ("0-.25", 0, .25), (".25-.5", .25, .5), (".5-.75", .5, .75),
            (".75-1", .75, 1.0 - 1e-12))
    out = {lab: sum(1 for x in fr if x is not None and lo <= x < hi) for lab, lo, hi in bins}
    out["unchanged"] = sum(1 for x in fr if x is None)
    return out


def cmd_partA(C):
    from e1_mechanics import brute_profile
    out = {"fractions": {}, "null": {}}
    sample_pool = []
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        for tag, rule, label in (("REC", "extreme", "primary"), ("REC", "poc", "a"), ("RECX", "extreme", "b")):
            R = load_rec(m, T, tag)
            F = [(t, r) for t, r in zip(T, R) if r["vpx_fired"] == "1"]
            rows = [new_stops(C, t, r, rule=rule) for t, r in F]
            for h in HALVES:
                sel = [x for (t, _), x in zip(F, rows) if h == "ALL" or t["half"] == h]
                fr = [None if x[1] is None else x[2] for x in sel]
                out["fractions"][f"{label}_{m}_{h}"] = dict(fired=len(sel), hist=hist(fr),
                                                            unchanged_share=round(sum(v is None for v in fr) / max(1, len(sel)), 4),
                                                            fast_le5=sum(1 for x in sel if x[0] <= 5))
            if label == "primary" and m in ("ASIA", "LONDON"):
                sample_pool += [(m, t, r, x) for (t, r), x in zip(F, rows)]
            if label == "primary":
                pairs = {(t["half"], t["side"]): [] for t in T}
                for (t, _), x in zip(F, rows):
                    pairs[(t["half"], t["side"])].append((x[0], x[2]))
                base = np.array([t["net_rec"] for t in T])
                half = np.array([t["half"] for t in T]); side = np.array([t["side"] for t in T])
                rng = np.random.default_rng(1)
                cache = {}
                sims = {"IS": np.zeros(1000), "HO": np.zeros(1000)}
                for h in ("IS", "HO"):
                    for sd in ("long", "short"):
                        idx = np.flatnonzero((half == h) & (side == sd))
                        P_ = pairs.get((h, sd), [])
                        tot = base[idx].sum()
                        for d in range(1000):
                            s_ = tot
                            if P_:
                                pick = rng.choice(idx, size=len(P_), replace=False)
                                perm = rng.permutation(len(P_))
                                for i, j in zip(pick, perm):
                                    k, fr = P_[j]
                                    if fr >= 1.0:
                                        continue
                                    key = (int(i), k, fr)
                                    if key not in cache:
                                        t = T[int(i)]
                                        ns = t["entry"] + fr * t["r"] if t["side"] == "short" else t["entry"] - fr * t["r"]
                                        o = C.W.walk(t, idf, k, ns)
                                        cache[key] = net_of(o[2], o[0], t["r"])
                                    s_ += cache[key] - base[int(i)]
                            sims[h][d] += s_
                sims["ALL"] = sims["IS"] + sims["HO"]
                np.save(RES / f"null_sims_{m}.npy", np.vstack([sims["ALL"], sims["IS"], sims["HO"]]))
                out["null"][m] = {h: dict(null_mean=round(float(sims[h].mean()), 2), null_sd=round(float(sims[h].std(ddof=1)), 2),
                                          mde_G=round(2.49 * float(sims[h].std(ddof=1)), 2),
                                          underpowered_vs_27R=bool(2.49 * float(sims[h].std(ddof=1)) > 27))
                                  for h in HALVES}
                out["null"][m]["base_net"] = {h: round(float(base.sum() if h == "ALL" else base[half == h].sum()), 2)
                                              for h in HALVES}
                print(m, "null", out["null"][m], flush=True)
    # 20-trade sample (10 Asia / 10 London, seed 1), the POC re-derived exactly
    rng = random.Random(1)
    pick = []
    for m in ("ASIA", "LONDON"):
        pick += rng.sample([x for x in sample_pool if x[0] == m], 10)
    rows, k_ok, maxd = [], 0, 0.0
    from src.volume_profile import globex_day_start
    for m, t, r, (k, ns, fr, ext, poc, kb) in pick:
        B = C.W.B
        start = globex_day_start(B[kb].dt + timedelta(minutes=1))
        j = kb
        while j > 0 and B[j - 1].dt >= start:
            j -= 1
        poc_x = brute_profile(B[j:kb + 1])["poc"]
        maxd = max(maxd, abs(poc_x - poc))
        b = B[kb]
        sd, e, s0 = t["side"], t["entry"], t["stop"]
        ext_x = b.h if sd == "short" else b.l
        c1 = ext_x + TICK if sd == "short" else ext_x - TICK
        ns_x = None if ((c1 >= s0) if sd == "short" else (c1 <= s0)) else c1
        c2 = poc_x + TICK if sd == "short" else poc_x - TICK
        na_x = None if ((c2 >= s0) if sd == "short" else (c2 <= s0)) else c2
        _, na, _, _, _, _ = new_stops(C, t, r, rule="poc")
        qual = (poc_x > e and b.c > poc_x) if sd == "short" else (poc_x < e and b.c < poc_x)
        ok = ns_x == ns and na_x == na and qual and kb - C.W.pos[t["fill"]] == k
        k_ok += ok
        rows.append(dict(setup_dt=t["setup_dt"], fill_dt=t["fill_dt"], market=m, side=sd, entry=e, orig_stop=s0, R=t["r"],
                         reclaim_dt=str(b.dt), bar_o=b.o, bar_h=b.h, bar_l=b.l, bar_c=b.c, poc_b=poc, poc_b_exact=poc_x,
                         bars_to_reclaim=k, new_stop_primary="" if ns is None else ns, new_stop_a="" if na is None else na,
                         fraction_primary=round(fr, 4), matches_idea="y" if ok else "n",
                         note=f"{sd} entry {e} stop {s0}; reclaim bar {b.dt:%H:%M} H {b.h} L {b.l} C {b.c}, POC {poc_x} "
                              f"(accept: {'yes' if qual else 'NO'}); primary stop {ns} (independent {ns_x}); (a) {na} "
                              f"(independent {na_x}) | checked by code on the user's behalf; TradingView visual check not done"))
    p = HERE / "defsample" / "definition_sample_VPX2.csv"
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    out["sample"] = dict(tally=f"{k_ok}/20", poc_max_abs_diff=maxd, tradingview="not done")
    (RES / "partA_G1.json").write_text(json.dumps(out, indent=1, default=str))
    (RES / "null_power.json").write_text(json.dumps(out["null"], indent=1))
    print(json.dumps(out["fractions"]))
    print("sample", out["sample"])


def cmd_partB(C):
    res = {}
    null_p = {}
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        sims = np.load(RES / f"null_sims_{m}.npy")
        for label, tag, rule, buf, fast in (("primary", "REC", "extreme", TICK, False), ("a", "REC", "poc", TICK, False),
                                            ("b", "RECX", "extreme", TICK, False), ("fast", "REC", "extreme", TICK, True),
                                            ("buf3", "REC", "extreme", 3.0, False)):
            R = load_rec(m, T, tag)
            new_net = [t["net_rec"] for t in T]
            fired = []
            for i, (t, r) in enumerate(zip(T, R)):
                if r["vpx_fired"] != "1":
                    continue
                k, ns, fr, *_ = new_stops(C, t, r, buf=buf, rule=rule)
                if fast and k > 5:
                    continue
                o = C.W.walk(t, idf, k, ns) if ns is not None else C.W.walk(t, idf)
                nn = net_of(o[2], o[0], t["r"])
                new_net[i] = nn
                fired.append(dict(t=t, o=o, d=nn - t["net_rec"], changed=ns is not None))
            r_ = {}
            for j, h in enumerate(HALVES):
                F = [x for x in fired if h == "ALL" or x["t"]["half"] == h]
                d = [x["d"] for x in F]
                off = sum(t["net_rec"] for t in T if h == "ALL" or t["half"] == h)
                on = sum(n for t, n in zip(T, new_net) if h == "ALL" or t["half"] == h)
                ordered = sorted([(t["rec"][3], n, t["net_rec"]) for t, n in zip(T, new_net) if h == "ALL" or t["half"] == h])

                def dd(xs):
                    pk = cum = mx = 0.0
                    for x in xs:
                        cum += x; pk = max(pk, cum); mx = max(mx, pk - cum)
                    return round(mx, 2)
                mix = Counter((x["t"]["rec"][1] if x["t"]["rec"][1] in ("TP", "SL") else "flatten") + "->" +
                              (x["o"][1] if x["o"][1] in ("TP", "SL", "SL_tight") else "flatten") for x in F)
                k_ = int((sims[j] >= on - 1e-9).sum()) if label == "primary" else None
                r_[h] = dict(n_fired=len(F), changed=sum(x["changed"] for x in F), dR=round(sum(d), 2),
                             dR_q={q: round(float(np.quantile(d, q)), 3) for q in (.05, .5, .95)} if d else None,
                             off=round(off, 2), on=round(on, 2), outcome_mix_off_to_new=dict(mix),
                             off_tp_still_tp=sum(1 for x in F if x["t"]["rec"][1] == "TP" and x["o"][1] == "TP"),
                             off_tp=sum(1 for x in F if x["t"]["rec"][1] == "TP"),
                             off_sl_new_net=round(sum(x["o"][2] for x in F if x["t"]["rec"][1] == "SL"), 2),
                             off_sl=sum(1 for x in F if x["t"]["rec"][1] == "SL"),
                             dd_off=dd([x[2] for x in ordered]), dd_on=dd([x[1] for x in ordered]),
                             sides={sd: round(sum(x["d"] for x in F if x["t"]["side"] == sd), 2) for sd in ("long", "short")},
                             p=round((k_ + 1) / (len(sims[j]) + 1), 4) if k_ is not None else None)
            yrs = {y: round(sum(x["d"] for x in fired if x["t"]["year"] == y), 2) for y in range(2020, 2027)}
            r_["years_dR"] = yrs
            r_["years_ok"] = sum(v >= -0.5 for v in yrs.values())
            res[f"{label}_{m}"] = r_
            if label == "primary":
                null_p[m] = r_["ALL"]["p"]
            print(label, m, {h: (r_[h]["n_fired"], r_[h]["dR"], r_[h]["on"], r_[h]["p"]) for h in HALVES}, flush=True)
    vm = ["ASIA", "LONDON", "NEWYORK"]
    ps = sorted((null_p[m], m) for m in vm)
    holm, prev = {}, 0.0
    for i, (p, m) in enumerate(ps):
        adj = min(1.0, max(prev, (len(ps) - i) * p)); prev = adj
        holm[m] = round(adj, 4)
    res["holm_p_ALL"] = holm
    (RES / "partB_G1.json").write_text(json.dumps(res, indent=1, default=str))
    print("holm", holm)


def cmd_mktcheck(C):
    """Sensitivity (deviation, not in the PREREG): how many new stops are already at / through the reclaim bar's close
    (could not rest as a stop), and the re-score with those exiting at the next bar's open (mkt_fix)."""
    res = {}
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        for label, tag, rule, buf in (("primary", "REC", "extreme", TICK), ("a", "REC", "poc", TICK),
                                      ("b", "RECX", "extreme", TICK), ("buf3", "REC", "extreme", 3.0)):
            R = load_rec(m, T, tag)
            r_ = {h: dict(n_changed=0, n_mkt=0, dR_asis=0.0, dR_mkt=0.0) for h in HALVES}
            for t, r in zip(T, R):
                if r["vpx_fired"] != "1":
                    continue
                k, ns, fr, ext, poc, kb = new_stops(C, t, r, buf=buf, rule=rule)
                if ns is None:
                    continue
                c = C.W.B[kb].c
                through = (c >= ns) if t["side"] == "short" else (c <= ns)
                o1 = C.W.walk(t, idf, k, ns)
                o2 = C.W.walk(t, idf, k, ns, mkt_fix=True)
                d1 = net_of(o1[2], o1[0], t["r"]) - t["net_rec"]
                d2 = net_of(o2[2], o2[0], t["r"]) - t["net_rec"]
                for h in ("ALL", t["half"]):
                    x = r_[h]
                    x["n_changed"] += 1; x["n_mkt"] += int(through); x["dR_asis"] += d1; x["dR_mkt"] += d2
            for h in HALVES:
                r_[h]["dR_asis"] = round(r_[h]["dR_asis"], 2); r_[h]["dR_mkt"] = round(r_[h]["dR_mkt"], 2)
            res[f"{label}_{m}"] = r_
            print(label, m, {h: tuple(r_[h].values()) for h in HALVES}, flush=True)
    (RES / "partB_G1_mktcheck.json").write_text(json.dumps(res, indent=1))


def main():
    RES.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1]
    C = Ctx()
    print("last bar", C.W.B[-1].dt, flush=True)
    {"identity": cmd_identity, "partA": cmd_partA, "partB": cmd_partB, "mktcheck": cmd_mktcheck}[cmd](C)


if __name__ == "__main__":
    main()
