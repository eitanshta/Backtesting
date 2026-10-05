"""External flag intervals (T37, v0.47.0) — ONE implementation shared by every engine (RULE 2).

A flag file is a CSV with the header

    start_et,end_et,side,label

one row per interval: naive America/New_York datetimes (ISO, e.g. ``2024-03-05 16:00``),
``side`` in long | short | both, ``label`` a free tag (e.g. ``vix9d_ratio_ge_1``). The
interval is half-open: a setup whose SETUP-CANDLE time ``t`` (the 1m bar's label, ET)
satisfies ``start_et <= t < end_et`` and whose side matches is flagged. Blank lines and
lines starting with ``#`` are ignored.

The file is prepared IN ADVANCE from data known before the interval starts (e.g. the
prior close's VIX9D/VIX for the night that follows) — the engine never looks up anything
itself, so the backtest and the live paper_sim read exactly the same rows. Any lag
decision (which close feeds which night) belongs to whoever writes the file.
"""
from __future__ import annotations

import bisect
import csv
from datetime import datetime
from pathlib import Path

SIDES = ("long", "short", "both")


class ExtFlags:
    """Interval lookup: ``match(side, dt) -> label | None``."""

    def __init__(self, rows):
        per = {"long": [], "short": []}
        for start, end, side, label in rows:
            if side not in SIDES:
                raise ValueError(f"ext flag side must be one of {SIDES}: {side!r}")
            if not end > start:
                raise ValueError(f"ext flag interval must have end > start: {start} .. {end}")
            for s in (("long", "short") if side == "both" else (side,)):
                per[s].append((start, end, label))
        self._starts, self._ivs, self._maxend = {}, {}, {}
        for s, ivs in per.items():
            ivs.sort(key=lambda x: (x[0], x[1]))
            self._ivs[s] = ivs
            self._starts[s] = [x[0] for x in ivs]
            mx, run = [], None
            for x in ivs:
                run = x[1] if run is None or x[1] > run else run
                mx.append(run)
            self._maxend[s] = mx
        self.n_rows = sum(len(v) for v in per.values())

    def match(self, side: str, dt):
        ivs = self._ivs.get(side)
        if not ivs:
            return None
        i = bisect.bisect_right(self._starts[side], dt) - 1   # last interval with start <= dt
        mx = self._maxend[side]
        while i >= 0 and mx[i] > dt:                          # running max end prunes the scan
            s, e, label = ivs[i]
            if s <= dt < e:
                return label
            i -= 1
        return None


def _parse_dt(v: str) -> datetime:
    d = datetime.fromisoformat(v.strip())
    if d.tzinfo is not None:
        raise ValueError(f"ext flag datetimes must be naive ET (no offset): {v!r}")
    return d


def load_ext_flags(path, labels=None) -> ExtFlags:
    """Read a flag CSV. ``labels``: None = every row; a str ("a,b") or list keeps only those."""
    if isinstance(labels, (int, float)):          # a numeric label parsed by --set
        labels = str(labels)
    if isinstance(labels, str):
        labels = [x.strip() for x in labels.split(",") if x.strip()]
    keep = set(str(x) for x in labels) if labels else None
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = Path(__file__).resolve().parent.parent / p     # relative to the repo root
    rows = []
    with p.open(newline="") as f:
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    rd = csv.DictReader(lines)
    need = {"start_et", "end_et", "side", "label"}
    if rd.fieldnames is None or not need <= set(h.strip() for h in rd.fieldnames):
        raise ValueError(f"{p}: ext flag CSV needs header start_et,end_et,side,label; got {rd.fieldnames}")
    for r in rd:
        r = {k.strip(): (v or "").strip() for k, v in r.items()}
        if keep is not None and r["label"] not in keep:
            continue
        rows.append((_parse_dt(r["start_et"]), _parse_dt(r["end_et"]), r["side"].lower(), r["label"]))
    return ExtFlags(rows)
