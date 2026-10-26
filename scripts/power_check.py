"""Power check for phantom-filter screens (T44/T45 style): minimum detectable effect + positive control.

Run it BEFORE the screen, as part of the pre-registration (optimize-research skill, "Power statement").
It reads the base trade list's net R and only the COUNT of flagged trades per half — it never prints or
uses the flagged trades' outcomes, so running it does not spend the test.

  .venv/bin/python scripts/power_check.py --trades research/T44_htf_wick/runs/OFF_london.csv \\
      --flagged research/T44_htf_wick/runs/ENGINE_london_rel_q67_phantoms.csv [--save power.json]
  .venv/bin/python scripts/power_check.py --trades OFF_asia.csv --flags flags_ASIA.csv   # ext-flag intervals
  .venv/bin/python scripts/power_check.py --trades OFF_asia.csv --flag-frac 0.33        # planned share only

What it reports, per market x ALL / IS / HO:
- SD of net R per trade and the noise SD of the phantom gain G = -(sum of flagged net R) under random
  flagging (finite-population, the same quantity the trade-matched null spreads over);
- analytic MDE at 80 % power / one-sided alpha .05: "MDE G" = phantom gain above the null's mean, and
  "gap R/t" = how much worse per trade the flagged trades must be than the unflagged ones to produce it
  (the null draws from the whole pool, flagged included, so G rises by gap * k * (1 - k/n)); also in
  win-rate points (a win -> loss swap moves net R by ~2R, so a 0.10 R/t gap ~ 5 WR pts).
Positive control (simulation): draw a random flag set with the real per-half counts, PLANT an effect
(flagged trades' net R lowered by --shift R each, or --plant flip: a fraction of flagged wins become
losses), and run the screen exactly as T44/T45 do — trade-matched null, same count per half, p = (k+1)/(D+1)
— then report the detection rate over --reps repetitions for: p_ALL <= .05; the stage-2 null rule
(p_ALL <= .05, p_IS <= .10, p_HO <= .10); and the full stage 1 + stage 2 rule (G_IS, G_HO >= -3 and one > 0,
>= 4/7 years with G_year >= -0.5, kept gross R/t > 0, >= 20 flagged per half, NY: ON > 0 both halves).
Cousin / neighbour / family checks are not simulated, so the full-rule rate is an upper bound.
Shift 0 is always run as the size check (p_ALL <= .05 must fire ~5 %). With --search (default on) it also
bisects the shift at which the FULL rule detects 80 % — the honest MDE of the conjunction rule.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
Z_ALPHA, Z_POWER = 1.6448536, 0.8416212          # one-sided .05, power .80
WIN_SWAP_R = 2.0                                 # a TP win (+1R) turned into a stop loss (-1R)


# ---------------------------------------------------------------- loading
def load_trades(path):
    """Base trade list (t27_c1 --trades-out / the T44-T45 runs/OFF_*.csv) -> dict of numpy arrays."""
    rows = list(csv.DictReader(open(path)))
    assert rows, f"{path}: no trades"
    fill = [datetime.fromisoformat(r["fill_dt"]) for r in rows]
    return {
        "fill_dt": np.array([r["fill_dt"] for r in rows]),
        "setup_dt": np.array([r.get("setup_dt", "") for r in rows]),
        "side": np.array([r["side"] for r in rows]),
        "market": np.array([r.get("market") or "ALL" for r in rows]),
        "net": np.array([float(r["net_rr"]) for r in rows]),
        "rr": np.array([float(r["rr"]) for r in rows]),
        "win": np.array([r.get("outcome") == "win" for r in rows]),
        "half": np.array(["IS" if f < SPLIT else "HO" for f in fill]),
        "year": np.array([f.year for f in fill]),
    }


def flag_mask(T, flagged=None, flags=None, labels=None):
    """Flagged base trades: --flagged = csv of fill_dt[,side] (e.g. an engine *_phantoms.csv; joined on
    fill_dt + side, as sweep_tools phantom-null); --flags = ext-flag intervals matched on setup_dt."""
    n = len(T["net"])
    mask = np.zeros(n, bool)
    if flagged:
        key = {(f, s): i for i, (f, s) in enumerate(zip(T["fill_dt"], T["side"]))}
        for r in csv.DictReader(open(flagged)):
            fd = datetime.fromisoformat(r["fill_dt"]).isoformat(sep=" ")
            hits = [key[(fd, s)] for s in ([r["side"]] if r.get("side") else ["long", "short"]) if (fd, s) in key]
            if not hits:
                raise SystemExit(f"flagged fill {fd} {r.get('side')} is not a base trade")
            mask[hits] = True
    if flags:
        sys.path.insert(0, str(ROOT))
        from src.ext_flags import load_ext_flags
        ef = load_ext_flags(flags, labels)
        for i, (sd, s) in enumerate(zip(T["setup_dt"], T["side"])):
            assert sd, "--flags needs a setup_dt column"
            mask[i] = ef.match(s, datetime.fromisoformat(sd)) is not None
    return mask


def counts_by_half(T, sel, mask=None, frac=None):
    """Planned flagged count per half inside the selection `sel` (a market)."""
    out = {}
    for h in ("IS", "HO"):
        n_h = int((sel & (T["half"] == h)).sum())
        out[h] = int(round(frac * n_h)) if frac is not None else int((mask & sel & (T["half"] == h)).sum())
    return out


# ---------------------------------------------------------------- analytic MDE
def mde(net_by_half, k_by_half, z_alpha=Z_ALPHA, z_power=Z_POWER):
    """Analytic MDE of the phantom gain for random flagging of k_h of the n_h trades in each half.
    Var(sum of a random k-subset) = k * s^2 * (n - k) / (n - 1) (finite population)."""
    out, var_all, k_all, n_all, eff_all = {}, 0.0, 0, 0, 0.0
    for h in ("IS", "HO"):
        v, k = np.asarray(net_by_half[h], float), int(k_by_half[h])
        n = len(v)
        s = float(v.std(ddof=1)) if n > 1 else 0.0
        var = k * s * s * (n - k) / (n - 1) if n > 1 else 0.0
        eff = k * (n - k) / n if n else 0.0
        out[h] = _mde_row(n, k, s, var, eff, z_alpha, z_power)
        var_all, k_all, n_all, eff_all = var_all + var, k_all + k, n_all + n, eff_all + eff
    s_all = float(np.concatenate([np.asarray(net_by_half[h], float) for h in ("IS", "HO")]).std(ddof=1))
    out["ALL"] = _mde_row(n_all, k_all, s_all, var_all, eff_all, z_alpha, z_power)
    return out


def _mde_row(n, k, s, var, eff, za, zp):
    """mde_total = phantom gain ABOVE the null's mean detected 80 % of the time. The null draws from the
    whole pool (flagged trades included), so a gap of d R/trade between flagged and unflagged trades
    lifts G above the null mean by d * k * (1 - k/n) = d * eff; mde_per_trade = mde_total / eff."""
    sd_g = float(np.sqrt(var))
    tot = (za + zp) * sd_g
    per = tot / eff if eff else float("inf")
    return {"n": n, "k": k, "sd_trade": round(s, 4), "sd_gain": round(sd_g, 2), "mde_total": round(tot, 2),
            "mde_per_trade": round(per, 4), "mde_wr_pts": round(100 * per / WIN_SWAP_R, 1)}


# ---------------------------------------------------------------- the screen (T44/T45 rule)
def null_index(n, k, draws, rng):
    """D x k random subsets of range(n) — the T45 / sweep_tools phantom-null draw (argpartition)."""
    if k == 0:
        return np.zeros((draws, 0), int)
    if k >= n:
        return np.tile(np.arange(n), (draws, 1))
    return np.argpartition(rng.random((draws, n)), k - 1, axis=1)[:, :k]


def screen(net_h, rr_h, year_h, flag_h, null_idx, ny=False):
    """Score one flag set exactly as T44/T45: gain G = -(flagged net R) per half, trade-matched null per
    half (pooled draw = IS draw + HO draw), p = (k+1)/(D+1), stage 1 + stage 2. Inputs are dicts by half."""
    G, sims = {}, {}
    for h in ("IS", "HO"):
        G[h] = -float(net_h[h][flag_h[h]].sum())
        sims[h] = -net_h[h][null_idx[h]].sum(axis=1)
    G["ALL"], sims["ALL"] = G["IS"] + G["HO"], sims["IS"] + sims["HO"]
    D = len(sims["ALL"])
    p = {h: (1 + int((sims[h] >= G[h] - 1e-9).sum())) / (D + 1) for h in ("ALL", "IS", "HO")}
    excess = G["ALL"] - float(sims["ALL"].mean())
    gy = {y: 0.0 for y in YEARS}
    for h in ("IS", "HO"):
        for y, v in zip(year_h[h][flag_h[h]], net_h[h][flag_h[h]]):
            if y in gy:
                gy[y] -= v
    kept_rr = np.concatenate([rr_h[h][~flag_h[h]] for h in ("IS", "HO")])
    on = {h: float(net_h[h][~flag_h[h]].sum()) for h in ("IS", "HO")}
    s1 = (G["IS"] >= -3 and G["HO"] >= -3 and max(G["IS"], G["HO"]) > 0
          and sum(v >= -0.5 for v in gy.values()) >= 4
          and (kept_rr.mean() if len(kept_rr) else 0) > 0
          and flag_h["IS"].sum() >= 20 and flag_h["HO"].sum() >= 20)
    if ny:
        s1 = s1 and on["IS"] > 0 and on["HO"] > 0
    s2null = p["ALL"] <= .05 and p["IS"] <= .10 and p["HO"] <= .10
    return {"G": G, "excess": excess, "p": p, "null_all": p["ALL"] <= .05, "stage2_null": s2null, "full": bool(s1 and s2null)}


def positive_control(net_h, rr_h, year_h, win_h, k_h, shift=0.0, flip=0.0, reps=300, draws=2000, seed=1, ny=False):
    """Plant an effect on RANDOM flag sets of the planned size and count how often the screen finds it.
    shift: flagged trades' net R (and gross) lowered by `shift` R each; flip: each flagged win turns into
    a loss with probability `flip` (net and gross -2R). The null draws are fixed per call (seeded), like a
    real screen's single seeded null; the planted values change per repetition."""
    rng = np.random.default_rng(seed)
    nidx = {h: null_index(len(net_h[h]), k_h[h], draws, rng) for h in ("IS", "HO")}
    hits = {"null_all": 0, "stage2_null": 0, "full": 0}
    gsum = 0.0
    for _ in range(reps):
        fl, nv, rv = {}, {}, {}
        for h in ("IS", "HO"):
            n = len(net_h[h])
            m = np.zeros(n, bool)
            m[rng.choice(n, k_h[h], replace=False)] = True
            d = np.where(m, shift, 0.0)
            if flip:
                d = d + np.where(m & win_h[h] & (rng.random(n) < flip), WIN_SWAP_R, 0.0)
            fl[h], nv[h], rv[h] = m, net_h[h] - d, rr_h[h] - d
        r = screen(nv, rv, year_h, fl, nidx, ny=ny)
        gsum += r["excess"]
        for key in hits:
            hits[key] += bool(r[key])
    return {"shift": round(shift, 4), "flip": flip, "reps": reps, "mean_excess_G": round(gsum / reps, 2),
            **{f"det_{k}": round(v / reps, 3) for k, v in hits.items()}}


