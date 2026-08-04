#!/usr/bin/env python3
"""Human-verifiable per-DATE reporting for the live paper bot.

Reads a paper-bot event log (runs/paper/events-YYYYMMDD.jsonl) and writes ONE
folder per date (named with the human-readable date). A single day can contain
several sessions (each = one `run` "live loop started" marker to the next);
every row/position is tagged with a session_id (= the session's start time,
HH:MM:SS) so a specific session's raw log is easy to find. Each date folder has:

  summary.txt   - date totals + a per-session breakdown
  setups.csv    - EVERY setup the machine found across all sessions (entered or
                  not), one row each, session_id-tagged, with the setup candle,
                  its price targets + predicted TP/SL, the candle where a
                  decision was made, the decision, and WHY (e.g. vol gate:
                  config 7.75 vs actual 6.90).
  positions.pdf - one candlestick panel per position (setup -> exit), titled
                  with its session_id, with entry / TP / SL / actual-exit
                  levels marked, easy to eyeball.

Pure post-processor: it never trades and never touches the engine. It parses
the events the bot already writes, so it works on historical logs too.

Usage:
  python scripts/session_report.py                      # today's log, all sessions
  python scripts/session_report.py --date 20260729      # a specific day
  python scripts/session_report.py --events PATH         # an explicit file
  python scripts/session_report.py --latest              # only the last session
  python scripts/session_report.py --outdir reports/paper
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- parsing helpers --------------------------------------------------------
_BAR_RE = re.compile(
    r"(?P<hm>\d{2}:\d{2}) O=(?P<o>[-\d.]+) H=(?P<h>[-\d.]+) "
    r"L=(?P<l>[-\d.]+) C=(?P<c>[-\d.]+)\s+(?P<sess>\S+)")
_ENTRY_RE = re.compile(r"entry placed: (?P<act>BUY|SELL) (?P<qty>\d+) @ (?P<px>[-\d.]+)")
_GATE_RE = re.compile(r"vol24 (?P<actual>[-\d.]+) < (?P<gate>[-\d.]+)")
_REJ_RE = re.compile(r"R=(?P<r>[-\d.]+) < floor")
_CANCEL_RE = re.compile(r"cancelled \((?P<reason>[^)]+)\)")


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


class Event:
    __slots__ = ("ts", "kind", "msg", "data", "bar", "_candle_hm")

    def __init__(self, d):
        self.ts = datetime.fromisoformat(d["ts"])
        self.kind = d.get("kind", "")
        self.msg = d.get("msg", "")
        self.data = d
        self.bar = None
        self._candle_hm = None
        if self.kind == "bar":
            m = _BAR_RE.search(self.msg)
            if m:
                self.bar = {
                    "hm": m.group("hm"),
                    "o": float(m.group("o")), "h": float(m.group("h")),
                    "l": float(m.group("l")), "c": float(m.group("c")),
                    "in_session": m.group("sess").startswith("in"),
                    "dt": self.ts,  # processing ts; candle minute is hm
                }


def load_events(path: Path):
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(Event(json.loads(line)))
            except Exception:
                continue
    return out


def split_sessions(events):
    """A session runs from one `run` marker to the next. Startup lines that
    precede the first run are attached to it."""
    sessions, cur, pre = [], None, []
    for ev in events:
        if ev.kind == "run":
            if cur:
                sessions.append(cur)
            cur = {"start": ev.ts, "events": list(pre), "run_msg": ev.msg}
            cur["events"].append(ev)
            pre = []
        elif cur is None:
            pre.append(ev)
        else:
            cur["events"].append(ev)
    if cur:
        sessions.append(cur)
    elif pre:  # a log with no `run` marker at all
        sessions.append({"start": pre[0].ts, "events": pre, "run_msg": ""})
    return sessions


# ---- setups reconstruction --------------------------------------------------
def build_setups(events, cfg_floor=None, cfg_gate=None):
    """Walk the event stream and emit one row per `setup`, resolved to the
    decision that ended it (replaced / armed->order / gated / rejected /
    reset / expired-at-session-end)."""
    rows = []
    last_bar_hm = None          # candle minute of the most recent bar
    open_setup = None           # the setup awaiting resolution

    def close(setup, dec_ev, decision, reason):
        setup["decision"] = decision
        setup["decision_ts"] = dec_ev.ts.isoformat() if dec_ev else ""
        setup["decision_candle"] = getattr(dec_ev, "_candle_hm", "") if dec_ev else ""
        setup["reason"] = reason
        rows.append(setup)

    for ev in events:
        if ev.kind == "bar" and ev.bar:
            last_bar_hm = ev.bar["hm"]
            ev._candle_hm = ev.bar["hm"]
            continue
        ev._candle_hm = last_bar_hm

        if ev.kind == "setup":
            # a fresh setup supersedes any still-open one
            if open_setup is not None:
                close(open_setup, ev, "replaced",
                      "superseded by a newer sweep (same/opposite side)")
            open_setup = {
                "setup_ts": ev.ts.isoformat(),
                "setup_candle": last_bar_hm or "",
                "side": ev.data.get("side", ""),
                "line": ev.data.get("line", ""),
                "entry": "", "stop": "", "tp": "", "r": "", "vol24": "",
                "qty": "",
            }
        elif ev.kind == "armed" and open_setup is not None:
            open_setup["entry"] = ev.data.get("line", "")
            open_setup["stop"] = ev.data.get("stop", "")
            open_setup["tp"] = ev.data.get("tp", "")
            open_setup["r"] = ev.data.get("r", "")
            open_setup["vol24"] = round(ev.data.get("vol24", 0) or 0, 2)
            # armed alone is not terminal; the next order/gated/rejected decides
        elif ev.kind == "order" and open_setup is not None and "entry placed" in ev.msg:
            m = _ENTRY_RE.search(ev.msg)
            if m:
                open_setup["qty"] = int(m.group("qty"))
                open_setup["entry"] = _f(m.group("px"))
            close(open_setup, ev, "send order",
                  f"armed R={open_setup.get('r')} >= floor "
                  f"{cfg_floor if cfg_floor is not None else '?'}, "
                  f"vol24={open_setup.get('vol24')} >= gate "
                  f"{cfg_gate if cfg_gate is not None else '?'}")
            open_setup = None
        elif ev.kind == "gated" and open_setup is not None:
            m = _GATE_RE.search(ev.msg)
            actual = m.group("actual") if m else "?"
            gate = m.group("gate") if m else (cfg_gate if cfg_gate is not None else "?")
            close(open_setup, ev, "cancel (vol gate)",
                  f"vol gate: config {gate} vs actual vol24 {actual} — below floor")
            open_setup = None
        elif ev.kind == "rejected" and open_setup is not None:
            m = _REJ_RE.search(ev.msg)
            r = m.group("r") if m else "?"
            close(open_setup, ev, "cancel (R floor)",
                  f"R floor: config {cfg_floor if cfg_floor is not None else '?'} "
                  f"vs actual R {r} — stop too tight")
            open_setup = None
        elif ev.kind == "reset" and open_setup is not None:
            close(open_setup, ev, "cancel (reset)", ev.msg)
            open_setup = None

    if open_setup is not None:
        close(open_setup, None, "unresolved", "still pending at end of log")
    return rows


# ---- positions reconstruction ----------------------------------------------
def build_positions(events):
    """Each entry FILL -> one position, closed by the next EXIT/flatten. Carries
    the planned entry/stop/tp and the setup candle for charting context."""
    positions = []
    bars = []
    cur = None
    last_armed = {}
    for ev in events:
        if ev.kind == "bar" and ev.bar:
            bars.append(ev.bar)
        elif ev.kind == "armed":
            last_armed = dict(ev.data)
        elif ev.kind == "order" and "entry placed" in ev.msg:
            m = _ENTRY_RE.search(ev.msg)
            last_armed["_qty"] = int(m.group("qty")) if m else None
            last_armed["_order_ts"] = ev.ts
        elif ev.kind == "FILL":
            cur = {
                "entry_ts": ev.ts,
                "entry_px": ev.data.get("fill_px"),
                "side": ev.data.get("side"),
                "plan_stop": last_armed.get("stop"),
                "plan_tp": last_armed.get("tp"),
                "plan_entry": last_armed.get("line"),
                "r": last_armed.get("r"),
                "qty": last_armed.get("_qty"),
                "bar_start_idx": len(bars),  # bars seen up to entry
            }
        elif ev.kind == "EXIT" and cur is not None:
            cur["exit_ts"] = ev.ts
            cur["exit_px"] = ev.data.get("exit_px")
            cur["exit_kind"] = ev.data.get("exit_kind")
            cur["realized_r"] = ev.data.get("realized_r")
            cur["bar_end_idx"] = len(bars)
            positions.append(cur)
            cur = None
        elif ev.kind == "flatten" and cur is not None:
            cur["exit_ts"] = ev.ts
            cur["exit_px"] = None
            cur["exit_kind"] = "flatten"
            cur["realized_r"] = None
            cur["bar_end_idx"] = len(bars)
            positions.append(cur)
            cur = None
    if cur is not None:  # entered but never exited within the log
        cur["exit_ts"] = None
        cur["exit_px"] = None
        cur["exit_kind"] = "open/unknown"
        cur["realized_r"] = None
        cur["bar_end_idx"] = len(bars)
        positions.append(cur)
    return positions, bars


# ---- writers ----------------------------------------------------------------
def write_setups_csv(path, rows):
    cols = ["session_id", "setup_ts", "setup_candle", "side", "line", "entry",
            "stop", "tp", "r", "vol24", "qty", "decision", "decision_candle",
            "decision_ts", "reason"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def write_positions_pdf(path, groups, symbol="MNQ"):
    """groups: list of (session_id, positions, bars). One page per position
    across all sessions of the date, each titled with its session_id."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    flat = [(sid, p, bars) for sid, positions, bars in groups for p in positions]
    if not flat:
        with PdfPages(path) as pdf:
            fig = plt.figure(figsize=(8, 4))
            fig.text(0.5, 0.5, "No positions taken on this date.",
                     ha="center", va="center", fontsize=14)
            pdf.savefig(fig)
            plt.close(fig)
        return

    with PdfPages(path) as pdf:
        for i, (sid, p, bars) in enumerate(flat, 1):
            lo = max(0, p["bar_start_idx"] - 6)
            hi = min(len(bars), p["bar_end_idx"] + 4)
            window = bars[lo:hi]
            if not window:
                continue
            fig, ax = plt.subplots(figsize=(11, 6))
            xs = range(len(window))
            for x, b in zip(xs, window):
                up = b["c"] >= b["o"]
                col = "#26a69a" if up else "#ef5350"
                ax.plot([x, x], [b["l"], b["h"]], color=col, linewidth=0.8, zorder=1)
                lo_c, hi_c = sorted((b["o"], b["c"]))
                ax.add_patch(plt.Rectangle((x - 0.3, lo_c), 0.6, max(hi_c - lo_c, 0.01),
                                           facecolor=col, edgecolor=col, zorder=2))
            entry_x = p["bar_start_idx"] - lo - 0.5
            exit_x = p["bar_end_idx"] - lo - 0.5

            def hline(y, color, label, ls):
                if y is None:
                    return
                ax.axhline(float(y), color=color, linestyle=ls, linewidth=1.2,
                           alpha=0.9, label=label)

            hline(p["entry_px"], "#1e88e5", f"entry {p['entry_px']}", "-")
            hline(p["plan_tp"], "#2e7d32", f"TP {p['plan_tp']}", "--")
            hline(p["plan_stop"], "#c62828", f"SL {p['plan_stop']}", "--")
            ax.axvline(entry_x, color="#1e88e5", linewidth=0.8, alpha=0.5)
            ax.annotate("ENTRY", (entry_x, p["entry_px"]), color="#1e88e5",
                        fontsize=8, xytext=(3, 6), textcoords="offset points")
            if p.get("exit_px") is not None:
                ax.plot([exit_x], [float(p["exit_px"])], marker="o", markersize=9,
                        color="black", zorder=5)
                ax.annotate(f"EXIT {p['exit_kind']} @ {p['exit_px']}",
                            (exit_x, float(p["exit_px"])), fontsize=8,
                            xytext=(3, -12), textcoords="offset points")

            r = p.get("realized_r")
            rtxt = f"{r:+.2f}R" if isinstance(r, (int, float)) else str(p["exit_kind"])
            ax.set_title(
                f"Position {i} [session {sid}]: {str(p['side']).upper()} "
                f"{p.get('qty') or ''} {symbol} @ {p['entry_px']}  ->  "
                f"{p.get('exit_kind')}  ({rtxt})\n"
                f"entry {p['entry_ts']:%Y-%m-%d %H:%M} ET   candles show "
                f"[setup-6 .. exit+4]", fontsize=10)
            ax.set_xticks(list(xs))
            ax.set_xticklabels([b["hm"] for b in window], rotation=90, fontsize=6)
            ax.set_ylabel("price")
            ax.legend(loc="best", fontsize=8)
            ax.grid(True, alpha=0.2)
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)


