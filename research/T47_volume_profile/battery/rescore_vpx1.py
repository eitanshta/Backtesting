"""T47 Wave F.1 (VP-X1) — re-scorer with an early exit at a bar offset, on the BASE trade lists (PREREG_F §F.1 ⑧,
WO#18 step 4).

  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx1.py identity
  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx1.py null [--draws 1000 --seed 1]
  .venv/bin/python research/T47_volume_profile/battery/rescore_vpx1.py rescore [--rec REC]      (WO#19)

Each base trade (runs/F1/OFF_<m>.csv) is walked once with its swing stop + 1R target on the engine's bars
(scripts/bar_window.load_window; reserve never loaded) by the engine's rules (rescore_vp10's walk: stop on the fill
bar, fill-bar target deferred, then per bar gap -> flatten at the prior close, outside the flatten window -> flatten
at the open, SL, TP, hold cap 480 at the close). `--exit-at k` = flatten at the close of the k-th bar after the fill
bar if the trade is still open there: a bar on which SL / TP fires keeps that exit (the engine's order: SL, TP, then
the early exit, then the hold cap); a session-gap / window flatten at or before that bar keeps the flatten.
  identity  the walk with no early exit reproduces every OFF outcome / exit_kind / rr / exit_dt (0 mismatches)
  null      ⑧ the multiset of vpx_bars_to_reclaim of the REC trades with vpx_fired = 1 reassigned to a random
            equal-size subset of each half x side stratum, each assigned trade exiting at that offset if still
            open; 1,000 draws, seed 1; ONLY the null's mean / SD per market x ALL/IS/HO and MDE G = 2.49 x SD.
  rescore   the reclaim re-score (each fired trade exits at its own offset) — WO#19, not run here.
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
GAP = timedelta(minutes=90)
MAX_HOLD = 480
RUNS, RES = HERE / "runs" / "F1", HERE / "results" / "F1"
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

    def walk(self, t, in_day, exit_at=None, next_open=False):
        """(outcome, exit_kind, rr, exit_dt) with stop + 1R and an optional early exit at bar offset `exit_at`
        (at that bar's close; next_open=True: at the NEXT bar's open after that bar's gap / window / stop / target
        checks — the WO#19 step-8 live-realism row)."""
        B, k0, e, sd, r = self.B, self.pos[t["fill"]], t["entry"], t["side"], t["r"]
        stop, tp = t["stop"], (e - r if sd == "short" else e + r)
        f = B[k0]
        if (f.h >= stop) if sd == "short" else (f.l <= stop):
            return ("loss", "SL", -1.0, f.dt)
        span, k = 1, k0
        pending = False
        mv = lambda px: ((e - px) if sd == "short" else (px - e)) / r
        while True:
            k += 1
            if k >= len(B):
                return ("flatten", "data_end", mv(B[k - 1].c), B[k - 1].dt)
            b, pv = B[k], B[k - 1]
            span += 1
            if b.dt - pv.dt > GAP:
                return ("flatten", "session_gap", mv(pv.c), pv.dt)
            if not in_day(b.dt):
                return ("flatten", "session_end", mv(b.o), b.dt)
            if (b.h >= stop) if sd == "short" else (b.l <= stop):
                return ("loss", "SL", -1.0, b.dt)
            if (b.l <= tp) if sd == "short" else (b.h >= tp):
                return ("win", "TP", 1.0, b.dt)
            if pending:
                return ("flatten", "vp_reclaim_next_open", mv(b.o), b.dt)
            if exit_at is not None and span - 1 == exit_at:
                if not next_open:
                    return ("flatten", "vp_reclaim", mv(b.c), b.dt)
                pending = True
            if span >= MAX_HOLD:
                return ("flatten", "max_hold", mv(b.c), b.dt)


def load_trades(m):
    out = []
    for r in csv.DictReader(open(RUNS / f"OFF_{MKTS[m]}.csv")):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill_dt=r["fill_dt"], fill=f, side=r["side"], entry=float(r["entry"]), stop=float(r["stop"]),
                        r=float(r["r"]), half="IS" if f < SPLIT else "HO",
                        rec=(r["outcome"], r["exit_kind"], round(float(r["rr"]), 4), r["exit_dt"]),
                        net_rec=float(r["net_rr"])))
    return out


