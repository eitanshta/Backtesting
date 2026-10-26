"""T47 WO#1 step 6 — outcome-free overlaps. Flag sets joined on setup_dt + side (features CSVs; A4 via ExtFlags.match
on the Asia list); the T44 / T45 London phantom sets on fill_dt + side (only those two columns are read)."""
import json, sys
from datetime import datetime
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags

F = {mk: pd.read_csv(HERE / f"features_{mk}.csv") for mk in ("ASIA", "LONDON", "NEWYORK", "NEWYORK_noc2")}


def fset(mk, stem, key=("setup_dt", "side")):
    d = F[mk]; m = d[stem.lower() + "__flag"] == 1
    return set(zip(*(d.loc[m, k] for k in key)))


def ov(a, b, N):
    i = len(a & b); u = len(a | b)
    return dict(n1=len(a), n2=len(b), inter=i, jaccard=round(i / u, 4) if u else None,
                expected_inter_if_indep=round(len(a) * len(b) / N, 1), N=N)


out = {}
A4 = load_ext_flags(ROOT / "research/T46_ttrades_playbook/wave1/flags/A4_ASIA.csv")
da = F["ASIA"]
a4 = {(s, sd) for s, sd in zip(da.setup_dt, da.side) if A4.match(sd, datetime.fromisoformat(s)) is not None}
N = len(da)
for st in ("VP4", "VP6", "VP9"):
    out[f"{st}_ASIA_vs_A4_ASIA"] = ov(fset("ASIA", st), a4, N)
for mk in F:
    N = len(F[mk])
    out[f"VP4_vs_VP9_{mk}"] = ov(fset(mk, "VP4"), fset(mk, "VP9"), N)
    out[f"VP2_vs_VP3_{mk}"] = ov(fset(mk, "VP2"), fset(mk, "VP3"), N)
    out[f"VP2_vs_VP2_f_{mk}"] = ov(fset(mk, "VP2"), fset(mk, "VP2_f"), N)
    out[f"VP7_vs_VP8_{mk}"] = ov(fset(mk, "VP7"), fset(mk, "VP8"), N)
dl = F["LONDON"]; N = len(dl)
base = set(zip(dl.fill_dt, dl.side))
for tag, p in (("T44_rel_q67", "research/T44_htf_wick/runs/ENGINE_london_rel_q67_phantoms.csv"),
               ("T45_ru20", "research/T45_range_used/runs/PH_london_phantoms.csv")):
    ph = pd.read_csv(ROOT / p, usecols=["fill_dt", "side"])          # outcome columns never loaded
    s = set(zip(ph.fill_dt, ph.side))
    out[f"_{tag}_not_in_base"] = len(s - base)
    for st in ("VP7", "VP8"):
        out[f"{st}_LONDON_vs_{tag}"] = ov(fset("LONDON", st, ("fill_dt", "side")), s & base, N)
print(json.dumps(out, indent=1))
(HERE / "overlap.json").write_text(json.dumps(out, indent=1))
