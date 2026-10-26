"""T44 screen — phantom S6 trades when the forming clock-hour candle's opposing run at the setup close is
>= the pre-registered IS quantile (PREREG.md, thresholds.json). Phantom identity: gain = -(net R of flagged).

  .venv/bin/python research/T44_htf_wick/screen.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import load_arrays, feature_at, minute_of   # noqa: E402

CELLS = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
VERDICT_MKTS = ("ASIA", "LONDON", "NEWYORK")
FORMS, QS = ("rel", "pts"), ("q67", "q75")
YEARS = range(2020, 2027)
NDRAW = 2000


def load(A, name):
    df = pd.read_csv(HERE / "runs" / f"{name}.csv")
    df["setup_dt"] = pd.to_datetime(df["setup_dt"]); df["fill_dt"] = pd.to_datetime(df["fill_dt"])
    i = np.searchsorted(A["T"], np.array([minute_of(d.to_pydatetime()) for d in df["setup_dt"]]))
    f = [feature_at(A, int(k), s) for k, s in zip(i, df["side"])]
    df["run_pts"] = [x[0] for x in f]; df["run_rel"] = [x[2] for x in f]
    df["half"] = np.where(df["fill_dt"] < pd.Timestamp("2023-06-01"), "IS", "HO")
    df["year"] = df["fill_dt"].dt.year
    df["win"] = df["outcome"] == "win"; df["dec"] = df["outcome"].isin(["win", "loss"])
    return df


def wr(d):
    return round(100 * d["win"].sum() / max(1, d["dec"].sum()), 1)


def null_draws(net, k, rng):
    """G of NDRAW random same-count flag sets from this pool (sum of -net)."""
    if k == 0:
        return np.zeros(NDRAW)
    return np.array([-net[rng.choice(len(net), k, replace=False)].sum() for _ in range(NDRAW)])


def main():
    A = load_arrays()
    th = json.loads((HERE / "thresholds.json").read_text())["thresholds"]
    rng = np.random.default_rng(1)
    rows = {}
    for mk, name in CELLS.items():
        df = load(A, name)
        base = {h: df.loc[df["half"] == h, "net_rr"].sum() for h in ("IS", "HO")}
        for form in FORMS:
            for q in QS:
                thr = th[mk][f"{form}_{q}"]
                fl = df[f"run_{form}"] >= thr
                F, K = df[fl], df[~fl]
                G = {h: -F.loc[F["half"] == h, "net_rr"].sum() for h in ("IS", "HO")}
                r = {"market": mk, "form": form, "q": q, "thr": thr, "n": len(df), "n_flag": int(fl.sum()),
                     "share": round(float(fl.mean()), 3), "flag_net": round(float(F["net_rr"].sum()), 2),
                     "flag_wr": wr(F), "kept_wr": wr(K), "base_wr": wr(df),
                     "flag_per": round(float(F["net_rr"].mean()), 4) if len(F) else None,
                     "kept_per": round(float(K["net_rr"].mean()), 4),
                     "kept_gross_per": round(float(K["rr"].mean()), 4),
                     "base_IS": round(base["IS"], 2), "base_HO": round(base["HO"], 2),
                     "G_IS": round(G["IS"], 2), "G_HO": round(G["HO"], 2), "G": round(G["IS"] + G["HO"], 2),
                     "on_IS": round(base["IS"] + G["IS"], 2), "on_HO": round(base["HO"] + G["HO"], 2)}
                for h in ("IS", "HO"):
                    Fh = F[F["half"] == h]
                    r[f"n_flag_{h}"] = len(Fh); r[f"flag_wr_{h}"] = wr(Fh)
                r["G_year"] = {y: round(float(-F.loc[F["year"] == y, "net_rr"].sum()), 2) for y in YEARS}
                r["years_ok"] = sum(1 for v in r["G_year"].values() if v >= -0.5)
                r["side"] = {sd: {h: {"n_flag": int(((F["side"] == sd) & (F["half"] == h)).sum()),
                                      "flag_net": round(float(F.loc[(F["side"] == sd) & (F["half"] == h), "net_rr"].sum()), 2),
                                      "flag_wr": wr(F[(F["side"] == sd) & (F["half"] == h)]),
                                      "n_side": int(((df["side"] == sd) & (df["half"] == h)).sum()),
                                      "side_net": round(float(df.loc[(df["side"] == sd) & (df["half"] == h), "net_rr"].sum()), 2)}
                                  for h in ("IS", "HO")} for sd in ("long", "short")}
                # trade-matched null, per half, pooled = IS + HO draw
                d = {}
                for h in ("IS", "HO"):
                    pool = df.loc[df["half"] == h, "net_rr"].to_numpy()
                    d[h] = null_draws(pool, r[f"n_flag_{h}"], rng)
                d["ALL"] = d["IS"] + d["HO"]
                obs = {"IS": G["IS"], "HO": G["HO"], "ALL": G["IS"] + G["HO"]}
                for h in ("ALL", "IS", "HO"):
                    r[f"p_{h}"] = round(float((1 + (d[h] >= obs[h] - 1e-9).sum()) / (NDRAW + 1)), 4)
                    # post-hoc reverse-sign p: flagged trades BETTER than random (keep-only direction)
                    r[f"p_rev_{h}"] = round(float((1 + (d[h] <= obs[h] + 1e-9).sum()) / (NDRAW + 1)), 4)
                r["stage1"] = bool(G["IS"] >= -3 and G["HO"] >= -3 and max(G["IS"], G["HO"]) > 0
                                   and r["years_ok"] >= 4 and r["kept_gross_per"] > 0 and r["n_flag"] > 0)
                if mk.startswith("NEWYORK"):
                    r["stage1"] = bool(r["stage1"] and r["on_IS"] > 0 and r["on_HO"] > 0)
                rows[(mk, form, q)] = r
    for (mk, form, q), r in rows.items():
        cous = rows[(mk, "pts" if form == "rel" else "rel", q)]
        nb = rows[(mk, form, "q75" if q == "q67" else "q67")]
        r["cousin_ok"] = bool(cous["G_IS"] > 0 and cous["G_HO"] > 0)
        r["neighbour_ok"] = bool(nb["G_IS"] > 0 and nb["G_HO"] > 0)
        r["stage2"] = bool(r["stage1"] and r["p_ALL"] <= .05 and r["p_IS"] <= .10 and r["p_HO"] <= .10
                           and r["cousin_ok"] and r["neighbour_ok"])
        r["p_family"] = round(min(1.0, 6 * r["p_ALL"]), 4)
        r["verdict_cell"] = form == "rel" and mk in VERDICT_MKTS
        r["PASS"] = bool(r["verdict_cell"] and r["stage2"] and r["p_family"] <= .10)
    out = [rows[k] for k in rows]
    (HERE / "results.json").write_text(json.dumps(out, indent=1, default=str))
    print(f"{'cell':26s} {'flag':>5s} {'flagR':>7s} {'fWR':>5s}/{'kWR':>5s} | {'G_IS':>6s} {'G_HO':>6s} | "
          f"{'yrs':>3s} | p ALL/IS/HO        | s1 s2 cous nb PASS")
    for r in out:
        print(f"{r['market']+' '+r['form']+' '+r['q']:26s} {r['n_flag']:5d} {r['flag_net']:+7.1f} {r['flag_wr']:5.1f}/{r['kept_wr']:5.1f} | "
              f"{r['G_IS']:+6.1f} {r['G_HO']:+6.1f} | {r['years_ok']:3d} | {r['p_ALL']:.3f} {r['p_IS']:.3f} {r['p_HO']:.3f} | "
              f"{'Y' if r['stage1'] else '.'}  {'Y' if r['stage2'] else '.'}  {'Y' if r['cousin_ok'] else '.'}    "
              f"{'Y' if r['neighbour_ok'] else '.'}  {'PASS' if r['PASS'] else ('-' if r['verdict_cell'] else 'cousin/report')}")
    print(f"\nPASS: {sum(r['PASS'] for r in out)} of {sum(r['verdict_cell'] for r in out)} verdict cells; "
          f"stage1 {sum(r['stage1'] for r in out if r['verdict_cell'])}")


if __name__ == "__main__":
    main()
