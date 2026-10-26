"""T46.C2 WO#13 run driver — mirrors scripts/t27_c1.py (same window, --keep-session, same_bar_tp defer, the same
trades.csv columns and net_rr) and adds `gate_source` per booked trade from the armed events, plus installed and
no_gap counts by source. Validated by reproducing T45's OFF lists byte-for-byte on the first 15 columns.

  .venv/bin/python research/T46_ttrades_playbook/wave2/c2/run_c2.py --cell ON_london --config config/t31_london.yaml \
      --set fvg_inversion=or --out-dir research/T46_ttrades_playbook/wave2/c2/runs
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, stats, SOURCES   # noqa: E402
from scripts.backtest_sim import run                          # noqa: E402
from scripts.sweep_param import parse_val                     # noqa: E402
from scripts.t27_c1 import net_rr                             # noqa: E402
from src.sessions import coarse_of                            # noqa: E402
from src.version import code_version                          # noqa: E402

SPLIT = datetime(2023, 6, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True); ap.add_argument("--config", required=True)
    ap.add_argument("--set", action="append", default=[]); ap.add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(ROOT / a.config))
    over = {k.strip(): parse_val(v.strip()) for k, v in (kv.split("=", 1) for kv in a.set)}
    cfg["strategy"].update(over)
    bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 2), SOURCES)
    assert bars[-1].dt < datetime(2026, 10, 2), "reserve breached"
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
    src = {}
    for e in events:
        if e["kind"] == "armed" and e.get("setup_dt") is not None:
            src[(e["setup_dt"], e["side"])] = e.get("gate_source")
    inst = [e for e in events if e["kind"] == "setup"]
    filt = Counter((e.get("gate"), e.get("why")) for e in events if e["kind"] == "setup_filtered")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    with open(a.out_dir / f"{a.cell}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fill_dt", "exit_dt", "side", "market", "entry", "stop", "tp", "r", "rr", "outcome", "exit_kind",
                    "bars_held", "vol24", "setup_dt", "net_rr", "gate_source"])
        for t in trades:
            w.writerow([t["fill_dt"], t.get("exit_dt"), t["side"], coarse_of(t["fill_dt"]), t["entry"], t["stop"], t["tp"],
                        t["r"], round(t["rr"], 4), t["outcome"], t["exit_kind"], t.get("bars_held"), t.get("vol24"),
                        t.get("setup_dt"), round(net_rr(t), 4), src.get((t.get("setup_dt"), t["side"]))])
    out = {"cell": a.cell, "config": a.config, "override": over, "code_version": code_version(), "last_bar": str(bars[-1].dt),
           "setups_installed": len(inst), "setup_filtered": {f"{g}|{y}": n for (g, y), n in filt.items()},
           "armed_by_source": dict(Counter(str(v) for v in src.values())),
           "ALL": stats(trades), "IS": stats([t for t in trades if t["fill_dt"] < SPLIT]),
           "HO": stats([t for t in trades if t["fill_dt"] >= SPLIT])}
    (a.out_dir / f"{a.cell}.json").write_text(json.dumps(out, indent=1, default=str))
    s = out["ALL"]
    print(f"[{out['code_version']}] {a.cell} {over}: {s['n']}t WR {s['wr']} net {s['net']:+.1f} IS {out['IS']['net']:+.1f} "
          f"HO {out['HO']['net']:+.1f} installed {len(inst)} armed_by_source {out['armed_by_source']}", flush=True)


if __name__ == "__main__":
    main()
