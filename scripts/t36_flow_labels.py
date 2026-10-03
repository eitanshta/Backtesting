"""T36 stage 0 — label the base cell's trades with shadow-ledger setup-flow features
(cheap screen: ranks candidate windows / thresholds; never adopts — the engine decides).

One run of the cell with the ledger ON and every gate OFF (trades identical to the base,
verified), the full ledger kept, then for every trade the features at ITS setup candle's
close are recomputed post-hoc for several windows (and checked against the engine's own
recorded window features: 0 mismatches = the post-hoc join is causal and exact).

  python scripts/t36_flow_labels.py --config config/t31_asia.yaml --source setups \\
      --out reports/grid_sweep/T36/labels_asia_setups.json --print 20
"""
from __future__ import annotations

import argparse
import bisect
import copy
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES   # noqa: E402
from scripts.backtest_sim import run                         # noqa: E402
from src.sessions import coarse_of                           # noqa: E402
from src.version import code_version                         # noqa: E402

SPLIT = datetime(2023, 6, 1)
RESERVE = datetime(2026, 10, 2)
WINDOWS = (30, 60, 120, 240)
RULES = {   # name -> (window list, k list, predicate(f, k))
    "opp_flow":  lambda f, k: f["n_opp"] >= k,
    "same_flow": lambda f, k: f["n_same"] >= k,
    "same_loss": lambda f, k: f["l_same"] >= k and f["w_same"] == 0,
    "opp_win":   lambda f, k: f["w_opp"] >= k and f["l_opp"] == 0,
    "same_wr_lt_half": lambda f, k: (f["w_same"] + f["l_same"]) >= k and f["w_same"] < f["l_same"],
    "opp_wr_gt_half":  lambda f, k: (f["w_opp"] + f["l_opp"]) >= k and f["w_opp"] > f["l_opp"],
}


class Index:
    """Sorted setup / resolution times per side for O(log n) window counts."""

    def __init__(self, entries):
        self.setups = {"long": [], "short": []}
        self.res = {("long", "win"): [], ("long", "loss"): [], ("short", "win"): [], ("short", "loss"): []}
        for e in entries:
            self.setups[e["side"]].append(e["setup_dt"])
            if e["outcome"] in ("win", "loss"):
                self.res[(e["side"], e["outcome"])].append(e["resolved_dt"])
        for v in self.setups.values():
            v.sort()
        for v in self.res.values():
            v.sort()

    @staticmethod
    def _n(arr, lo, hi, hi_inclusive):
        a = bisect.bisect_right(arr, lo)
        b = bisect.bisect_right(arr, hi) if hi_inclusive else bisect.bisect_left(arr, hi)
        return max(0, b - a)

    def features(self, side, now, w):
        lo, opp = now - timedelta(minutes=w), ("short" if side == "long" else "long")
        return {"n_same": self._n(self.setups[side], lo, now, False),      # before THIS setup is added
                "n_opp": self._n(self.setups[opp], lo, now, False),
                "w_same": self._n(self.res[(side, "win")], lo, now, True),
                "l_same": self._n(self.res[(side, "loss")], lo, now, True),
                "w_opp": self._n(self.res[(opp, "win")], lo, now, True),
                "l_opp": self._n(self.res[(opp, "loss")], lo, now, True)}


def split_stats(trades):
    out = {"ALL": stats(trades)}
    out["IS"] = stats([t for t in trades if t["fill_dt"] < SPLIT])
    out["HO"] = stats([t for t in trades if t["fill_dt"] >= SPLIT])
    out["years"] = {y: stats([t for t in trades if t["fill_dt"].year == y]) for y in range(2020, 2027)}
    return out


