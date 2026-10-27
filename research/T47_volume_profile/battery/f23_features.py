"""T47 Wave F.2 / F.3 (WO#20 Part A) — per-setup keep flags for the value-migration retest (setup H) and the broken-
level retest (setup C) on the S6 base lists. Outcome-free: reads the Wave-L features_<M>.csv (levels at S, roll-
adjusted, no outcome columns) and the bars (≤ S).

  .venv/bin/python research/T47_volume_profile/battery/f23_features.py            # features + flags + counts
  .venv/bin/python research/T47_volume_profile/battery/f23_features.py --prefix   # + the prefix test (100 / market)

Day scan for every base setup at S: the bars 18:00 (globex_day_start(S)) <= t < S, closes shifted into S's contract
(roll offsets of the Wave-L roll calendar, detect_rolls on 2019-12-01 -> 2026-10-02 bars).
F.2 (long; short mirrors with VAL-type levels broken DOWN and the dev VAH): L in {pRTH.vah, pON.vah}; break = first
close ABOVE L; broken_m = break_dt <= S - m min; migrated = |dev.val - L| <= tol; at_overlap = |line - L| <= tol.
  F2_keep (m 30, tol 2) / F2_keep_c (m 15, tol 4) / F2_break_only (m 30, tol 2, no migration condition).
F.3 (short; long mirrors with VAH / POC broken UP and the setup close above L): L in {pRTH.val, pRTH.poc, pON.val,
pON.poc}; break = first close BELOW L; retest = L - tol <= line <= L + tol and S.close < L.
  F3_keep (30, 2) / F3_keep_c (15, 4) / F3_vaonly (30, 2, VAL / VAH levels only).
-> features_F23_<M>.csv, flags/F23/<FLAG>_<M>.csv, results/F23/counts_F23.json, results/F23/prefix_test.json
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from features import load_bars, Ctx, compute, vp, write_setup_flags   # noqa: E402

MARKETS = ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2")
FLAGS = ("F2_keep", "F2_keep_c", "F2_break_only", "F3_keep", "F3_keep_c", "F3_vaonly")
SPLIT = datetime(2023, 6, 1)
RES = HERE / "results" / "F23"
FL = HERE / "flags" / "F23"


def num(x):
    return None if x in ("", None) else float(x)


def scan(idx, c, cum, S, side, line, lv):
    """lv: dict prth_vah/val/poc, pon_vah/val/poc, dev_vah/val (floats or None) at S. Returns (fields, flags)."""
    k = int(idx.searchsorted(S))
    assert idx[k] == S
    i0 = int(idx.searchsorted(vp.globex_day_start(S)))
    cs = c[i0:k] + (cum[k] - cum[i0:k])
    ts = idx[i0:k]
    s_close = float(c[k])
    out, fl = {}, {f: 0 for f in FLAGS}

    def brk(L, up):
        hit = np.flatnonzero(cs > L) if up else np.flatnonzero(cs < L)
        return None if len(hit) == 0 else ts[hit[0]].to_pydatetime()

    def old(b, m):
        return b is not None and b <= S - timedelta(minutes=m)

    def tag(name):        # side-neutral column names: rth_va / on_va / rth_poc / on_poc
        p_, k_ = name.split("_")
        return ("rth" if p_ == "prth" else "on") + ("_poc" if k_ == "poc" else "_va")

    # ---------------- F.2
    if side == "long":
        f2 = (("prth_vah", True), ("pon_vah", True)); dev = lv.get("dev_val")
    else:
        f2 = (("prth_val", False), ("pon_val", False)); dev = lv.get("dev_vah")
    for name, up in f2:
        L = lv.get(name)
        b = None if L is None else brk(L, up)
        mig = None if (L is None or dev is None) else abs(dev - L)
        ld = None if L is None else abs(line - L)
        out[f"f2_{tag(name)}"] = "" if L is None else L
        out[f"f2_{tag(name)}_break_dt"] = "" if b is None else str(b)
        out[f"f2_{tag(name)}_mig_dist"] = "" if mig is None else mig
        out[f"f2_{tag(name)}_line_dist"] = "" if ld is None else ld
        if L is None:
            continue
        if old(b, 30) and ld <= 2 and mig is not None and mig <= 2:
            fl["F2_keep"] = 1
        if old(b, 15) and ld <= 4 and mig is not None and mig <= 4:
            fl["F2_keep_c"] = 1
        if old(b, 30) and ld <= 2:
            fl["F2_break_only"] = 1
    out["f2_any_broken30"] = int(any(old(None if lv.get(n) is None else brk(lv[n], u), 30) for n, u in f2
                                     if lv.get(n) is not None))
    out["f2_any_broken30_migrated2"] = int(any(old(brk(lv[n], u), 30) and dev is not None and abs(dev - lv[n]) <= 2
                                               for n, u in f2 if lv.get(n) is not None))
    # ---------------- F.3
    if side == "short":
        f3 = (("prth_val", False, True), ("prth_poc", False, False), ("pon_val", False, True), ("pon_poc", False, False))
    else:
        f3 = (("prth_vah", True, True), ("prth_poc", True, False), ("pon_vah", True, True), ("pon_poc", True, False))
    anyb = 0
    for name, up, va in f3:
        L = lv.get(name)
        b = None if L is None else brk(L, up)
        ld = None if L is None else abs(line - L)
        cside = None if L is None else ((s_close > L) if up else (s_close < L))
        out[f"f3_{tag(name)}"] = "" if L is None else L
        out[f"f3_{tag(name)}_break_dt"] = "" if b is None else str(b)
        out[f"f3_{tag(name)}_line_dist"] = "" if ld is None else ld
        out[f"f3_{tag(name)}_close_broken_side"] = "" if cside is None else int(cside)
        if L is None:
            continue
        anyb |= int(old(b, 30))
        if old(b, 30) and ld <= 2 and cside:
            fl["F3_keep"] = 1
            if va:
                fl["F3_vaonly"] = 1
        if old(b, 15) and ld <= 4 and cside:
            fl["F3_keep_c"] = 1
    out["f3_any_broken30"] = anyb
    out["setup_close"] = s_close
    return out, fl


LEVELS = ("prth_vah", "prth_val", "prth_poc", "pon_vah", "pon_val", "pon_poc", "dev_vah", "dev_val")


def main():
    prefix = "--prefix" in sys.argv
    bars = load_bars()
    assert bars.index[-1] < datetime(2026, 10, 2)
    rolls = vp.detect_rolls(bars)
    cum = vp.roll_offsets(bars, rolls)
    idx, c = bars.index, bars["close"].values
    RES.mkdir(parents=True, exist_ok=True); FL.mkdir(parents=True, exist_ok=True)
    counts, allrows = {}, {}
    for mk in MARKETS:
        rows = []
        for r in csv.DictReader(open(HERE / f"features_{mk}.csv")):
            S = datetime.fromisoformat(r["setup_dt"])
            lv = {k: num(r[k]) for k in LEVELS}
            f, fl = scan(idx, c, cum, S, r["side"], float(r["line"]), lv)
            row = {k: r[k] for k in ("setup_dt", "fill_dt", "side", "market", "half", "year", "line")}
            row.update({k: r[k] for k in LEVELS}); row.update(f)
            row.update({x.lower(): v for x, v in fl.items()})
            rows.append(row)
        allrows[mk] = rows
        with open(HERE / f"features_F23_{mk}.csv", "w", newline="") as fo:
            w = csv.DictWriter(fo, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        for flag in FLAGS:
            write_setup_flags(FL / f"{flag}_{mk}.csv", [(x["setup_dt"], x["side"]) for x in rows if x[flag.lower()]],
                              flag.lower())
        cm = {}
        for flag in FLAGS:
            for h in ("ALL", "IS", "HO"):
                S_ = [x for x in rows if h == "ALL" or x["half"] == h]
                K = [x for x in S_ if x[flag.lower()]]
                cm[f"{flag}_{h}"] = dict(n=len(S_), k=len(K), share=round(len(K) / max(1, len(S_)), 4),
                                         sides=dict(Counter(x["side"] for x in K)),
                                         years=dict(sorted(Counter(x["year"] for x in K).items())) if h == "ALL" else None)
        for h in ("ALL", "IS", "HO"):
            S_ = [x for x in rows if h == "ALL" or x["half"] == h]
            b2 = [x for x in S_ if x["f2_any_broken30"]]
            cm[f"freq_{h}"] = dict(n=len(S_), f2_any_broken30=round(len(b2) / max(1, len(S_)), 4),
                                   f2_migrated_among_broken=round(sum(x["f2_any_broken30_migrated2"] for x in b2) / max(1, len(b2)), 4),
                                   f3_any_broken30=round(sum(x["f3_any_broken30"] for x in S_) / max(1, len(S_)), 4))
        counts[mk] = cm
        print(mk, {f: cm[f"{f}_ALL"]["k"] for f in FLAGS}, "IS/HO", {f: (cm[f"{f}_IS"]["k"], cm[f"{f}_HO"]["k"]) for f in FLAGS},
              cm["freq_ALL"], flush=True)
    (RES / "counts_F23.json").write_text(json.dumps(counts, indent=1, default=str))

    if prefix:
        # (i) prefix test: the CURRENT tool on bars[: S] vs the CURRENT tool on the full stream, then the day scan;
        # (ii) the features_<M>.csv levels predate the value_area tie-break fix (e6f724e; tie_impact.json lists
        #      26 setups whose pON VAH / VAL moved) -> every setup is also recomputed with the current tool on the
        #      full stream and the F23 flags compared with the CSV-level flags.
        full = Ctx(bars, rolls)
        rng = random.Random(20)
        res, bad, tool = {}, [], {}
        for mk in MARKETS:
            rows = allrows[mk]
            Rs = {(x["setup_dt"], x["side"]): float(x["R"]) for x in csv.DictReader(open(HERE / f"features_{mk}.csv"))}
            ny = mk.startswith("NEWYORK")
            for row in rng.sample(rows, 100):
                S = datetime.fromisoformat(row["setup_dt"])
                k = int(idx.searchsorted(S, side="right"))
                T = Ctx(bars.iloc[:k], rolls[rolls.index <= S])
                R_ = Rs[(row["setup_dt"], row["side"])]
                a = compute(full, S, row["side"], float(row["line"]), R_, ny)
                b = compute(T, S, row["side"], float(row["line"]), R_, ny)
                fa, la = scan(idx, c, cum, S, row["side"], float(row["line"]), {kk: num(a[kk]) for kk in LEVELS})
                fb, lb = scan(T.idx, T.c, T.cum, S, row["side"], float(row["line"]), {kk: num(b[kk]) for kk in LEVELS})
                diff = [kk for kk in fa if str(fa[kk]) != str(fb[kk])] + [x for x in FLAGS if la[x] != lb[x]] + \
                       [kk for kk in LEVELS if str(a[kk]) != str(b[kk])]
                if diff:
                    bad.append((mk, row["setup_dt"], diff[:5]))
            res[mk] = 100
            chg, fchg = [], Counter()
            for row in rows:
                S = datetime.fromisoformat(row["setup_dt"])
                a = compute(full, S, row["side"], float(row["line"]), Rs[(row["setup_dt"], row["side"])], ny)
                lv = {kk: num(a[kk]) for kk in LEVELS}
                if any(str(lv[kk] if lv[kk] is not None else "") != str(num(row[kk]) if row[kk] != "" else "")
                       for kk in LEVELS):
                    _, fl = scan(idx, c, cum, S, row["side"], float(row["line"]), lv)
                    chg.append(row["setup_dt"])
                    for x in FLAGS:
                        if fl[x] != row[x.lower()]:
                            fchg[f"{x}:{row[x.lower()]}->{fl[x]}"] += 1
            tool[mk] = dict(setups_with_level_change=len(chg), examples=chg[:5], flag_changes=dict(fchg))
            print(mk, tool[mk], flush=True)
        out = dict(points=res, mismatches=len(bad), examples=bad[:10], seed=20,
                   rule="current tool: features.compute on bars[: S] inclusive with rolls[rolls.index <= S] vs on the "
                        "full stream, then the day scan; every level, field and flag compared",
                   csv_levels_vs_current_tool=tool)
        print(json.dumps(out, default=str))
        (RES / "prefix_test.json").write_text(json.dumps(out, indent=1, default=str))

if __name__ == "__main__":
    main()