def search_mde(net_h, rr_h, year_h, win_h, k_h, hi, reps, draws, seed, ny, target=0.8, iters=8):
    """Bisect the planted shift at which the FULL rule detects `target` of the time."""
    lo_s, hi_s = 0.0, hi
    if positive_control(net_h, rr_h, year_h, win_h, k_h, hi_s, 0, reps, draws, seed, ny)["det_full"] < target:
        return None
    for _ in range(iters):
        mid = (lo_s + hi_s) / 2
        if positive_control(net_h, rr_h, year_h, win_h, k_h, mid, 0, reps, draws, seed, ny)["det_full"] >= target:
            hi_s = mid
        else:
            lo_s = mid
    return round(hi_s, 4)


# ---------------------------------------------------------------- driver
def run(T, mask=None, frac=None, shift=None, flip=0.0, reps=300, draws=2000, seed=1, search=True):
    out = {}
    for mk in sorted(set(T["market"])):
        sel = T["market"] == mk
        k_h = counts_by_half(T, sel, mask, frac)
        part = {h: sel & (T["half"] == h) for h in ("IS", "HO")}
        net_h = {h: T["net"][part[h]] for h in part}
        rr_h = {h: T["rr"][part[h]] for h in part}
        year_h = {h: T["year"][part[h]] for h in part}
        win_h = {h: T["win"][part[h]] for h in part}
        ny = mk.startswith("NEWYORK")
        m = mde(net_h, k_h)
        planted = m["ALL"]["mde_per_trade"] if shift is None else shift
        pc = [positive_control(net_h, rr_h, year_h, win_h, k_h, 0.0, 0.0, reps, draws, seed, ny),
              positive_control(net_h, rr_h, year_h, win_h, k_h, planted, flip, reps, draws, seed, ny)]
        res = {"k_by_half": k_h, "mde": m, "positive_control": pc}
        if search:
            res["full_rule_mde_per_trade"] = search_mde(net_h, rr_h, year_h, win_h, k_h, 4 * max(planted, .05),
                                                        reps, draws, seed, ny)
            if res["full_rule_mde_per_trade"] is not None:
                eff = sum(k * (len(net_h[h]) - k) / len(net_h[h]) for h, k in k_h.items() if len(net_h[h]))
                res["full_rule_mde_total"] = round(res["full_rule_mde_per_trade"] * eff, 1)
        out[mk] = res
    return out


