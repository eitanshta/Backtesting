"""Out-of-sample validation of the vol-relative R cap (max_r_vol_mult).

The honest test the in-sample 9mo sweep did NOT do:
  1. CALIBRATE the mult on a TRAIN window only (Sep-Feb, ~6mo).
  2. FREEZE it.
  3. VERIFY on an untouched HOLDOUT window (Mar-May, ~3mo) — and crucially
     compare the frozen cap against NOT USING THE FEATURE AT ALL (uncapped).
  4. Repeat on ES (second instrument) + cross-apply NQ's frozen mult to ES.

A feature is only "validated" if, on the holdout it never saw, the frozen cap
beats uncapped. We report gross net R AND a friction-adjusted net (in points),
since the cap changes trade count.

Trades come from PaperSimEngine (single-position model B, floor=8, overnight),
which reproduces backtest_overnight model B. For the holdout we run the engine
over the FULL series and slice trades by date, so vol24 is warm entering the
holdout (cold-start would unfairly disable the cap for the first ~200 bars).

Usage: python scripts/validate_vol_cap.py [split=2026-03-01] [friction_pts=1.0]
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import outside_rth
from src.sim_engine import PaperSimEngine

GRID = [0, 3.0, 2.5, 2.0, 1.75, 1.5, 1.25, 1.0]   # 0 = uncapped (feature OFF)
MIN_R = 8.0
VOL_GATE = 7.75      # deployed vol-gate; 0 = off


def run_trades(bars, mult, vol_gate=0.0):
    eng = PaperSimEngine(in_session=outside_rth, min_r_pts=MIN_R,
                         max_r_vol_mult=mult, vol_gate_pts=vol_gate)
    for b in bars:
        eng.on_bar(b)
    eng.finalize()
    return eng.trades


def stat(trades, friction_pts):
    n = len(trades)
    w = sum(1 for t in trades if t["outcome"] == "win")
    l = sum(1 for t in trades if t["outcome"] == "loss")
    net_r = sum(t["rr"] for t in trades)
    net_pts = sum(t["rr"] * t["r"] for t in trades)
    net_fric = net_pts - friction_pts * n          # fewer trades -> less friction
    wr = w / (w + l) * 100 if (w + l) else 0.0
    return dict(n=n, wr=wr, net_r=net_r, net_pts=net_pts, net_fric=net_fric)


def _row(tag, s):
    return (f"  {tag:<22} n={s['n']:>5} | WR {s['wr']:4.1f}% | "
            f"net {s['net_r']:>+8.1f}R | {s['net_pts']:>+9.1f}pt gross | "
            f"{s['net_fric']:>+9.1f}pt after friction")


def sweep_table(bars_for_each, friction_pts, label):
    """bars_for_each: callable(mult)->trades. Print net R per mult."""
    print(f"\n  {label} — sweep (is it a plateau or a lone spike?):")
    print(f"    {'mult':>6} | {'trades':>6} | {'WR':>6} | {'netR':>8} | {'fric-adj pt':>11}")
    for m in GRID:
        s = stat(bars_for_each(m), friction_pts)
        tag = "OFF" if m == 0 else f"{m:.2f}"
        print(f"    {tag:>6} | {s['n']:>6} | {s['wr']:5.1f}% | {s['net_r']:>+8.1f} | {s['net_fric']:>+11.1f}")


def calibrate(train_bars, friction_pts, vol_gate):
    best_m, best_net = 0.0, -1e18
    for m in GRID:
        s = stat(run_trades(train_bars, m, vol_gate), friction_pts)
        if s["net_r"] > best_net:        # pick on gross net R (friction-independent)
            best_m, best_net = m, s["net_r"]
    return best_m


def fric_row(tag, trades):
    """Friction sensitivity: gross + net after 0.3pt and 0.5pt round-trip
    (limit entry pays no spread; cost ~= commission + occasional stop slippage)."""
    n = len(trades)
    net_pts = sum(t["rr"] * t["r"] for t in trades)
    net_r = sum(t["rr"] for t in trades)
    w = sum(1 for t in trades if t["outcome"] == "win")
    l = sum(1 for t in trades if t["outcome"] == "loss")
    wr = w / (w + l) * 100 if (w + l) else 0.0
    return (f"  {tag:<24} n={n:>4} | WR {wr:4.1f}% | net {net_r:>+7.1f}R | "
            f"gross {net_pts:>+8.1f}pt | @0.3 {net_pts-0.3*n:>+8.1f} | @0.5 {net_pts-0.5*n:>+8.1f}")


def validate(name, path, split_dt, friction_pts, vol_gate, cross_mult=None):
    bars = load_bars(path)
    train = [b for b in bars if b.dt < split_dt]
    hold = [b for b in bars if b.dt >= split_dt]
    print(f"\n{'='*82}\n{name}: {bars[0].dt.date()} -> {bars[-1].dt.date()}  "
          f"(train {train[0].dt.date()}..{train[-1].dt.date()}, "
          f"HOLDOUT {hold[0].dt.date()}..{hold[-1].dt.date()})\n{'='*82}")

    # 1) calibrate on TRAIN only (deployed config: floor + gate)
    m_star = calibrate(train, friction_pts, vol_gate)
    print(f"  TRAIN-optimal mult (frozen): {m_star if m_star else 'OFF (uncapped won on train)'}")
    sweep_table(lambda m: run_trades(train, m, vol_gate), friction_pts, "TRAIN")

    # 2) HOLDOUT: feature OFF vs frozen cap. Run over FULL series, slice by date,
    #    so vol24 is warm entering the holdout.
    def hold_trades(mult):
        return [t for t in run_trades(bars, mult, vol_gate) if t["fill_dt"] >= split_dt]

    print(f"\n  HOLDOUT verdict — DEPLOYED config (floor {MIN_R} + vol-gate {vol_gate}); "
          f"frozen mult={m_star or 'OFF'} vs feature OFF:")
    off = hold_trades(0.0)
    cap = hold_trades(m_star) if m_star else off
    print(fric_row("feature OFF (uncapped)", off))
    print(fric_row(f"vol-cap mult={m_star}", cap))
    npts = lambda ts: sum(t["rr"] * t["r"] for t in ts)
    dR = sum(t["rr"] for t in cap) - sum(t["rr"] for t in off)
    d03 = (npts(cap) - 0.3 * len(cap)) - (npts(off) - 0.3 * len(off))
    d05 = (npts(cap) - 0.5 * len(cap)) - (npts(off) - 0.5 * len(off))
    print(f"  --> Δ(cap - OFF) on unseen holdout: {dR:+.1f}R gross | "
          f"{d03:+.1f}pt @0.3 friction | {d05:+.1f}pt @0.5 friction")
    sweep_table(hold_trades, friction_pts, "HOLDOUT")

    if cross_mult is not None:
        print(f"\n  CROSS-INSTRUMENT: NQ's frozen mult={cross_mult} on {name} holdout:")
        print(fric_row(f"vol-cap mult={cross_mult} (from NQ)", hold_trades(cross_mult)))
    return m_star


def main():
    split_dt = datetime.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime(2026, 3, 1)
    friction_pts = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4
    vol_gate = float(sys.argv[3]) if len(sys.argv) > 3 else VOL_GATE
    print(f"Vol-relative cap OUT-OF-SAMPLE validation | split={split_dt.date()} | "
          f"DEPLOYED config: floor={MIN_R}pt + vol-gate={vol_gate}pt | "
          f"friction shown @0.3 & 0.5pt/round-trip (limit entry)")
    nq_m = validate("NQ", "data/NQ_1m_9mo.csv", split_dt, friction_pts, vol_gate)
    validate("ES", "data/ES_1m_9mo.csv", split_dt, friction_pts, vol_gate, cross_mult=nq_m)


if __name__ == "__main__":
    main()
