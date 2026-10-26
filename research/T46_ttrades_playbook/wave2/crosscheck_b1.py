"""B1 cross-check: engine armed events (line_mode ob_open, London 2024-01..2024-06) vs features_b1 for base setups."""
import copy, csv, json, sys
from datetime import datetime
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
from scripts.backtest_sim import run
cfg = yaml.safe_load(open(ROOT / "config/t31_london.yaml"))
bars, _ = load_window(datetime(2023, 12, 20), datetime(2024, 7, 1), SOURCES)
_, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", line_mode="ob_open")
ev = {}
for e in events:
    if e["kind"] in ("armed", "rejected") and e.get("setup_dt") is not None:
        ev.setdefault((str(e["setup_dt"]), e["side"]), e)
F = [r for r in csv.DictReader(open(HERE / "features_b1_LONDON.csv")) if "2024-01-01" <= r["setup_dt"] < "2024-07-01"]
checked = bad = 0; ex = []
for r in F:
    e = ev.get((r["setup_dt"], r["side"]))
    if e is None or "line_s6" not in e:
        continue
    checked += 1
    f_ob = float(r["ob_open"]) if r["ob_open"] else None
    ok = (e.get("ob_open") == f_ob and float(e["line_s6"]) == float(r["line_s6"]) and
          bool(e.get("trigger_at_setup")) == (r["trigger_at_setup"] == "1") and
          (e.get("cisd_level") == (float(r["cisd_level"]) if r["cisd_level"] else None)))
    bad += not ok
    if not ok and len(ex) < 5:
        ex.append(dict(setup=r["setup_dt"], side=r["side"], engine={k: e.get(k) for k in ("ob_open", "cisd_level", "line_s6", "trigger_at_setup")},
                       feat={k: r[k] for k in ("ob_open", "cisd_level", "line_s6", "trigger_at_setup")}))
res = dict(base_setups_in_window=len(F), checked=checked, mismatches=bad, examples=ex)
print(res); (HERE / "crosscheck_b1.json").write_text(json.dumps(res, indent=1, default=str))
