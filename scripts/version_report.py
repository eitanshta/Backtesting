"""Re-run every STRATEGY version on one standard yardstick, for docs/VERSIONS.md.

Each strategy version = one config file (the engine keeps every old behaviour behind default-OFF
options, so an old config replays its own rules on today's code). All of them are scored the same
way so they can be compared: bars 2020-01-01 -> 2026-10-01 (RULE 4; the fresh reserve from
2026-10-02 is never loaded), `same_bar_tp: defer`, NQ economics ($20/pt, $2.86 round trip, 1 tick
slippage on non-TP exits), IS < 2023-06-01 <= HO, three markets (RULE 3: ASIA 16:00-02:00,
LONDON 02:00-09:30, NEWYORK 09:30-16:00 ET), per year. Results of a version that does not trade a
market show 0 trades there.

NOTE: historical results quoted in research/IDEAS.md for the older versions were measured on other
windows and fill conventions (2016+, `allow`/`guard`, 12-month splits); the numbers here supersede
them for comparison purposes only.

  python scripts/version_report.py --output reports/grid_sweep/versions.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES   # noqa: E402
from scripts.backtest_sim import run                          # noqa: E402
from src.sessions import coarse_of                            # noqa: E402
from src.version import code_version                          # noqa: E402

SPLIT = datetime(2023, 6, 1)
RESERVE = datetime(2026, 10, 2)

# (id, label, config, strategy overrides)
VERSIONS = [
    ("S1", "MTLS legacy baseline (CONFIG.md, v0.4-v0.15)", "config/paper_sim_nq.yaml", {}),
    ("S2", "Trader basics (v0.16)", "config/trader_basics.yaml", {}),
    ("S3", "Trader ICT reject + close-in gap (v0.27-v0.33)", "config/trader_ict_reject.yaml", {}),
    ("S4", "Asia killzone + wick rule (v0.32)", "config/trader_ict_reject_asia.yaml", {}),
    ("S5", "C1: 1h C2 + 12pt floor (v0.35)", "config/trader_ict_c2_floor12.yaml", {}),
    ("S6", "B2: Asia (floor 12, either-side gap) + London (+1h C2) (v0.38) - CURRENT BEST",
     "config/trader_ict_asia_london.yaml", {}),
    ("S6c", "Candidate: S6 London cell + setup wick <= 3pt (v0.42, forward-test only)",
     "config/t31_london.yaml", {"setup_wick_max_pts": 3.0}),
]


def table(trades):
    out = {"ALL": stats(trades)}
    for k in ("IS", "HO"):
        out[k] = stats([t for t in trades if (t["fill_dt"] < SPLIT) == (k == "IS")])
    for m in ("ASIA", "LONDON", "NEWYORK"):
        sub = [t for t in trades if coarse_of(t["fill_dt"]) == m]
        out[m] = stats(sub)
        out[m]["years"] = {y: stats([t for t in sub if t["fill_dt"].year == y]) for y in range(2020, 2027)}
    out["years"] = {y: stats([t for t in trades if t["fill_dt"].year == y]) for y in range(2020, 2027)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    bars, _ = load_window(datetime(2020, 1, 1), RESERVE, SOURCES)
    assert bars[-1].dt < RESERVE, "reserve breached"
    res = {"code_version": code_version(), "window": ["2020-01-01", str(bars[-1].dt)],
           "same_bar_tp": "defer", "split": str(SPLIT.date()), "versions": []}
    for vid, label, cfgp, over in VERSIONS:
        if a.only and vid not in a.only:
            continue
        cfg = yaml.safe_load(open(ROOT / cfgp))
        cfg["strategy"].update(over)
        trades, _, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
        r = {"id": vid, "label": label, "config": cfgp, "override": over, "session": cfg["session"], **table(trades)}
        res["versions"].append(r)
        s = r["ALL"]
        print(f"{vid:<4} {label[:60]:<60} {s['n']:>6}t WR {s['wr']:5.1f} net {s['net']:+8.1f} "
              f"IS {r['IS']['net']:+7.1f} HO {r['HO']['net']:+7.1f} | A {r['ASIA']['net']:+7.1f} "
              f"L {r['LONDON']['net']:+7.1f} NY {r['NEWYORK']['net']:+7.1f}", flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(f"wrote {a.output} [{res['code_version']}]")


if __name__ == "__main__":
    main()
