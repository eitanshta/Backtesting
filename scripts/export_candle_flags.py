"""Per-candle flag export: replay the shared SweepStateMachine over a 1m bar file and
write one row per candle with everything the strategy "sees" on it, ET-stamped, so
the trader can line the logic up against his own charting platform.

Columns:
  dt_et o h l c
  is_swing_high / is_swing_low   strict fractal (1 candle each side); confirmed by the NEXT candle,
                                 so filled in retrospectively
  sweep                          "short" if this candle closed above the previous high, "long" if
                                 below the previous low, else ""  (a sweep is a CANDIDATE setup)
  is_setup                       the sweep was installed as the active setup (passed every gate)
  setup_filtered / filter_why    the sweep failed a gate (which one)
  swing_count_10m                swing highs/lows in the last 10 min the candle closed beyond
  active_side / active_price_target   the live setup or pending entry after this candle
  state                          SETUP (waiting for the trigger) / PENDING (resting entry) / ""
  is_trigger                     this candle CLOSED through the target -> entry armed
  pending_stop / pending_tp / pending_r   the resting order's bracket (provisional until the fill)
  is_entry_touch                 this candle touched the target (fills the resting entry)
  fvg_formed                     this candle is candle 3 of a new fair value gap
  active_fvg_lo / hi / kind / formed_at / attempts   the live (unbroken) gap after this candle
  fvg_broken_by_this + broken_fvg_lo / hi / attempts  this candle CLOSED through the gap that was
                                 active before it (how many attempts it had survived)
  in_fvg                         this candle's CLOSE is inside the active (unbroken) gap
  fvg_attempt                    this candle's wick reached into the gap without closing through
  ema                            EMA of closes when trend_ema_len > 0
  liq_price_above / below        the HTF liquidity prices standing before this candle (liq_sweep_tf_min > 0)
  liq_sweep_high / low           this candle swept the level (wick reached it, close stayed inside)
  reset                          session gap / out-of-window: state cleared

Usage:
  python scripts/export_candle_flags.py --bars data/NQ_1m_march.csv --config config/trader_basics.yaml \
      --out reports/candle_flags/NQ_1m_march_flags.csv [--start "2026-03-01 18:00" --end "2026-03-02 09:30"]
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.backtest_hybrid import window_pred  # noqa: E402
from scripts.signal_scanner import load_bars  # noqa: E402
from src.state_machine import SweepStateMachine, sweep_of  # noqa: E402

SWING_WINDOW = 10


def build_machine(cfg):
    st = cfg["strategy"]
    return SweepStateMachine(
        tick=st["tick"], min_successive=st.get("min_successive_sweeps", 1),
        min_r_pts=st.get("min_r_pts", 0.0), max_r_pts=st.get("max_r_pts", 0.0),
        stop_mode=st.get("stop_mode", "extreme"), wick_stop_ticks=st.get("wick_stop_ticks", 1),
        swing_stop_ticks=st.get("swing_stop_ticks", 1),
        same_side_replace=st.get("same_side_replace", False),
        swing_count_window_min=st.get("swing_count_window_min", 0),
        swing_count_min=st.get("swing_count_min", 0),
        fvg_filter=st.get("fvg_filter", False), fvg_max_eaten=st.get("fvg_max_eaten", 0.0),
        fvg_min_size_pts=st.get("fvg_min_size_pts", 0.0),
        fvg_reject_wick_break=st.get("fvg_reject_wick_break", False),
        fvg_min_attempts=st.get("fvg_min_attempts", 0), fvg_max_attempts=st.get("fvg_max_attempts", 0),
        trend_ema_len=st.get("trend_ema_len", 0), setup_gate_mode=st.get("setup_gate_mode", "and"),
        trend_short_rule=st.get("trend_short_rule", "with"), trend_long_rule=st.get("trend_long_rule", "with"),
        trend_ma_type=st.get("trend_ma_type", "ema"),
        trend_ma_tf_min=st.get("trend_ma_tf_min", 1),
        trend2_len=st.get("trend2_len", 0),
        trend2_ma_type=st.get("trend2_ma_type", "sma"),
        trend2_tf_min=st.get("trend2_tf_min", 1),
        trend2_short_rule=st.get("trend2_short_rule", "any"),
        trend2_long_rule=st.get("trend2_long_rule", "any"),
        liq_sweep_tf_min=st.get("liq_sweep_tf_min", 0), liq_sweep_filter=st.get("liq_sweep_filter", False),
        liq_sweep_lookback=st.get("liq_sweep_lookback", 0),
        sweep_mode=st.get("sweep_mode", "close"),          # v0.27.0
        entry_mode=st.get("entry_mode", "break_retest"),   # v0.28.0
        setup_wick_rule=st.get("setup_wick_rule", "off"),  # v0.31.0
        fvg_mode=st.get("fvg_mode", "close_in"),           # v0.29.0
        fvg_side_mode=st.get("fvg_side_mode", "any"),      # v0.30.0
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True)
    ap.add_argument("--config", default="config/trader_basics.yaml")
    ap.add_argument("--start", default=None)
    ap.add_argument("--end", default=None)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text())
    in_session = window_pred(cfg)
    bars = load_bars(a.bars)
    start = datetime.fromisoformat(a.start) if a.start else None
    end = datetime.fromisoformat(a.end) if a.end else None
    sm = build_machine(cfg)
    rows = []
    for i, b in enumerate(bars):
        prev_gap = dict(sm.last_fvg) if sm.last_fvg else None
        sweep = sweep_of(bars[i - 1], b) if i > 0 else None
        evs = sm.on_bar(b, in_session=in_session(b.dt))
        if start and b.dt < start:
            continue
        if end and b.dt >= end:
            break
        kinds = [e["type"] for e in evs]
        filt = next((e for e in evs if e["type"] == "setup_filtered"), None)
        g = sm.last_fvg
        row = {
            "dt_et": b.dt.strftime("%Y-%m-%d %H:%M"), "o": b.o, "h": b.h, "l": b.l, "c": b.c,
            "is_swing_high": "", "is_swing_low": "",
            "sweep": sweep or "",
            "is_setup": int("setup" in kinds),
            "setup_filtered": int(filt is not None),
            "filter_why": (filt.get("why") or ("swing_count<%s" % filt.get("need"))) if filt else "",
            "swing_count_10m": len(sm.swing_pivots(b, sweep, SWING_WINDOW)) if sweep else "",
            "state": sm.state[0] if sm.state else "",
            "active_side": sm.state[1]["side"] if sm.state else "",
            "active_price_target": sm.state[1]["line"] if sm.state else "",
            "is_trigger": int("armed" in kinds),
            "pending_stop": sm.state[1].get("stop", "") if sm.state and sm.state[0] == "PENDING" else "",
            "pending_tp": sm.state[1].get("tp", "") if sm.state and sm.state[0] == "PENDING" else "",
            "pending_r": sm.state[1].get("r", "") if sm.state and sm.state[0] == "PENDING" else "",
            "is_entry_touch": int("touch" in kinds),
            "fvg_formed": int(g is not None and g["dt"] == b.dt),
            "active_fvg_lo": g["lo"] if g and not g["broken"] else "",
            "active_fvg_hi": g["hi"] if g and not g["broken"] else "",
            "active_fvg_kind": g["kind"] if g and not g["broken"] else "",
            "active_fvg_formed_at": g["dt"].strftime("%H:%M") if g and not g["broken"] else "",
            "active_fvg_attempts": g["attempts"] if g and not g["broken"] else "",
            # the gap that was active BEFORE this candle got closed through by it
            # (also true when the same candle formed a replacement gap)
            "fvg_broken_by_this": int(prev_gap is not None and not prev_gap["broken"] and (
                (prev_gap["kind"] == "down" and b.c > prev_gap["hi"]) or
                (prev_gap["kind"] == "up" and b.c < prev_gap["lo"]))),
            "broken_fvg_lo": "", "broken_fvg_hi": "", "broken_fvg_attempts": "",
            "in_fvg": int(prev_gap is not None and not prev_gap["broken"] and prev_gap["lo"] <= b.c <= prev_gap["hi"]),
            "fvg_attempt": int(prev_gap is not None and not prev_gap["broken"] and g is prev_gap and False),
            "ema": round(sm.ema, 2) if sm.ema is not None else "",
            "liq_price_above": (sm.liq.hist.get(b.dt) or (None,))[0] if sm.liq else "",
            "liq_price_below": (sm.liq.hist.get(b.dt) or (None, None))[1] if sm.liq else "",
            "liq_sweep_high": int((sm.liq.hist.get(b.dt) or (0, 0, False))[2]) if sm.liq else "",
            "liq_sweep_low": int((sm.liq.hist.get(b.dt) or (0, 0, 0, False))[3]) if sm.liq else "",
            "reset": int("reset" in kinds),
        }
        if row["fvg_broken_by_this"]:
            row["broken_fvg_lo"], row["broken_fvg_hi"] = prev_gap["lo"], prev_gap["hi"]
            row["broken_fvg_attempts"] = prev_gap["attempts"]
        # attempt = the active gap's counter went up on this candle
        if prev_gap is not None and g is not None and g["dt"] == prev_gap["dt"]:
            row["fvg_attempt"] = int(g["attempts"] > prev_gap["attempts"])
        rows.append((i, row))
    # swings are confirmed by the next candle: fill retrospectively
    for k, (i, row) in enumerate(rows):
        if 0 < i < len(bars) - 1:
            row["is_swing_high"] = int(bars[i].h > bars[i - 1].h and bars[i].h > bars[i + 1].h)
            row["is_swing_low"] = int(bars[i].l < bars[i - 1].l and bars[i].l < bars[i + 1].l)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0][1].keys()))
        w.writeheader(); w.writerows(r for _, r in rows)
    n_setup = sum(r["is_setup"] for _, r in rows); n_gap = sum(r["fvg_formed"] for _, r in rows)
    print(f"wrote {a.out}  ({len(rows)} candles, {n_setup} setups, {n_gap} gaps formed)")


if __name__ == "__main__":
    main()