def year_null(trades, forb, n_perm=300, seed=1):
    """Year-stratified random null for the allowed-minus-forbidden WR gap (pooled)."""
    rng = random.Random(seed)
    by_year = {}
    for t, f in zip(trades, forb):
        by_year.setdefault(t["fill_dt"].year, []).append((t, f))

    def gap(pairs_by_year):
        a = [t for ps in pairs_by_year.values() for t, f in ps if not f]
        b = [t for ps in pairs_by_year.values() for t, f in ps if f]
        if not a or not b:
            return 0.0
        wr = lambda xs: sum(1 for t in xs if t["outcome"] == "win") / max(1, sum(1 for t in xs if t["outcome"] in ("win", "loss")))
        return wr(a) - wr(b)
    obs = gap(by_year)
    k = 0
    for _ in range(n_perm):
        sh = {}
        for y, ps in by_year.items():
            fl = [f for _, f in ps]
            rng.shuffle(fl)
            sh[y] = [(t, f) for (t, _), f in zip(ps, fl)]
        if gap(sh) >= obs:
            k += 1
    return round(obs * 100, 2), round((k + 1) / (n_perm + 1), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--source", default="setups", choices=["setups", "sweeps"])
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-10-02")
    ap.add_argument("--window-check", type=int, default=60, help="the engine-recorded window to verify against")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trades-out", type=Path)
    ap.add_argument("--print", type=int, default=0, dest="nprint")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    bars, _ = load_window(datetime.fromisoformat(a.start), datetime.fromisoformat(a.end), SOURCES)
    assert bars[-1].dt < RESERVE, f"reserve breached: last bar {bars[-1].dt}"
    print(f"last bar loaded: {bars[-1].dt}", flush=True)
    hold = {}

    def hook(eng):
        hold["eng"] = eng
        eng.sm.flow.archive = []
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", setup_flow_source=a.source,
                            setup_flow_window_min=a.window_check, _on_engine=hook)
    led = hold["eng"].sm.flow
    entries = led.all_entries()
    idx = Index(entries)
    base = split_stats(trades)
    print(f"[{code_version()}] {a.config} source={a.source}: {len(trades)} trades net {base['ALL']['net']:+.1f} "
          f"(IS {base['IS']['net']:+.1f} / HO {base['HO']['net']:+.1f}); ledger {len(entries)} entries, "
          f"resolved {led.resolved_counts}", flush=True)
    # identity check: the engine's recorded features at window_check == the post-hoc join
    mism = 0
    for t in trades:
        f = idx.features(t["side"], t["setup_dt"], a.window_check)
        for k in f:
            if t.get(f"flow_{k}") != f[k]:
                mism += 1
                break
    print(f"identity check at window {a.window_check}: {mism} mismatches over {len(trades)} trades", flush=True)
    assert mism == 0, "post-hoc features differ from the engine's causal features"
    feats = {w: [idx.features(t["side"], t["setup_dt"], w) for t in trades] for w in WINDOWS}
    # shadow population per side (base rates)
    pop = {}
    for sd in ("long", "short"):
        es = [e for e in entries if e["side"] == sd]
        wl = [e for e in es if e["outcome"] in ("win", "loss")]
        pop[sd] = {"n": len(es), "resolved": len(wl),
                   "shadow_wr": round(100 * sum(1 for e in wl if e["outcome"] == "win") / max(1, len(wl)), 1),
                   "outcomes": {o: sum(1 for e in es if e["outcome"] == o) for o in ("win", "loss", "flat", "rejected", "expired")}}
    screen = []
    for rule, pred in RULES.items():
        for w in WINDOWS:
            for k in (1, 2, 3):
                forb = [pred(f, k) for f in feats[w]]
                nf = sum(forb)
                if nf < 20 or nf > len(trades) - 20:
                    continue
                allowed = [t for t, f in zip(trades, forb) if not f]
                forbidden = [t for t, f in zip(trades, forb) if f]
                sa, sf = split_stats(allowed), split_stats(forbidden)
                gapw, p = year_null(trades, forb)
                yrs = sum(1 for y in range(2020, 2027)
                          if sa["years"][y]["n"] and sf["years"][y]["n"] and sa["years"][y]["wr"] > sf["years"][y]["wr"])
                screen.append({"rule": rule, "window": w, "k": k, "n_forbidden": nf, "share": round(nf / len(trades), 3),
                               "allowed": {x: sa[x] for x in ("ALL", "IS", "HO")},
                               "forbidden": {x: sf[x] for x in ("ALL", "IS", "HO")},
                               "wr_gap_IS": round(sa["IS"]["wr"] - sf["IS"]["wr"], 1) if sf["IS"]["n"] else None,
                               "wr_gap_HO": round(sa["HO"]["wr"] - sf["HO"]["wr"], 1) if sf["HO"]["n"] else None,
                               "years_allowed_better": yrs, "wr_gap_pooled": gapw, "null_p": p})
    screen.sort(key=lambda s: -(s["forbidden"]["ALL"]["n"] * (s["allowed"]["ALL"]["per"] - s["forbidden"]["ALL"]["per"])))
    out = {"code_version": code_version(), "config": a.config, "source": a.source, "last_bar": str(bars[-1].dt),
           "n_trades": len(trades), "base": {x: base[x] for x in ("ALL", "IS", "HO")}, "ledger_entries": len(entries),
           "resolved_counts": led.resolved_counts, "population": pop, "identity_mismatches": mism, "screen": screen}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(f"\n{'rule':16s} {'w':>4s} {'k':>2s} {'forb':>5s} {'share':>6s} | allowed n/WR/net  IS  HO | forbidden n/WR/net  IS  HO | "
          f"gapIS gapHO yrs  p")
    for s in screen[:40]:
        A, F = s["allowed"], s["forbidden"]
        print(f"{s['rule']:16s} {s['window']:4d} {s['k']:2d} {s['n_forbidden']:5d} {s['share']:6.3f} | "
              f"{A['ALL']['n']:4d} {A['ALL']['wr']:4.1f} {A['ALL']['net']:+6.1f} {A['IS']['net']:+6.1f} {A['HO']['net']:+6.1f} | "
              f"{F['ALL']['n']:4d} {F['ALL']['wr']:4.1f} {F['ALL']['net']:+6.1f} {F['IS']['net']:+6.1f} {F['HO']['net']:+6.1f} | "
              f"{s['wr_gap_IS'] if s['wr_gap_IS'] is not None else 0:+5.1f} {s['wr_gap_HO'] if s['wr_gap_HO'] is not None else 0:+5.1f} "
              f"{s['years_allowed_better']}/7 {s['null_p']:.3f}")
    if a.trades_out:
        import csv
        with a.trades_out.open("w", newline="") as f:
            w = csv.writer(f)
            cols = ["fill_dt", "setup_dt", "side", "market", "r", "rr", "outcome"]
            for wdw in WINDOWS:
                cols += [f"{k}_{wdw}" for k in ("n_same", "n_opp", "w_same", "l_same", "w_opp", "l_opp")]
            w.writerow(cols)
            for t, *fs in zip(trades, *[feats[wdw] for wdw in WINDOWS]):
                row = [t["fill_dt"], t["setup_dt"], t["side"], coarse_of(t["fill_dt"]), t["r"], round(t["rr"], 3), t["outcome"]]
                for f in fs:
                    row += [f[k] for k in ("n_same", "n_opp", "w_same", "l_same", "w_opp", "l_opp")]
                w.writerow(row)
    if a.nprint:
        print(f"\n--- {a.nprint} trades with the ledger entries inside their {a.window_check}-minute window (hand check) ---")
        step = max(1, len(trades) // a.nprint)
        for t in trades[::step][:a.nprint]:
            now, lo = t["setup_dt"], t["setup_dt"] - timedelta(minutes=a.window_check)
            print(f"\nTRADE {t['side']:5s} setup {t['setup_dt']} fill {t['fill_dt']} entry {t['entry']} stop {t['stop']} "
                  f"R {t['r']:.2f} rr {t['rr']:+.2f} | engine flow: " +
                  " ".join(f"{k}={t.get('flow_' + k)}" for k in ("n_same", "n_opp", "w_same", "l_same", "w_opp", "l_opp")))
            for e in entries:
                in_setup = lo < e["setup_dt"] < now
                in_res = e["outcome"] in ("win", "loss") and lo < e["resolved_dt"] <= now
                if in_setup or in_res:
                    print(f"   ledger {e['side']:5s} setup {e['setup_dt']} line {e['line']} trig {e['trigger_dt']} fill {e['fill_dt']} "
                          f"entry {e['entry']} stop {e['stop']} tp {e['tp']} -> {e['outcome']} @ {e['resolved_dt']}"
                          f"{' [setup in window]' if in_setup else ''}{' [resolved in window]' if in_res else ''}")


if __name__ == "__main__":
    main()