def report(out):
    for mk, r in out.items():
        print(f"\n== {mk}  flagged per half {r['k_by_half']}")
        print(f"  {'':4s} {'n':>5s} {'k':>4s} {'SD/t':>6s} {'noiseSD(G)':>10s} {'MDE G':>8s} {'gap R/t':>8s} {'~WR pts':>7s}")
        for h in ("ALL", "IS", "HO"):
            x = r["mde"][h]
            print(f"  {h:4s} {x['n']:5d} {x['k']:4d} {x['sd_trade']:6.3f} {x['sd_gain']:10.1f} "
                  f"{x['mde_total']:+8.1f} {x['mde_per_trade']:+8.3f} {x['mde_wr_pts']:7.1f}")
        for pc in r["positive_control"]:
            what = f"shift {pc['shift']:+.3f} R/t" + (f" + flip {pc['flip']:.0%} of wins" if pc["flip"] else "")
            print(f"  positive control [{what}] G above null mean {pc['mean_excess_G']:+.1f} over {pc['reps']} reps: "
                  f"p_ALL<=.05 {pc['det_null_all']:.0%} | stage-2 null {pc['det_stage2_null']:.0%} | "
                  f"full rule {pc['det_full']:.0%}")
        if "full_rule_mde_per_trade" in r:
            v = r["full_rule_mde_per_trade"]
            print("  full-rule MDE (80 % detection): " + ("> search ceiling" if v is None else
                  f"gap {v:+.3f} R/t = G {r['full_rule_mde_total']:+.1f}R above the null mean (~{100 * v / WIN_SWAP_R:.1f} WR pts)"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trades", required=True, help="base trade list csv (fill_dt, setup_dt, side, market, rr, net_rr, outcome)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--flagged", help="csv of fill_dt[,side] of the flagged trades (only the COUNT per half is used)")
    g.add_argument("--flags", help="ext-flag interval csv (start_et,end_et,side,label) matched on setup_dt")
    g.add_argument("--flag-frac", type=float, help="planned flagged share of each half (no flag file yet)")
    ap.add_argument("--labels", default=None, help="with --flags: keep only these labels (a,b)")
    ap.add_argument("--shift", type=float, default=None, help="planted R/trade (default: the analytic ALL MDE)")
    ap.add_argument("--flip", type=float, default=0.0, help="also flip this fraction of flagged wins to losses")
    ap.add_argument("--reps", type=int, default=300)
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--no-search", dest="search", action="store_false")
    ap.add_argument("--save")
    a = ap.parse_args(argv)
    T = load_trades(a.trades)
    labels = a.labels.split(",") if a.labels else None
    mask = None if a.flag_frac is not None else flag_mask(T, a.flagged, a.flags, labels)
    out = run(T, mask, a.flag_frac, a.shift, a.flip, a.reps, a.draws, a.seed, a.search)
    report(out)
    if a.save:
        Path(a.save).write_text(json.dumps({"trades": a.trades, "flagged_from": a.flagged or a.flags or a.flag_frac,
                                            "reps": a.reps, "draws": a.draws, "seed": a.seed, "markets": out},
                                           indent=1, default=str))
    return out


if __name__ == "__main__":
    main()