def load_rec(m, T, tag="REC"):
    R = list(csv.DictReader(open(RUNS / f"{tag}_{MKTS[m]}.csv")))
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
        mm, nd = [], 0.0
        for t in T:
            o = fmt(W.walk(t, idf, None))
            if o != t["rec"]:
                mm.append((t["fill_dt"], t["rec"], o))
            nd = max(nd, abs(round(net_of(o[2], o[0], t["r"]), 4) - t["net_rec"]))
        res[m] = dict(n=len(T), mismatches_no_exit=len(mm), first=mm[:5], max_abs_net_rr_diff=nd)
        print(m, res[m], flush=True)
    (RES / "rescore_identity.json").write_text(json.dumps(res, indent=1, default=str))


def cmd_null(W, draws, seed, tag):
    out = {"draws": draws, "seed": seed, "rec": tag, "strata": "market x half x side",
           "rule": "vpx_bars_to_reclaim of the fired REC trades reassigned to a random equal-size subset of each "
                   "stratum; an assigned trade exits at the close of that bar offset if still open (SL / TP on that "
                   "bar keep their exit); others unchanged",
           "mde_note": "MDE G = 2.49 x SD of the null's pooled net; the engine's slot effect adds variance",
           "markets": {}}
    rng = np.random.default_rng(seed)
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        R = load_rec(m, T, tag)
        base = np.array([t["net_rec"] for t in T])
        cache = {}

        def net_at(i, k):
            if (i, k) not in cache:
                o = W.walk(T[i], idf, k)
                cache[(i, k)] = net_of(o[2], o[0], T[i]["r"])
            return cache[(i, k)]
        half = np.array([t["half"] for t in T]); side = np.array([t["side"] for t in T])
        fired = np.array([r["vpx_fired"] == "1" for r in R])
        btr = np.array([int(r["vpx_bars_to_reclaim"]) if r["vpx_fired"] == "1" else 0 for r in R])
        sims = {"IS": np.zeros(draws), "HO": np.zeros(draws)}
        strata = {}
        for h in ("IS", "HO"):
            for sd in ("long", "short"):
                idx = np.flatnonzero((half == h) & (side == sd))
                D = btr[idx[fired[idx]]]
                strata[f"{h}_{sd}"] = dict(n=int(len(idx)), k_fired=int(len(D)))
                tot = base[idx].sum()
                for d in range(draws):
                    s_ = tot
                    if len(D):
                        for i, k in zip(rng.choice(idx, size=len(D), replace=False), rng.permutation(D)):
                            s_ += net_at(int(i), int(k)) - base[i]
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
        np.save(RES / f"null_sims_{tag}_{m}.npy", np.vstack([sims["ALL"], sims["IS"], sims["HO"]]))
    (RES / f"null_power{'' if tag == 'REC' else '_' + tag}.json").write_text(json.dumps(out, indent=1, default=str))


def cmd_rescore(W, tag, next_open=False):
    for m in MKTS:
        T, idf = load_trades(m), in_day_of(m)
        R = load_rec(m, T, tag)
        rows = []
        for t, r in zip(T, R):
            k = int(r["vpx_bars_to_reclaim"]) if r["vpx_fired"] == "1" else None
            o = W.walk(t, idf, k, next_open)
            rows.append(dict(fill_dt=t["fill_dt"], side=t["side"], half=t["half"], fired=r["vpx_fired"], k=k,
                             outcome=o[0], exit_kind=o[1], rr=round(o[2], 4), exit_dt=o[3],
                             net_rr=round(net_of(o[2], o[0], t["r"]), 4)))
        with (RES / f"rescore_{tag}{'_nextopen' if next_open else ''}_{m}.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        print(m, "written", len(rows), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["identity", "null", "rescore"])
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rec", default="REC", help="REC (accept) | RECX (recross)")
    ap.add_argument("--next-open", action="store_true", help="rescore: exit at the next bar's open (WO#19 step 8)")
    a = ap.parse_args()
    W = Walker()
    print("last bar", W.B[-1].dt, flush=True)
    {"identity": lambda: cmd_identity(W), "null": lambda: cmd_null(W, a.draws, a.seed, a.rec),
     "rescore": lambda: cmd_rescore(W, a.rec, a.next_open)}[a.cmd]()


if __name__ == "__main__":
    main()
