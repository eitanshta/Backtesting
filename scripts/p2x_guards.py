"""P2-X tail guards for an exit change, from two t27_c1 trade CSVs (ON vs OFF, one market cell each).

  python scripts/p2x_guards.py --off reports/grid_sweep/T33/OFF_london.csv --on reports/grid_sweep/T33/V2b_london.csv

concentration: tail_gain = top-5% rr sum (ON) - top-5% rr sum (OFF); pass if gain > 0 and tail_gain <= 0.5*gain.
best year: gain without the year of the largest ON-OFF difference >= 0.
slippage stress: 2 ticks on stop losses, 4 ticks on flattens; ON >= OFF under the same stress (IS and HO).
"""
import argparse
import csv
from collections import defaultdict

PV, TICK, COMM = 20.0, 0.25, 2.86


def load(p):
    return list(csv.DictReader(open(p)))


def net1(t, stop_slip=1.0, flat_slip=1.0):
    r = float(t["r"]) * PV
    o = t["outcome"]
    sl = stop_slip if o == "loss" else (flat_slip if o == "flatten" else 0.0)
    return float(t["rr"]) - (COMM + sl * TICK * PV) / r


def tot(T, **k):
    return sum(net1(t, **k) for t in T)


def half(T, h):
    return [t for t in T if (t["fill_dt"] < "2023-06-01") == (h == "IS")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--off", required=True)
    ap.add_argument("--on", required=True)
    a = ap.parse_args()
    off, on = load(a.off), load(a.on)
    gain = tot(on) - tot(off)
    top = lambda T: sum(sorted((float(t["rr"]) for t in T), reverse=True)[:max(1, len(T) // 20)])
    tail = top(on) - top(off)
    yr = defaultdict(float)
    for t in on:
        yr[t["fill_dt"][:4]] += net1(t)
    for t in off:
        yr[t["fill_dt"][:4]] -= net1(t)
    best = max(yr, key=yr.get)
    print(f"gain {gain:+.1f}  top5% ON {top(on):.1f} OFF {top(off):.1f} tail_gain {tail:+.1f} "
          f"-> concentration {'PASS' if gain > 0 and tail <= 0.5 * gain else 'FAIL'}")
    print(f"best year {best} ({yr[best]:+.1f}); gain without it {gain - yr[best]:+.1f} -> "
          f"{'PASS' if gain - yr[best] >= 0 else 'FAIL'}")
    for h in ("IS", "HO"):
        s_on, s_off = tot(half(on, h), stop_slip=2, flat_slip=4), tot(half(off, h), stop_slip=2, flat_slip=4)
        print(f"stress {h}: ON {s_on:+.1f} vs OFF {s_off:+.1f} -> {'PASS' if s_on >= s_off else 'FAIL'}")


if __name__ == "__main__":
    main()
