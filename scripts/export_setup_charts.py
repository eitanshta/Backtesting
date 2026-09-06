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
    """Losers (or winners) spread across the month, alternating sides when possible."""
    cand = [r for r in rows if r["outcome"] == outcome and (not sides or r["side"] in sides)]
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


def draw(bars, i0, i1, tr, setup_idx, break_idx, fill_idx, exit_idx, stop_idx, fvg, gap, pivots, win,
         mas, ma_labels, out_png):
    seg = bars[i0:i1]
    xs = list(range(i0, i1))
    fig, ax = plt.subplots(figsize=(22, 11), dpi=110)
    # --- moving averages first (behind the candles), each in its own colour, value at the setup
    for key, col in MA_COLORS.items():
        pts = [(x, mas[key].get(x)) for x in xs if mas[key].get(x) is not None]
        if pts and ma_labels.get(key):
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, linewidth=1.8, alpha=0.9, zorder=1,
                    label=ma_labels[key])
    offscreen = []          # averages far from the candles: say so instead of squashing the chart
    for key, col in MA_COLORS.items():
        v = mas[key].get(setup_idx)
        if v is not None and ma_labels.get(key):
            lo_c, hi_c = min(b.l for b in seg), max(b.h for b in seg)
            span = hi_c - lo_c
            if v < lo_c - span * 0.6 or v > hi_c + span * 0.6:
                offscreen.append((key, col, v, "below" if v < lo_c else "above"))
    up_c, dn_c = "#2e7d32", "#c62828"
    for x, b in zip(xs, seg):
        col = up_c if b.c >= b.o else dn_c
        ax.plot([x, x], [b.l, b.h], color=col, linewidth=1)
        body_lo, body_hi = min(b.o, b.c), max(b.o, b.c)
        ax.add_patch(Rectangle((x - 0.35, body_lo), 0.7, max(body_hi - body_lo, 0.01),
                               facecolor=col, edgecolor=col))
    side = tr["side"]
    entry, stop, tp = float(tr["entry"]), float(tr["stop"]), float(tr["tp"])
    t = lambda i: bars[i].dt.strftime("%H:%M")

    # --- the role of EVERY candle in the trade's life, written under it
    role = {}
    if gap is not None:
        g3 = next((k for k in range(setup_idx, -1, -1) if bars[k].dt == gap["dt"]), None)
        if g3 is not None:
            role[g3 - 2], role[g3 - 1], role[g3] = "FVG c1", "FVG c2", "FVG c3"
    for k in range(setup_idx + 1, break_idx):
        role[k] = "wait"                      # setup live, waiting for a close through the target
    for k in range(break_idx + 1, fill_idx):
        role[k] = "rest"                      # entry order resting, waiting for the touch
    for k in range(fill_idx + 1, exit_idx):
        role[k] = "open"                      # in the trade
    role[setup_idx] = "SETUP"; role[break_idx] = "TRIGGER"; role[fill_idx] = "ENTRY"; role[exit_idx] = "EXIT"
    if fill_idx == exit_idx:
        role[fill_idx] = "ENTRY+EXIT"
    if break_idx == fill_idx:
        role[fill_idx] = "TRIGGER+ENTRY" if fill_idx != exit_idx else "TRIG+ENT+EXIT"
    if stop_idx is not None:
        role[stop_idx] = (role.get(stop_idx, "") + " / stop swing").strip(" /")

    # --- FVG zone + its three candles
    if gap is not None:
        g3 = next((k for k in range(setup_idx, -1, -1) if bars[k].dt == gap["dt"]), None)
        if g3 is not None:
            g1 = g3 - 2
            ax.add_patch(Rectangle((g1 - 0.5, gap["lo"]), (setup_idx + 6) - g1 + 0.5, gap["hi"] - gap["lo"],
                                   facecolor="#7e57c2", alpha=0.18, edgecolor="#7e57c2", linewidth=1.2, linestyle="--"))
            if fvg["fvg_in"]:
                verdict = f"setup close INSIDE, {fvg['fvg_eaten']:.0%} of the gap eaten"
            else:
                where = "above" if bars[setup_idx].c > gap["hi"] else "below"
                verdict = f"setup close NOT inside ({where} the zone)"
            ax.text(g1 - 0.4, gap["lo"], f"last FVG {gap['lo']:.2f}–{gap['hi']:.2f} ({gap['hi']-gap['lo']:.2f}pt, formed {t(g3)})",
                    fontsize=8.5, color="#4527a0", va="top")

    # --- counted swing highs / lows (only when the swing-count gate is part of the config)
    for n, p in enumerate(reversed(pivots), 1):        # oldest first
        k = next(j for j in range(setup_idx - 1, -1, -1) if bars[j].dt == p.dt)
        y = p.h if side == "short" else p.l
        ax.plot(k, y, marker="v" if side == "short" else "^", color="#f9a825", markersize=11,
                markeredgecolor="black", zorder=5)
        ax.annotate(f"swing {'high' if side=='short' else 'low'} #{n}\n{t(k)}  {y:.2f}", (k, y),
                    xytext=(0, 18 if side == "short" else -30), textcoords="offset points",
                    ha="center", fontsize=8, color="#8d6e00")
    if win > 0:
        win_lo = setup_idx - win
        ax.axvspan(win_lo - 0.5, setup_idx - 0.5, color="#fff59d", alpha=0.25, zorder=0)
        ax.text(win_lo - 0.4, max(b.h for b in seg),
                f"{win}-min swing-count window: {len(pivots)} swing "
                f"{'highs' if side=='short' else 'lows'} closed {'above' if side=='short' else 'below'}",
                fontsize=8.5, color="#8d6e00", va="bottom")

    # --- setup candle + target line
    sb = bars[setup_idx]
    ax.add_patch(Rectangle((setup_idx - 0.5, sb.l), 1.0, sb.h - sb.l, fill=False, edgecolor="#1565c0", linewidth=2))
    prev = bars[setup_idx - 1]
    ref = f"prev high {prev.h:.2f}" if side == "short" else f"prev low {prev.l:.2f}"
    ax.annotate(f"SETUP {t(setup_idx)}\nclose {sb.c:.2f} {'>' if side=='short' else '<'} {ref}",
                (setup_idx, sb.h if side == "short" else sb.l),
                xytext=(-95, 55 if side == "short" else -65), textcoords="offset points", fontsize=9,
                color="#0d47a1", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#0d47a1"))
    ax.hlines(entry, setup_idx - 0.5, exit_idx + 0.5, colors="#1565c0", linestyles="--", linewidth=1.3)

    # --- trigger candle
    bb = bars[break_idx]
    ax.annotate(f"TRIGGER {t(break_idx)}\nclose {bb.c:.2f} {'below' if side=='short' else 'above'} target",
                (break_idx, bb.c), xytext=(0, -75 if side == "short" else 75), textcoords="offset points",
                ha="center", fontsize=9, color="#00695c", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#00695c"))

    # --- entry fill
    ax.plot(fill_idx, entry, marker="o", color="white", markeredgecolor="#0d47a1", markersize=10, zorder=6)
    ax.annotate(f"ENTRY {side.upper()} {t(fill_idx)} @ {entry:.2f}", (fill_idx, entry),
                xytext=(-120, -45 if side == "short" else 40), textcoords="offset points", fontsize=9,
                color="#0d47a1", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#0d47a1"))

    # --- stop swing, stop / tp levels, risk band
    if stop_idx is not None:
        sw = bars[stop_idx]
        y = sw.h if side == "short" else sw.l
        ax.plot(stop_idx, y, marker="*", color="#d50000", markersize=15, markeredgecolor="black", zorder=6)
        ax.annotate(f"STOP SWING {'high' if side=='short' else 'low'} {t(stop_idx)} = {y:.2f}\n"
                    f"first swing left of the entry candle; {'+' if side=='short' else '-'}3pt → SL {stop:.2f}",
                    (stop_idx, y), xytext=(-160, 70 if side == "short" else -80), textcoords="offset points",
                    fontsize=8.5,
                    color="#b71c1c", arrowprops=dict(arrowstyle="->", color="#b71c1c"))
    ax.hlines(stop, fill_idx - 0.5, exit_idx + 0.5, colors="#d50000", linewidth=1.6)
    ax.hlines(tp, fill_idx - 0.5, exit_idx + 0.5, colors="#2e7d32", linewidth=1.6)
    ax.add_patch(Rectangle((fill_idx - 0.5, min(entry, stop)), exit_idx - fill_idx + 1, abs(stop - entry),
                           facecolor="#ef5350", alpha=0.12, zorder=0))
    ax.add_patch(Rectangle((fill_idx - 0.5, min(entry, tp)), exit_idx - fill_idx + 1, abs(tp - entry),
                           facecolor="#66bb6a", alpha=0.12, zorder=0))
    r = float(tr["r"])
    ax.text(exit_idx + 0.8, stop, f"SL {stop:.2f}  (risk {r:.2f}pt)", color="#b71c1c", fontsize=8.5,
            va="bottom" if side == "short" else "top")
    ax.text(exit_idx + 0.8, tp, f"TP {tp:.2f}  (1R)", color="#1b5e20", fontsize=8.5,
            va="top" if side == "short" else "bottom")
    ax.text(exit_idx + 0.8, entry, f"target / entry {entry:.2f} (setup {'low' if side=='short' else 'high'})",
            color="#0d47a1", fontsize=8.5, va="center")

    # --- exit
    ex_px = float(tr["exit_px"])
    ax.plot(exit_idx, ex_px, marker="X", color="#d50000" if tr["outcome"] == "loss" else "#2e7d32",
            markersize=12, markeredgecolor="black", zorder=6)
    up = (tr["outcome"] == "win") == (side == "long")      # exit price sits above entry?
    ax.annotate(f"EXIT {tr['exit_kind']} {t(exit_idx)} @ {ex_px:.2f}  ({float(tr['rr']):+.2f}R)", (exit_idx, ex_px),
                xytext=(50, 60 if up else -70), textcoords="offset points", fontsize=9,
                fontweight="bold", color="#b71c1c" if tr["outcome"] == "loss" else "#1b5e20",
                arrowprops=dict(arrowstyle="->", color="black"))

    # --- facts panel
    facts = [f"{side.upper()}  ·  NQ 1m  ·  {sb.dt:%a %Y-%m-%d} (ET)",
             f"setup {t(setup_idx)}  close {sb.c:.2f}  {'>' if side=='short' else '<'}  {ref}",
             f"target / entry {entry:.2f}   trigger {t(break_idx)}   fill {t(fill_idx)}",
             f"stop {stop:.2f}  (swing {t(stop_idx) if stop_idx is not None else '?'} {'+' if side=='short' else '-'}3pt)   "
             f"TP {tp:.2f}   risk {r:.2f}pt",
             f"exit {t(exit_idx)} {tr['exit_kind']} @ {ex_px:.2f}   result {float(tr['rr']):+.2f}R",
             *([f"swing {'highs' if side=='short' else 'lows'} closed {'above' if side=='short' else 'below'} "
                f"in last {win} min: {len(pivots)}"] if win > 0 else []),
             *[f"{ma_labels[k]} at setup: {mas[k].get(setup_idx):.2f}  (close {sb.c:.2f} is "
               f"{'above' if sb.c > mas[k].get(setup_idx) else 'below'})"
               for k in ("trend", "trend2") if ma_labels.get(k) and mas[k].get(setup_idx) is not None],
             ("last FVG: none / broken" if gap is None else
              f"last FVG [{gap['lo']:.2f}–{gap['hi']:.2f}] {gap['hi']-gap['lo']:.2f}pt ({gap['kind']} move, {t(idx_of(bars, gap['dt'], setup_idx))}) — " +
              (f"setup close INSIDE, {fvg['fvg_eaten']:.0%} eaten" if fvg["fvg_in"] else
               f"setup close NOT inside ({'above' if sb.c > gap['hi'] else 'below'} the zone)"))]
    ax.text(0.01, 0.99, "\n".join(facts), transform=ax.transAxes, va="top", ha="left", fontsize=9,
            family="monospace", bbox=dict(boxstyle="round", facecolor="white", edgecolor="#9e9e9e", alpha=0.95), zorder=10)

    # --- axes / title
    ax.set_xlim(i0 - 1, i1 + 16)
    ax.legend(loc="upper right", fontsize=9)
    lo = min(min(b.l for b in seg), stop, tp) ; hi = max(max(b.h for b in seg), stop, tp)
    vis_ma = [mas[k].get(x) for k in MA_COLORS for x in xs
              if mas[k].get(x) is not None and not any(o[0] == k for o in offscreen)]
    if vis_ma:
        lo, hi = min(lo, min(vis_ma)), max(hi, max(vis_ma))
    pad = (hi - lo) * 0.12
    ax.set_ylim(lo - pad * 2.4, hi + pad)
    # the role of every candle, pinned to the bottom edge
    y_role = lo - pad * 0.25
    for k, rl in role.items():
        if i0 <= k < i1:
            ax.text(k, y_role, rl, rotation=90, fontsize=7, ha="center", va="top", color="#424242")
    for n, (key, col, v, where) in enumerate(offscreen):
        ax.text(0.99, 0.02 + 0.03 * n, f"{ma_labels[key]} = {v:.2f}  ({where} this chart; setup close is "
                f"{'above' if sb.c > v else 'below'} it)", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=8.5, color=col, fontweight="bold")
    ticks = [x for x in xs if bars[x].dt.minute % 5 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([bars[x].dt.strftime("%H:%M") for x in ticks], rotation=0, fontsize=8)
    ax.set_xlabel("time (ET, exchange-local)  — 1-minute candles, NQ front month")
    ax.set_ylabel("price")
    ax.grid(alpha=0.25)
    ax.set_title(f"NQ 1m  ·  {side.upper()} setup {sb.dt:%Y-%m-%d %H:%M} ET  →  entry {bars[fill_idx].dt:%H:%M}  "
                 f"→  {tr['exit_kind']} {bars[exit_idx].dt:%H:%M}  ·  {tr['outcome'].upper()} {float(tr['rr']):+.2f}R  ·  "
                 f"risk {r:.2f}pt", fontsize=12, fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--trades", required=True)
    ap.add_argument("--outcome", default="loss", choices=["loss", "win"])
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
        name = f"{setup_dt:%Y-%m-%d_%H%M}_ET_{tr['side']}_{tr['outcome']}.png"
        draw(bars, i0, i1, tr, si, bi, fi, ei, sti, fvg, gap, pivots, win, mas, ma_labels, a.out / name)
        index.append({"chart": name, "side": tr["side"], "setup_ET": setup_dt, "trigger_ET": break_dt,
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
        "1-minute NQ candles, timestamps in ET (exchange-local). Each chart marks:\n\n"
        "- **SETUP candle** (blue box): closed beyond the previous candle's high (short) / low (long). Dashed blue line = target / entry price (setup low for a short, high for a long).\n"
        "- **Yellow band** = the 10-minute swing-count window before the setup; **yellow triangles** = the swing highs (lows) inside it that the setup candle closed above (below), numbered oldest→newest.\n"
        "- **Purple zone** = the last fair value gap before the setup (gap between the wicks of candles 1 and 3, either direction); its three candles are labelled. The caption says whether the setup close landed inside it and how much of it was eaten.\n"
        "- **TRIGGER candle** (teal): first close through the target.\n"
        "- **ENTRY** (white circle): the touch of the target that filled the resting order.\n"
        "- **Red star** = the first swing high (low) to the left of the entry candle that anchors the stop; **red line** = SL (swing ± 3 points); **green line** = TP (1R). Shaded red / green = risk / reward bands.\n"
        "- **X** = exit.\n"
        "- **Orange line** = the main moving average, **navy line** = the second one (names, timeframes and their values at the setup candle are in the facts panel). The rule requires the setup close on the correct side of both.\n"
        "- **Small vertical labels under the candles** say what each candle was to the strategy: FVG c1/c2/c3, SETUP, wait (setup live), TRIGGER, rest (entry order resting), ENTRY, open (in the trade), EXIT, stop swing.\n\n"
        "`index.csv` lists the same facts per chart.\n")


if __name__ == "__main__":
    main()
