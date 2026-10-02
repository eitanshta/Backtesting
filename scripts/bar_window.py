"""Run several named strategy variants over an arbitrary BAR window, stitching the
1m CSVs that cover it.

Bar (not tick) execution, so `--same-bar-tp` decides how a take-profit landing on the
ENTRY candle is treated: "defer" never credits it (pessimistic), "allow" always does
(optimistic), "frac" credits a share. T18/T20 measured tick truth for a ~17pt-R config
and it lands ON the "defer" bound, so defer is the honest default here; run "allow"
alongside to see how much of a result rides on that one assumption.

  python scripts/bar_window.py --start 2026-01-01 --end 2026-07-22 \
      --config config/trader_ict_reject.yaml \
      --variant "baseline:" --variant "gate on:setup_wick_rule=longer"

GOTCHA baked in: data/NQ_1m_10yr.csv STOPS at 2026-05-31, so anything past that needs
data/NQ_1m_oos.csv too. Files are stitched and de-duplicated on the timestamp; a
mismatched single file silently yields a short window rather than an error.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.signal_scanner import Bar          # noqa: E402
from scripts.sweep_param import parse_val       # noqa: E402
from scripts.backtest_sim import run            # noqa: E402
from src import perf                            # noqa: E402
from src.version import code_version            # noqa: E402
from src.sessions import session_of, coarse_of, FINE_ORDER, COARSE_ORDER  # noqa: E402

SOURCES = ["data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv"]
FR = dict(point_value=20.0, tick=0.25, commission_rt=2.86, slippage_ticks=1.0, risk_pct=0.5)


def load_window(lo: datetime, hi: datetime, sources):
    seen, bars, per_file = {}, [], {}
    for rel in sources:
        path = ROOT / rel
        if not path.exists():
            continue
        n = 0
        for row in csv.DictReader(open(path)):
            dt = datetime.fromisoformat(row["datetime"])
            if not (lo <= dt < hi) or dt in seen:
                continue
            seen[dt] = True
            n += 1
            bars.append(Bar(dt=dt, o=float(row["open"]), h=float(row["high"]),
                            l=float(row["low"]), c=float(row["close"]), v=float(row["volume"])))
        per_file[rel] = n
    bars.sort(key=lambda b: b.dt)
    return bars, per_file


def stats(trades):
    s = perf.summarize(trades, **FR)
    if s is None:
        return dict(n=0, wr=0.0, gross=0.0, net=0.0, dd=0.0, per=0.0, gper=0.0, r=0.0, cut=0)
    n = s["trades"]
    return dict(n=n, wr=round(s["win_rate"], 1), gross=round(s["gross_R"], 1),
                net=round(s["net_full_R"], 1), dd=round(s["net_dd_R"], 1),
                per=round(s["net_full_R"] / n, 4), gper=round(s["gross_R"] / n, 4),
                r=round(s["avg_r_pts"], 2),
                cut=sum(1 for x in trades if x.get("exit_kind") == "session_end"))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--variant", action="append", required=True, metavar="LABEL:k=v,k=v")
    ap.add_argument("--same-bar-tp", default="defer", choices=["defer", "allow", "guard", "frac"])
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--pooled-only", action="store_true",
                    help="suppress the per-session breakdown (RULE 3: on by default)")
    a = ap.parse_args()

    lo, hi = datetime.fromisoformat(a.start), datetime.fromisoformat(a.end)
    base = yaml.safe_load(Path(a.config).read_text())
    variants = []
    for spec in a.variant:
        label, _, kvs = spec.partition(":")
        over, sess = {}, {}
        for kv in (x for x in kvs.split(",") if x.strip()):
            k, v = kv.split("=", 1)
            k = k.strip()
            # "session.end_et=05:00" overrides the TRADING WINDOW, not a strategy knob.
            # Shortening the window is not the same as dropping a session's rows from
            # the report: leaving the session FLATTENS an open position at the next
            # bar's open, so the buckets cannot simply be added or subtracted.
            key, val = k.split(".", 1)[-1], v.strip()
            if k.startswith("session.") and key == "windows":
                sess["mode"] = "windows"
                sess["windows"] = [w.split("-") for w in val.split("|")]
            else:
                (sess if k.startswith("session.") else over)[key] = parse_val(val)
        variants.append((label.strip(), over, sess))

    bars, per_file = load_window(lo, hi, SOURCES)
    version = code_version()
    print(f"=== bar_window [{version}]  {a.config}  same_bar_tp={a.same_bar_tp} ===")
    print(f"{len(bars)} bars  {bars[0].dt} -> {bars[-1].dt}   rows kept per file: {per_file}\n")

    rows = []
    hdr = f"{'variant':<28}{'trades':>7}{'WR':>6}{'gross':>8}{'net':>8}{'dd':>7}{'g/trade':>9}{'avgR':>7}{'cut':>6}"
    print(hdr + "   long net | short net    (cut = flattened at the window close)"); print("-" * (len(hdr) + 22))
    for label, over, sess in variants:
        cfg = copy.deepcopy(base)
        cfg["strategy"].update(over)
        cfg["session"].update(sess)
        trades, _, _ = run(bars, cfg, same_bar_tp=a.same_bar_tp)
        s = stats(trades)
        L = stats([t for t in trades if t["side"] == "long"])
        S = stats([t for t in trades if t["side"] == "short"])
        months = {}
        for t in trades:
            months.setdefault(t["fill_dt"].strftime("%Y-%m"), []).append(t)
        by_month = {m: stats(v)["net"] for m, v in sorted(months.items())}
        fine = {k: stats([t for t in trades if session_of(t["fill_dt"]) == k]) for k in FINE_ORDER}
        coarse = {k: stats([t for t in trades if coarse_of(t["fill_dt"]) == k]) for k in COARSE_ORDER}
        rows.append({"variant": label, "override": over, "session": sess, "all": s, "long": L, "short": S,
                     "by_month": by_month, "by_session": fine, "by_block": coarse})
        print(f"{label:<28}{s['n']:>7}{s['wr']:>6.1f}{s['gross']:>+8.1f}{s['net']:>+8.1f}"
              f"{s['dd']:>7.1f}{s['gper']:>+9.4f}{s['r']:>7.2f}{s['cut']:>6}   {L['net']:>+8.1f} | {S['net']:>+8.1f}",
              flush=True)

    print("\nby month (net R)")
    all_m = sorted({m for r in rows for m in r["by_month"]})
    print(f"{'variant':<28}" + "".join(f"{m[-2:]:>9}" for m in all_m))
    for r in rows:
        print(f"{r['variant']:<28}" + "".join(f"{r['by_month'].get(m, 0.0):>+9.1f}" for m in all_m))

    if not a.pooled_only:
        for key, order, title in (("by_block", COARSE_ORDER, "ASIA (16:00-02:00 ET) / LONDON (02:00-09:30 ET) / NEW YORK (09:30-16:00 ET)"),
                                  ("by_session", FINE_ORDER, "fine-grained (asia / london rows are the ICT killzones)")):
            print(f"\n=== by trading session — {title} ===")
            print(f"{'variant':<28}" + "".join(f"{k:>26}" for k in order if k != "outside"))
            print(f"{'':<28}" + "".join(f"{'n / WR / net / g per t':>26}" for k in order if k != "outside"))
            for r in rows:
                line = f"{r['variant']:<28}"
                for k in order:
                    if k == "outside":
                        continue
                    d = r[key][k]
                    line += f"{d['n']:>6} {d['wr']:>5.1f} {d['net']:>+7.1f} {d['gper']:>+7.4f}"
                print(line)
            drop = sum(r[key]["outside"]["n"] for r in rows)
            if drop:
                print(f"  (trades outside the traded window: {drop} — should be 0)")

    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps({"code_version": version, "config": a.config,
                                        "window": [a.start, a.end], "same_bar_tp": a.same_bar_tp,
                                        "friction": FR, "bars": len(bars), "rows": rows},
                                       indent=2, default=str) + "\n")
        print(f"\nwrote {a.output}")


if __name__ == "__main__":
    main()