def write_date_summary(path, day, per_session):
    """per_session: list of (session_id, sess, setups, positions)."""
    all_setups = [s for _, _, setups, _ in per_session for s in setups]
    all_pos = [p for _, _, _, positions in per_session for p in positions]
    realized = sum((p.get("realized_r") or 0) for p in all_pos
                   if isinstance(p.get("realized_r"), (int, float)))
    wins = sum(1 for p in all_pos
               if isinstance(p.get("realized_r"), (int, float)) and p["realized_r"] > 0)
    dec_counts = {}
    for s in all_setups:
        dec_counts[s["decision"]] = dec_counts.get(s["decision"], 0) + 1

    lines = [
        f"DATE {day:%Y-%m-%d}  —  {len(per_session)} session(s)",
        "",
        f"  setups found      : {len(all_setups)}",
        "  -> decisions      : " + ", ".join(f"{k}={v}" for k, v in sorted(dec_counts.items())),
        f"  orders sent       : {sum(1 for s in all_setups if s['decision'] == 'send order')}",
        f"  positions taken   : {len(all_pos)}",
        f"  wins / positions  : {wins}/{len(all_pos)}",
        f"  realized (R)      : {realized:+.2f}",
        "",
        "  Per session (session_id = start time, greppable in the day's log):",
    ]
    for sid, sess, setups, positions in per_session:
        r = sum((p.get("realized_r") or 0) for p in positions
                if isinstance(p.get("realized_r"), (int, float)))
        end = sess["events"][-1].ts
        lines.append(
            f"    {sid} -> {end:%H:%M:%S}  setups={len(setups):<3} "
            f"positions={len(positions)}  realized={r:+.2f}R")
    lines += [
        "",
        "  Files: setups.csv (every setup across all sessions, session_id-tagged),",
        "         positions.pdf (candles setup->exit with entry/TP/SL marks).",
    ]
    path.write_text("\n".join(lines) + "\n")


