"""T46 W2 WO#8 step 3: B1 smoke — London 2024-03, line_mode ob_open (and cisd_low), 20 trades printed with the
levels used, hand-check aid (run candles' o/c), trigger_at_setup / opened_through counts, rejections ON vs OFF.
  .venv/bin/python research/T46_ttrades_playbook/wave2/smoke_b1.py"""
import copy, json, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from scripts.bar_window import load_window, SOURCES
from scripts.backtest_sim import run

cfg = yaml.safe_load(open(ROOT / "config/t31_london.yaml"))
bars, _ = load_window(datetime(2024, 2, 20), datetime(2024, 4, 1), SOURCES)
B = {b.dt: b for b in bars}; idx = {b.dt: i for i, b in enumerate(bars)}
out = {}
for mode in ("setup_extreme", "ob_open", "cisd_low"):
    trades, events, _ = run(bars, copy.deepcopy(cfg), same_bar_tp="defer", line_mode=mode)
    trades = [t for t in trades if t["fill_dt"] >= datetime(2024, 3, 1)]
    armed = {}
    for e in events:
        if e["kind"] == "armed":
            armed[(e["setup_dt"], e["side"])] = e
    rej = Counter(e.get("reason") for e in events if e["kind"] == "rejected" and e["dt"] >= datetime(2024, 3, 1))
    inst = sum(1 for e in events if e["kind"] == "setup" and e["dt"] >= datetime(2024, 3, 1))
    tas = sum(1 for e in armed.values() if e.get("trigger_at_setup") and e["setup_dt"] >= datetime(2024, 3, 1))
    rows = []
    for t in trades:
        a = armed.get((t["setup_dt"], t["side"]), {})
        S = B[t["setup_dt"]]; i = idx[t["setup_dt"]]
        bo = a.get("breakout_dt"); nb = bars[idx[bo] + 1] if bo in idx else None
        opened_through = None if nb is None else ((nb.o >= a.get("line", 0)) if t["side"] == "short" else (nb.o <= a.get("line", 0)))
        runc = []
        if a.get("cisd_run_len"):
            k = i if ((S.c > S.o) if t["side"] == "short" else (S.c < S.o)) else i - 1
            for j in range(k - a["cisd_run_len"] + 1, k + 1):
                runc.append(f"{bars[j].dt:%H:%M} o{bars[j].o} c{bars[j].c} l{bars[j].l} h{bars[j].h}")
        rows.append(dict(setup=str(t["setup_dt"]), side=t["side"], S=f"o{S.o} h{S.h} l{S.l} c{S.c}", run_len=a.get("cisd_run_len"),
                         line_s6=a.get("line_s6", a.get("line")), ob_open=a.get("ob_open"), cisd=a.get("cisd_level"), line=a.get("line"),
                         line_src=a.get("line_src", "s6"), trigger=str(bo), trigger_at_setup=a.get("trigger_at_setup"),
                         next_open=None if nb is None else nb.o, opened_through=opened_through, fill=str(t["fill_dt"]),
                         entry=t["entry"], stop=t["stop"], r=t["r"], outcome=t["outcome"], run=runc))
    out[mode] = dict(installed=inst, trades=len(trades), trigger_at_setup=tas, rejected=dict(rej),
                     opened_through=sum(1 for r in rows if r["opened_through"]), rows=rows)
    print(f"== {mode}: installed {inst} trades {len(trades)} trigger_at_setup {tas} opened_through {out[mode]['opened_through']} rejected {dict(rej)}")
    for r in rows[: (20 if mode == "ob_open" else 5)]:
        print(" ", {k: v for k, v in r.items() if k != "run"})
        if mode == "ob_open":
            print("     run:", r["run"])
(HERE / "smoke_b1.json").write_text(json.dumps(out, indent=1, default=str))
