"""T46 W1 check 3: C3 replica identity vs the engine's own gating gap (setup events), read-only driver.

  .venv/bin/python research/T46_ttrades_playbook/wave1/c3_identity.py <ASIA|LONDON|NEWYORK>
"""
import copy, csv, json, sys
from datetime import datetime
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
from scripts.backtest_sim import run
CFG = {"ASIA": "config/t31_asia.yaml", "LONDON": "config/t31_london.yaml", "NEWYORK": "config/t31_ny_c2.yaml"}
mk = sys.argv[1]
cfg = yaml.safe_load(open(ROOT / CFG[mk]))
bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 2), SOURCES)
assert bars[-1].dt < datetime(2026, 10, 2)
trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
eng = {}
for e in events:
    if e["kind"] in ("setup", "armed") and e.get("setup_dt") is not None:
        eng.setdefault((str(e["setup_dt"]), e["side"]), (e.get("fvg_lo"), e.get("fvg_hi"), e.get("fvg_kind")))
rows = list(csv.DictReader(open(HERE / f"features_{mk}.csv")))
bad = []
for r in rows:
    k = (r["setup_dt"] if len(r["setup_dt"]) > 16 else r["setup_dt"] + ":00", r["side"])
    E = eng.get(k)
    R = (float(r["fvg_lo"]) if r["fvg_lo"] else None, float(r["fvg_hi"]) if r["fvg_hi"] else None, r["fvg_kind"] or None)
    if E is None or E[0] is None or abs(E[0] - R[0]) > 1e-9 or abs(E[1] - R[1]) > 1e-9 or E[2] != R[2] or r["fvg_in"] != "1":
        bad.append(dict(setup=r["setup_dt"], side=r["side"], engine=E, replica=R))
res = dict(market=mk, trades_engine=len(trades), base_rows=len(rows), engine_setups=len(eng), mismatches=len(bad), first5=bad[:5])
print(json.dumps(res, default=str))
(HERE / f"c3_identity_{mk}.json").write_text(json.dumps(res, indent=1, default=str))
