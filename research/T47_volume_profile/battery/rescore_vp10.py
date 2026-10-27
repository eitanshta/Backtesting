"""T47 Wave E, E.1.6 — VP10 re-scorer on the BASE trade lists (PREREG_E §E.1.6, WO#9 step 4).

  .venv/bin/python research/T47_volume_profile/battery/rescore_vp10.py identity
  .venv/bin/python research/T47_volume_profile/battery/rescore_vp10.py null [--draws 1000 --seed 1]
  .venv/bin/python research/T47_volume_profile/battery/rescore_vp10.py rescore --target-col vp_tp_px   (WO#10)

Each base trade (runs/E1/OFF_<m>.csv) is re-walked on the engine's own bars (scripts/bar_window.load_window, the
loader t27_c1 uses; reserve never loaded) with the engine's exit rules: filled at the line on the fill bar, stop
checked on the fill bar, a fill-bar target deferred (same_bar_tp defer), then per bar: session gap (> 90 min) ->
flatten at the prior close; outside the cell's flatten window -> flatten at the open; stop before target; target;
hold cap 480 bars (span counted from the fill bar = 1) -> flatten at the close; data end -> flatten at the last close.
Net R uses the t27_c1 / src.perf friction (FR of scripts/bar_window).

For speed every trade is walked ONCE without a target: the no-target exit, and the running maximum favourable
excursion over the bars on which the engine would test the target. A target x points away is then hit on the first
such bar with excursion >= x (price comparisons on the 0.25 grid are exact), else the no-target exit stands.

  identity  (i) the direct walk with the 1R target AND (ii) the per-trade-target path with every target = 1R must both
            reproduce every recorded outcome / exit_kind / rr / exit_dt of OFF_<m>.csv: 0 mismatches.
  null      (iii) random-target null: the multiset of chosen node distances (vp_tp_r of the REC trades whose vp_tp_src
            is node) reassigned at random to trades within market x half x side strata (same count per stratum),
            targets rounded to the tick; other trades keep 1R. Reports ONLY the null's mean / SD of the pooled net per
            market x ALL / IS / HO and the analytic MDE G = 2.49 x SD (80 % power, one-sided .05) vs 27R.
  rescore   the node re-score itself (WO#10; not run in WO#9).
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
TICK = 0.25
GAP = timedelta(minutes=90)
MAX_HOLD = 480
RUNS = HERE / "runs" / "E1"
RES = HERE / "results" / "E1"
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}


def net_of(rr, outcome, r):
    r_usd = r * FR["point_value"]
    sf = 1.0 if outcome in ("loss", "flatten") else 0.0
    fr = FR["commission_rt"] + FR["slippage_ticks"] * FR["tick"] * FR["point_value"] * sf
    return rr - (fr / r_usd if r_usd else 0.0)


class Walker:
    def __init__(self):
        bars, _ = load_window(datetime(2020, 1, 1), RESERVE, SOURCES)
        assert bars[-1].dt < RESERVE, "reserve breached"
        self.B = bars
        self.pos = {b.dt: i for i, b in enumerate(bars)}

    def path(self, t, in_day):
        """no-target exit + (eligible bar indices, running max favourable excursion)."""
        B, k0 = self.B, self.pos[t["fill"]]
        e, s, side = t["entry"], t["stop"], t["side"]
        f = B[k0]
        if (f.h >= s) if side == "short" else (f.l <= s):
            return dict(exit=("loss", "SL", -1.0, f.dt), elig=[], runmax=np.array([]))
        elig, fav = [], []
        span, k = 1, k0
        while True:
            k += 1
            if k >= len(B):
                last = B[k - 1]
                rr = ((e - last.c) if side == "short" else (last.c - e)) / t["r"]
                ex = ("flatten", "data_end", rr, last.dt)
                break
            b, pv = B[k], B[k - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                rr = ((e - pv.c) if side == "short" else (pv.c - e)) / t["r"]
                ex = ("flatten", "session_gap", rr, pv.dt)
                break
            if not in_day(b.dt):
                rr = ((e - b.o) if side == "short" else (b.o - e)) / t["r"]
                ex = ("flatten", "session_end", rr, b.dt)
                break
            if (b.h >= s) if side == "short" else (b.l <= s):
                ex = ("loss", "SL", -1.0, b.dt)
                break
            elig.append(k)
            fav.append((e - b.l) if side == "short" else (b.h - e))
            if span >= MAX_HOLD:
                rr = ((e - b.c) if side == "short" else (b.c - e)) / t["r"]
                ex = ("flatten", "max_hold", rr, b.dt)
                break
        return dict(exit=ex, elig=elig, runmax=np.maximum.accumulate(np.array(fav)) if fav else np.array([]))

    def direct_1r(self, t, in_day):
        """the plain bar-by-bar walk WITH the 1R target (independent of the excursion shortcut)."""
        B, k0 = self.B, self.pos[t["fill"]]
        e, s, side, r = t["entry"], t["stop"], t["side"], t["r"]
        tp = e - r if side == "short" else e + r
        f = B[k0]
        if (f.h >= s) if side == "short" else (f.l <= s):
            return ("loss", "SL", -1.0, f.dt)
        span, k = 1, k0
        while True:
            k += 1
            if k >= len(B):
                last = B[k - 1]
                return ("flatten", "data_end", ((e - last.c) if side == "short" else (last.c - e)) / r, last.dt)
            b, pv = B[k], B[k - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                return ("flatten", "session_gap", ((e - pv.c) if side == "short" else (pv.c - e)) / r, pv.dt)
            if not in_day(b.dt):
                return ("flatten", "session_end", ((e - b.o) if side == "short" else (b.o - e)) / r, b.dt)
            if (b.h >= s) if side == "short" else (b.l <= s):
                return ("loss", "SL", -1.0, b.dt)
            if (b.l <= tp) if side == "short" else (b.h >= tp):
                return ("win", "TP", 1.0, b.dt)
            if span >= MAX_HOLD:
                return ("flatten", "max_hold", ((e - b.c) if side == "short" else (b.c - e)) / r, b.dt)

    def at_target(self, t, P, x):
        """outcome with the target x points from the line (x > 0)."""
        rm = P["runmax"]
        j = int(np.searchsorted(rm, x - 1e-9, side="left")) if len(rm) else 0
        if j < len(rm):
            rr = x / t["r"]
            return ("win", "TP", 1.0 if abs(rr - 1.0) < 1e-9 else rr, self.B[P["elig"][j]].dt)
        return P["exit"]


def load_trades(m):
    out = []
    for r in csv.DictReader(open(RUNS / f"OFF_{MKTS[m]}.csv")):
        out.append(dict(fill_dt=r["fill_dt"], fill=datetime.fromisoformat(r["fill_dt"]), side=r["side"],
                        entry=float(r["entry"]), stop=float(r["stop"]), r=float(r["r"]),
                        rec=(r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), r["exit_dt"]),
                        net_rec=float(r["net_rr"]),
                        half="IS" if datetime.fromisoformat(r["fill_dt"]) < SPLIT else "HO"))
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
        T, in_day = load_trades(m), in_day_of(m)
        mm_direct, mm_path, net_dev = [], [], 0.0
        for t in T:
            d = fmt(W.direct_1r(t, in_day))
            if d != t["rec"]:
                mm_direct.append((t["fill_dt"], t["rec"], d))
            P = W.path(t, in_day)
            p = fmt(W.at_target(t, P, t["r"]))
            if p != t["rec"]:
                mm_path.append((t["fill_dt"], t["rec"], p))
            net_dev = max(net_dev, abs(round(net_of(p[2], p[0], t["r"]), 4) - t["net_rec"]))
        res[m] = dict(n=len(T), mismatches_direct_1R=len(mm_direct), mismatches_target_path_all_1R=len(mm_path),
                      first_direct=mm_direct[:5], first_path=mm_path[:5], max_abs_net_rr_diff=net_dev)
        print(m, res[m], flush=True)
    (RES / "rescore_identity.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def cmd_null(W, draws, seed):
    out = {"draws": draws, "seed": seed, "strata": "market x half x side",
           "rule": "node distances (vp_tp_r of REC vp_tp_src == node) reassigned to a random equal-size subset of the "
                   "stratum's base trades; target = round(d * R / tick) * tick; others 1R; net = t27_c1 friction",
           "mde_note": "analytic MDE G = 2.49 x SD of the null's pooled net (80 % power, one-sided .05); "
                       "the engine's slot effect adds variance, so the real MDE is larger", "markets": {}}
    rng = np.random.default_rng(seed)
    for m in MKTS:
        T, in_day = load_trades(m), in_day_of(m)
        R = load_rec(m, T)
        P = [W.path(t, in_day) for t in T]
        base = np.array([net_of(*(lambda o: (o[2], o[0]))(W.at_target(t, p, t["r"])), t["r"]) for t, p in zip(T, P)])
        half = np.array([t["half"] for t in T]); side = np.array([t["side"] for t in T])
        node = np.array([r["vp_tp_src"] == "node" for r in R])
        dist = np.array([float(r["vp_tp_r"]) if r["vp_tp_src"] == "node" else 1.0 for r in R])
        sims = {"IS": np.zeros(draws), "HO": np.zeros(draws)}
        strata = {}
        for h in ("IS", "HO"):
            for sd in ("long", "short"):
                idx = np.flatnonzero((half == h) & (side == sd))
                D = dist[idx[node[idx]]]
                strata[f"{h}_{sd}"] = dict(n=int(len(idx)), k_node=int(len(D)))
                tot = base[idx].sum()
                for d in range(draws):
                    if len(D) == 0:
                        sims[h][d] += tot
                        continue
                    pick = rng.choice(idx, size=len(D), replace=False)
                    ds = rng.permutation(D)
                    s = tot
                    for i, dd in zip(pick, ds):
                        t = T[i]
                        x = max(TICK, round(dd * t["r"] / TICK) * TICK)
                        o = W.at_target(t, P[i], x)
                        s += net_of(o[2], o[0], t["r"]) - base[i]
                    sims[h][d] += s
        sims["ALL"] = sims["IS"] + sims["HO"]
        r = {"strata": strata, "base_net_1R": {h: round(float(base[(half == h)].sum() if h != "ALL" else base.sum()), 2)
                                                for h in ("ALL", "IS", "HO")}}
        for h in ("ALL", "IS", "HO"):
            sd_ = float(sims[h].std(ddof=1))
            r[h] = dict(null_mean=round(float(sims[h].mean()), 2), null_sd=round(sd_, 2),
                        null_mean_minus_base=round(float(sims[h].mean()) - r["base_net_1R"][h], 2),
                        mde_G=round(2.49 * sd_, 2), underpowered_vs_27R=bool(2.49 * sd_ > 27.0))
        out["markets"][m] = r
        print(m, json.dumps({k: v for k, v in r.items()}), flush=True)
        np.save(RES / f"null_sims_{m}.npy", np.vstack([sims["ALL"], sims["IS"], sims["HO"]]))
    (RES / "null_power.json").write_text(json.dumps(out, indent=1, default=str))


def cmd_rescore(W, col):
    """WO#10: per-trade target from REC's `col` where vp_tp_src == node, else 1R. Writes per-trade rows."""
    for m in MKTS:
        T, in_day = load_trades(m), in_day_of(m)
        R = load_rec(m, T)
        rows = []
        for t, r in zip(T, R):
            P = W.path(t, in_day)
            x = abs(float(r[col]) - t["entry"]) if r["vp_tp_src"] == "node" else t["r"]
            o = W.at_target(t, P, x)
            rows.append(dict(fill_dt=t["fill_dt"], side=t["side"], half=t["half"], src=r["vp_tp_src"], x_pts=x,
                             outcome=o[0], exit_kind=o[1], rr=round(o[2], 4), exit_dt=o[3],
                             net_rr=round(net_of(o[2], o[0], t["r"]), 4)))
        with (RES / f"rescore_node_{m}.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        print(m, "written", len(rows), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["identity", "null", "rescore"])
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--target-col", default="vp_tp_px")
    a = ap.parse_args()
    W = Walker()
    print("last bar", W.B[-1].dt, flush=True)
    if a.cmd == "identity":
        cmd_identity(W)
    elif a.cmd == "null":
        cmd_null(W, a.draws, a.seed)
    else:
        cmd_rescore(W, a.target_col)


if __name__ == "__main__":
    main()
