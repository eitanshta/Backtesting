"""T44: compare the in-engine phantom runs (confirm.py) with the screen's flagged trades.

  .venv/bin/python research/T44_htf_wick/compare_engine.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
CASES = [("ASIA", "rel", "q67", "OFF_asia"), ("NEWYORK", "rel", "q75", "OFF_ny_c2"), ("LONDON", "rel", "q67", "OFF_london")]


def main():
    res = {r["market"] + r["form"] + r["q"]: r for r in json.loads((HERE / "results.json").read_text())}
    out = {}
    for mk, form, q, base in CASES:
        tag = f"{mk.lower()}_{form}_{q}"
        ph = pd.read_csv(RUNS / f"ENGINE_{tag}_phantoms.csv")
        tr = pd.read_csv(RUNS / f"ENGINE_{tag}_trades.csv")
        b = pd.read_csv(RUNS / f"{base}.csv")
        key = lambda d: set(zip(d["setup_dt"], d["side"], d["fill_dt"]))
        r = res[mk + form + q]
        seq_equal = key(b) == key(ph) | key(tr) and not (key(ph) & key(tr))
        o = {"engine_phantoms": len(ph), "engine_phantom_net": round(float(ph["net_rr"].sum()), 2),
             "screen_flagged": r["n_flag"], "screen_flag_net": r["flag_net"],
             "engine_kept": len(tr), "engine_kept_net": round(float(tr["net_rr"].sum()), 2),
             "sequence_equals_base": bool(seq_equal),
             "match": bool(len(ph) == r["n_flag"] and abs(ph["net_rr"].sum() - r["flag_net"]) <= 0.1 and seq_equal)}
        out[tag] = o
        print(tag, o)
    (HERE / "engine_confirmation.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
