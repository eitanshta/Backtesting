"""T46.C2 smoke: London 2024-01..03 with fvg_inversion or / only / age 120 — ifvg-sourced setups printed, gate_source
counts, installed ON vs OFF, replica-vs-engine check on ifvg_lo/hi/age for every armed ifvg setup. No outcome sums."""
import copy, csv, json, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import numpy as np
import yaml
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[3]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
from scripts.backtest_sim import run
cfg = yaml.safe_load(open(ROOT / "config/t31_london.yaml"))
bars, _ = load_window(datetime(2020, 1, 1), datetime(2024, 4, 1), SOURCES)   # full prefix: gap state never resets
idx = {b.dt: i for i, b in enumerate(bars)}
Z = np.load(HERE / "replica240.npz")
DT = np.load(Path("/private/tmp/claude-501/-Users-eitanshtainkort-Documents-Backtesting/8f1e0341-ba23-4cc3-8c4a-13b68db2adbf/scratchpad/t46/bars.npz"))["dt"]
out = {}
for tag, kw in (("off", {}), ("or", dict(fvg_inversion="or")), ("only", dict(fvg_inversion="only")),
                ("or_age120", dict(fvg_inversion="or", fvg_inversion_max_age_min=120))):
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", **kw)
    win = lambda d: datetime(2024, 1, 1) <= d < datetime(2024, 4, 1)
    inst = [e for e in events if e["kind"] == "setup" and win(e["dt"])]
    armed = [e for e in events if e["kind"] == "armed" and win(e["dt"])]
    src = Counter(e.get("gate_source") for e in armed)
    T = {(t["setup_dt"], t["side"]): t for t in trades if win(t["setup_dt"])}
    rows = []; mism = 0; checked = 0
    for e in armed:
        if e.get("gate_source") not in ("ifvg", "both"):
            continue
        S = e["setup_dt"]; i = idx[S]; g = int(np.searchsorted(DT, np.datetime64(S, "m")))
        lo, hi = (Z["res_lo"][g], Z["res_hi"][g]) if e["side"] == "short" else (Z["sup_lo"][g], Z["sup_hi"][g])
        if tag in ("or", "only"):
            checked += 1; mism += not (lo == e["ifvg_lo"] and hi == e["ifvg_hi"])
        t = T.get((S, e["side"]))
        rows.append(dict(setup=str(S), side=e["side"], gate_source=e["gate_source"], zone=(e["ifvg_lo"], e["ifvg_hi"]),
                         age_min=e["ifvg_age_min"], S_c=bars[i].c, fvg=(e.get("fvg_lo"), e.get("fvg_hi"), e.get("fvg_kind")),
                         filled=t is not None, outcome=None if t is None else t["outcome"]))
    out[tag] = dict(installed=len(inst), armed=len(armed), gate_source=dict(src), trades=len(T),
                    replica_checked=checked, replica_mismatches=mism, rows=rows)
    print(f"== {tag}: installed {len(inst)} armed {len(armed)} trades {len(T)} gate_source {dict(src)} replica {checked}/{mism}")
    for r in rows[: (20 if tag == "or" else 5)]:
        print("  ", r)
(HERE / "smoke_c2.json").write_text(json.dumps(out, indent=1, default=str))
