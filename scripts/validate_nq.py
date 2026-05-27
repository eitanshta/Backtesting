"""Validate our strategy against the user's hand-picked NQ trade list.

For each user-provided entry, find the closest matching trade in our backtester's
output and report match quality (time, price, direction).
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/NQ_1m_2026-05-26_2026-05-28.csv"
CONFIG = "config/mtls_nq_futures.yaml"

# User-provided entries — times are ET. Despite "May 27" label (trading day
# convention for futures), entries before midnight are actually May 26 ET.
USER_ENTRIES = [
    # (date, time, price, side)
    ("2026-05-26", "20:07", 30104.25, "long"),
    ("2026-05-26", "20:43", 30113.75, "long"),
    ("2026-05-26", "21:00", 30120.75, "long"),
    ("2026-05-26", "21:05", 30130.00, "long"),
    ("2026-05-26", "21:08", 30132.00, "long"),
    ("2026-05-26", "21:43", 30147.25, "short"),
    ("2026-05-26", "21:53", 30129.00, "short"),
    ("2026-05-26", "22:07", 30131.00, "long"),
    ("2026-05-26", "23:11", 30141.75, "short"),
    ("2026-05-26", "23:23", 30133.50, "short"),
    ("2026-05-26", "23:39", 30120.25, "long"),
    ("2026-05-27", "00:00", 30101.25, "short"),
    ("2026-05-27", "00:05", 30101.50, "long"),
    ("2026-05-27", "00:14", 30115.75, "short"),
    ("2026-05-27", "00:21", 30093.75, "long"),
    ("2026-05-27", "00:24", 30093.75, "short"),
    ("2026-05-27", "01:07", 30105.75, "short"),
    ("2026-05-27", "01:11", 30107.50, "short"),
    ("2026-05-27", "02:26", 30083.75, "short"),
    ("2026-05-27", "02:49", 30074.25, "long"),
    ("2026-05-27", "02:59", 30072.50, "long"),
    ("2026-05-27", "03:18", 30115.50, "long"),
    ("2026-05-27", "04:02", 30142.75, "long"),
    ("2026-05-27", "04:35", 30208.00, "short"),
]


def main() -> None:
    run_dir = run(CONFIG, DATA)
    print(f"\nRun: {run_dir}")

    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    print(f"\n=== FUNNEL ===")
    for k, v in s["funnel"].items():
        print(f"  {k}: {v}")

    # Load our setups/breakouts/trades
    trades = []
    with (run_dir / "trades.csv").open() as f:
        for row in csv.DictReader(f):
            if not row["setup_time"]:
                continue
            trades.append({
                "setup_time": datetime.fromisoformat(row["setup_time"]),
                "breakout_time": datetime.fromisoformat(row["breakout_time"]) if row["breakout_time"] else None,
                "entry_time": datetime.fromisoformat(row["entry_time"]) if row["entry_time"] else None,
                "side": row["side"],
                "trigger_line": float(row["trigger_line"]),
                "entry_price": float(row["entry_price"]) if row["entry_price"] else None,
                "exit_reason": row.get("exit_reason", ""),
            })
    print(f"\nOur strategy generated {len(trades)} setups (some may have been rejected)")

    # For each user entry, find ALL setups within +/-5 min, then highlight
    # any same-side match (not just closest)
    print(f"\n{'User entry':>20} | {'side':>5} | {'price':>10} || {'Best same-side match':>40}")
    print("-" * 100)
    user_matches = 0
    no_match = 0
    for d, t, price, side in USER_ENTRIES:
        user_dt = datetime.fromisoformat(f"{d}T{t}:00")
        # Collect all setups within +/-5 min
        nearby = []
        for tr in trades:
            for ct in (tr["entry_time"], tr["breakout_time"], tr["setup_time"]):
                if ct is None:
                    continue
                dist = abs(ct - user_dt)
                if dist <= timedelta(minutes=5):
                    nearby.append((tr, ct, dist))
        # Find best SAME-SIDE match
        same_side = [(tr, ct, dist) for tr, ct, dist in nearby if tr["side"] == side]
        same_side.sort(key=lambda x: x[2])
        opposite = [(tr, ct, dist) for tr, ct, dist in nearby if tr["side"] != side]
        opposite.sort(key=lambda x: x[2])
        match_str = ""
        if same_side:
            tr, ct, dist = same_side[0]
            match_str = (f"{tr['side']:>5} @ {tr['trigger_line']:8.2f} ({ct.strftime('%H:%M')}, "
                         f"Δ{int(dist.total_seconds()/60):+d}m) ✓ {len(same_side)} same-side / "
                         f"{len(opposite)} opp")
            user_matches += 1
        elif opposite:
            tr, ct, dist = opposite[0]
            match_str = (f"{tr['side']:>5} @ {tr['trigger_line']:8.2f} ({ct.strftime('%H:%M')}, "
                         f"Δ{int(dist.total_seconds()/60):+d}m) ⨯ ONLY opp-side ({len(opposite)})")
        else:
            match_str = "(no setup within 5 min)"
            no_match += 1
        print(f"{user_dt.strftime('%m-%d %H:%M'):>20} | {side:>5} | {price:>10.2f} || {match_str}")
    print(f"\n=== {user_matches}/{len(USER_ENTRIES)} have same-side setup within 5min. "
          f"{no_match} have no setup at all ===")


if __name__ == "__main__":
    main()
