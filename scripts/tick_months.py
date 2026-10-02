"""Run several named strategy variants across the PURCHASED TICK MONTHS.

Tick-exact execution (HybridTickEngine): a fill-bar target is credited only if it
actually printed after the fill, so there is no same_bar_tp convention to argue
about. This is the right harness for any config whose R is small — see the method
law at the end of research/IDEAS.md (T18).

Each --variant is "label:key=val,key=val" applied over --config's strategy block;
an empty override list runs the base config unchanged.

  python scripts/tick_months.py --config config/trader_ict_reject.yaml \
      --variant "aligned (test gate):" \
      --variant "old close_in gate:fvg_mode=close_in" \
      --variant "no FVG gate:fvg_filter=false"

GOTCHA baked in below: data/NQ_1m_10yr.csv STOPS at 2026-05-31, so Jun 2026 needs
data/NQ_1m_oos.csv. A mismatched bar file yields ZERO trades, not an error.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.backtest_hybrid import TradeTickStore, summarize  # noqa: E402
from scripts.signal_scanner import load_bars                   # noqa: E402
from scripts.sweep_param import parse_val                      # noqa: E402
from scripts.sweep_swing_count import replay_cell              # noqa: E402
from src.version import code_version                           # noqa: E402
from src.sessions import session_of, coarse_of, FINE_ORDER, COARSE_ORDER  # noqa: E402

MONTHS = {
    "sep2022": ("data/NQ_1m_10yr.csv", "data/orderflow/NQ_trades_2022-09.dbn.zst",
                "2022-08-31T20:00:00", "2022-09-30T20:00:00"),
    "mar2026": ("data/NQ_1m_10yr.csv", "data/orderflow/NQ_trades_2026-03.dbn.zst",
                "2026-02-28T19:00:00", "2026-03-31T20:00:00"),
    "jun2026": ("data/NQ_1m_oos.csv", "data/orderflow/NQ_tbbo_2026-06.dbn.zst",
                "2026-05-31T20:00:00", "2026-06-30T20:00:00"),
}


def parse_variant(spec: str):
    label, _, kvs = spec.partition(":")
    over = {}
    for kv in (x for x in kvs.split(",") if x.strip()):
        k, v = kv.split("=", 1)
        over[k.strip()] = parse_val(v.strip())
    return label.strip(), over


def line(tag, s, L, S, extra=""):
    return (f"{tag:<26}{s['trades']:>6}t  WR{s['win_rate']:5.1f}  gross{s['gross_R']:+8.1f}  "
            f"net{s['net_full_R']:+8.1f}  dd{s['net_dd_R']:6.1f} | L {L['trades']:>4} "
            f"{L['win_rate']:4.1f}% {L['net_full_R']:+7.1f} | S {S['trades']:>4} "
            f"{S['win_rate']:4.1f}% {S['net_full_R']:+7.1f}{extra}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/trader_ict_reject.yaml")
    ap.add_argument("--variant", action="append", required=True,
                    metavar="LABEL:k=v,k=v", help='repeatable; "label:" alone = base config')
    ap.add_argument("--only", nargs="*", choices=list(MONTHS), default=list(MONTHS))
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--pooled-only", action="store_true",
                    help="suppress the per-session breakdown (RULE 3: on by default)")
    a = ap.parse_args()

    base = yaml.safe_load(Path(a.config).read_text())
    variants = [parse_variant(v) for v in a.variant]
    version = code_version()
    print(f"=== tick_months  [{version}]  base {a.config} ===")
    for lbl, ov in variants:
        print(f"  {lbl:<26} {ov if ov else '(base config)'}")

    pooled = {lbl: [] for lbl, _ in variants}
    rows = []
    for m in a.only:
        bars_f, ticks_f, start, end = MONTHS[m]
        t0 = time.time()
        bars = load_bars(str(ROOT / bars_f))
        if not (ROOT / ticks_f).resolve().is_file():
            sys.exit(f"ERROR: tick file missing: {ROOT / ticks_f} (a broken symlink?). "
                     "Purchased tick data must live under data/orderflow/ as REAL files — "
                     "see BACKLOG.md 'tick-data incident'.")
        ticks = TradeTickStore(ROOT / ticks_f)
        print(f"\n--- {m}  ({bars_f}, {len(ticks.ts):,} ticks, {time.time()-t0:.0f}s) ---", flush=True)
        for lbl, over in variants:
            cfg = copy.deepcopy(base)
            cfg["strategy"].update(over)
            t1 = time.time()
            trades, counts, _ = replay_cell(bars, ticks, cfg, pd.Timestamp(start), pd.Timestamp(end))
            pooled[lbl].extend(trades)
            s = summarize(trades)
            L = summarize([t for t in trades if t["side"] == "long"])
            S = summarize([t for t in trades if t["side"] == "short"])
            rows.append({"month": m, "variant": lbl, "all": s, "long": L, "short": S,
                         "setups": counts.get("setup", 0), "filtered": counts.get("setup_filtered", 0)})
            print(line(lbl, s, L, S, f"  [{time.time()-t1:.0f}s]"), flush=True)
        del bars, ticks

    print(f"\n=== POOLED ({', '.join(a.only)}) ===")
    for lbl, _ in variants:
        tr = pooled[lbl]
        s = summarize(tr)
        L = summarize([t for t in tr if t["side"] == "long"])
        S = summarize([t for t in tr if t["side"] == "short"])
        fine = {k: summarize([t for t in tr if session_of(t["fill_dt"]) == k]) for k in FINE_ORDER}
        coarse = {k: summarize([t for t in tr if coarse_of(t["fill_dt"]) == k]) for k in COARSE_ORDER}
        rows.append({"month": "pooled", "variant": lbl, "all": s, "long": L, "short": S,
                     "by_session": fine, "by_block": coarse})
        print(line(lbl, s, L, S))

    if not a.pooled_only:      # RULE 3 — never report the sessions pooled only
        pooled_rows = [r for r in rows if r["month"] == "pooled"]
        for key, order, title in (("by_block", COARSE_ORDER, "ASIA (16:00-02:00 ET) / LONDON (02:00-09:30 ET) / NEW YORK (09:30-16:00 ET)"),
                                  ("by_session", FINE_ORDER, "fine-grained (asia / london = the ICT killzones)")):
            print(f"\n=== by trading session — {title} ===")
            print(f"{'variant':<26}" + "".join(f"{k:>22}" for k in order if k != "outside"))
            print(f"{'':<26}" + "".join(f"{'n / WR / net R':>22}" for k in order if k != "outside"))
            for r in pooled_rows:
                out = f"{r['variant']:<26}"
                for k in order:
                    if k == "outside":
                        continue
                    d = r[key][k]
                    out += f"{d['trades']:>7}{d['win_rate']:>7.1f}{d['net_full_R']:>8.1f}"
                print(out)

    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps({"code_version": version, "config": a.config,
                                        "variants": a.variant, "months": a.only,
                                        "rows": rows}, indent=2) + "\n")
        print(f"\nwrote {a.output}")


if __name__ == "__main__":
    main()
