"""T48.1 (B27) — NQ 20/10-trading-day drift, per base trade; flag files; T37.C4P size_raw cross-check.

Daily close = close of the 15:59 ET bar of a calendar date (no 15:59 bar -> no close that date). r20_D =
ln(c_D) - ln(c_{D-20 closes}); sd = date(setup_dt + 6h); D = latest close date < sd. against = (long & r<0) |
(short & r>0); r == 0 or missing -> neutral. OUTCOME-FREE (t48lib.load_base reads allowed columns only).

  cd research/T48_backlog_leftovers && ../../.venv/bin/python features_drift.py
"""
import json

import numpy as np
import pandas as pd

from t48lib import HERE, ROOT, load_bars, load_base, write_trade_flags, side_half_counts, MARKETS

A = load_bars()
dt = pd.DatetimeIndex(A["dt"].astype("datetime64[ns]"))
c = pd.Series(A["c"], index=dt)
is1559 = (dt.hour == 15) & (dt.minute == 59)
dc = c[is1559]
dc.index = dc.index.normalize()
assert dc.index.is_unique
# trading dates without a 15:59 bar: calendar dates carrying RTH bars (09:30-15:58) but no 15:59 bar
hm = dt.hour * 100 + dt.minute
rth_dates = pd.DatetimeIndex(dt[(hm >= 930) & (hm < 1559)].normalize().unique())
no_close = sorted(set(rth_dates) - set(dc.index))
print(f"daily closes {len(dc)} ({dc.index[0].date()} .. {dc.index[-1].date()}); RTH dates without a 15:59 bar: "
      f"{len(no_close)}")

lc = np.log(dc.values)
close_dates = dc.index.values
res = {"no_close_dates": {"n": len(no_close), "dates": [d.strftime("%Y-%m-%d") for d in no_close]}}

T37 = {"ASIA": "C4P_asia.csv", "LONDON": "C4P.csv", "NEWYORK": "C4P_ny.csv"}
counts, cross = {}, {}
for mk in MARKETS:
    T = load_base(mk)
    T["sd"] = (T.setup_dt + pd.Timedelta(hours=6)).dt.normalize()
    j = np.searchsorted(close_dates, T.sd.values, side="left") - 1          # latest close date < sd
    assert (j >= 20).all(), "warm-up too short"
    T["D"] = close_dates[j]
    assert (T.D < T.sd).all()
    T["close_D"] = dc.values[j]
    T["close_D20"] = dc.values[j - 20]
    T["close_D10"] = dc.values[j - 10]
    T["r20"] = lc[j] - lc[j - 20]
    T["r10"] = lc[j] - lc[j - 10]
    lg, sh = (T.side == "long").values, (T.side == "short").values
    for w in ("20", "10"):
        r = T[f"r{w}"].values
        T[f"against{w}"] = ((lg & (r < 0)) | (sh & (r > 0))).astype(int)
        T[f"with{w}"] = ((lg & (r > 0)) | (sh & (r < 0))).astype(int)
        T[f"neutral{w}"] = (~np.isfinite(r) | (r == 0)).astype(int)
    # D's 15:59 bar strictly before the setup candle
    assert ((T.D + pd.Timedelta(hours=15, minutes=59)) < T.setup_dt).all()
    cols = ["setup_dt", "fill_dt", "side", "market", "sd", "D", "close_D", "close_D20", "close_D10", "r20", "r10",
            "against20", "against10", "with20"]
    F = T[cols].copy()
    for k in ("sd", "D"):
        F[k] = F[k].dt.strftime("%Y-%m-%d")
    F.to_csv(HERE / "features" / f"features_drift_{mk}.csv", index=False)
    write_trade_flags(HERE / "flags" / f"B27_against20_{mk}.csv", T, T.against20 == 1, "B27_against20")
    write_trade_flags(HERE / "flags" / f"B27_against10_{mk}.csv", T, T.against10 == 1, "B27_against10")
    write_trade_flags(HERE / "flags" / f"B27_against20_short_{mk}.csv", T, (T.against20 == 1) & sh,
                      "B27_against20_short")
    write_trade_flags(HERE / "flags" / f"B27_against20_long_{mk}.csv", T, (T.against20 == 1) & lg,
                      "B27_against20_long")
    T["size_raw"] = np.where(T.with20 == 1, 1.5, np.where(T.against20 == 1, 0.5, 1.0))
    T[["setup_dt", "side", "size_raw"]].to_csv(HERE / "features" / f"tilt_sizes_{mk}.csv", index=False)

    # T37 cross-check (reads ONLY setup_dt, side, size_raw)
    R = pd.read_csv(ROOT / "research/T37/C_tilts/pertrade" / T37[mk], usecols=["setup_dt", "side", "size_raw"],
                    parse_dates=["setup_dt"])
    assert not R.duplicated(["setup_dt", "side"]).any() and not T.duplicated(["setup_dt", "side"]).any()
    M = T[["setup_dt", "side", "against20", "with20", "neutral20"]].merge(R, on=["setup_dt", "side"], how="outer",
                                                                          indicator=True)
    both = M._merge == "both"
    agree_a = (M.against20[both] == 1) == (M.size_raw[both] == 0.5)
    agree_all = (M.size_raw[both] == np.where(M.with20[both] == 1, 1.5, np.where(M.against20[both] == 1, 0.5, 1.0)))
    cross[mk] = {"t37_file": T37[mk], "n_t48": len(T), "n_t37": len(R), "joined": int(both.sum()),
                 "unmatched": int((~both).sum()), "against20_vs_size05_agree_pct": round(100 * agree_a.mean(), 3),
                 "against20_mismatches": int((~agree_a).sum()), "all3_states_agree_pct": round(100 * agree_all.mean(), 3)}
    if (~agree_a).any() or (~both).any():
        print(M[both][~agree_a.values].head(5))
        raise SystemExit(f"T37 cross-check mismatch in {mk}")

    c = {"against20": side_half_counts(T, T.against20 == 1), "against10": side_half_counts(T, T.against10 == 1),
         "neutral20": side_half_counts(T, T.neutral20 == 1), "neutral10": side_half_counts(T, T.neutral10 == 1),
         "with20": side_half_counts(T, T.with20 == 1),
         "against20_short": side_half_counts(T, (T.against20 == 1) & sh),
         "against20_long": side_half_counts(T, (T.against20 == 1) & lg),
         "abs_r20_lt_0.01": side_half_counts(T, np.abs(T.r20) < 0.01),
         "per_year_against20": {int(y): {"n": int(len(g)), "k": int(g.against20.sum()),
                                         "share": round(g.against20.mean(), 3)} for y, g in T.groupby("year")},
         "per_year_against10": {int(y): {"n": int(len(g)), "k": int(g.against10.sum()),
                                         "share": round(g.against10.mean(), 3)} for y, g in T.groupby("year")}}
    counts[mk] = c
    print(mk, "n", len(T), "against20", int(T.against20.sum()), "against10", int(T.against10.sum()),
          "neutral20", int(T.neutral20.sum()), "|r20|<.01", int((np.abs(T.r20) < 0.01).sum()), "T37", cross[mk])

res["counts"] = counts
res["t37_cross_check"] = cross
(HERE / "results" / "counts_B27.json").write_text(json.dumps(res, indent=1, default=str))