# ---- driver -----------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=str, default=None)
    ap.add_argument("--date", type=str, default=None, help="YYYYMMDD")
    ap.add_argument("--outdir", type=str, default="reports/paper")
    ap.add_argument("--latest", action="store_true", help="only the last session")
    ap.add_argument("--vol-gate", type=float, default=7.75)
    ap.add_argument("--r-floor", type=float, default=8.0)
    ap.add_argument("--symbol", type=str, default="MNQ")
    args = ap.parse_args()

    if args.events:
        evpath = Path(args.events)
    else:
        day = args.date or datetime.now().strftime("%Y%m%d")
        evpath = ROOT / "runs" / "paper" / f"events-{day}.jsonl"
    if not evpath.exists():
        raise SystemExit(f"no event log at {evpath}")

    events = load_events(evpath)
    sessions = split_sessions(events)
    if args.latest:
        sessions = sessions[-1:]
    outroot = ROOT / args.outdir
    outroot.mkdir(parents=True, exist_ok=True)

    # Every event in events-<YYYYMMDD>.jsonl belongs to ONE trading day by
    # construction: paper_bot keys the log on the SESSION date, which is wrap-aware
    # (a 02:00 ET fill belongs to the 16:00 session of the previous calendar day).
    # So bucket by the FILE's date rather than each run's calendar start date —
    # otherwise an overnight session that restarted after midnight is reported as
    # two separate days, and neither shows the real total.
    _m = re.search(r"events-(\d{8})\.jsonl$", evpath.name)
    file_day = datetime.strptime(_m.group(1), "%Y%m%d").date() if _m else None

    # Group everything by DATE; tag each row/position with its session_id.
    by_date = {}
    for sess in sessions:
        sid = f"{sess['start']:%H:%M:%S}"
        setups = build_setups(sess["events"], args.r_floor, args.vol_gate)
        for r in setups:
            r["session_id"] = sid
        positions, bars = build_positions(sess["events"])
        day = file_day or sess["start"].date()
        agg = by_date.setdefault(day, {"setups": [], "pdf_groups": [], "per_session": []})
        agg["setups"].extend(setups)
        agg["pdf_groups"].append((sid, positions, bars))
        agg["per_session"].append((sid, sess, setups, positions))

    made = []
    for day, agg in sorted(by_date.items()):
        folder = outroot / f"{day:%Y-%m-%d}"
        folder.mkdir(parents=True, exist_ok=True)
        write_setups_csv(folder / "setups.csv", agg["setups"])
        write_positions_pdf(folder / "positions.pdf", agg["pdf_groups"], args.symbol)
        write_date_summary(folder / "summary.txt", day, agg["per_session"])
        npos = sum(len(p) for _, p, _ in agg["pdf_groups"])
        made.append((folder, len(agg["setups"]), npos, len(agg["per_session"])))

    for folder, ns, npos, nsess in made:
        print(f"{folder.relative_to(ROOT)}  ({nsess} sessions, {ns} setups, {npos} positions)")


if __name__ == "__main__":
    main()
