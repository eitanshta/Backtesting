"""Run NQ validation in both reversion (default) and momentum (reverse_signals=true) modes
and report which captures more user entries."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/NQ_1m_2026-05-26_2026-05-28.csv"
BASE_CONFIG = "config/mtls_nq_futures.yaml"

USER_ENTRIES = [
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


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def run_and_load_setups(reverse: bool):
    with open(BASE_CONFIG) as f:
        cfg = yaml.safe_load(f)
    cfg = deep_merge(cfg, {
        "experimental": {"reverse_signals": reverse},
        "logging": {"level": "quiet"},
    })
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf); tmp = tf.name
    run_dir = run(tmp, DATA)
    setups = []
    with (run_dir / "trades.csv").open() as f:
        for row in csv.DictReader(f):
            if not row["setup_time"]:
                continue
            setups.append({
                "setup_time": datetime.fromisoformat(row["setup_time"]),
                "breakout_time": datetime.fromisoformat(row["breakout_time"]) if row["breakout_time"] else None,
                "entry_time": datetime.fromisoformat(row["entry_time"]) if row["entry_time"] else None,
                "side": row["side"],
                "trigger_line": float(row["trigger_line"]),
            })
    return setups


def evaluate(setups, label):
    print(f"\n=== {label} — {len(setups)} setups generated ===")
    hits = 0
    no_setup = 0
    for d, t, price, side in USER_ENTRIES:
        user_dt = datetime.fromisoformat(f"{d}T{t}:00")
        nearby_same_side = []
        nearby_any = []
        for tr in setups:
            for ct in (tr["entry_time"], tr["breakout_time"], tr["setup_time"]):
                if ct is None:
                    continue
                dist = abs(ct - user_dt)
                if dist <= timedelta(minutes=5):
                    nearby_any.append((tr, ct, dist))
                    if tr["side"] == side:
                        nearby_same_side.append((tr, ct, dist))
        if nearby_same_side:
            hits += 1
            ns = sorted(nearby_same_side, key=lambda x: x[2])[0]
            print(f"  ✓ {user_dt.strftime('%m-%d %H:%M')} {side:>5} @ {price:>8.2f}  →  "
                  f"{ns[0]['side']} @ {ns[0]['trigger_line']:.2f} ({ns[1].strftime('%H:%M')})")
        elif not nearby_any:
            no_setup += 1
            print(f"  ⨯ {user_dt.strftime('%m-%d %H:%M')} {side:>5} @ {price:>8.2f}  →  (no setup)")
        else:
            ns = sorted(nearby_any, key=lambda x: x[2])[0]
            print(f"  ~ {user_dt.strftime('%m-%d %H:%M')} {side:>5} @ {price:>8.2f}  →  "
                  f"only OPP {ns[0]['side']} @ {ns[0]['trigger_line']:.2f}")
    print(f"\n  {hits}/{len(USER_ENTRIES)} same-side hits | {no_setup} no setup at all")
    return hits


def main() -> None:
    print("Running REVERSION mode (close<min_low → LONG, default)...")
    setups_rev = run_and_load_setups(reverse=False)
    h_rev = evaluate(setups_rev, "REVERSION (default)")

    print("\nRunning MOMENTUM mode (close<min_low → SHORT, reverse_signals=true)...")
    setups_mom = run_and_load_setups(reverse=True)
    h_mom = evaluate(setups_mom, "MOMENTUM (reversed)")

    print(f"\n{'='*70}")
    print(f"REVERSION:  {h_rev}/{len(USER_ENTRIES)} same-side hits")
    print(f"MOMENTUM:   {h_mom}/{len(USER_ENTRIES)} same-side hits")
    if h_mom > h_rev:
        print(f"\n→ MOMENTUM matches user's trades better. User is going WITH the sweep direction.")
    elif h_rev > h_mom:
        print(f"\n→ REVERSION matches user's trades better. User is fading the sweep.")
    else:
        print(f"\n→ Both modes match equally — user may be using different criteria entirely.")


if __name__ == "__main__":
    main()
