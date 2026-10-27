"""WO#15 helper: re-run the NODE cells through backtest_sim.run (the function t27_c1 uses) to capture the fill-time
floor vetoes (rejected events, reason below_floor_node) -> runs/E3/VETO_<m>.csv (dt, side, line = the OFF fill), and
check the trade list equals runs/E3/NODE_<m>.csv (fill_dt / side / entry / exit_dt / rr)."""
import copy, csv, sys
from datetime import datetime
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES     # noqa: E402
from scripts.backtest_sim import run                    # noqa: E402
from src.version import code_version                     # noqa: E402
m, extra = sys.argv[1], sys.argv[2:]
cfg = yaml.safe_load(open(ROOT / "config" / f"t31_{m}.yaml"))
cfg["strategy"].update({"vp_stop_mode": "node"})
for kv in extra:
    k, v = kv.split("=", 1); cfg["strategy"][k] = float(v) if v.replace(".", "").isdigit() else v
bars, _ = load_window(datetime(2020, 1, 1), datetime(2026, 10, 2), SOURCES)
assert bars[-1].dt < datetime(2026, 10, 2)
trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer")
veto = [e for e in events if e["kind"] == "rejected" and e.get("reason") == "below_floor_node"]
tag = "NODE" if not extra else "NODE_" + "_".join(x.split("=")[1] for x in extra)
with open(HERE / "runs" / "E3" / f"VETO_{m}.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["dt", "side", "line"])
    for e in veto:
        w.writerow([e["dt"], e["side"], e["line"]])
ref = [(r["fill_dt"], r["side"], r["entry"], r["exit_dt"], r["rr"]) for r in csv.DictReader(open(HERE / "runs" / "E3" / f"NODE_{m}.csv"))]
mine = [(str(t["fill_dt"]), t["side"], str(t["entry"]), str(t.get("exit_dt")), str(round(t["rr"], 4))) for t in trades]
print(code_version(), m, "vetoes", len(veto), "trades", len(trades), "equal to NODE csv:", ref == mine, flush=True)
