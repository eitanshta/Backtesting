"""What happens if we trade EVERY entry with the fixed momentum rule
("close below previous -> short", "close above previous -> long")?

For each of the user's 77 entry points:
  - anchor to the nearest preceding sweep candle (as in resolve_direction)
  - RULE direction = momentum(sweep type); this AGREES with the user on ~68%
    of entries and FLIPS the other ~32%
  - simulate a 1R bracket from the user's entry price at the user's entry time:
      short: SL = sweep high (+pad), TP = entry - R   where R = SL - entry
      long:  SL = sweep low  (-pad), TP = entry + R
    pessimistic same-bar resolution (SL wins ties), 240-bar timeout.
  - ALSO simulate the user's actual direction under identical mechanics
    (sanity baseline: they logged all 77 as wins).

Outputs per batch + combined: wins/losses/timeouts and net R for both policies.
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.manual_trades import load_manual_entries
from src.logic import Candle, detect_setup

N = 1
PAD = 0.25          # one tick beyond the sweep extreme for the stop
MAX_BARS = 240      # 4h timeout


def find_sweeps(bars):
    out = []
    for i in range(N, len(bars)):
        cur = Candle(bars[i].o, bars[i].h, bars[i].l, bars[i].c)
        lb = [Candle(b.o, b.h, b.l, b.c) for b in bars[i - N:i]]
        side, _ = detect_setup(cur, lb)
        if side is None:
            continue
        out.append({"i": i, "dt": bars[i].dt, "type": "down" if side == "long" else "up",
                    "h": bars[i].h, "l": bars[i].l, "c": bars[i].c})
    return out


def simulate(bars, start_idx, side, entry, sl, tp):
    """Walk forward; return ('win'|'loss'|'timeout', bars_held)."""
    for k in range(start_idx + 1, min(start_idx + 1 + MAX_BARS, len(bars))):
        b = bars[k]
        if side == "short":
            sl_hit = b.h >= sl
            tp_hit = b.l <= tp
        else:
            sl_hit = b.l <= sl
            tp_hit = b.h >= tp
        if sl_hit:          # pessimistic: SL wins ties
            return "loss", k - start_idx
        if tp_hit:
            return "win", k - start_idx
    return "timeout", MAX_BARS


def run_batch(data, batch):
    bars = load_bars(data)
    idx_by_dt = {b.dt: i for i, b in enumerate(bars)}
    sweeps = find_sweeps(bars)
    entries = [e for e in load_manual_entries() if e.batch == batch]

    results = {"rule": {"win": 0, "loss": 0, "timeout": 0, "netR": 0.0},
               "user": {"win": 0, "loss": 0, "timeout": 0, "netR": 0.0}}
    flipped_outcomes = {"win": 0, "loss": 0, "timeout": 0}
    n_flipped = 0
    skipped = 0

    for e in entries:
        cands = [s for s in sweeps
                 if e.dt - timedelta(minutes=12) <= s["dt"] <= e.dt + timedelta(minutes=2)]
        if not cands:
            skipped += 1
            continue
        anchor = min(cands, key=lambda s: abs(s["c"] - e.price))
        rule_side = "short" if anchor["type"] == "down" else "long"

        # entry bar = bar at/just after the user's entry time
        ei = idx_by_dt.get(e.dt)
        if ei is None:
            for off in (1, -1, 2, -2):
                ei = idx_by_dt.get(e.dt + timedelta(minutes=off))
                if ei is not None:
                    break
        if ei is None:
            skipped += 1
            continue

        for policy, side in (("rule", rule_side), ("user", e.side)):
            if side == "short":
                sl = anchor["h"] + PAD
                r = sl - e.price
                tp = e.price - r
            else:
                sl = anchor["l"] - PAD
                r = e.price - sl
                tp = e.price + r
            if r <= 0:
                continue
            outcome, _held = simulate(bars, ei, side, e.price, sl, tp)
            results[policy][outcome] += 1
            results[policy]["netR"] += (1 if outcome == "win" else (-1 if outcome == "loss" else 0))
            if policy == "rule" and side != e.side:
                if outcome in flipped_outcomes:
                    flipped_outcomes[outcome] += 1

        if rule_side != e.side:
            n_flipped += 1

    print(f"\n=== {batch.upper()} ({len(entries)} entries, {skipped} skipped, "
          f"{n_flipped} direction-flipped by rule) ===")
    for policy in ("user", "rule"):
        r = results[policy]
        total = r["win"] + r["loss"] + r["timeout"]
        wr = r["win"] / (r["win"] + r["loss"]) * 100 if (r["win"] + r["loss"]) else 0
        label = "USER directions (their actual sides)" if policy == "user" else \
                "FIXED MOMENTUM RULE (flips 1/3 of sides)"
        print(f"  {label}:")
        print(f"    {r['win']}W / {r['loss']}L / {r['timeout']}T  "
              f"win-rate {wr:.0f}%  net {r['netR']:+.0f}R over {total} trades")
    print(f"  flipped trades under rule: {flipped_outcomes['win']}W / "
          f"{flipped_outcomes['loss']}L / {flipped_outcomes['timeout']}T")
    return results


def main() -> None:
    r_may = run_batch("data/NQ_1m_may.csv", "may")
    r_mar = run_batch("data/NQ_1m_march.csv", "march")
    print("\n=== COMBINED (77 entries) ===")
    for policy, label in (("user", "USER directions"), ("rule", "FIXED MOMENTUM RULE")):
        w = r_may[policy]["win"] + r_mar[policy]["win"]
        l = r_may[policy]["loss"] + r_mar[policy]["loss"]
        t = r_may[policy]["timeout"] + r_mar[policy]["timeout"]
        net = r_may[policy]["netR"] + r_mar[policy]["netR"]
        wr = w / (w + l) * 100 if (w + l) else 0
        print(f"  {label:<38}: {w}W/{l}L/{t}T  win-rate {wr:.0f}%  net {net:+.0f}R")


if __name__ == "__main__":
    main()
