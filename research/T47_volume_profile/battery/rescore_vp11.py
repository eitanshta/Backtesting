"""T47 Wave E.3 (VP11) — re-scorer with a per-trade STOP on the BASE trade lists (PREREG_E §E.3 ⑧, WO#14 step 4).

  .venv/bin/python research/T47_volume_profile/battery/rescore_vp11.py identity
  .venv/bin/python research/T47_volume_profile/battery/rescore_vp11.py null [--draws 1000 --seed 1]
  .venv/bin/python research/T47_volume_profile/battery/rescore_vp11.py rescore --stop-col vp_stop_px   (WO#15)

Each base trade (runs/E3/OFF_<m>.csv) is walked on the engine's bars (scripts/bar_window.load_window; reserve never
loaded) with the engine's exit rules (rescore_vp10.py's walk, generalised): filled at the line, stop checked on the
fill bar, the fill-bar target deferred, then per bar: session gap > 90 min -> flatten at the prior close; outside the
cell's flatten window -> flatten at the open; stop before target; target; hold cap 480 -> flatten at the close.
The walk is done ONCE per trade without stop or target: per-bar adverse / favourable excursions and the no-exit end.
A stop s points away with a target x points away then exits at the first bar whose adverse excursion >= s (stop
first on a bar) or favourable >= x, else at the end; rr = x / s on a target, -1 on a stop, signed move / s on a flatten.
Net R with the t27_c1 friction on R = s.

  identity  (i) a plain bar-by-bar walk and (ii) the excursion path, both with each trade's own swing stop + 1R, must
            reproduce every recorded outcome / exit_kind / rr / exit_dt (0 mismatches).
  null      ⑧ the multiset of R_node / R_sw ratios of the would-be node trades (REC vp_stop_src == node) reassigned
            at random to an equal-size subset of each half x side stratum; each assigned trade re-scored with stop
            distance = round(ratio x R_sw to the tick), target 1R of it, floor 12 pt (below -> the trade is dropped,
            0 R); the rest keep the swing stop + 1R. Only the null's mean / SD per market x ALL/IS/HO and
            MDE G = 2.49 x SD are reported.
  rescore   the node re-score itself (stop from `--stop-col` where vp_stop_src == node, floor applied) — WO#15.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES, FR      # noqa: E402
from src.sessions import flatten_pred                         # noqa: E402

RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
TICK, FLOOR = 0.25, 12.0
GAP = timedelta(minutes=90)
MAX_HOLD = 480
RUNS, RES = HERE / "runs" / "E3", HERE / "results" / "E3"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}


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

    def path(self, t, in_day):
        B, k0, e, sd = self.B, self.pos[t["fill"]], t["entry"], t["side"]
        f = B[k0]
        adv0 = (f.h - e) if sd == "short" else (e - f.l)
        adv, fav, el = [], [], []
        span, k = 1, k0
        while True:
            k += 1
            if k >= len(B):
                last = B[k - 1]; end = ("data_end", (e - last.c) if sd == "short" else (last.c - e), last.dt); break
            b, pv = B[k], B[k - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                end = ("session_gap", (e - pv.c) if sd == "short" else (pv.c - e), pv.dt); break
            if not in_day(b.dt):
                end = ("session_end", (e - b.o) if sd == "short" else (b.o - e), b.dt); break
            adv.append((b.h - e) if sd == "short" else (e - b.l))
            fav.append((e - b.l) if sd == "short" else (b.h - e))
            el.append(b.dt)
            if span >= MAX_HOLD:
                end = ("max_hold", (e - b.c) if sd == "short" else (b.c - e), b.dt); break
        return dict(adv0=adv0, adv=np.array(adv), fav=np.array(fav), dts=el, end=end, fill_dt=f.dt)

    @staticmethod
    def at(P, s, x):
        """(outcome, exit_kind, rr, exit_dt) with stop s pts and target x pts from the entry."""
        if P["adv0"] >= s - 1e-9:
            return ("loss", "SL", -1.0, P["fill_dt"])
        a, f = P["adv"], P["fav"]
        ia = int(np.argmax(a >= s - 1e-9)) if len(a) and (a >= s - 1e-9).any() else None
        it = int(np.argmax(f >= x - 1e-9)) if len(f) and (f >= x - 1e-9).any() else None
        if ia is not None and (it is None or ia <= it):
            return ("loss", "SL", -1.0, P["dts"][ia])
        if it is not None:
            rr = x / s
            return ("win", "TP", 1.0 if abs(rr - 1.0) < 1e-9 else rr, P["dts"][it])
        kind, move, dt = P["end"]
        return ("flatten", kind, move / s, dt)

    def direct(self, t, in_day, stop, tp):
        """plain bar-by-bar walk with explicit stop / target prices (independent of the excursion shortcut)."""
        B, k0, e, sd = self.B, self.pos[t["fill"]], t["entry"], t["side"]
        r = abs(stop - e)
        f = B[k0]
        if (f.h >= stop) if sd == "short" else (f.l <= stop):
            return ("loss", "SL", -1.0, f.dt)
        span, k = 1, k0
        while True:
            k += 1
            if k >= len(B):
                last = B[k - 1]
                return ("flatten", "data_end", ((e - last.c) if sd == "short" else (last.c - e)) / r, last.dt)
            b, pv = B[k], B[k - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                return ("flatten", "session_gap", ((e - pv.c) if sd == "short" else (pv.c - e)) / r, pv.dt)
            if not in_day(b.dt):
                return ("flatten", "session_end", ((e - b.o) if sd == "short" else (b.o - e)) / r, b.dt)
            if (b.h >= stop) if sd == "short" else (b.l <= stop):
                return ("loss", "SL", -1.0, b.dt)
            if (b.l <= tp) if sd == "short" else (b.h >= tp):
                rr = abs(tp - e) / r
                return ("win", "TP", 1.0 if abs(rr - 1.0) < 1e-9 else rr, b.dt)
            if span >= MAX_HOLD:
                return ("flatten", "max_hold", ((e - b.c) if sd == "short" else (b.c - e)) / r, b.dt)


def load_trades(m):
    out = []
    for r in csv.DictReader(open(RUNS / f"OFF_{MKTS[m]}.csv")):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill_dt=r["fill_dt"], fill=f, side=r["side"], entry=float(r["entry"]), stop=float(r["stop"]),
                        tp=float(r["tp"]), r=float(r["r"]), half="IS" if f < SPLIT else "HO",
                        rec=(r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), r["exit_dt"]),
                        net_rec=float(r["net_rr"])))
    return out


def load_rec(m, T):
    R = list(csv.DictReader(open(RUNS / f"REC_{MKTS[m]}.csv")))
    assert len(R) == len(T) and all(a["fill_dt"] == b["fill_dt"] and a["side"] == b["side"] for a, b in zip(R, T))
    return R


def in_day_of(m):
    return flatten_pred(yaml.safe_load(open(ROOT / "config" / f"t31_{MKTS[m]}.yaml")))


def fmt(o):
    return (o[0], o[1], round(o[2], 4), str(o[3]))


def cmd_identity(W):
    res = {}
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        md, mp, nd = [], [], 0.0
        for t in T:
            d = fmt(W.direct(t, idf, t["stop"], t["tp"]))
            if d != t["rec"]:
                md.append((t["fill_dt"], t["rec"], d))
            P = W.path(t, idf)
            p = fmt(W.at(P, t["r"], t["r"]))
            if p != t["rec"]:
                mp.append((t["fill_dt"], t["rec"], p))
            nd = max(nd, abs(round(net_of(p[2], p[0], t["r"]), 4) - t["net_rec"]))
        res[m] = dict(n=len(T), mismatches_direct=len(md), mismatches_path=len(mp), first_direct=md[:5],
                      first_path=mp[:5], max_abs_net_rr_diff=nd)
        print(m, res[m], flush=True)
    (RES / "rescore_identity.json").write_text(json.dumps(res, indent=1, default=str))


def stop_dist(ratio, r_sw):
    return max(TICK, round(ratio * r_sw / TICK) * TICK)


def cmd_null(W, draws, seed, fallback=False):
    out = {"draws": draws, "seed": seed, "strata": "market x half x side",
           "rule": "ratios R_node/R_sw of REC vp_stop_src == node reassigned to a random equal-size subset of each "
                   "stratum; stop = round(ratio x R_sw, tick), target 1R of it, floor 12 pt (below -> dropped, 0 R)",
           "mde_note": "MDE G = 2.49 x SD of the null's pooled net; the engine's slot effect adds variance", "markets": {}}
    rng = np.random.default_rng(seed)
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        R = load_rec(m, T)
        P = [W.path(t, idf) for t in T]
        base = np.array([net_of(*(lambda o: (o[2], o[0]))(W.at(p, t["r"], t["r"])), t["r"]) for t, p in zip(T, P)])
        half = np.array([t["half"] for t in T]); side = np.array([t["side"] for t in T])
        node = np.array([r["vp_stop_src"] == "node" for r in R])
        ratio = np.array([float(r["vp_r_ratio"]) if r["vp_stop_src"] == "node" else 1.0 for r in R])
        sims = {"IS": np.zeros(draws), "HO": np.zeros(draws)}
        strata = {}
        for h in ("IS", "HO"):
            for sd in ("long", "short"):
                idx = np.flatnonzero((half == h) & (side == sd))
                D = ratio[idx[node[idx]]]
                strata[f"{h}_{sd}"] = dict(n=int(len(idx)), k_node=int(len(D)))
                tot = base[idx].sum()
                for d in range(draws):
                    s_ = tot
                    if len(D):
                        pick = rng.choice(idx, size=len(D), replace=False)
                        for i, rr_ in zip(pick, rng.permutation(D)):
                            s = stop_dist(rr_, T[i]["r"])
                            if s < FLOOR:
                                if not fallback:              # primary: dropped (0 R); (c): keeps swing (base)
                                    s_ -= base[i]
                                continue
                            o = W.at(P[i], s, s)
                            s_ += net_of(o[2], o[0], s) - base[i]
                    sims[h][d] += s_
        sims["ALL"] = sims["IS"] + sims["HO"]
        r = {"strata": strata, "base_net": {h: round(float(base.sum() if h == "ALL" else base[half == h].sum()), 2)
                                            for h in ("ALL", "IS", "HO")}}
        for h in ("ALL", "IS", "HO"):
            sd_ = float(sims[h].std(ddof=1))
            r[h] = dict(null_mean=round(float(sims[h].mean()), 2), null_sd=round(sd_, 2), mde_G=round(2.49 * sd_, 2),
                        underpowered_vs_27R=bool(2.49 * sd_ > 27.0))
        out["markets"][m] = r
        print(m, json.dumps(r), flush=True)
        np.save(RES / f"null_sims{'_c' if fallback else ''}_{m}.npy", np.vstack([sims["ALL"], sims["IS"], sims["HO"]]))
    out["fallback"] = fallback
    (RES / f"null_power{'_c' if fallback else ''}.json").write_text(json.dumps(out, indent=1, default=str))


def cmd_rescore(W, col, fallback=False):
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        R = load_rec(m, T)
        rows = []
        for t, r in zip(T, R):
            P = W.path(t, idf)
            s = abs(float(r[col]) - t["entry"]) if r["vp_stop_src"] == "node" else t["r"]
            if fallback and s < FLOOR and r["vp_stop_src"] == "node":
                s = t["r"]                                   # (c): the swing stop is kept
            elif s < FLOOR and r["vp_stop_src"] == "node":
                rows.append(dict(fill_dt=t["fill_dt"], side=t["side"], half=t["half"], src=r["vp_stop_src"], s_pts=s,
                                 outcome="rejected_floor", exit_kind="", rr=0.0, exit_dt="", net_rr=0.0))
                continue
            o = W.at(P, s, s)
            rows.append(dict(fill_dt=t["fill_dt"], side=t["side"], half=t["half"], src=r["vp_stop_src"], s_pts=s,
                             outcome=o[0], exit_kind=o[1], rr=round(o[2], 4), exit_dt=o[3],
                             net_rr=round(net_of(o[2], o[0], s), 4)))
        with (RES / f"rescore_node{'_c' if fallback else ''}_{m}.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        print(m, "written", len(rows), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["identity", "null", "rescore"])
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--stop-col", default="vp_stop_px")
    ap.add_argument("--fallback", action="store_true", help="cousin (c): stops < 12 pt fall back to the swing stop")
    a = ap.parse_args()
    W = Walker()
    print("last bar", W.B[-1].dt, flush=True)
    {"identity": lambda: cmd_identity(W), "null": lambda: cmd_null(W, a.draws, a.seed, a.fallback),
     "rescore": lambda: cmd_rescore(W, a.stop_col, a.fallback)}[a.cmd]()


if __name__ == "__main__":
    main()
