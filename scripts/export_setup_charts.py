"""Export annotated 1-minute charts of individual setups for review with the trader.

Each PNG shows, connected to the candle that produced it: the setup candle and its
target line, the swing highs/lows the swing-count gate counts (10-minute window),
the last fair value gap (zone + its three candles), the trigger candle, the entry
fill, the swing that anchors the stop, the stop / target levels with the risk
band, and the exit. All timestamps are exchange-local ET (the bar files' clock),
so a candle can be found on any charting platform.

Usage:
  python scripts/export_setup_charts.py --bars data/NQ_1m_12mo.csv \
      --trades reports/hybrid_mar2026__trader_basics/trades.csv \
      --outcome loss --n 5 --out reports/setup_charts/mar2026_losses
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import yaml  # noqa: E402

from scripts.export_candle_flags import build_machine  # noqa: E402
from scripts.signal_scanner import load_bars  # noqa: E402

WARMUP = 3000               # bars fed to the machine before the setup (FVG / pivots / 1h SMA20 needs 1,200)
MA_COLORS = {"trend": "#e65100", "trend2": "#1a237e"}     # orange = main average, navy = second


def parse_dt(v):
    s = str(v)
    s = s.split("+")[0] if "+" in s[10:] else s
    return pd.Timestamp(s).to_pydatetime().replace(tzinfo=None)


def pick_trades(rows, outcome, n, sides):
    """Losers (or winners) spread across the month, alternating sides when possible.
    outcome "all" keeps every row in file order — used when exporting a whole set."""
    cand = [r for r in rows
            if (outcome == "all" or r["outcome"] == outcome) and (not sides or r["side"] in sides)]
    if len(cand) <= n:
        return cand
    step = len(cand) / n
    return [cand[int(i * step)] for i in range(n)]


def replay_context(bars, setup_idx, end_idx, side, cfg):
    """Run the SAME machine the strategy uses (built from the config) over the bars
    before the setup candle and on through the trade, collecting: the FVG the setup
    candle is judged against, the swing-count pivots (if that gate is configured),
    and both moving averages per bar for drawing."""
    sm = build_machine(cfg)
    start = max(0, setup_idx - WARMUP)
    ma1, ma2 = {}, {}
    for i in range(start, setup_idx):
        sm.on_bar(bars[i], in_session=True)
        ma1[i], ma2[i] = sm.ema, sm.ema2
    setup = bars[setup_idx]
    fvg = sm._fvg_features(setup, side)         # judged against the gaps that predate it
    gap = None if sm.last_fvg is None or sm.last_fvg["broken"] else dict(sm.last_fvg)
    sm.on_bar(setup, in_session=True)
    ma1[setup_idx], ma2[setup_idx] = sm.ema, sm.ema2
    win = sm.swing_count_window_min
    pivots = sm.swing_pivots(setup, side, win) if win > 0 else []
    for i in range(setup_idx + 1, min(end_idx + 1, len(bars))):
        sm.on_bar(bars[i], in_session=True)
        ma1[i], ma2[i] = sm.ema, sm.ema2
    labels = {"trend": f"SMA{sm._trend.length} on {_tf_name(sm._trend.tf_min)}" if sm._trend.on else None,
              "trend2": f"SMA{sm._trend2.length} on {_tf_name(sm._trend2.tf_min)}" if sm._trend2.on else None}
    return fvg, gap, pivots, win, {"trend": ma1, "trend2": ma2}, labels


def _tf_name(tf):
    return "1m" if tf <= 1 else ("daily" if tf >= 1440 else (f"{tf // 60}h" if tf % 60 == 0 else f"{tf}m"))


def idx_of(bars, dt, hint):
    return next((k for k in range(hint, -1, -1) if bars[k].dt == dt), hint)


def _spread(levels, min_gap):
    """Push right-margin label y-positions apart so they never overlap (levels: list of [y, ...])."""
    levels.sort(key=lambda L: L[0])
    for i in range(1, len(levels)):
        if levels[i][0] - levels[i - 1][0] < min_gap:
            levels[i][0] = levels[i - 1][0] + min_gap
    return levels


TAG_COLORS = {"SETUP": "#0d47a1", "FVG1": "#6a1b9a", "FVG2": "#6a1b9a", "FVG3": "#6a1b9a",
              "TRIG": "#00695c", "ENTRY": "#0d47a1", "EXIT": "#b71c1c", "SL-SWING": "#d50000",
              "H-SWING": "#8d6e00", "L-SWING": "#8d6e00"}


def _buf_txt(stcfg, side):
    """How far beyond the swing the stop sits, read from the config (0 = on the wick)."""
    pts = stcfg.get("swing_stop_ticks", 1) * stcfg.get("tick", 0.25)
    if pts == 0:
        return ""                      # the stop sits ON the swing wick
    return f" {'+' if side == 'short' else '-'}{pts:g}pt"


def draw(bars, i0, i1, tr, setup_idx, break_idx, fill_idx, exit_idx, stop_idx, fvg, gap, pivots, win,
         mas, ma_labels, out_png, cfg=None):
    """RULES: (1) one short tag ABOVE each key candle, nothing else in the plot area; (2) every price
    is a horizontal line labelled in the RIGHT margin, labels spaced apart; (3) no arrows; (4) the
    trade's phases are background shading; (5) key candles are outlined; pre-context is dimmed."""
    seg = bars[i0:i1]
    xs = list(range(i0, i1))
    side = tr["side"]
    entry, stop, tp = float(tr["entry"]), float(tr["stop"]), float(tr["tp"])
    ex_px = float(tr["exit_px"]); r = float(tr["r"])
    t = lambda i: bars[i].dt.strftime("%H:%M")
    g3 = next((k for k in range(setup_idx, -1, -1) if bars[k].dt == gap["dt"]), None) if gap else None
    first_key = min([k for k in (g3 - 2 if g3 is not None else setup_idx, setup_idx, stop_idx or setup_idx)])

    fig, ax = plt.subplots(figsize=(0.32 * (i1 - i0) + 7, 11), dpi=110)   # fixed width per candle

    # --- phases (background)
    ax.axvspan(setup_idx + 0.5, break_idx + 0.5, color="#bbdefb", alpha=0.25, zorder=0)   # setup live
    ax.axvspan(break_idx + 0.5, fill_idx - 0.5, color="#b2dfdb", alpha=0.30, zorder=0)    # order resting
    band_ok, band_bad = ("#66bb6a", "#ef5350")
    ax.add_patch(Rectangle((fill_idx - 0.5, min(entry, stop)), exit_idx - fill_idx + 1, abs(stop - entry),
                           facecolor=band_bad, alpha=0.10, zorder=0))
    ax.add_patch(Rectangle((fill_idx - 0.5, min(entry, tp)), exit_idx - fill_idx + 1, abs(tp - entry),
                           facecolor=band_ok, alpha=0.10, zorder=0))
    # --- FVG zone from its first candle to the exit
    if g3 is not None:
        ax.add_patch(Rectangle((g3 - 2 - 0.5, gap["lo"]), exit_idx - (g3 - 2) + 1, gap["hi"] - gap["lo"],
                               facecolor="#7e57c2", alpha=0.22, edgecolor="#5e35b1", linewidth=1.0, zorder=1))
    # --- moving averages
    for key, col in MA_COLORS.items():
        pts = [(x, mas[key].get(x)) for x in xs if mas[key].get(x) is not None]
        if pts and ma_labels.get(key):
            ax.plot([q[0] for q in pts], [q[1] for q in pts], color=col, linewidth=1.6, alpha=0.9, zorder=2,
                    label=ma_labels[key])
    # --- candles (dimmed before the first key candle)
    up_c, dn_c = "#2e7d32", "#c62828"
    for x, b in zip(xs, seg):
        col = up_c if b.c >= b.o else dn_c
        a = 0.35 if x < first_key else 1.0
        ax.plot([x, x], [b.l, b.h], color=col, linewidth=1, alpha=a, zorder=3)
        lo_b, hi_b = min(b.o, b.c), max(b.o, b.c)
        ax.add_patch(Rectangle((x - 0.35, lo_b), 0.7, max(hi_b - lo_b, 0.01), facecolor=col, edgecolor=col,
                               alpha=a, zorder=3))
    # --- outlines for the key candles
    def outline(k, color, lw=2.0):
        if k is not None and i0 <= k < i1:
            b = bars[k]
            ax.add_patch(Rectangle((k - 0.5, b.l), 1.0, b.h - b.l, fill=False, edgecolor=color, linewidth=lw, zorder=4))
    outline(setup_idx, "#0d47a1")
    outline(stop_idx, "#d50000")
    if g3 is not None:
        for k in (g3 - 2, g3 - 1, g3):
            outline(k, "#6a1b9a", 1.2)
    # --- level lines
    ax.hlines(entry, setup_idx - 0.5, exit_idx + 0.5, colors="#0d47a1", linestyles="--", linewidth=1.3, zorder=2)
    ax.hlines(stop, fill_idx - 0.5, exit_idx + 0.5, colors="#d50000", linewidth=1.6, zorder=2)
    ax.hlines(tp, fill_idx - 0.5, exit_idx + 0.5, colors="#2e7d32", linewidth=1.6, zorder=2)
    # --- markers at fill and exit (no text)
    ax.plot(fill_idx, entry, marker="o", color="white", markeredgecolor="#0d47a1", markersize=9, zorder=6)
    ax.plot(exit_idx, ex_px, marker="X", color="#d50000" if tr["outcome"] == "loss" else "#2e7d32",
            markersize=11, markeredgecolor="black", zorder=6)
    if stop_idx is not None and i0 <= stop_idx < i1:
        y = bars[stop_idx].h if side == "short" else bars[stop_idx].l
        ax.plot(stop_idx, y, marker="*", color="#d50000", markersize=13, markeredgecolor="black", zorder=6)
    for pv in pivots:
        k = next((j for j in range(setup_idx - 1, -1, -1) if bars[j].dt == pv.dt), None)
        if k is not None and i0 <= k < i1:
            y = pv.h if side == "short" else pv.l
            ax.plot(k, y, marker="v" if side == "short" else "^", color="#f9a825", markersize=9,
                    markeredgecolor="black", zorder=5)

    # --- y-range (candles + levels + on-screen averages), then tags and margin labels
    lo = min(min(b.l for b in seg), stop, tp); hi = max(max(b.h for b in seg), stop, tp)
    offscreen = []
    for key, col in MA_COLORS.items():
        v = mas[key].get(setup_idx)
        if v is not None and ma_labels.get(key):
            span = hi - lo
            if v < lo - span * 0.6 or v > hi + span * 0.6:
                offscreen.append((key, col, v, "below" if v < lo else "above"))
    vis = [mas[k].get(x) for k in MA_COLORS for x in xs
           if mas[k].get(x) is not None and not any(o[0] == k for o in offscreen)]
    if vis:
        lo, hi = min(lo, min(vis)), max(hi, max(vis))
    pad = (hi - lo) * 0.10
    ax.set_ylim(lo - pad, hi + pad * 2.2)          # head-room for the tags
    ax.set_xlim(i0 - 1, i1 + 14)                   # right margin for the level labels

    # --- RULE 1: one tag above each key candle
    tags = {}
    if g3 is not None:
        tags[g3 - 2], tags[g3 - 1], tags[g3] = ["FVG1"], ["FVG2"], ["FVG3"]
    for k, name in ((setup_idx, "SETUP"), (break_idx, "TRIG"), (fill_idx, "ENTRY"), (exit_idx, "EXIT")):
        tags.setdefault(k, []).append(name)
    if stop_idx is not None:
        tags.setdefault(stop_idx, []).append("SL-SWING")
    for pv in pivots:
        k = next((j for j in range(setup_idx - 1, -1, -1) if bars[j].dt == pv.dt), None)
        if k is not None:
            tags.setdefault(k, []).append("H-SWING" if side == "short" else "L-SWING")
    ymax = hi + pad * 2.1
    for k, names in tags.items():
        if i0 <= k < i1:
            label = " / ".join(dict.fromkeys(names))
            ax.text(k, bars[k].h + pad * 0.12, label, rotation=90, fontsize=7.5, ha="center", va="bottom",
                    color=TAG_COLORS.get(names[0], "#212121"), fontweight="bold", zorder=7, clip_on=False)

    # --- RULE 2: every price labelled once, in the right margin, spaced apart
    levels = [[entry, f"target / entry {entry:.2f}", "#0d47a1"],
              [stop, f"SL {stop:.2f}  (risk {r:.2f}pt)", "#b71c1c"],
              [tp, f"TP {tp:.2f}  (1R)", "#1b5e20"]]
    if g3 is not None:
        levels.append([(gap["lo"] + gap["hi"]) / 2, f"FVG {gap['lo']:.2f}–{gap['hi']:.2f}  ({gap['hi']-gap['lo']:.2f}pt, {t(g3)})", "#5e35b1"])
    for key, col in MA_COLORS.items():
        v = mas[key].get(exit_idx) or mas[key].get(setup_idx)
        if v is not None and ma_labels.get(key) and not any(o[0] == key for o in offscreen):
            levels.append([v, f"{ma_labels[key]} {v:.2f}", col])
    ylo_, yhi_ = ax.get_ylim()
    for L in _spread(levels, (yhi_ - ylo_) * 0.028):
        ax.text(i1 + 0.3, L[0], L[1], color=L[2], fontsize=8.5, va="center", ha="left", zorder=7)   # clear of the last candles
    for n, (key, col, v, where) in enumerate(offscreen):
        ax.text(0.99, 0.02 + 0.03 * n, f"{ma_labels[key]} = {v:.2f}  ({where} this chart; setup close is "
                f"{'above' if bars[setup_idx].c > v else 'below'} it)", transform=ax.transAxes, ha="right",
                va="bottom", fontsize=8.5, color=col, fontweight="bold")

    # --- facts panel (top-left) and legend (top-right)
    sb, bb = bars[setup_idx], bars[break_idx]
    prev = bars[setup_idx - 1]
    stcfg = (cfg or {}).get("strategy", {})
    sweep_mode = stcfg.get("sweep_mode", "close")
    if sweep_mode == "close":
        ref = f"prev high {prev.h:.2f}" if side == "short" else f"prev low {prev.l:.2f}"
        setup_txt = f"close {sb.c:.2f} {'>' if side=='short' else '<'} {ref}"
    else:
        # reject_* : the WICK takes the previous extreme, the CLOSE comes back
        lvl = {"reject_high": (prev.h, prev.l, "prev high", "prev low"),
               "reject_close": (prev.c, prev.c, "prev close", "prev close"),
               "reject_low": (prev.l, prev.h, "prev low", "prev high"),
               "reject_body": (sb.o, sb.o, "own open", "own open")}[sweep_mode]
        if side == "short":
            setup_txt = (f"high {sb.h:.2f} > prev high {prev.h:.2f}, "
                         f"close {sb.c:.2f} back below {lvl[2]} {lvl[0]:.2f}")
        else:
            setup_txt = (f"low {sb.l:.2f} < prev low {prev.l:.2f}, "
                         f"close {sb.c:.2f} back above {lvl[3]} {lvl[1]:.2f}")
    facts = [f"{side.upper()}  ·  NQ 1m  ·  {sb.dt:%a %Y-%m-%d} ET  ·  setup rule: {sweep_mode}",
             f"SETUP    {t(setup_idx)}  {setup_txt}",
             f"TRIG     {t(break_idx)}  close {bb.c:.2f} {'below' if side=='short' else 'above'} target {entry:.2f}",
             f"ENTRY    {t(fill_idx)}  @ {entry:.2f}",
             f"SL-SWING {t(stop_idx) if stop_idx is not None else '?'}  "
             f"{'high' if side=='short' else 'low'} {((bars[stop_idx].h if side=='short' else bars[stop_idx].l) if stop_idx is not None else float('nan')):.2f}"
             f"{_buf_txt(stcfg, side)} -> SL {stop:.2f}   TP {tp:.2f}   risk {r:.2f}pt",
             f"EXIT     {t(exit_idx)}  {tr['exit_kind']} @ {ex_px:.2f}   {float(tr['rr']):+.2f}R",
             ("FVG      none / broken" if gap is None else
              f"FVG      {gap['lo']:.2f}–{gap['hi']:.2f} ({gap['hi']-gap['lo']:.2f}pt, {gap['kind']} move, formed {t(g3)})  "
              + (f"setup close INSIDE, {fvg['fvg_eaten']:.0%} eaten" if fvg["fvg_in"] else "setup close NOT inside"))]
    for k in ("trend", "trend2"):
        v = mas[k].get(setup_idx)
        if ma_labels.get(k) and v is not None:
            facts.append(f"{ma_labels[k]:<14} {v:.2f} at setup  (close is {'above' if sb.c > v else 'below'})")
    if win > 0:
        facts.append(f"swing {'highs' if side=='short' else 'lows'} closed {'above' if side=='short' else 'below'} in last {win} min: {len(pivots)}")
    ax.text(0.01, 0.99, "\n".join(facts), transform=ax.transAxes, va="top", ha="left", fontsize=9,
            family="monospace", bbox=dict(boxstyle="round", facecolor="white", edgecolor="#9e9e9e", alpha=0.95), zorder=10)
    handles = [plt.Line2D([], [], color=MA_COLORS[k], lw=1.6, label=ma_labels[k]) for k in MA_COLORS if ma_labels.get(k)]
    handles += [plt.Rectangle((0, 0), 1, 1, fc="#bbdefb", alpha=0.6, label="setup live"),
                plt.Rectangle((0, 0), 1, 1, fc="#b2dfdb", alpha=0.7, label="entry order resting"),
                plt.Rectangle((0, 0), 1, 1, fc="#7e57c2", alpha=0.4, label="fair value gap"),
                plt.Line2D([], [], marker="*", color="#d50000", markeredgecolor="black", lw=0, markersize=11, label="swing that sets the SL"),
                plt.Line2D([], [], marker="o", color="white", markeredgecolor="#0d47a1", lw=0, markersize=8, label="entry fill"),
                plt.Line2D([], [], marker="X", color="black", lw=0, markersize=9, label="exit")]
    ax.legend(handles=handles, loc="upper right", fontsize=8.5, framealpha=0.95)

    ticks = [x for x in xs if bars[x].dt.minute % 5 == 0]
    ax.set_xticks(ticks); ax.set_xticklabels([bars[x].dt.strftime("%H:%M") for x in ticks], fontsize=8)
    ax.set_xlabel("time (ET, exchange-local)  — 1-minute candles, NQ front month")
    ax.set_ylabel("price"); ax.grid(alpha=0.2)
    ax.set_title(f"NQ 1m  ·  {side.upper()} setup {sb.dt:%Y-%m-%d %H:%M} ET  →  entry {t(fill_idx)}  →  "
                 f"{tr['exit_kind']} {t(exit_idx)}  ·  {tr['outcome'].upper()} {float(tr['rr']):+.2f}R  ·  risk {r:.2f}pt",
                 fontsize=12, fontweight="bold", loc="left")
    fig.tight_layout(); fig.savefig(out_png); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--trades", required=True)
    ap.add_argument("--outcome", default="loss", choices=["loss", "win", "all"])
    ap.add_argument("--subdir-by-outcome", action="store_true",
                    help="write each chart into win/ loss/ flatten/ under --out")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--sides", default="", help="comma list, e.g. short,long (default both)")
    ap.add_argument("--config", default="config/trader_basics.yaml",
                    help="the strategy config the trades came from (machine is rebuilt from it)")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    bars = load_bars(a.bars)
    cfg = yaml.safe_load(Path(a.config).read_text())
    idx = {b.dt: i for i, b in enumerate(bars)}
    rows = list(csv.DictReader(open(a.trades)))
    sides = [s for s in a.sides.split(",") if s]
    picked = pick_trades(rows, a.outcome, a.n, sides)
    a.out.mkdir(parents=True, exist_ok=True)
    index = []
    for tr in picked:
        setup_dt, break_dt = parse_dt(tr["setup_dt"]), parse_dt(tr["breakout_dt"])
        fill_dt, exit_dt = parse_dt(tr["fill_dt"]).replace(second=0, microsecond=0), parse_dt(tr["exit_dt"]).replace(second=0, microsecond=0)
        stop_dt = parse_dt(tr["stop_dt"]) if tr.get("stop_dt") else None
        try:
            si, bi, fi, ei = idx[setup_dt], idx[break_dt], idx[fill_dt], idx[exit_dt]
        except KeyError as e:
            print("skip (bar not found):", e); continue
        sti = idx.get(stop_dt) if stop_dt else None
        fvg, gap, pivots, win, mas, ma_labels = replay_context(bars, si, ei, tr["side"], cfg)
        i0 = min(si - 25, (sti or si) - 5, idx.get(gap["dt"], si) - 6 if gap else si)
        i0 = max(0, i0)
        i1 = min(len(bars), ei + 3)
        # a `chart_name` column in the trades CSV fixes the filename, so a caller can
        # number a set across several bar files instead of naming by timestamp
        stem = tr.get("chart_name") or f"{setup_dt:%Y-%m-%d_%H%M}_ET_{tr['side']}_{tr['outcome']}"
        sub = a.out / tr["outcome"] if a.subdir_by_outcome else a.out
        sub.mkdir(parents=True, exist_ok=True)
        name = f"{stem}.png"
        draw(bars, i0, i1, tr, si, bi, fi, ei, sti, fvg, gap, pivots, win, mas, ma_labels,
             sub / name, cfg)
        index.append({"chart": (f"{tr['outcome']}/{name}" if a.subdir_by_outcome else name), "side": tr["side"], "setup_ET": setup_dt, "trigger_ET": break_dt,
                      "entry_ET": tr["fill_dt"], "exit_ET": tr["exit_dt"], "entry": tr["entry"], "stop": tr["stop"],
                      "tp": tr["tp"], "risk_pts": tr["r"], "outcome": tr["outcome"], "rr": tr["rr"],
                      "swing_count": len(pivots) if win > 0 else "", "fvg_in": fvg["fvg_in"], "fvg_lo": fvg["fvg_lo"],
                      **{f"{ma_labels[k]}_at_setup": mas[k].get(si) for k in ("trend", "trend2") if ma_labels.get(k)},
                      "fvg_hi": fvg["fvg_hi"], "fvg_eaten": fvg["fvg_eaten"], "stop_swing_ET": stop_dt})
        print("wrote", name)
    with open(a.out / "index.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(index[0].keys())); w.writeheader(); w.writerows(index)
    (a.out / "README.md").write_text(
        "# Setup charts for review\n\n"
        "1-minute NQ candles, timestamps in ET (exchange-local). Layout rules: one short tag ABOVE each key candle; "
        "every price is a horizontal line labelled once in the right margin; no arrows; the trade's phases are "
        "background shading; key candles are outlined; candles before the first key candle are dimmed.\n\n"
        "**Tags above candles**\n"
        "- `FVG1 FVG2 FVG3` — the three candles that formed the fair value gap (purple zone, purple outlines)\n"
        "- `SETUP` — the setup candle under the configured rule (blue outline); dashed blue line = target / entry\n"
        "- `TRIG` — first close through the target; `ENTRY` — the touch that filled the resting order (white circle)\n"
        f"- `SL-SWING` — the candle whose swing high/low sets the stop (red outline, red star); "
        f"SL = that swing{_buf_txt(cfg.get('strategy', {}), 'short') or ' exactly, no buffer'}\n"
        "- `EXIT` — the exit candle (X)\n"
        "- `H-SWING` / `L-SWING` — swings counted by the swing-count gate, only when that gate is in the config\n\n"
        "**Background**: light blue = setup live (waiting for the trigger); light teal = entry order resting; "
        "red / green bands = risk / reward from entry to exit.\n\n"
        "**Lines**: orange = main moving average, navy = second one (names and values at the setup candle in the facts "
        "panel; when a line is far from the candles a note at the bottom right gives its value instead).\n\n"
        "`index.csv` lists the same facts per chart.\n")


if __name__ == "__main__":
    main()
