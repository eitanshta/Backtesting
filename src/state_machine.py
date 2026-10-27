"""The trader-confirmed sweep state machine — SHARED by backtest and live bot.

Single-track: state is None | ("SETUP", st) | ("PENDING", st).

Rules (trader-confirmed 2026-06-03):
  1. Sweep: candle CLOSES below previous candle's low -> LONG setup;
     closes above previous high -> SHORT setup (reversion, never the opposite).
     `sweep_mode` (v0.27.0) can swap this expansion-close definition for the ICT
     liquidity-sweep one - wick beyond the prior extreme, close rejected back -
     see sweep_of(). Default "close" = the original rule.
  2. Setup line = sweep candle's HIGH (long) / LOW (short).
  3. Breakout: only a candle CLOSE through the line.
  4. Entry: limit at the line, filled on a TOUCH (live: resting limit order).
  5. A newer sweep before entry REPLACES the setup / pending entry.

Stop placement (stop_mode):
  "extreme"  (default, backtest-validated): structural extreme over
             [setup..breakout] -/+ 1 tick. This is what the +211.0R replay
             anchor (tests/test_sim_engine.py) is pinned to — do NOT change.
  "swing"    (trader's real rule, 2026-06-24): the CLOSEST swing high (short)
             / swing low (long) -/+ 1 tick, where a swing = a candle whose
             high/low exceeds its single neighbour on EACH side. "Closest" =
             most recent, scanning back from the break bar to just before the
             setup candle. Falls back to "extreme" when no qualifying swing
             exists in that window. See _swing_stop().
  "wick"     (research B2): stop just beyond the SETUP (sweep) candle's OWN far
             wick -/+ wick_stop_ticks ticks — long: setup_wick (the setup
             candle's low) - k*tick; short: setup_wick (its high) + k*tick. A
             structural stop anchored at the originating sweep candle, NOT the
             running extreme over [setup..breakout]. Default OFF.
  "swing_entry" (trader's rule as re-confirmed in person 2026-09-02): the stop
             is decided at the ENTRY, not at the break. It sits swing_stop_ticks
             (trader: 3 points = 12 ticks on NQ) beyond the FIRST swing high
             (short) / swing low (long) to the LEFT of the entry candle, where a
             swing = a candle whose high/low exceeds its single neighbour on EACH
             side and which lies beyond the entry price. "First" = most recent
             in time. There is NO lookback limit (bounded only by the rolling
             bar buffer). The entry candle itself is never part of a pivot: at
             fill time it is still forming, so only pivots confirmed by the LAST
             COMPLETED bar before the entry count (centre <= entry-2). Until the
             touch, `armed` carries a PROVISIONAL stop/R/TP (same scan run at the
             break) so the R gates and the live order log have something to show;
             the touch event carries the FINAL numbers. If no qualifying swing
             exists the entry is declined (rejected, reason "no_swing") — there
             is no fallback, because the trader has no such rule.
TP at 1R; optional min-R floor and min-successive-sweeps requirements.

Swing-count setup gate (trader's indicator, 2026-09-02; default OFF):
  a SHORT setup candle qualifies only if it CLOSES above at least
  `swing_count_min` swing-high candles inside the `swing_count_window_min`
  minutes before it (LONG: closes below that many swing lows). Swing = strictly
  beyond its single neighbour on each side, fully confirmed before the setup
  candle. A sweep that fails the gate is NOT a setup: it is neither installed nor
  does it replace a live one (event "setup_filtered"). The count is stored on the
  setup (`swing_count`) and travels to the trade record for post-hoc analysis.

Per-bar evaluation order (matches engine spec §2): touch-fill -> breakout ->
new-sweep install/replace. The breakout bar is consumed (no same-bar re-setup).

`on_bar` returns a list of event dicts; the caller decides what to DO with
them (backtest: simulate fills; live: place/cancel real orders).
Event types:
  reset             - session gap / out-of-session; all state cleared
  touch             - PENDING line touched (backtest fill; live = broker fills)
  armed             - breakout confirmed -> PENDING created (line/stop/tp/r)
  rejected          - breakout happened but min-R floor rejected the trade
  setup             - new setup installed (replaces SETUP or PENDING alike)
  pending_replaced  - a pending entry was cancelled by a newer sweep
  setup_filtered    - a sweep failed the swing-count or FVG gate (not installed)

Fair-value-gap setup gate (trader's indicator, 2026-09-02; default OFF):
  FVG (trader's definition) = three consecutive candles whose 1st and 3rd wick
  ranges share no price; the zone between them is the gap, REGARDLESS of the
  direction it formed in (trader, 2026-09-02). Down move: c3.high < c1.low, zone
  [c3.high, c1.low], price below it; up move: c3.low > c1.high, zone
  [c1.high, c3.low], price above it. The machine tracks THE LAST gap (either
  kind) and marks it broken once a later candle CLOSES through to the far side
  (down-gap: close > top; up-gap: close < bottom). A setup of EITHER side
  qualifies when it CLOSES inside the last unbroken gap. Recorded on every
  setup/trade: fvg_in, fvg_kind ("down"/"up" = how the gap formed, so the
  directional split can be tested later without a rerun), fvg_size (pts),
  fvg_eaten (fraction of the zone the setup close has consumed in the setup's
  own direction: 0 = just entered, 1 = at the far edge), fvg_wick_broke (the
  setup wick poked past the far edge in its direction), fvg_age_min.
  fvg_attempts (trader, 2026-09-02) = how many candles BEFORE the setup candle
  "tried to break" the active gap: their wick reached into the zone (down-gap:
  high >= bottom; up-gap: low <= top) without CLOSING through the far side. Each
  candle counts once; the setup candle itself is not counted for its own setup.
  Gates: fvg_filter (require fvg_in), fvg_max_eaten (0=off), fvg_min_size_pts
  (0=off), fvg_reject_wick_break, fvg_min_attempts (0=off), fvg_max_attempts
  (0=off; -1 = allow only ZERO prior attempts). A failing sweep is not a setup
  (setup_filtered).

setup_gate_mode ("and" default | "or"): how the swing-count gate and the FVG gate
  combine when BOTH are switched on. "and" = a sweep must pass both; "or" (trader,
  2026-09-02: "either 3 swing highs or a close inside the FVG") = it is a setup if
  it passes EITHER. The trend gate is independent of this and always applies.

Liquidity-sweep gate (trader's indicator, 2026-09-02; default OFF): liq_sweep_tf_min>0
  runs a LiquiditySweeps tracker (src/liquidity.py) on that timeframe. A SHORT
  sweep qualifies only if it IS a liquidity sweep of the level above (its high
  reached the liquidity price, its close stayed below) or one happened within the
  previous liq_sweep_lookback 1m candles; LONG mirrors with the level below.
  Recorded on every setup: liq_swept, liq_level, liq_sweep_age (bars).
  Gate: liq_sweep_filter.

Trend gate (trader's request, 2026-09-02/05; default OFF): trend_ema_len>0 keeps an
  EMA of closes over that many 1m bars and records the signed distance close-EMA
  (pts) as `ema_dist`. Per side, trend_short_rule / trend_long_rule say where the
  setup candle's close must sit relative to the EMA for the sweep to be a setup:
    "any"    no condition
    "above"  close must be above the EMA
    "below"  close must be below the EMA
    "with"   with the trend  (short -> "below", long -> "above")   [default]
    "against" against it     (short -> "above", long -> "below")
  A SECOND, independent average (trend2_len / trend2_ma_type / trend2_tf_min /
  trend2_short_rule / trend2_long_rule, same semantics, default OFF) lets two
  filters stack — e.g. the 20-DAY SMA as the main filter and the 20 x 1m SMA as a
  second gate (trader, 2026-09-05). Its distance is recorded as `ema2_dist`.
  Defaults reproduce the original with-trend gate. trend_ma_type "ema" (default) or
  "sma" (simple mean of the last trend_ema_len closes) selects the average.
  trend_ma_tf_min (default 1) is the candle size the average is built on: 1 = the
  1m closes themselves; N = closes of completed N-minute candles; 1440 = DAILY
  closes, one trading day = 18:00 ET -> 17:00 ET next day (CME Globex), so the
  20-day SMA is the classic level a trader sees on a daily chart. Only COMPLETED
  candles feed the average, so on higher timeframes it is a fixed line until the
  next candle closes. Until `trend_ma_len` candles exist the gate stands down.
"""
from __future__ import annotations

import random
from collections import Counter, deque


def _hm(hhmm) -> int:
    h, m = str(hhmm).split(":")
    return int(h) * 60 + int(m)

from datetime import timedelta

from src.liquidity import LiquiditySweeps
from src.shadow_ledger import ShadowLedger

SESSION_GAP_MIN = 90


SWEEP_MODES = ("close", "reject_high", "reject_close", "reject_low", "reject_body")
ENTRY_MODES = ("break_retest", "sweep_close", "sweep_mid", "trigger_close", "fvg_edge", "trigger_mid")


def sweep_of(prev, cur, mode: str = "close"):
    """Which side (if any) the candle `cur` sets up, given the previous candle.

    mode "close" (DEFAULT, the original rule the +211R anchor is pinned to):
        the candle CLOSES beyond the previous candle's extreme -
        close < prev.low -> LONG setup, close > prev.high -> SHORT setup.
        Note this is an EXPANSION close; the reversion only comes later, when a
        candle closes back through the setup candle's opposite extreme (the line).

    The "reject_*" modes (trader, 2026-09-11) are the classic ICT liquidity
    SWEEP instead: the candle must take the previous candle's extreme with its
    WICK and close back on the near side of a reference level - i.e. a failed
    breakout, reversion inside the setup candle itself. For a SHORT the wick
    must exceed prev.high (raid on the buy-side liquidity above it) and the
    close must come back below:
        "reject_high"  close < prev.high  (back inside the prior range)
        "reject_close" close < prev.close (back below the prior body close)
        "reject_low"   close < prev.low   (a full bearish engulf of prev)
        "reject_body"  close < own open   (the sweep candle itself is bearish)
    LONG mirrors each rule. An outside bar can satisfy both sides at once; the
    LARGER excursion beyond the prior extreme wins (an exact tie = no setup).
    """
    if mode == "close":
        if cur.c < prev.l:
            return "long"
        if cur.c > prev.h:
            return "short"
        return None
    took_high = cur.h > prev.h
    took_low = cur.l < prev.l
    if mode == "reject_high":
        short_ok, long_ok = cur.c < prev.h, cur.c > prev.l
    elif mode == "reject_close":
        short_ok, long_ok = cur.c < prev.c, cur.c > prev.c
    elif mode == "reject_low":
        short_ok, long_ok = cur.c < prev.l, cur.c > prev.h
    elif mode == "reject_body":
        short_ok, long_ok = cur.c < cur.o, cur.c > cur.o
    else:
        raise ValueError(f"unknown sweep_mode {mode!r}")
    short_ok, long_ok = short_ok and took_high, long_ok and took_low
    if short_ok and long_ok:                    # outside bar: the bigger raid wins
        up, dn = cur.h - prev.h, prev.l - cur.l
        if up == dn:
            return None
        return "short" if up > dn else "long"
    if short_ok:
        return "short"
    if long_ok:
        return "long"
    return None


# Human-readable rejection reasons — ONE definition so every logger says the same
# thing. Both paper_bot and paper_sim hardcoded "< floor" (fixed v0.14.1), which
# reported an ABOVE-cap rejection as a below-floor one: exactly backwards. Observed
# live 2026-08-17 02:05 — "long R=17.50 < floor" against a floor of 8.0, when the
# real cause was max_r_vol_mult 2.0 x vol24 7.44 = 14.88, i.e. the setup was too
# WIDE, not too tight.
REJECT_REASONS = {
    "below_floor":   "below the min_r_pts floor",
    "above_cap":     "above the max_r_pts cap",
    "above_vol_cap": "above max_r_vol_mult x vol24 — too WIDE for current vol",
    "filter":        "blocked by an entry filter",
    "overext":       "overextended (overext_filter)",
    "no_swing":      "no confirmed swing beyond the entry to anchor the stop (swing_entry)",
}


# T47.VP10 (v0.50.0): the target-at-a-volume-node record carried on setups / trades and written as
# the last trades.csv columns by backtest_sim AND paper_sim (RULE 2); empty unless vp_tp_mode is on.
VP_COLS = ("vp_tp_src", "vp_tp_px", "vp_tp_r", "vp_cand_r", "vp_n_cand")
# T47.VP13 (v0.51.0): the balance-fade record (strategy_mode vp_balance); empty otherwise.
# T47.VP11 (v0.52.0): the node-stop record (vp_stop_mode); empty otherwise.
VPS_COLS = ("vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio")
VPB_COLS = ("vpb_shape_pos", "vpb_vah", "vpb_val", "vpb_rng_hi", "vpb_rng_lo", "vpb_n_bars", "vpb_orders_night",
            "vpb_gap_fill", "vpb_gap_pts", "vpb_losses_day")


# T47.VP12-E (v0.53.0): the prior-level family record (strategy_mode vp_level); empty otherwise.
VPL_COLS = ("vpl_profile", "vpl_kind", "vpl_level", "vpl_va_width", "vpl_gap_fill", "vpl_gap_pts",
            "vpl_n_levels_day", "vpl_fill_idx_day")


# T47.VP-X1 (v0.54.0): the POC-reclaim early-exit record (PaperSimEngine vp_exit_mode); empty otherwise.
VPX_COLS = ("vpx_poc_fill", "vpx_poc_side", "vpx_reclaim_dt", "vpx_reclaim_px", "vpx_bars_to_reclaim", "vpx_fired")


def vp_vals(t, cols=VP_COLS + VPB_COLS + VPS_COLS + VPL_COLS + VPX_COLS) -> list:
    """The values of `cols` (VP_COLS / VPB_COLS / VPS_COLS) of a trade dict; ratios / distances in R and the shape
    position rounded to 4 dp. trades.csv (backtest_sim, paper_sim) writes all five groups."""
    return [round(t[k], 4) if k in ("vp_tp_r", "vp_cand_r", "vpb_shape_pos", "vp_r_ratio") and t.get(k) is not None
            else t.get(k) for k in cols]


def reject_msg(side, r, reason) -> str:
    """One line describing WHY a setup was declined, naming the actual rule."""
    try:
        rs = f"{float(r):.2f}"
    except (TypeError, ValueError):
        rs = str(r)
    why = REJECT_REASONS.get(reason, f"reason={reason!r}")
    return f"{side} R={rs} {why}"


class TrendAvg:
    """One moving average of closes for the trend gate: EMA or SMA over `length`
    candles of `tf_min` minutes (1 = the 1m closes themselves; N = completed
    N-minute candles aligned to the 18:00 ET session start; >= 1440 = completed
    trading DAYS, 18:00 -> 17:00 ET).
    `value` is None until `length` candles exist. length 0 = OFF."""

    def __init__(self, length: int, ma_type: str = "ema", tf_min: int = 1):
        assert ma_type in ("ema", "sma"), ma_type
        self.length, self.ma_type, self.tf_min = int(length), ma_type, int(tf_min)
        self.on = self.length > 0
        self.value = None
        self._win: deque = deque(maxlen=max(self.length, 1))
        self._tf_key = None
        self._tf_close = None

    def _completed_closes(self, bar):
        if self.tf_min <= 1:
            return [bar.c]
        # candles are aligned to the 18:00 ET session start, so a 4h / 12h candle
        # never straddles the daily break (30m / 60m are unaffected by this).
        t = bar.dt - timedelta(hours=18)
        if self.tf_min >= 1440:
            key = t.date()
        else:
            m = t.hour * 60 + t.minute
            key = (t.date(), m - m % self.tf_min)
        out = []
        if self._tf_key is not None and key != self._tf_key:
            out.append(self._tf_close)
        self._tf_key, self._tf_close = key, bar.c
        return out

    def update(self, bar) -> None:
        if not self.on:
            return
        for close in self._completed_closes(bar):
            if self.ma_type == "sma":
                self._win.append(close)
                self.value = sum(self._win) / len(self._win) if len(self._win) == self.length else None
            else:
                k = 2.0 / (self.length + 1)
                self.value = close if self.value is None else self.value + k * (close - self.value)


class SweepStateMachine:
    def __init__(self, *, tick: float = 0.25, min_successive: int = 1,
                 min_r_pts: float = 0.0, max_r_pts: float = 0.0,
                 max_r_vol_mult: float = 0.0, vol_fn=None,
                 extra_arm_filter=None, stop_mode: str = "extreme",
                 wick_stop_ticks: int = 1, swing_stop_ticks: int = 1,
                 swing_count_window_min: int = 0, swing_count_min: int = 0,
                 fvg_filter: bool = False, fvg_max_eaten: float = 0.0,
                 fvg_min_size_pts: float = 0.0, fvg_reject_wick_break: bool = False,
                 fvg_min_attempts: int = 0, fvg_max_attempts: int = 0,
                 fvg_mode: str = "close_in", fvg_side_mode: str = "any",
                 trend_ema_len: int = 0, setup_gate_mode: str = "and",
                 trend_short_rule: str = "with", trend_long_rule: str = "with",
                 trend_ma_type: str = "ema", trend_ma_tf_min: int = 1,
                 trend2_len: int = 0, trend2_ma_type: str = "sma", trend2_tf_min: int = 1,
                 trend2_short_rule: str = "any", trend2_long_rule: str = "any",
                 liq_sweep_tf_min: int = 0, liq_sweep_filter: bool = False,
                 liq_sweep_lookback: int = 0,
                 same_side_replace: bool = False, overext_filter: bool = False,
                 entry_embargo_bars: int = 0, embargo_mode: str = "wait",
                 sweep_mode: str = "close", entry_mode: str = "break_retest",
                 setup_wick_rule: str = "off",
                 line_mode: str = "setup_extreme",
                 fvg_inversion: str = "off", fvg_inversion_max_age_min: int = 240,
                 fvg_inversion_side: str = "directional", fvg_inversion_min_age_min: int = 0,
                 vp_tp_mode: str = "off", vp_tp_min_r: float = 0.7, vp_tp_max_r: float = 2.0,
                 vp_tp_cands: str = "all",
                 vp_bal_band: float = 0.30, vp_bal_min_bars: int = 120, vp_bal_stop_pts: float = 3.0,
                 vp_bal_target: str = "edge", vp_bal_orders: str = "refresh", vp_bal_shift_frac: float = 0.0,
                 vp_bal_stop_after_loss: int = 0,
                 vp_stop_mode: str = "off", vp_stop_cap_r: float = 2.0, vp_stop_pts: float = 3.0,
                 vp_stop_only: str = "any", vp_stop_floor: str = "reject", vp_stop_tp: str = "node",
                 vp_lvl_profiles: str = "prior_rth,prior_on", vp_lvl_stop_pts: float = 12.0,
                 vp_lvl_stop_mode: str = "fixed", vp_lvl_target: str = "1r", vp_lvl_add_poc: bool = False,
                 vp_lvl_shift_frac: float = 0.0, vp_lvl_first_only: bool = True, vp_lvl_ny_from: str = "10:00",
                 htf_c2_tf_min: int = 0, htf_c2_filter: bool = False,
                 htf_c2_windows=None, htf_c2_anchor_min: int = 0,
                 trig_body_min: float = 0.0, setup_wick_ratio_max: float = 0.0,
                 trig_late_skip_min: int = 0,
                 pdh_sweep_filter: bool = False, cancel_on_close_back: bool = False,
                 smt_es_filter: bool = False, smt_fn=None,
                 strategy_mode: str = "default",
                 tp_r_mult: float = 1.0, setup_wick_max_pts: float = 0.0,
                 min_r_vol_mult: float = 0.0, tp_vol_mult: float = 0.0,
                 setup_wick_max_vol_mult: float = 0.0, iccisd_ltf_min: int = 0,
                 sweep_ref: str = "prev_candle", smt_htf_filter: bool = False,
                 smt_htf_tf_min: int = 0,
                 side_mode: str = "both", setup_wick_windows=None,
                 key_level_filter: str = "off", vol_measure: str = "vol24",
                 iccisd_ltf_fvg: str = "ltf",
                 setup_flow_source: str = "off", setup_flow_gate: str = "off",
                 setup_flow_window_min: int = 0, setup_flow_min: int = 1,
                 max_hold_bars: int = 480, same_bar_tp: str = "defer",
                 skip_prob: float = 0.0, skip_seed: int = 0,
                 filter_action: str = "skip", ext_flags_file=None, ext_flags_labels=None):
        assert sweep_mode in SWEEP_MODES, sweep_mode
        # T37 (v0.47.0), all default OFF:
        #   filter_action  "skip" (default) | "phantom" — what the EXTERNAL-FLAG gate and the
        #                  max_r_vol_mult cap do with a setup they catch. "skip" = the existing
        #                  behaviour (the setup is dropped; a later setup may take the slot).
        #                  "phantom" = the setup lives on exactly as a real one — it replaces /
        #                  is replaced like any setup, triggers, fills, holds the one position
        #                  slot and exits on the normal rules — but its st carries
        #                  phantom=<why> so the engine books NO P&L for it (the engine records
        #                  it in a separate phantom list). With phantom the trade sequence
        #                  equals the unfiltered run, so the gain = -(net R of the flagged set).
        #   ext_flags_file  CSV start_et,end_et,side,label (src/ext_flags.py): a setup whose
        #                  SETUP-CANDLE time falls in a matching interval is caught (gate
        #                  "ext_flag"). ext_flags_labels: None = every row, or "a,b" / [..].
        assert filter_action in ("skip", "phantom"), filter_action
        self.filter_action = filter_action
        self.ext_flags = None
        if ext_flags_file:
            from src.ext_flags import load_ext_flags
            self.ext_flags = load_ext_flags(ext_flags_file, ext_flags_labels)
        # T36 (v0.46.0): the shadow setup ledger + setup-flow gates, all default OFF.
        #   setup_flow_source  "off" | "setups" (every sweep that passed every setup gate, i.e. the
        #                      engine's install candidates — before skip_prob and before this gate) |
        #                      "sweeps" (every sweep candle of either side, before any gate). Each
        #                      entry is resolved by the strategy's own rules without the one-position
        #                      constraint (src/shadow_ledger.py). Needs entry_mode break_retest and
        #                      stop_mode swing_entry (the only resolution rules built).
        #   setup_flow_gate    "off" | "opp_flow" (filter the setup when >= setup_flow_min entries of
        #                      the OTHER side set up in the last setup_flow_window_min minutes) |
        #                      "same_flow" (>= k entries of the SAME side in the window) |
        #                      "same_loss" (>= k same-side shadow LOSSES resolved in the window and no
        #                      same-side shadow win) | "opp_win" (>= k opposite-side shadow WINS resolved
        #                      in the window and no opposite-side loss).
        #   Features are read at the setup candle's close BEFORE the setup is added to the ledger,
        #   from resolutions dated no later than that close (see the ledger's causality note), and
        #   are recorded on every setup / trade as flow_n_same, flow_n_opp, flow_w_same, flow_l_same,
        #   flow_w_opp, flow_l_opp (None when the source is off).
        assert setup_flow_source in ("off", "setups", "sweeps"), setup_flow_source
        assert setup_flow_gate in ("off", "opp_flow", "same_flow", "same_loss", "opp_win"), setup_flow_gate
        assert setup_flow_gate == "off" or setup_flow_source != "off", "setup_flow_gate needs a setup_flow_source"
        assert setup_flow_gate == "off" or setup_flow_window_min > 0, "setup_flow_gate needs setup_flow_window_min"
        assert setup_flow_source == "off" or (entry_mode == "break_retest" and stop_mode == "swing_entry"
                                              and iccisd_ltf_min == 0 and strategy_mode == "default"), \
            "setup_flow_source resolves shadows only for break_retest + swing_entry on the default model"
        self.setup_flow_source = setup_flow_source
        self.setup_flow_gate = setup_flow_gate
        self.setup_flow_window_min = int(setup_flow_window_min)
        self.setup_flow_min = int(setup_flow_min)
        self.flow = None
        if setup_flow_source != "off":
            # vp=False: the ledger keeps its 1R resolution even when vp_tp_mode is on (T47.VP10)
            self.flow = ShadowLedger(stop_fn=lambda st, bars: self.entry_stop(st, bars, vp=False),
                                     floor_fn=self._floor,
                                     max_hold_bars=max_hold_bars, same_bar_tp=same_bar_tp,
                                     keep_min=max(300, 2 * self.setup_flow_window_min))
        # T34 (v0.45.0): iccisd_ltf_fvg "ltf" (default, the K1-5m rule: the N-minute setup candle
        # closes inside an N-minute gap) | "1m": it must close inside a standing 1m gap instead
        # (the 1m gaps that predate the candle's last minute; same close_in / side rules).
        assert iccisd_ltf_fvg in ("ltf", "1m"), iccisd_ltf_fvg
        self.iccisd_ltf_fvg = iccisd_ltf_fvg
        # T33 (v0.44.0), all default OFF (anchor untouched):
        #   side_mode          "both" (default) | "long" | "short": a setup of the other side is
        #                      filtered (gate "side") BEFORE every other gate, so it neither installs
        #                      nor replaces a waiting setup (substitution is the engine's, as for any gate)
        #   setup_wick_windows ET windows [["HH:MM","HH:MM"], ...] in which the setup-wick gates
        #                      (setup_wick_max_pts / _max_vol_mult / _ratio_max) apply; None = everywhere.
        #                      Same pattern as htf_c2_windows (lets the London wick gate live in B2).
        #   key_level_filter   "off" | "htf" | "bar" (A3 as an OVERLAY on the normal sweep): a short
        #                      setup qualifies only if some pool level L (previous trading day high and
        #                      the last COMPLETED Asia / London / NY highs, the A3 pool) was raided and
        #                      the setup closed back below it: "htf" = the FORMING clock-hour candle
        #                      (incl. the setup bar) traded above L and setup.close < L; "bar" = the
        #                      setup candle itself: setup.high > L > setup.close. Long mirrors with lows.
        #                      Empty pool -> the gate stands down.
        #   vol_measure        which volatility the T32 vol-relative options (min_r_vol_mult,
        #                      tp_vol_mult, setup_wick_max_vol_mult) read: "vol24" (default, the
        #                      owner's 24h mean 1m TR, includes the NY session) | "tr120" (mean 1m true
        #                      range of the last 120 completed bars = the local / session tape) |
        #                      "pdr" (the previous trading day's high - low, 18:00->17:00 ET).
        #                      Not ready (< 120 bars / no previous day) -> 0 = the option stands down.
        assert side_mode in ("both", "long", "short"), side_mode
        self.side_mode = side_mode
        self._wick_wins = [(_hm(w[0]), _hm(w[1])) for w in (setup_wick_windows or [])]
        assert key_level_filter in ("off", "htf", "bar"), key_level_filter
        self.key_level_filter = key_level_filter
        self._kl_hour = {"start": None, "h": None, "l": None}
        assert vol_measure in ("vol24", "tr120", "pdr"), vol_measure
        self.vol_measure = vol_measure
        self._tr120: deque = deque(maxlen=120)
        self._tr_prev_c = None
        assert iccisd_ltf_min == 0 or (side_mode == "both" and key_level_filter == "off"), \
            "side_mode / key_level_filter are not applied on the iccisd N-minute install path"
        # T32 (v0.43.0), all default OFF (anchor untouched):
        #   min_r_vol_mult  (V1) R floor = max(min_r_pts, k * vol24) where vol24 = vol_fn() (the
        #                   owner's 24h mean 1m true range); vol24 unavailable (<= 0) -> min_r_pts
        #   tp_vol_mult     (V2) take-profit distance = k * vol24 points (tick-rounded) instead of
        #                   tp_r_mult * R; vol24 unavailable -> the tp_r_mult target
        #   setup_wick_max_vol_mult (V3) setup only if its own-side wick <= k * vol24
        #                   (vol24 unavailable -> the gate stands down)
        #   iccisd_ltf_min  (K1-5m) with strategy_mode iccisd: the setup / T-spot / CISD /
        #                   protected swing are read on completed N-minute candles (clock
        #                   aligned, N <= 60) instead of 1m; trigger, retest entry and fills stay 1m
        #   sweep_ref       (A3) "prev_candle" (default) | "session_level" | "session_only" (the
        #                   cousin: the same pool without the previous day's high/low): the setup candle must
        #                   raid a key level instead of the previous candle's extreme (pool: the
        #                   previous trading day's high/low and the last COMPLETED Asia 20:00-00:00,
        #                   London 02:00-09:30, New York 09:30-16:00 ranges); short: prev.h < L,
        #                   open < L, high > L, close < L (long mirrors); two sides -> bigger raid
        #   smt_htf_filter  (SMT-1h) the forming htf candle (htf_c2_tf_min) has traded beyond the
        #                   previous htf candle's high (short) / low (long) on NQ while ES's forming
        #                   htf candle has NOT (ES feed via smt_fn; missing ES data -> pass);
        #                   smt_htf_tf_min = that candle's minutes (0 = htf_c2_tf_min); NQ and ES
        #                   candles for this gate are tracked separately from the C2 tracker
        self.min_r_vol_mult = float(min_r_vol_mult)
        self.tp_vol_mult = float(tp_vol_mult)
        self.setup_wick_max_vol_mult = float(setup_wick_max_vol_mult)
        self.iccisd_ltf_min = int(iccisd_ltf_min)
        assert self.iccisd_ltf_min == 0 or (strategy_mode == "iccisd" and 2 <= self.iccisd_ltf_min <= 60
                                            and 60 % self.iccisd_ltf_min == 0), "iccisd_ltf_min"
        self._ltf = {"key": None, "cur": None, "bars": deque(maxlen=400), "down": None, "up": None,
                     "feat": None, "done": None}
        assert sweep_ref in ("prev_candle", "session_level", "session_only"), sweep_ref
        self.sweep_ref = sweep_ref
        self._sess = {k: {"cur": None, "last": None} for k in ("asia", "london", "ny")}
        self.smt_htf_filter = bool(smt_htf_filter)
        self.smt_htf_tf_min = int(smt_htf_tf_min) or int(htf_c2_tf_min)
        assert not self.smt_htf_filter or (smt_fn is not None and 0 < self.smt_htf_tf_min <= 60
                                           and 60 % self.smt_htf_tf_min == 0), \
            "smt_htf_filter needs an ES feed (smt_fn) and a clock-aligned tf <= 60"
        self._es_htf = {"start": None, "h": None, "l": None, "prev": None}
        self._nq_smt = {"start": None, "h": None, "l": None, "prev": None}
        # htf_c2 (T27.C1, v0.35.0): "Candle Range Theory C2" on htf_c2_tf_min-minute
        # candles (<= 60 clock-aligned, larger ones anchored at 18:00 ET). A short
        # setup qualifies when the FORMING htf candle (including the setup bar) has
        # traded above the PREVIOUS completed htf candle's high AND the setup closes
        # back below that high; long mirrors with lows. 0 = off (anchor untouched).
        # With htf_c2_filter False the flag is only recorded on setups/trades.
        self.htf_c2_tf_min = int(htf_c2_tf_min)
        self.htf_c2_filter = bool(htf_c2_filter)
        # htf_c2_windows (T29, v0.38.0): ET windows [["HH:MM","HH:MM"], ...] in which the
        # C2 FILTER applies; setups outside them are not filtered (the flag is still
        # recorded). None/empty = everywhere. T29: C2 is a LONDON filter — it turns
        # London -187R into +51R and cuts Asia +72R to +16R.
        self._c2_wins = [(_hm(w[0]), _hm(w[1])) for w in (htf_c2_windows or [])]
        # T31 (v0.39.0), all default OFF:
        #   htf_c2_anchor_min    shift the htf candle boundaries by this many minutes (K7 probe)
        #   trig_body_min        arm only if the BREAKOUT candle's |close-open|/(high-low) >= x (N1)
        #   setup_wick_ratio_max setup only if its own-side wick / range <= x (N2; short = upper wick)
        #   trig_late_skip_min   arm only if the breakout closes within the first x minutes of the
        #                        clock hour (minute + 1 <= x) (R11)
        self.htf_c2_anchor_min = int(htf_c2_anchor_min)
        self.trig_body_min = float(trig_body_min)
        self.setup_wick_ratio_max = float(setup_wick_ratio_max)
        self.trig_late_skip_min = int(trig_late_skip_min)
        # T31 order #3 (v0.40.0), all default OFF:
        #   pdh_sweep_filter     (K2) the forming trading day (18:00 ET ->), including the setup
        #                        bar, has traded beyond the PREVIOUS trading day's high (short) /
        #                        low (long) and the setup closed back inside it; no previous day
        #                        yet -> the gate stands down
        #   cancel_on_close_back (K5) a resting entry placed AWAY from the trigger line
        #                        (entry_mode fvg_edge / trigger_mid) is cancelled when a candle
        #                        closes back on the setup side of the trigger line before the fill
        #   smt_es_filter        (N3) a short setup qualifies only if ES did NOT exceed its previous
        #                        candle's high on the setup candle (long mirrors); smt_fn(dt, prev_dt)
        #                        -> (es_h, es_l, es_prev_h, es_prev_l) or None (missing -> pass)
        self.pdh_sweep_filter = bool(pdh_sweep_filter)
        self.cancel_on_close_back = bool(cancel_on_close_back)
        self.smt_es_filter = bool(smt_es_filter)
        self._smt_fn = smt_fn
        assert not self.smt_es_filter or smt_fn is not None, "smt_es_filter needs an ES feed (smt_fn)"
        self._day = {"start": None, "h": None, "l": None, "prev": None}
        # strategy_mode "iccisd" (T31.K1, v0.41.0): the IC-CISD model as written —
        #   HTF : the previous completed htf candle (htf_c2_tf_min, normally 60) is a
        #         REVERSAL closure in the setup's direction (short: its high > the candle
        #         before's high AND its close < that high); the forming candle is "C3"
        #   T-spot: the setup candle (the usual sweep + gap rules) closes on the far side
        #         of the forming htf candle's OPEN (short: close > that open)
        #   IC-CISD: the trigger/entry line is the CISD level = the lowest low (short) of
        #         the up-close run into the setup (the setup's own low when there is no run)
        # Stop/TP come from stop_mode (K1 uses protected_swing +3pt, 1R).
        assert strategy_mode in ("default", "iccisd", "vp_balance", "vp_level"), strategy_mode
        assert strategy_mode != "iccisd" or htf_c2_tf_min > 0, "iccisd needs htf_c2_tf_min"
        self.strategy_mode = strategy_mode
        # tp_r_mult (T31.X1, v0.42.0): take-profit at line -/+ tp_r_mult * R; 0 = NO target
        # (exit only at the stop, the session/day flatten or the hold cap). Default 1.0.
        # setup_wick_max_pts (T31.N2c): setup only if its own-side wick <= x points (0 = off).
        self.tp_r_mult = float(tp_r_mult)
        self.setup_wick_max_pts = float(setup_wick_max_pts)
        self._htf = {"start": None, "h": None, "l": None, "prev": None}
        # skip_prob (T27 in-engine null, v0.35.0): a setup that passed every gate is
        # dropped with this probability (seeded) — a random filter of the same rate
        # as a real gate, so a gate must beat "trade less at random". 0 = off.
        self.skip_prob = float(skip_prob)
        self._skip_rng = random.Random(skip_seed)
        assert entry_mode in ENTRY_MODES, entry_mode
        self.sweep_mode = sweep_mode
        # entry_mode (v0.28.0) — WHEN the setup candle is traded:
        #   "break_retest" (default, every result to date): wait for a candle to
        #       CLOSE through the setup candle's far extreme, then fill a resting
        #       limit at that extreme on a later touch.
        #   "sweep_close": the rejection candle IS the trigger — a market entry at
        #       the OPEN of the next bar (a close-of-bar decision cannot fill
        #       inside the bar that produced it).
        #   "sweep_mid": a resting limit at 50% of the rejection candle's range
        #       (ICT equilibrium of the raid leg), filled on a touch while the
        #       setup lives; a newer sweep replaces it like any other pending.
        # In both new modes there is no breakout bar, so the stop comes from
        # _entry_plan(): the swing scan for stop_mode swing/swing_entry, else the
        # setup candle's own far wick. The R gates are applied when R is known.
        self.entry_mode = entry_mode
        #   "trigger_close" (T27.B4, v0.36.0): ICT "Track A" — the BREAKOUT candle
        #       (close through the line) is the entry signal; a market order fills at
        #       the next bar's open (the fill_at_open path). No retest, no resting
        #       limit, and no replacement between the signal and the fill.
        # stop_mode "protected_swing" (T27.B4): stop beyond the PROTECTED SWING =
        #   the highest high (short) / lowest low (long) over the up-close (down-close)
        #   run that drove into the setup candle, plus the setup candle itself
        #   (T27 section 2), +/- swing_stop_ticks. Only valid with a market entry.
        # v0.40.0 (K4): protected_swing / protected_body also work with the retest entry —
        # the stop is fixed at the break from the setup-time protected swing.
        # setup_wick_rule (trader, 2026-09-23; default "off" = every prior result
        # untouched): a SETUP gate on top of every existing rule. The setup candle's
        # wick on its own side must beat the NEAREST PREVIOUS CONFIRMED swing high
        # (short) / swing low (long).
        #   "longer" — wick LENGTH: short needs high - max(open, close) STRICTLY
        #       greater than that swing candle's own upper wick; long mirrors with
        #       min(open, close) - low. This is the trader's own wording.
        #   "beyond" — price LEVEL: the setup high must sit strictly above the swing
        #       high (it raided that swing's liquidity); long mirrors with lows.
        # No qualifying swing at all => the sweep is NOT a setup (setup_filtered,
        # why="no_swing"), never a silent pass. On 1m NQ that branch is effectively
        # unreachable: a confirmed prior swing exists for every candle (max observed
        # gap 33 bars over 60k bars), so it has never fired on real data.
        assert setup_wick_rule in ("off", "longer", "beyond"), setup_wick_rule
        self.setup_wick_rule = setup_wick_rule
        # line_mode (T46.B1, v0.48.0): WHERE the trigger line / retest entry sits.
        #   "setup_extreme" (default, every prior result): the setup candle's low (short) /
        #       high (long).
        #   "ob_open": the OPEN of the first candle of the order-block run (the engine's
        #       _protected_swing up-close run for a short, down-close for a long).
        #   "cisd_low": that run's lowest low (short) / highest high (long).
        # No run -> the S6 line, unchanged. When the setup candle has ALREADY closed
        # through the new line the trigger has happened: the setup arms on that candle
        # (trigger_at_setup) through the same arming code the SETUP branch uses.
        assert line_mode in ("setup_extreme", "ob_open", "cisd_low"), line_mode
        assert line_mode == "setup_extreme" or (strategy_mode == "default" and entry_mode == "break_retest"), \
            "line_mode needs strategy_mode default + entry_mode break_retest"
        self.line_mode = line_mode
        self.tick = tick
        self.min_successive = min_successive
        self.min_r_pts = min_r_pts
        self.max_r_pts = max_r_pts        # 0 disables; rejects arms with R ABOVE this
        # Vol-RELATIVE ceiling: reject arms with R > max_r_vol_mult * vol_fn().
        # An absolute cap is regime-blind (in high vol, R scales up across the
        # board and a fixed cap can reject everything); this adapts. vol_fn()
        # returns the owner's current vol metric (e.g. vol24); 0/None disables.
        self.max_r_vol_mult = max_r_vol_mult
        self.vol_fn = vol_fn
        # optional callable(st, bar) -> bool; False rejects the arm (e.g. ATR floors)
        self.extra_arm_filter = extra_arm_filter
        # "extreme" (validated) | "swing" (2026-06 reading of the trader's rule, benched)
        # | "wick" (B2, deployed) | "swing_entry" (trader's rule re-confirmed 2026-09-02)
        self.stop_mode = stop_mode
        # wick stop buffer: ticks beyond the SETUP candle's own far wick (stop_mode="wick").
        self.wick_stop_ticks = wick_stop_ticks
        # swing stop buffer: ticks beyond the pivot for "swing" AND "swing_entry".
        # Default 1 keeps the old "swing" mode byte-identical; the trader's number
        # is 3 points = 12 ticks on NQ (config/trader_basics.yaml).
        self.swing_stop_ticks = swing_stop_ticks
        # Swing-count setup gate (trader's indicator 2026-09-02). window 0 = OFF
        # (nothing counted, anchor untouched); window>0 with min 0 = count only.
        self.swing_count_window_min = swing_count_window_min
        self.swing_count_min = swing_count_min
        # FVG setup gate (trader's indicator 2026-09-02). Features are ALWAYS
        # tracked (cheap) and recorded on the setup; gates default OFF.
        self.fvg_filter = fvg_filter
        self.fvg_max_eaten = fvg_max_eaten
        self.fvg_min_size_pts = fvg_min_size_pts
        self.fvg_reject_wick_break = fvg_reject_wick_break
        self.fvg_min_attempts = fvg_min_attempts     # 0 = off
        self.fvg_max_attempts = fvg_max_attempts     # 0 = off, -1 = require zero attempts
        # TWO INDEPENDENT gaps (trader, 2026-09-23). A SHORT is judged against the
        # DOWN-move gap sitting ABOVE price (price rallies back into it); a LONG
        # against the UP-move gap BELOW it. Tracking them separately means a new
        # bullish gap no longer erases a live bearish one, and each is broken and
        # counts its own attempts independently. fvg_side_mode selects which view
        # the gate uses: "any" (pre-0.30.0) or "directional".
        self.fvg_down = None         # {"lo","hi","dt","kind","broken","attempts","broken_dt"}
        self.fvg_up = None
        # Trend gate: EMA of closes; 0 = OFF (nothing tracked, anchor untouched).
        self.trend_ema_len = trend_ema_len
        self.trend_ma_type = trend_ma_type
        self.trend_ma_tf_min = int(trend_ma_tf_min)
        self._trend = TrendAvg(trend_ema_len, trend_ma_type, trend_ma_tf_min)
        self._trend2 = TrendAvg(trend2_len, trend2_ma_type, trend2_tf_min)
        _map = {"short": {"with": "below", "against": "above"},
                "long": {"with": "above", "against": "below"}}
        self.trend_short_rule = _map["short"].get(trend_short_rule, trend_short_rule)
        self.trend_long_rule = _map["long"].get(trend_long_rule, trend_long_rule)
        self.trend2_short_rule = _map["short"].get(trend2_short_rule, trend2_short_rule)
        self.trend2_long_rule = _map["long"].get(trend2_long_rule, trend2_long_rule)
        for r in (self.trend_short_rule, self.trend_long_rule,
                  self.trend2_short_rule, self.trend2_long_rule):
            assert r in ("any", "above", "below"), r
        # fvg_mode — WHAT the FVG gate asks of the setup candle:
        #   "close_in" (default, every result before 2026-09-23): its CLOSE must sit
        #       inside the gap.
        #   "test"     (trader, 2026-09-23): its WICK must reach into the gap and its
        #       CLOSE must not pass through the far edge — "tests it but does not
        #       break it". A superset of close_in.
        # NOTE fvg_max_eaten measures the close's depth INTO the zone, so under
        # "test" it can fall outside [0,1] (the close may be back outside the gap);
        # the two are not meant to be combined. Default 0 = off.
        assert fvg_mode in ("close_in", "test"), fvg_mode
        self.fvg_mode = fvg_mode
        # fvg_side_mode — WHICH gap a setup is judged against:
        #   "any"         (default, what every result before 2026-09-23 used): the most
        #       recently formed gap, whichever direction it formed in. The trader
        #       confirmed this on 2026-09-02 and REVERSED it on 2026-09-23.
        #   "directional" (trader, 2026-09-23): a SHORT is judged only against the
        #       down-move gap above price, a LONG only against the up-move gap below.
        assert fvg_side_mode in ("any", "directional"), fvg_side_mode
        self.fvg_side_mode = fvg_side_mode
        assert setup_gate_mode in ("and", "or"), setup_gate_mode
        self.setup_gate_mode = setup_gate_mode
        # fvg_inversion (T46.C2, v0.49.0): a gap first closed through its far edge flips
        # role (ICT inverted FVG). A broken up-gap becomes resistance for SHORTS
        # (inv_res), a broken down-gap support for LONGS (inv_sup); one slot per kind,
        # a newer break overwrites it; it dies on a close back through its original side
        # or after fvg_inversion_max_age_min. "or": a setup installs if fvg_in OR ifvg_in;
        # "only": ifvg_in alone; "off" (default): nothing tracked. fvg_inversion_side
        # "any" judges both sides against the most recent alive zone of either kind.
        assert fvg_inversion in ("off", "or", "only"), fvg_inversion
        assert fvg_inversion_side in ("directional", "any"), fvg_inversion_side
        assert fvg_inversion == "off" or (fvg_filter and fvg_mode == "close_in" and strategy_mode == "default"
                                           and setup_gate_mode == "and"), \
            "fvg_inversion needs fvg_filter + fvg_mode close_in + strategy_mode default + setup_gate_mode and"
        self.fvg_inversion = fvg_inversion
        self.fvg_inversion_max_age_min = fvg_inversion_max_age_min
        self.fvg_inversion_side = fvg_inversion_side
        # v0.49.1: an inverted zone gates only once it is at least this many minutes old
        # (0 = no minimum, the v0.49.0 behaviour).
        self.fvg_inversion_min_age_min = fvg_inversion_min_age_min
        # vp_tp_mode (T47.VP10, v0.50.0): the TARGET at a volume-profile level, decided at the
        # FILL (PREREG_E §E.1). At the fill, once line / stop / R are known, the developing
        # profile is built from the completed bars handed to entry_stop / _entry_plan whose dt
        # is >= 18:00 of the current Globex day (volume_profile.globex_day_start of the entry
        # candle's first possible minute = bars[-1].dt + 1 min; nothing from the entry candle),
        # with build_profile (uniform alloc, tick rows, VA 70 % tv). NOT roll-adjusted (the
        # engine has no roll calendar). Candidates, counted only when STRICTLY beyond the line
        # in the trade's direction (short: p < line), duplicates merged:
        #   vp_tp_cands "all"   (default): the dev POC + the NEAR edge of every dev HVN
        #                       (Profile.hvns(), sigma 2 / prominence .15 / edge .5; near edge =
        #                       upper_edge for a short, lower_edge for a long)
        #               "poc"  : the dev POC only
        #               "prior": the prior-RTH (09:30-15:59) VAH / POC / VAL built from the same
        #                        bars; none when that slice is not fully inside the bars handed in
        #   "off"    (default): nothing computed, tp = _tp (every prior result).
        #   "record": tp = _tp unchanged; the would-be choice is recorded on the setup / trade.
        #   "node"  : tp = the NEAREST candidate p with vp_tp_min_r*R <= |p - line| <= vp_tp_max_r*R,
        #             none in that band -> the _tp default (the S6 1R target).
        # Recorded (record and node): vp_tp_src node | 1R (candidates, none in band) | none (no
        # candidate at all, e.g. no bar of the Globex day yet); vp_tp_px / vp_tp_r = the (would-be)
        # target price and its distance in R; vp_cand_r = the nearest candidate's distance in R
        # (even outside the band); vp_n_cand. Hooked where R is final at the fill: entry_stop
        # (swing_entry, every entry mode) and _entry_plan's other stop paths (sweep_close /
        # sweep_mid / trigger_close fills). With break_retest and a stop fixed at the BREAK
        # (extreme / wick / swing / protected_*) the target is set at the break, not the fill,
        # so that combination is refused. The provisional break-bar entry_stop call and the T36
        # shadow ledger do not compute it (the ledger keeps its 1R definition).
        # LIVE: paper_sim must prime `recent` back to the previous 18:00 (its 2-day warm-up does;
        # it logs the depth at start-up), else the live developing profile is truncated.
        assert vp_tp_mode in ("off", "record", "node"), vp_tp_mode
        assert vp_tp_cands in ("all", "poc", "prior"), vp_tp_cands
        assert 0 < vp_tp_min_r <= vp_tp_max_r, (vp_tp_min_r, vp_tp_max_r)
        assert vp_tp_mode == "off" or stop_mode == "swing_entry" \
            or entry_mode in ("sweep_close", "sweep_mid", "trigger_close"), \
            "vp_tp_mode needs a stop decided at the fill (stop_mode swing_entry, or a sweep/trigger_close entry)"
        self.vp_tp_mode = vp_tp_mode
        self.vp_tp_min_r = float(vp_tp_min_r)
        self.vp_tp_max_r = float(vp_tp_max_r)
        self.vp_tp_cands = vp_tp_cands
        # strategy_mode "vp_balance" (T47.VP13, v0.51.0; PREREG_E §E.2): a standalone family — the
        # Asia balance fade. Per completed in-session bar while the engine is FLAT, the developing
        # profile of the current Globex day (completed bars since its 18:00, the E.1 anchor; uniform,
        # tick rows, VA 70 % tv; NOT roll-adjusted) with >= vp_bal_min_bars bars is read:
        #   shape = Profile.shape(vp_bal_band) (POC position); shape != D -> no resting orders;
        #   shape D -> a short limit at VAH and a long limit at VAL (moved OUTWARD by
        #   vp_bal_shift_frac x VA width, rounded to the tick; negative = inward: the level null);
        #   stop = dev range high + vp_bal_stop_pts (short) / range low - pts (long); R < the R floor
        #   (_floor(), = min_r_pts) -> that side is not placed; target "edge" = the opposite VA edge
        #   (short -> VAL, long -> VAH; a side whose target is not beyond its entry is not placed),
        #   "1r" = entry -/+ R. Orders placed at a bar's close rest during the NEXT bar.
        #   vp_bal_orders "refresh": re-placed every bar at the current levels (a placement is counted
        #   when a side's entry/stop/target changes); "frozen": kept as first placed until filled,
        #   cancelled by shape != D / too few bars / the window end / a session gap.
        # Fill = the first bar with high >= the short entry / low <= the long entry, at the level; a
        # bar touching both -> no fill (counted, orders stay). A fill emits the engine's ordinary
        # "touch" (line / stop / r / tp / setup_dt = the bar the order's levels were last set on), so
        # PaperSimEngine's fill-bar check (same_bar_tp), exits, window flatten and hold cap are the
        # existing code; the other side is cancelled. Flatness comes from the engine (ext_flat /
        # ext_just_closed, set by PaperSimEngine before each bar; the machine alone = always flat).
        # v0.51.1 (PREREG_E §E.2 mechanics ruling 1): a side rests only while the bar's close is strictly
        # inside value for it (short c < VAH, long c > VAL; and on the near side of its own level, which
        # matters only for the shift cousins), else it is not placed / is cancelled (reason "outside");
        # the fill price is the level when the fill bar opens inside it, else the OPEN (vpb_gap_fill,
        # vpb_gap_pts), with R (floor on the actual R; else "vpb_reject_floor_gap") and a 1r target
        # recomputed from the actual fill; the stop and an edge target stay where they were placed.
        # Every S6 setup key (sweep_mode, fvg_*, htf_c2_*, stop_mode, entry_mode, line, swing ...) is
        # NOT consulted: on_bar branches out before any of it. Recorded on the trade: vpb_shape_pos,
        # vpb_vah, vpb_val, vpb_rng_hi, vpb_rng_lo, vpb_n_bars, vpb_orders_night. Live: needs `recent`
        # primed back to 18:00 (paper_sim logs it, as for E.1). Not built in the tick engine (refused).
        assert vp_bal_target in ("edge", "1r"), vp_bal_target
        assert vp_bal_orders in ("refresh", "frozen"), vp_bal_orders
        assert 0 < vp_bal_band < 1 and vp_bal_min_bars >= 1 and vp_bal_stop_pts >= 0, \
            (vp_bal_band, vp_bal_min_bars, vp_bal_stop_pts)
        assert strategy_mode != "vp_balance" or (
            vp_tp_mode == "off" and setup_flow_source == "off" and iccisd_ltf_min == 0 and skip_prob == 0
            and not ext_flags_file and line_mode == "setup_extreme" and fvg_inversion == "off"
            and side_mode == "both"), \
            "vp_balance is a standalone family: vp_tp_mode / setup_flow / iccisd_ltf / skip_prob / ext_flags / " \
            "line_mode / fvg_inversion / side_mode must be at their defaults"
        # strategy_mode "vp_level" (T47.VP12-E, v0.53.0; PREREG_E §E.4): first tap of a PRIOR value level
        # with the level as the entry. Once per Globex day, at the first in-window bar, the levels come from
        # the completed `recent` bars: vp_lvl_profiles "prior_rth" (the most recent complete 09:30-15:59
        # session ended before this Globex day's 18:00, vp_prior_rth_bars) and/or "prior_on" (the most recent
        # complete 18:00-09:29 overnight ended by then, vp_prior_on_bars) -> VAH (a SHORT level) and VAL (a
        # LONG level) of each; vp_lvl_add_poc adds each POC (cousin p). A level is TOUCHED once any bar of the
        # day (from 18:00; from 09:30 when the window is inside RTH = the NY cell) traded through it (short
        # level: day high >= it; long level: day low <= it; a POC: both) and is then dead (vp_lvl_first_only).
        # Per in-window bar while the book is flat (ext_flat, as vp_balance): a short limit rests at the
        # NEAREST untouched short level above the close and a long limit at the nearest untouched long level
        # below it, each only while the close is strictly inside (short c < level; long c > level — the E.2
        # ruling-1 rule); in the NY cell orders rest only from vp_lvl_ny_from (placed at a close whose next
        # minute is >= it). vp_lvl_shift_frac moves the order level OUTWARD by that x the profile's VA width
        # (tick-rounded; negative = inward; the level null); touch / inside are judged on the order level.
        # Fill on a later bar by touch (short h >= level); price = the level when the bar opens inside it,
        # else the OPEN (vpl_gap_fill / vpl_gap_pts); a bar touching both orders fills nothing (both die).
        # Stop = fill +/- vp_lvl_stop_pts ("fixed", 12) or max(12, 0.5 x VA width) ("va_half", cousin s); R
        # under the R floor -> not placed. Target "1r" = fill -/+ R; "poc" (cousin t) = the profile's POC when
        # beyond the fill, else 1R. A fill is the engine's ordinary "touch": fills / exits / flatten / hold cap
        # are the existing PaperSimEngine code; the other order is cancelled; after an exit the remaining
        # untouched levels re-arm. S6 setup keys are not consulted. Recorded: vpl_profile (rth | on), vpl_kind
        # (vah | val | poc), vpl_level, vpl_va_width, vpl_gap_fill, vpl_gap_pts, vpl_n_levels_day,
        # vpl_fill_idx_day. Live: `recent` must reach the prior RTH open (paper_sim primes 2 sessions; a
        # Monday needs Friday's RTH — the levels are None when not reachable). Not built in the tick engine.
        prof_list = [x.strip() for x in str(vp_lvl_profiles).split(",") if x.strip()]
        assert set(prof_list) <= {"prior_rth", "prior_on"}, vp_lvl_profiles
        assert vp_lvl_stop_mode in ("fixed", "va_half"), vp_lvl_stop_mode
        assert vp_lvl_target in ("1r", "poc"), vp_lvl_target
        assert vp_lvl_stop_pts > 0, vp_lvl_stop_pts
        assert strategy_mode != "vp_level" or (
            vp_tp_mode == "off" and vp_stop_mode == "off" and setup_flow_source == "off" and iccisd_ltf_min == 0
            and skip_prob == 0 and not ext_flags_file and line_mode == "setup_extreme" and fvg_inversion == "off"
            and side_mode == "both"), \
            "vp_level is a standalone family: vp_tp_mode / vp_stop_mode / setup_flow / iccisd_ltf / skip_prob / " \
            "ext_flags / line_mode / fvg_inversion / side_mode must be at their defaults"
        self.vp_lvl_profiles = prof_list
        self.vp_lvl_stop_pts = float(vp_lvl_stop_pts)
        self.vp_lvl_stop_mode = vp_lvl_stop_mode
        self.vp_lvl_target = vp_lvl_target
        self.vp_lvl_add_poc = bool(vp_lvl_add_poc)
        self.vp_lvl_shift_frac = float(vp_lvl_shift_frac)
        self.vp_lvl_first_only = bool(vp_lvl_first_only)
        self.vp_lvl_ny_from = _hm(vp_lvl_ny_from)
        self._vpl_day = None
        self._vpl_levels: list = []      # [{"side","price","profile","kind","va_width","poc"}]
        self._vpl_hi = self._vpl_lo = None
        self._vpl_rth = False
        self._vpl_orders = None
        self._vpl_fill_idx = 0
        self._vpl_n_place = 0
        self.vpl_days: dict = {}
        self.vpl_stats = Counter()
        self.vp_bal_band = float(vp_bal_band)
        self.vp_bal_min_bars = int(vp_bal_min_bars)
        self.vp_bal_stop_pts = float(vp_bal_stop_pts)
        self.vp_bal_target = vp_bal_target
        self.vp_bal_orders = vp_bal_orders
        self.vp_bal_shift_frac = float(vp_bal_shift_frac)
        # vp_bal_stop_after_loss (T47.VP-F, v0.55.0; PREREG_F §F.4): 0 = off (every prior result); k >= 1 = after
        # the k-th LOSING exit (rr < 0: a stop or a negative flatten) of the Globex day, no new vp_balance orders
        # until the next day's window; target / positive-flatten exits do not count. The engine reports each exit
        # (vpb_note_exit, from PaperSimEngine._finish); the counter is per Globex day (18:00 reset). Resting orders
        # at that point are cancelled (vpb_cancel reason loss_cap). vpb_losses_day (losses of the day before the
        # fill) is recorded on every vp_balance trade.
        assert int(vp_bal_stop_after_loss) >= 0, vp_bal_stop_after_loss
        self.vp_bal_stop_after_loss = int(vp_bal_stop_after_loss)
        self._vpb_losses: dict = {}
        self.ext_flat, self.ext_just_closed = True, False    # set by PaperSimEngine (vp_balance only)
        # vp_stop_mode (T47.VP11, v0.52.0; PREREG_E §E.3): the STOP behind a volume node, decided at the
        # FILL. After the swing stop (R_sw) is fixed in entry_stop / _entry_plan, the developing Globex-day
        # profile (the E.1 helpers vp_dev_bars / vp_profile; not roll-adjusted) gives node candidates = dev
        # HVNs (Profile.hvns(), the Wave-L constants) whose OUTER edge lies beyond the line on the stop side
        # (short: upper_edge > line; long: lower_edge < line — a node straddling the line qualifies through
        # its outer edge); the node used = the nearest outer edge; stop_node = outer edge +/- vp_stop_pts,
        # R_node = |stop_node - line|.
        #   "node"  : R_node <= vp_stop_cap_r * R_sw (and, with vp_stop_only "tighter", R_node < R_sw) ->
        #             stop = stop_node, R = R_node, tp = _tp(line, R_node, side); R_node under the R floor
        #             (_floor(), = min_r_pts) -> the entry is DECLINED at the fill (entry_stop returns None,
        #             last_stop_reject = "below_floor_node"); else the swing stop.
        #   "record": the swing stop kept; the would-be decision recorded.
        # WHERE THE FLOOR SITS on the swing_entry path: min_r_pts is enforced at the ARM (_arm_on_break, on
        # the provisional swing stop of the break bar); the final swing stop resolved at the touch is NOT
        # re-checked. The node stop exists only at the fill, so its own floor check is done there (only
        # when the node stop is taken; swing / record / off paths are unchanged).
        # Recorded: vp_stop_src node | swing | none (| swing_floor under vp_stop_floor fallback), vp_stop_px (stop_node), vp_r_node, vp_r_swing,
        # vp_r_ratio (= R_node / R_sw). The provisional break-bar stop and the T36 ledger do not use it.
        assert vp_stop_mode in ("off", "record", "node"), vp_stop_mode
        assert vp_stop_only in ("any", "tighter"), vp_stop_only
        assert vp_stop_cap_r >= 0 and vp_stop_pts >= 0, (vp_stop_cap_r, vp_stop_pts)
        assert vp_stop_mode == "off" or vp_tp_mode == "off", "vp_stop_mode and vp_tp_mode are not combined"
        assert vp_stop_mode == "off" or stop_mode == "swing_entry" \
            or entry_mode in ("sweep_close", "sweep_mid", "trigger_close"), \
            "vp_stop_mode needs a stop decided at the fill (stop_mode swing_entry, or a sweep/trigger_close entry)"
        assert vp_stop_mode == "off" or strategy_mode != "vp_balance", "vp_stop_mode is not for vp_balance"
        self.vp_stop_mode = vp_stop_mode
        self.vp_stop_cap_r = float(vp_stop_cap_r)
        self.vp_stop_pts = float(vp_stop_pts)
        self.vp_stop_only = vp_stop_only
        # v0.52.1 (PREREG_E §E.3 ruling 3): vp_stop_floor "reject" (default, the v0.52.0 behaviour: a node stop
        # under the R floor declines the entry) | "fallback" (cousin (c): it is not taken and the trade keeps
        # the SWING stop, vp_stop_src = "swing_floor"). vp_stop_tp "node" (default: target = 1R of R_node) |
        # "swing" (report run (r): the node stop with the swing plan's target, i.e. 1R of R_sw).
        assert vp_stop_floor in ("reject", "fallback"), vp_stop_floor
        assert vp_stop_tp in ("node", "swing"), vp_stop_tp
        self.vp_stop_floor = vp_stop_floor
        self.vp_stop_tp = vp_stop_tp
        self.last_stop_reject = "no_swing"      # why the last entry_stop returned None
        self._vpb_orders = None          # {"short": order | None, "long": order | None} resting now
        self._vpb_night = None
        self._vpb_n_place = 0
        from collections import Counter as _Counter
        self.vpb_stats = _Counter()      # research counters (bars evaluated / D / floor hits / ...)
        self.vpb_nights: dict = {}       # Globex-day start -> per-night counters
        self.inv_res = None          # {"lo","hi","inv_dt","kind"} — gates shorts
        self.inv_sup = None          # gates longs
        # Liquidity-sweep tracker (trader's indicator); owned here so backtest, tick
        # replay and live bot feed it identically. tf 0 = OFF (anchor untouched).
        self.liq_sweep_tf_min = liq_sweep_tf_min
        self.liq_sweep_filter = liq_sweep_filter
        self.liq_sweep_lookback = liq_sweep_lookback
        self.liq = LiquiditySweeps(liq_sweep_tf_min, 1) if liq_sweep_tf_min > 0 else None
        # same_side_replace: when True, an OPPOSITE-side sweep does NOT replace the
        # current setup/pending — only a same-side sweep (or a clear slate) does
        # (trader rule 2026-06-24). When False (default) any sweep replaces, which
        # is what the +211.0R replay anchor is pinned to.
        self.same_side_replace = same_side_replace
        # overext_filter (OFF by default; research option, did NOT bank in-engine):
        # reject a setup whose sweep broke INTO new ~60-bar territory before
        # reverting, and require the entry to sit in the overextended channel.
        # Post-hoc on a FIXED trade list this looked like +WR (52.5->56), but
        # IN-ENGINE it left WR flat ~53% and cut net R ~proportionally to trades
        # dropped: rejecting a setup just frees the single-position slot for the
        # next ~53% setup, so entry-filters don't move aggregate WR here.
        self.overext_filter = overext_filter
        # Retest-delay entry embargo (research 2026-07-21; default 0 = OFF, anchor
        # untouched). entry_embargo_bars=k => a PENDING touch arriving within k bars
        # of the breakout is a "slice-through" (price cutting straight back through
        # the swept level with no displacement — the trending-tape failure mode that
        # dominated June 2026); a genuine retest takes longer and wins far more.
        # embargo_mode "wait": keep the pending resting for a later (post-embargo)
        # fill; "cancel": void the setup on an instant re-touch (breakout failure).
        self.entry_embargo_bars = entry_embargo_bars
        self.embargo_mode = embargo_mode
        self._bar_i = 0              # monotonic completed-bar clock (for embargo delay)
        self.state = None            # None | ("SETUP", st) | ("PENDING", st)
        self.prev = None
        # Rolling completed bars for the swing-pivot scans + overext. 4096 1m bars
        # (~2.8 days of 23h trading) so the unlimited-lookback "swing_entry" scan
        # is bounded only by memory, never by a rule the trader does not have.
        self.recent: deque = deque(maxlen=4096)
        self.run_side = None
        self.run_len = 0

    @property
    def ema(self):
        """The primary trend average's current value (None until warmed up)."""
        return self._trend.value

    @property
    def ema2(self):
        return self._trend2.value

    # ------------------------------------------------------------------
    def _clear(self):
        self.state = None
        self.run_side, self.run_len = None, 0

    def on_bar(self, bar, in_session: bool) -> list[dict]:
        """Advance one COMPLETED bar. `bar` needs .dt .o .h .l .c attributes."""
        events: list[dict] = []
        self._bar_i += 1
        prev, self.prev = self.prev, bar
        self.recent.append(bar)
        if self.strategy_mode == "vp_balance":
            return self._vpb_on_bar(bar, prev, in_session)     # T47.VP13: no S6 logic at all
        if self.strategy_mode == "vp_level":
            return self._vpl_on_bar(bar, prev, in_session)     # T47.VP12-E: no S6 logic at all
        if self.flow is not None:
            # T36: resolve the shadow entries on this bar BEFORE any gate reads them
            self.flow.on_bar(bar, in_session, list(self.recent)[:-1])
        if self.htf_c2_tf_min > 0:
            self._htf_update(bar)
        if self.pdh_sweep_filter or self.sweep_ref == "session_level" \
                or self.key_level_filter != "off" or self.vol_measure == "pdr":
            self._day_update(bar)
        if self.sweep_ref != "prev_candle" or self.key_level_filter != "off":
            self._sess_update(bar)
        if self.key_level_filter != "off":
            hs = bar.dt.replace(minute=0, second=0, microsecond=0)
            k = self._kl_hour
            if k["start"] != hs:
                k.update(start=hs, h=bar.h, l=bar.l)
            else:
                k["h"], k["l"] = max(k["h"], bar.h), min(k["l"], bar.l)
        if self.vol_measure == "tr120":
            pc = self._tr_prev_c
            self._tr120.append(bar.h - bar.l if pc is None else
                               max(bar.h - bar.l, abs(bar.h - pc), abs(bar.l - pc)))
            self._tr_prev_c = bar.c
        if self.smt_htf_filter:
            self._es_htf_update(bar)
        ltf_done = self._ltf_update(bar) if self.iccisd_ltf_min > 0 else None
        # FVG: judge this candle against the gaps that PREDATE it, then let it
        # form / break gaps for the candles that follow.
        fvg_short = self._fvg_features(bar, "short")
        fvg_long = self._fvg_features(bar, "long")
        if self.fvg_inversion != "off":
            ifvg = {sd: self._ifvg_features(bar, sd) for sd in ("short", "long")}
            pre = [(g, g["broken"]) for g in (self.fvg_down, self.fvg_up) if g is not None]
            self._fvg_update(bar)
            self._inv_advance(bar, pre)
        else:
            ifvg = None
            self._fvg_update(bar)
        if self.liq is not None:
            self.liq.note(bar)          # judged against the levels standing before this bar
        self._trend.update(bar)
        self._trend2.update(bar)
        if prev is None:
            return events

        gap = (bar.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN)
        if gap or not in_session:
            if self.state is not None:
                events.append({"type": "reset", "dt": bar.dt,
                               "was": self.state[0]})
            self._clear()
            return events

        consumed = False

        # 1) PENDING: touch?
        if self.state and self.state[0] == "PENDING":
            st = self.state[1]
            if st.get("fill_at_open"):
                # entry_mode "sweep_close": market order decided on the rejection
                # candle's close fills at THIS bar's open, so the whole of this
                # bar's range is post-entry (no same-bar ambiguity at all).
                plan = self._entry_plan(st, bar.o, list(self.recent)[:-1])
                if plan is None:
                    events.append({"type": "rejected", "dt": bar.dt, "reason": "no_swing",
                                   "r": 0.0, "side": st["side"], "line": bar.o})
                else:
                    ok, why = self._r_gates(plan["r"])
                    if not ok:
                        events.append({"type": "rejected", "dt": bar.dt, "reason": why,
                                       "r": plan["r"], "side": st["side"], "line": bar.o})
                    else:
                        st.update(line=bar.o, fill_at_open=False, **plan)
                        self.mark_r_phantom(st, why)
                        events.append({"type": "touch", "dt": bar.dt, "bar": bar, **st})
                self.state = None
                touched = False
            else:
                touched = (bar.l <= st["line"]) if st["side"] == "long" \
                    else (bar.h >= st["line"])
            if touched:
                # Retest-delay embargo: bars elapsed since the breakout armed it.
                delay = self._bar_i - st.get("armed_idx", self._bar_i)
                if self.entry_embargo_bars > 0 and delay <= self.entry_embargo_bars:
                    events.append({"type": "embargo", "dt": bar.dt, "delay": delay,
                                   "mode": self.embargo_mode,
                                   "side": st["side"], "line": st["line"]})
                    if self.embargo_mode == "cancel":
                        self.state = None      # instant slice-through -> void setup
                    # "wait": leave PENDING resting for a later post-embargo touch
                elif self.stop_mode == "swing_entry":
                    # The entry candle is `bar` (just appended to self.recent) and is
                    # still forming at fill time -> scan only the bars BEFORE it.
                    res = self.entry_stop(st, list(self.recent)[:-1])
                    if res is None:
                        events.append({"type": "rejected", "dt": bar.dt,
                                       "reason": self.last_stop_reject, "r": 0.0,
                                       "side": st["side"], "line": st["line"]})
                    else:
                        st.update(res)
                        events.append({"type": "touch", "dt": bar.dt, "bar": bar, **st})
                    self.state = None
                else:
                    events.append({"type": "touch", "dt": bar.dt, "bar": bar, **st})
                    self.state = None
            elif self.cancel_on_close_back and self.state is not None and self.state[0] == "PENDING" \
                    and st.get("trigger_line") is not None:
                back = (bar.c > st["trigger_line"]) if st["side"] == "short" else (bar.c < st["trigger_line"])
                if back:
                    events.append({"type": "cancelled", "dt": bar.dt, "reason": "close_back",
                                   "side": st["side"], "line": st["line"]})
                    self.state = None

        # 2) SETUP: breakout on CLOSE?
        if self.state and self.state[0] == "SETUP":
            st = self.state[1]
            # track the extreme AND which bar made it (for stop attribution / fallback)
            if st["side"] == "long":
                if bar.l < st["ext"]:
                    st["ext"], st["ext_dt"] = bar.l, bar.dt
            else:
                if bar.h > st["ext"]:
                    st["ext"], st["ext_dt"] = bar.h, bar.dt
            broke = (bar.c > st["line"]) if st["side"] == "long" \
                else (bar.c < st["line"])
            if broke and self.entry_mode == "trigger_close":
                # Track A: R is only known at the fill (next bar's open), so the R
                # gates run there, in the fill_at_open branch above.
                st.update(trigger_line=st["line"], line=None, fill_at_open=True,
                          breakout_dt=bar.dt, armed_idx=self._bar_i, at_open_entry=True)
                self.state = ("PENDING", st)
                events.append({"type": "armed", "dt": bar.dt, **st})
                consumed = True
            elif broke:
                self._arm_on_break(st, bar, events)
                consumed = True

        if self.iccisd_ltf_min > 0:
            # K1-5m: setups come only from completed N-minute candles (never from 1m).
            events.extend(self._ltf_install(bar, ltf_done, consumed))
            return events

        # 3) sweep-run tracking + install/replace
        side = (sweep_of(prev, bar, self.sweep_mode) if self.sweep_ref == "prev_candle"
                else self._level_sweep(prev, bar))
        if side is not None:
            self.run_len = self.run_len + 1 if side == self.run_side else 1
            self.run_side = side
        else:
            self.run_side, self.run_len = None, 0
        flow_feat = None
        if self.flow is not None and side is not None and self.run_len >= self.min_successive \
                and self.setup_flow_source == "sweeps":
            flow_feat = self.flow.features(side, bar.dt, self.setup_flow_window_min)
            self.flow.add(side, bar)
        cur_side = self.state[1]["side"] if self.state else None
        # same_side_replace: an opposite-side sweep must NOT replace the current
        # setup/pending — it just gets ignored and the existing one lives on.
        blocked = self.same_side_replace and cur_side is not None and cur_side != side
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.side_mode != "both" and side != self.side_mode:
            events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                           "line": bar.h if side == "long" else bar.l,
                           "gate": "side", "why": f"side_mode_{self.side_mode}"})
            blocked = True
        swing_count = None
        swing_fail = None            # OR mode: the swing gate's verdict, decided together with FVG
        fvg_gate_on = (self.fvg_filter or self.fvg_max_eaten > 0 or self.fvg_min_size_pts > 0
                       or self.fvg_reject_wick_break or self.fvg_min_attempts > 0
                       or self.fvg_max_attempts != 0)
        or_mode = self.setup_gate_mode == "or" and self.swing_count_window_min > 0 \
            and self.swing_count_min > 0 and fvg_gate_on
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.swing_count_window_min > 0:
            swing_count = self._swing_count(bar, side)
            if swing_count < self.swing_count_min:
                swing_fail = {"type": "setup_filtered", "dt": bar.dt, "side": side, "gate": "swing_count",
                              "line": bar.h if side == "long" else bar.l,
                              "swing_count": swing_count,
                              "window_min": self.swing_count_window_min,
                              "need": self.swing_count_min}
                if not or_mode:
                    events.append(swing_fail)
                    blocked = True
        liq_feat = {"liq_swept": None, "liq_level": None, "liq_sweep_age": None}
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.liq is not None:
            swept, lvl, age = self.liq.swept(side, bar.dt, self.liq_sweep_lookback,
                                             list(self.recent)[:-1])
            liq_feat = {"liq_swept": swept, "liq_level": lvl, "liq_sweep_age": age}
            if self.liq_sweep_filter and not swept:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "liq_sweep", "why": "no_liquidity_sweep", **liq_feat})
                blocked = True
        ema_dist = ema2_dist = None
        for tag, avg, s_rule, l_rule in (("trend", self._trend, self.trend_short_rule, self.trend_long_rule),
                                         ("trend2", self._trend2, self.trend2_short_rule, self.trend2_long_rule)):
            if not consumed and side is not None and self.run_len >= self.min_successive \
                    and not blocked and avg.on and avg.value is not None:
                dist = bar.c - avg.value
                if tag == "trend":
                    ema_dist = dist
                else:
                    ema2_dist = dist
                rule = s_rule if side == "short" else l_rule
                fails = (rule == "above" and dist <= 0) or (rule == "below" and dist >= 0)
                if fails:
                    events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                                   "line": bar.h if side == "long" else bar.l,
                                   "gate": tag, "why": f"{side}_needs_close_{rule}_{tag}",
                                   "ema_dist": dist, "ema_len": avg.length})
                    blocked = True
        fvg = None
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked:
            fvg = fvg_short if side == "short" else fvg_long
            why = self._fvg_reject(fvg)
            if ifvg is not None:
                fi = ifvg[side]
                if self.fvg_inversion == "only":
                    why = None if fi["ifvg_in"] else "not_in_ifvg"
                    gate_source = "ifvg"
                else:
                    gate_source = ("both" if fi["ifvg_in"] else "fvg") if why is None else ("ifvg" if fi["ifvg_in"] else None)
                    if why is not None and fi["ifvg_in"]:
                        why = None
                fvg = {**fvg, **fi, "gate_source": gate_source}
            if or_mode:
                # OR: a setup if EITHER gate passes; filtered only when both fail
                if why is not None and swing_fail is not None:
                    events.append({**swing_fail, "gate": "swing_or_fvg", "why": why, **fvg})
                    blocked = True
            elif why is not None:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "fvg", "why": why, **fvg})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.setup_wick_rule != "off":
            why, sw = self._setup_wick_reject(bar, side)
            if why is not None:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "setup_wick", "why": why,
                               "rule": self.setup_wick_rule,
                               "swing_dt": None if sw is None else sw.dt})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.pdh_sweep_filter and self._day["prev"] is not None:
            ph, pl = self._day["prev"]
            ok = (self._day["h"] > ph and bar.c < ph) if side == "short" else (self._day["l"] < pl and bar.c > pl)
            if not ok:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "pdh_sweep", "why": "no_prev_day_sweep"})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.smt_es_filter:
            es = self._smt_fn(bar.dt, prev.dt)
            if es is not None:
                eh, el, ph, pl = es
                diverged = (eh <= ph) if side == "short" else (el >= pl)
                if not diverged:
                    events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                                   "line": bar.h if side == "long" else bar.l,
                                   "gate": "smt_es", "why": "es_confirmed_the_sweep"})
                    blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.setup_wick_max_pts > 0 and self._wick_applies(bar.dt):
            wk = (bar.h - max(bar.o, bar.c)) if side == "short" else (min(bar.o, bar.c) - bar.l)
            if wk > self.setup_wick_max_pts:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "setup_wick_pts", "why": "wick_pts_above_max"})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.setup_wick_max_vol_mult > 0 and self._wick_applies(bar.dt):
            v = self._vol()
            wk = (bar.h - max(bar.o, bar.c)) if side == "short" else (min(bar.o, bar.c) - bar.l)
            if v > 0 and wk > self.setup_wick_max_vol_mult * v:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "setup_wick_vol", "why": "wick_above_k_vol24"})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.key_level_filter != "off" and not self._key_level_ok(bar, side):
            events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                           "line": bar.h if side == "long" else bar.l,
                           "gate": "key_level", "why": f"no_key_level_raid_{self.key_level_filter}"})
            blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.smt_htf_filter and not self._smt_htf_ok(side):
            events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                           "line": bar.h if side == "long" else bar.l,
                           "gate": "smt_htf", "why": "no_htf_smt_divergence"})
            blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.setup_wick_ratio_max > 0 and self._wick_applies(bar.dt):
            rng = bar.h - bar.l
            wk = (bar.h - max(bar.o, bar.c)) if side == "short" else (min(bar.o, bar.c) - bar.l)
            if rng <= 0 or wk / rng > self.setup_wick_ratio_max:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "setup_wick_ratio", "why": "wick_ratio_above_max"})
                blocked = True
        c2_htf = None
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.htf_c2_tf_min > 0:
            c2_htf = self._htf_c2(bar, side)
            if self.htf_c2_filter and not c2_htf and self._c2_applies(bar.dt):
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "htf_c2", "why": "no_htf_c2", "c2_htf": c2_htf})
                blocked = True
        tspot_depth = None
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.strategy_mode == "iccisd":
            P, PP = self._htf.get("prev_full"), self._htf.get("prev2_full")
            why = None
            if P is None or PP is None:
                why = "no_htf_history"
            else:
                rev = (P[1] > PP[1] and P[3] < PP[1]) if side == "short" else (P[2] < PP[2] and P[3] > PP[2])
                ho = self._htf["o"]
                tspot = (bar.c > ho) if side == "short" else (bar.c < ho)
                rng = self._htf["h"] - self._htf["l"]
                tspot_depth = (((bar.c - ho) if side == "short" else (ho - bar.c)) / rng) if rng > 0 else None
                if not rev:
                    why = "prev_htf_not_reversal"
                elif not tspot:
                    why = "not_in_tspot"
            if why is not None:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "iccisd", "why": why})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.flow is not None:
            if self.setup_flow_source == "setups":
                flow_feat = self.flow.features(side, bar.dt, self.setup_flow_window_min)
                self.flow.add(side, bar)
            why = self._flow_reject(flow_feat)
            if why is not None:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "setup_flow", "why": why, **self._flow_rec(flow_feat)})
                blocked = True
        ext_phantom = None
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.ext_flags is not None:
            lab = self.ext_flags.match(side, bar.dt)
            if lab is not None:
                if self.filter_action == "phantom":
                    ext_phantom = f"ext_flag:{lab}"
                else:
                    events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                                   "line": bar.h if side == "long" else bar.l,
                                   "gate": "ext_flag", "why": lab})
                    blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked and self.skip_prob > 0:
            if self._skip_rng.random() < self.skip_prob:
                events.append({"type": "setup_filtered", "dt": bar.dt, "side": side,
                               "line": bar.h if side == "long" else bar.l,
                               "gate": "random", "why": "random_skip"})
                blocked = True
        if not consumed and side is not None and self.run_len >= self.min_successive \
                and not blocked:
            if self.state and self.state[0] == "PENDING":
                events.append({"type": "pending_replaced", "dt": bar.dt,
                               "old_side": self.state[1]["side"]})
            st = {"side": side,
                  "line": bar.h if side == "long" else bar.l,
                  "ext": bar.l if side == "long" else bar.h,
                  # setup_wick: the SETUP candle's OWN far wick, frozen at install
                  # (long -> its low, short -> its high). Distinct from "ext",
                  # which becomes the running extreme over [setup..breakout].
                  "setup_wick": bar.l if side == "long" else bar.h,
                  "ext_dt": bar.dt,
                  "swing_count": swing_count,
                  **(fvg or {}),
                  "ema_dist": ema_dist, "ema2_dist": ema2_dist, **liq_feat,
                  "c2_htf": c2_htf,
                  **self._protected_swing(side),
                  "tspot_depth": tspot_depth, "c3_htf": True if self.strategy_mode == "iccisd" else None,
                  **self._flow_rec(flow_feat),
                  "setup_dt": bar.dt, "breakout_dt": None}
            if ext_phantom is not None:
                st["phantom"] = ext_phantom
            if self.strategy_mode == "iccisd" and st.get("cisd_level") is not None:
                st["line"] = st["cisd_level"]          # IC-CISD trigger + retest entry level
            if self.line_mode != "setup_extreme":
                lvl = st.get("ob_open") if self.line_mode == "ob_open" else st.get("cisd_level")
                st["line_s6"], st["trigger_at_setup"] = st["line"], False
                st["line_src"] = "s6" if lvl is None else self.line_mode
                if lvl is not None:
                    st["line"] = lvl
                    if (bar.c > lvl) if side == "long" else (bar.c < lvl):
                        # the setup candle itself closed through the line: the trigger
                        # has happened -> arm now, exactly as a later break would
                        st["trigger_at_setup"] = True
                        self.state = ("SETUP", st)
                        events.append({"type": "setup", "dt": bar.dt, "side": side,
                                       "line": st["line"]})
                        self._arm_on_break(st, bar, events)
                        return events
            if self.entry_mode in ("break_retest", "trigger_close", "fvg_edge", "trigger_mid"):
                # trigger_close waits for the same break of the line; only the
                # entry after it differs (market at the next open, no retest).
                self.state = ("SETUP", st)
                events.append({"type": "setup", "dt": bar.dt, "side": side,
                               "line": st["line"]})
            else:
                # The rejection candle is the trigger: no break of its far extreme,
                # no retest of that break. `line` becomes the ENTRY price.
                st["breakout_dt"] = bar.dt
                events.append({"type": "setup", "dt": bar.dt, "side": side,
                               "line": st["line"], "entry_mode": self.entry_mode})
                if self.entry_mode == "sweep_close":
                    st.update(line=None, fill_at_open=True, armed_idx=self._bar_i)
                    self.state = ("PENDING", st)
                    events.append({"type": "armed", "dt": bar.dt, **st})
                else:                        # sweep_mid
                    mid = round((bar.h + bar.l) / 2 / self.tick) * self.tick
                    # A limit can only REST on the correct side of the market. If the
                    # rejection candle already closed at/through its own 50% level
                    # (short: close >= mid) the order is MARKETABLE — a broker fills
                    # it immediately, it is not a retrace entry — so it becomes the
                    # same next-bar-open market entry as sweep_close. Measured on
                    # 12 months of NQ: 1.1% of reject_low setups, 24% of reject_high,
                    # and 91.7% of "close" setups are marketable this way (an
                    # expansion candle closes nowhere near its own midpoint).
                    marketable = (bar.c >= mid) if side == "short" else (bar.c <= mid)
                    if marketable:
                        st.update(line=None, fill_at_open=True, armed_idx=self._bar_i)
                        self.state = ("PENDING", st)
                        events.append({"type": "armed", "dt": bar.dt, "marketable": True, **st})
                    else:
                        plan = self._entry_plan(st, mid, list(self.recent))
                        ok, why = (False, "no_swing") if plan is None else self._r_gates(plan["r"])
                        if ok:
                            st.update(line=mid, armed_idx=self._bar_i, **plan)
                            self.mark_r_phantom(st, why)
                            self.state = ("PENDING", st)
                            events.append({"type": "armed", "dt": bar.dt, **st})
                        else:
                            events.append({"type": "rejected", "dt": bar.dt, "reason": why,
                                           "r": 0.0 if plan is None else plan["r"],
                                           "side": side, "line": mid})
                            self.state = None

        return events

    def _arm_on_break(self, st, bar, events) -> None:
        """The SETUP branch's "breakout on close -> stop / R gates / PENDING" step on `bar`
        (the break candle). Shared by the SETUP branch and the line_mode trigger-at-setup
        install (T46.B1, v0.48.0) so the arming logic exists once."""
        if self.entry_mode in ("fvg_edge", "trigger_mid"):
            # K3: the resting order is placed AWAY from the trigger line.
            st["trigger_line"] = st["line"]
            if self.entry_mode == "fvg_edge":
                # the gating gap's near edge: short -> fvg_lo, long -> fvg_hi; when that
                # edge is not beyond the line (the gap starts below/above it) the line stays
                lo, hi = st.get("fvg_lo"), st.get("fvg_hi")
                if st["side"] == "short" and lo is not None:
                    st["line"] = max(st["line"], lo)
                elif st["side"] == "long" and hi is not None:
                    st["line"] = min(st["line"], hi)
            else:
                st["line"] = round((bar.h + bar.l) / 2 / self.tick) * self.tick
        if self.stop_mode in ("protected_swing", "protected_body"):
            ps = st["prot_swing"] if self.stop_mode == "protected_swing" else st["prot_body"]
            buf = self.swing_stop_ticks * self.tick
            sw = ((ps + buf) if st["side"] == "short" else (ps - buf), st.get("prot_swing_dt"))
        elif self.stop_mode == "swing":
            sw = self._swing_stop(st)
        elif self.stop_mode == "swing_entry":
            # PROVISIONAL: the real stop is resolved at the touch (entry_stop).
            # Same scan, anchored at the break bar, so `armed` has numbers.
            pv = self.entry_stop(st, list(self.recent), vp=False)
            sw = (pv["stop"], pv["stop_dt"]) if pv is not None else None
        elif self.stop_mode not in ("protected_swing", "protected_body"):
            sw = None
        swstop, swdt = sw if sw is not None else (None, None)
        # B2 "wick": stop beyond the SETUP candle's own far wick + k ticks.
        wkstop = None
        if self.stop_mode == "wick":
            if st["side"] == "long":
                wkstop = st["setup_wick"] - self.wick_stop_ticks * self.tick
            else:
                wkstop = st["setup_wick"] + self.wick_stop_ticks * self.tick
        if st["side"] == "long":
            if wkstop is not None:
                stop = wkstop
            else:
                stop = swstop if swstop is not None else st["ext"] - self.tick
            r = st["line"] - stop
            tp = self._tp(st["line"], r, "long")
        else:
            if wkstop is not None:
                stop = wkstop
            else:
                stop = swstop if swstop is not None else st["ext"] + self.tick
            r = stop - st["line"]
            tp = self._tp(st["line"], r, "short")
        # which candle defined the stop: setup candle (wick), swing pivot, or extreme bar
        if wkstop is not None:
            stop_dt = st.get("setup_dt")
        elif swstop is not None:
            stop_dt = swdt
        else:
            stop_dt = st.get("ext_dt")
        ok = r > 0 and r >= self._floor()
        reason = None if ok else "below_floor"
        if ok and self.max_r_pts > 0 and r > self.max_r_pts:
            ok, reason = False, "above_cap"
        vol_phantom = False
        if ok and self.max_r_vol_mult > 0 and self.vol_fn is not None:
            v = self.vol_fn()
            if v > 0 and r > self.max_r_vol_mult * v:   # v<=0 => can't judge, allow
                if self.filter_action == "phantom":
                    vol_phantom = True      # T37: arm it, but as a phantom
                else:
                    ok, reason = False, "above_vol_cap"
        if ok and self.extra_arm_filter is not None:
            st_probe = dict(st, stop=stop, r=r, tp=tp)
            if not self.extra_arm_filter(st_probe, bar):
                ok, reason = False, "filter"
        if ok and self.overext_filter and not self._overext_ok(st):
            ok, reason = False, "overext"
        if ok and self.trig_body_min > 0:
            rng = bar.h - bar.l
            if rng <= 0 or abs(bar.c - bar.o) / rng < self.trig_body_min:
                ok, reason = False, "trig_body"
        if ok and self.trig_late_skip_min > 0 and bar.dt.minute + 1 > self.trig_late_skip_min:
            ok, reason = False, "trig_late"
        if ok:
            st.update(stop=stop, r=r, tp=tp, breakout_dt=bar.dt,
                      stop_dt=stop_dt, armed_idx=self._bar_i)
            if vol_phantom and not st.get("phantom"):
                st["phantom"] = "vol_cap"
            self.state = ("PENDING", st)
            events.append({"type": "armed", "dt": bar.dt, **st})
        else:
            events.append({"type": "rejected", "dt": bar.dt, "reason": reason,
                           "r": r, **{k: st[k] for k in ("side", "line")}})
            self.state = None

    # ------------------------------------------------------------------
    def _r_gates(self, r):
        """The R floor/cap checks, shared by every arm path. (ok, reason)."""
        if not (r > 0) or r < self._floor():
            return False, "below_floor"
        if self.max_r_pts > 0 and r > self.max_r_pts:
            return False, "above_cap"
        if self.max_r_vol_mult > 0 and self.vol_fn is not None:
            v = self.vol_fn()
            if v > 0 and r > self.max_r_vol_mult * v:
                if self.filter_action == "phantom":
                    return True, "phantom_vol_cap"      # T37: caller marks st phantom
                return False, "above_vol_cap"
        return True, None

    @staticmethod
    def mark_r_phantom(st, why) -> None:
        """T37: after an ok _r_gates verdict, tag the setup a phantom when the vol cap caught it."""
        if why == "phantom_vol_cap" and not st.get("phantom"):
            st["phantom"] = "vol_cap"

    def _entry_plan(self, st, line, bars):
        """stop/R/TP for an entry taken AT the rejection candle (entry_mode
        sweep_close / sweep_mid), where no breakout bar exists to anchor a stop.

        swing / swing_entry -> the same swing scan the break path uses, against
        this entry price. Otherwise the stop sits beyond the rejection candle's
        OWN far wick (the level it raided): wick_stop_ticks for stop_mode "wick",
        one tick for "extreme" (with no breakout the running extreme IS that
        wick). Returns {stop, r, tp, stop_dt}, or None when no swing qualifies."""
        if self.stop_mode in ("swing", "swing_entry"):
            return self.entry_stop(dict(st, line=line), bars)
        if self.stop_mode in ("protected_swing", "protected_body"):
            ps = st["prot_swing"] if self.stop_mode == "protected_swing" else st["prot_body"]
            buf = self.swing_stop_ticks * self.tick
            if st["side"] == "short":
                stop = ps + buf
                r = stop - line
                tp = self._tp(line, r, "short")
            else:
                stop = ps - buf
                r = line - stop
                tp = self._tp(line, r, "long")
            if not (r > 0):
                return None              # filled already beyond the swing
            plan = {"stop": stop, "r": r, "tp": tp, "stop_dt": st.get("prot_swing_dt")}
            if self.vp_stop_mode != "off":       # T47.VP11 (v0.52.0)
                return self._vp_stop_apply(plan, line, st["side"], bars)
            if self.vp_tp_mode != "off":         # T47.VP10 (v0.50.0)
                plan.update(self._vp_target(line, r, st["side"], bars))
            return plan
        buf = (self.wick_stop_ticks if self.stop_mode == "wick" else 1) * self.tick
        if st["side"] == "long":
            stop = st["setup_wick"] - buf
            r = line - stop
            tp = self._tp(line, r, "long")
        else:
            stop = st["setup_wick"] + buf
            r = stop - line
            tp = self._tp(line, r, "short")
        plan = {"stop": stop, "r": r, "tp": tp, "stop_dt": st["setup_dt"]}
        if self.vp_stop_mode != "off" and r > 0:  # T47.VP11 (v0.52.0)
            return self._vp_stop_apply(plan, line, st["side"], bars)
        if self.vp_tp_mode != "off" and r > 0:   # T47.VP10 (v0.50.0)
            plan.update(self._vp_target(line, r, st["side"], bars))
        return plan

    # ------------------------------------------------------------------
    def _overext_ok(self, st) -> bool:
        """Overextension entry filter (OOS-validated 2026-06-24). Reject when:
          (1) the sweep broke INTO new ~60-bar territory before reverting — i.e.
              for a short the sweep's max high exceeded the prior-60-bar high (or
              for a long the min low broke the prior-60-bar low). Those tend to be
              real breakouts, not reversions (~30-37% WR in both halves); OR
          (2) the entry doesn't sit in the overextended part of the channel
              (channel position <= 0.4 in the sweep direction).
        Returns True to ALLOW the arm; True (allow) when there isn't enough
        history to judge."""
        bars = list(self.recent)            # oldest..newest; newest == break bar
        si = next((i for i, b in enumerate(bars) if b.dt == st["setup_dt"]), None)
        if si is None or si < 10:
            return True                     # not enough prior structure -> allow
        prior = bars[max(0, si - 60):si]    # ~60 bars BEFORE the setup
        chan = bars[max(0, si - 60):]       # prior + sweep..breakout (channel)
        hh, ll = max(b.h for b in chan), min(b.l for b in chan)
        if hh <= ll:
            return True
        if st["side"] == "short":
            if st["ext"] > max(b.h for b in prior):     # new high -> real breakout
                return False
            pos = (st["line"] - ll) / (hh - ll)         # entry near range high?
        else:
            if st["ext"] < min(b.l for b in prior):     # new low -> real breakout
                return False
            pos = 1.0 - (st["line"] - ll) / (hh - ll)   # entry near range low?
        return pos > 0.4

    # ------------------------------------------------------------------
    def _swing_stop(self, st):
        """Trader's rule (2026-06-24): stop at the CLOSEST swing high (short) /
        swing low (long), -/+ 1 tick.

        swing high = a candle whose high is strictly above the high of the
        single candle on EACH side; swing low mirrors with lows. "Closest" =
        most recent: scan backwards from the break bar (newest in self.recent)
        and take the first confirmed pivot that lies BEYOND the entry line,
        looking back no further than the candle just before the setup candle
        (the swing that "creates" the setup). The break bar itself can never be
        a pivot (it has no right neighbour yet — matches the trader's "candle on
        each side"). Returns (stop_price, swing_bar_dt), or None to fall back to
        "extreme".
        """
        bars = list(self.recent)            # oldest..newest; newest == break bar
        if len(bars) < 3:
            return None
        lo_idx = 1                          # never scan index 0 (needs a left neighbour)
        for i, b in enumerate(bars):
            if b.dt == st["setup_dt"]:
                lo_idx = max(1, i - 1)      # allow the candle just before the setup
                break
        line = st["line"]
        for k in range(len(bars) - 2, lo_idx - 1, -1):   # newest pivot first
            c, lft, rgt = bars[k], bars[k - 1], bars[k + 1]
            if st["side"] == "short":
                if c.h > lft.h and c.h > rgt.h and c.h > line:
                    return c.h + self.swing_stop_ticks * self.tick, c.dt
            else:
                if c.l < lft.l and c.l < rgt.l and c.l < line:
                    return c.l - self.swing_stop_ticks * self.tick, c.dt
        return None

    # ------------------------------------------------------------------
    @property
    def last_fvg(self):
        """The most recently FORMED gap of either kind — the single-slot view the
        engine had before 0.30.0, kept so the chart/flag exporters and the gate's
        "any" mode read exactly what they always did."""
        gaps = [g for g in (self.fvg_down, self.fvg_up) if g is not None]
        return max(gaps, key=lambda g: g["dt"]) if gaps else None

    def _fvg_update(self, bar) -> None:
        """Advance BOTH gaps — mark one broken if this candle CLOSED through to its
        far side, else count a wick that reached in as an attempt — then detect a new
        gap with this candle as candle 3 (bars[-3..-1]). A new gap replaces only the
        gap of its OWN direction."""
        self.fvg_down, self.fvg_up = self._fvg_advance(self.fvg_down, self.fvg_up, bar, self.recent)

    @staticmethod
    def _fvg_advance(fvg_down, fvg_up, bar, recent):
        """The body of _fvg_update on explicit state (also used for the K1-5m candles)."""
        for g in (fvg_down, fvg_up):
            if g is None or g["broken"]:
                continue
            if (g["kind"] == "down" and bar.c > g["hi"]) or \
               (g["kind"] == "up" and bar.c < g["lo"]):
                g["broken"] = True
                g["broken_dt"] = bar.dt
            elif (g["kind"] == "down" and bar.h >= g["lo"]) or \
                 (g["kind"] == "up" and bar.l <= g["hi"]):
                g["attempts"] += 1           # reached into the zone, did not close through
        if len(recent) < 3:
            return fvg_down, fvg_up
        c1, c3 = recent[-3], recent[-1]
        if c3.h < c1.l:                      # down move: zone ABOVE price -> shorts
            fvg_down = {"lo": c3.h, "hi": c1.l, "dt": c3.dt, "kind": "down", "broken": False,
                        "attempts": 0, "broken_dt": None}
        elif c3.l > c1.h:                    # up move: zone BELOW price -> longs
            fvg_up = {"lo": c1.h, "hi": c3.l, "dt": c3.dt, "kind": "up", "broken": False,
                      "attempts": 0, "broken_dt": None}
        return fvg_down, fvg_up

    def _inv_alive(self, z, bar) -> bool:
        return z is not None and (bar.dt - z["inv_dt"]).total_seconds() / 60.0 <= self.fvg_inversion_max_age_min

    def _ifvg_features(self, bar, side) -> dict:
        """T46.C2: the inverted zone this candle is judged against (state that PREDATES it)."""
        if self.fvg_inversion_side == "any":
            zs = [z for z in (self.inv_res, self.inv_sup) if self._inv_alive(z, bar)]
            z = max(zs, key=lambda x: x["inv_dt"]) if zs else None
        else:
            z = self.inv_res if side == "short" else self.inv_sup
            z = z if self._inv_alive(z, bar) else None
        if z is None:
            return {"ifvg_in": False, "ifvg_lo": None, "ifvg_hi": None, "ifvg_size": None, "ifvg_age_min": None}
        age = (bar.dt - z["inv_dt"]).total_seconds() / 60.0
        return {"ifvg_in": z["lo"] <= bar.c <= z["hi"] and age >= self.fvg_inversion_min_age_min,
                "ifvg_lo": z["lo"], "ifvg_hi": z["hi"], "ifvg_size": z["hi"] - z["lo"], "ifvg_age_min": age}

    def _inv_advance(self, bar, pre) -> None:
        """T46.C2: kill inverted zones closed back through (or too old), then invert the
        gaps this bar broke for the first time (`pre` = the gaps standing before it)."""
        if self.inv_res is not None and (bar.c > self.inv_res["hi"] or not self._inv_alive(self.inv_res, bar)):
            self.inv_res = None
        if self.inv_sup is not None and (bar.c < self.inv_sup["lo"] or not self._inv_alive(self.inv_sup, bar)):
            self.inv_sup = None
        for g, was_broken in pre:
            if not was_broken and g["broken"]:
                z = {"lo": g["lo"], "hi": g["hi"], "inv_dt": bar.dt, "kind": g["kind"], "gap_dt": g["dt"]}
                if g["kind"] == "up":
                    self.inv_res = z
                else:
                    self.inv_sup = z

    def _fvg_features(self, bar, side) -> dict:
        """How this candle sits relative to the gap it is judged against.

        fvg_side_mode "directional" (trader, 2026-09-23): a SHORT is judged against
        the DOWN-move gap above price, a LONG against the UP-move gap below it.
        "any" (default, pre-0.30.0): the most recently formed gap of either kind,
        where `side` only fixed which edge "eaten" was measured from.
        Always returns the full feature dict (None values = no usable gap)."""
        return self._fvg_feat_from(bar, side, self.fvg_down, self.fvg_up)

    def _fvg_feat_from(self, bar, side, fvg_down, fvg_up) -> dict:
        """_fvg_features on explicit gaps (also used for the K1-5m candles)."""
        if self.fvg_side_mode == "directional":
            g = fvg_down if side == "short" else fvg_up
        else:
            gaps = [x for x in (fvg_down, fvg_up) if x is not None]
            g = max(gaps, key=lambda x: x["dt"]) if gaps else None
        out = {"fvg_in": False, "fvg_tested": False, "fvg_kind": None, "fvg_lo": None, "fvg_hi": None,
               "fvg_size": None, "fvg_eaten": None, "fvg_wick_broke": None, "fvg_age_min": None,
               "fvg_attempts": None}
        if g is None or g["broken"]:
            return out
        out["fvg_kind"], out["fvg_lo"], out["fvg_hi"] = g["kind"], g["lo"], g["hi"]
        out["fvg_attempts"] = g["attempts"]
        size = g["hi"] - g["lo"]
        if size <= 0:
            return out
        out["fvg_size"] = size
        out["fvg_age_min"] = (bar.dt - g["dt"]).total_seconds() / 60.0
        if side == "short":
            out["fvg_in"] = g["lo"] <= bar.c <= g["hi"]
            # fvg_tested (trader, 2026-09-23): "the setup candle TESTS the gap but
            # does not BREAK it" — the WICK reached into the zone and the CLOSE did
            # not pass through the far edge. Strictly WIDER than fvg_in: a candle
            # that pokes into the gap and closes back out on the NEAR side (the
            # cleanest rejection there is) counts here and does not count as fvg_in.
            out["fvg_tested"] = bar.h >= g["lo"] and bar.c <= g["hi"]
            out["fvg_eaten"] = (bar.c - g["lo"]) / size
            out["fvg_wick_broke"] = bar.h > g["hi"]
        else:
            out["fvg_in"] = g["lo"] <= bar.c <= g["hi"]
            out["fvg_tested"] = bar.l <= g["hi"] and bar.c >= g["lo"]
            out["fvg_eaten"] = (g["hi"] - bar.c) / size
            out["fvg_wick_broke"] = bar.l < g["lo"]
        return out

    def _fvg_reject(self, f) -> str | None:
        """None = passes the FVG gates (or gates off); else the reason."""
        if not (self.fvg_filter or self.fvg_max_eaten > 0 or self.fvg_min_size_pts > 0
                or self.fvg_reject_wick_break or self.fvg_min_attempts > 0
                or self.fvg_max_attempts != 0):
            return None
        if self.fvg_mode == "test":
            if not f["fvg_tested"]:
                return "fvg_not_tested"
        elif not f["fvg_in"]:
            return "not_in_fvg"
        if self.fvg_max_eaten > 0 and f["fvg_eaten"] > self.fvg_max_eaten:
            return "eaten_too_much"
        if self.fvg_min_size_pts > 0 and f["fvg_size"] < self.fvg_min_size_pts:
            return "gap_too_small"
        if self.fvg_reject_wick_break and f["fvg_wick_broke"]:
            return "wick_broke"
        if self.fvg_min_attempts > 0 and f["fvg_attempts"] < self.fvg_min_attempts:
            return "too_few_attempts"
        if self.fvg_max_attempts != 0 and f["fvg_attempts"] > max(self.fvg_max_attempts, 0):
            return "too_many_attempts"
        return None

    # ------------------------------------------------------------------
    def _protected_swing(self, side, bars=None) -> dict:
        """T27 section 2: the up-close (short) / down-close (long) run ending at the
        setup candle (self.recent[-1]) if it is one, else at the candle before it.
        prot_swing = the extreme over that run plus the setup candle (no run -> the
        setup candle's own extreme); cisd_level = the run's lowest low (short) /
        highest high (long), None with no run."""
        bars = list(self.recent) if bars is None else bars
        s = bars[-1]
        up = (lambda b: b.c > b.o) if side == "short" else (lambda b: b.c < b.o)
        if up(s):
            end = len(bars) - 1
        elif len(bars) >= 2 and up(bars[-2]):
            end = len(bars) - 2
        else:
            end = None
        if end is None:
            return {"prot_swing": s.h if side == "short" else s.l, "prot_swing_dt": s.dt,
                    "prot_body": max(s.o, s.c) if side == "short" else min(s.o, s.c),
                    "cisd_run_len": None, "cisd_level": None, "ob_open": None}
        k = end
        while k - 1 >= 0 and up(bars[k - 1]):
            k -= 1
        run, ext = bars[k:end + 1], bars[k:end + 1] + ([s] if end != len(bars) - 1 else [])
        pick = max(ext, key=lambda b: b.h) if side == "short" else min(ext, key=lambda b: b.l)
        return {"prot_swing": pick.h if side == "short" else pick.l, "prot_swing_dt": pick.dt,
                "prot_body": max(pick.o, pick.c) if side == "short" else min(pick.o, pick.c),
                "cisd_run_len": len(run),
                "cisd_level": min(b.l for b in run) if side == "short" else max(b.h for b in run),
                "ob_open": bars[k].o}

    def _tp(self, line, r, side):
        """TP price: line -/+ tp_r_mult * R; tp_r_mult 0 -> unreachable (no target)."""
        if self.tp_vol_mult > 0:
            v = self._vol()
            if v > 0:
                d = max(self.tick, round(self.tp_vol_mult * v / self.tick) * self.tick)
                return line - d if side == "short" else line + d
        if self.tp_r_mult == 0:
            return float("-inf") if side == "short" else float("inf")
        if self.tp_r_mult == 1.0:
            return line - r if side == "short" else line + r     # bit-identical to pre-0.42
        return line - self.tp_r_mult * r if side == "short" else line + self.tp_r_mult * r

    # ------------------------------------------------------------------ T36 helpers
    FLOW_KEYS = ("n_same", "n_opp", "w_same", "l_same", "w_opp", "l_opp")

    @classmethod
    def _flow_rec(cls, f) -> dict:
        return {f"flow_{k}": (None if f is None else f[k]) for k in cls.FLOW_KEYS}

    def _flow_reject(self, f):
        """None = passes the setup-flow gate (or gate off); else the reason."""
        g, k = self.setup_flow_gate, self.setup_flow_min
        if g == "off" or f is None:
            return None
        if g == "opp_flow":
            return "opp_flow" if f["n_opp"] >= k else None
        if g == "same_flow":
            return "same_flow" if f["n_same"] >= k else None
        if g == "same_loss":
            return "same_loss" if (f["l_same"] >= k and f["w_same"] == 0) else None
        return "opp_win" if (f["w_opp"] >= k and f["l_opp"] == 0) else None

    def _day_update(self, bar) -> None:
        """K2: trading day = 18:00 ET -> 17:00 ET; prev = the last completed day with bars."""
        a = bar.dt.replace(hour=18, minute=0, second=0, microsecond=0)
        start = a if a <= bar.dt else a - timedelta(days=1)
        d = self._day
        if d["start"] != start:
            if d["start"] is not None:
                d["prev"] = (d["h"], d["l"])
            d.update(start=start, h=bar.h, l=bar.l)
        else:
            d["h"], d["l"] = max(d["h"], bar.h), min(d["l"], bar.l)

    def _c2_applies(self, dt) -> bool:
        if not self._c2_wins:
            return True
        m = dt.hour * 60 + dt.minute
        return any((lo <= m < hi) if lo <= hi else (m >= lo or m < hi) for lo, hi in self._c2_wins)

    def _htf_start(self, dt):
        tf, sh = self.htf_c2_tf_min, self.htf_c2_anchor_min
        if tf <= 60:
            m = dt.replace(second=0, microsecond=0) - timedelta(minutes=sh)
            return m - timedelta(minutes=m.minute % tf) + timedelta(minutes=sh)
        anchor = dt.replace(hour=18, minute=0, second=0, microsecond=0) + timedelta(minutes=sh)
        if anchor > dt:
            anchor -= timedelta(days=1)
        k = int((dt - anchor).total_seconds() // 60) // tf
        return anchor + timedelta(minutes=k * tf)

    def _htf_update(self, bar) -> None:
        """Fold this completed 1m bar into the forming htf candle; on a new htf start
        the previous one becomes the completed reference (same as T26's c2_60)."""
        h, s = self._htf, self._htf_start(bar.dt)
        if h["start"] != s:
            if h["start"] is not None:
                h["prev"] = (h["h"], h["l"])
                h["prev2_full"] = h.get("prev_full")
                h["prev_full"] = (h["o"], h["h"], h["l"], h["c"])
            h.update(start=s, h=bar.h, l=bar.l, o=bar.o, c=bar.c)
        else:
            h["h"], h["l"], h["c"] = max(h["h"], bar.h), min(h["l"], bar.l), bar.c

    def _htf_c2(self, bar, side):
        """True/False = this setup sits in an htf C2 of its own direction; None = no
        previous completed htf candle yet."""
        prev = self._htf["prev"]
        if prev is None:
            return None
        if side == "short":
            return self._htf["h"] > prev[0] and bar.c < prev[0]
        return self._htf["l"] < prev[1] and bar.c > prev[1]

    # ------------------------------------------------------------------ T32 helpers
    def _floor(self) -> float:
        """V1: the R floor — max(min_r_pts, min_r_vol_mult * vol24); vol24 <= 0 -> min_r_pts."""
        if self.min_r_vol_mult > 0:
            v = self._vol()
            if v > 0:
                return max(self.min_r_pts, self.min_r_vol_mult * v)
        return self.min_r_pts

    # ------------------------------------------------------------------ T33 helpers
    def _vol(self) -> float:
        """The vol the T32 vol-relative options read (vol_measure); 0 = not ready."""
        if self.vol_measure == "tr120":
            return sum(self._tr120) / len(self._tr120) if len(self._tr120) == 120 else 0.0
        if self.vol_measure == "pdr":
            p = self._day.get("prev")
            return (p[0] - p[1]) if p is not None else 0.0
        return self.vol_fn() if self.vol_fn is not None else 0.0

    def _wick_applies(self, dt) -> bool:
        if not self._wick_wins:
            return True
        m = dt.hour * 60 + dt.minute
        return any((lo <= m < hi) if lo <= hi else (m >= lo or m < hi) for lo, hi in self._wick_wins)

    def _key_level_ok(self, bar, side) -> bool:
        """T33.A3o: was a pool level raided (forming clock hour / the setup bar) with the
        setup closing back inside it? Empty pool -> True (stands down)."""
        pool = []
        if self._day.get("prev") is not None:
            pool.append(self._day["prev"])
        pool += [d["last"] for d in self._sess.values() if d["last"] is not None]
        if not pool:
            return True
        k = self._kl_hour
        if side == "short":
            ext = k["h"] if self.key_level_filter == "htf" else bar.h
            return any(ext > hi and bar.c < hi for hi, _ in pool)
        ext = k["l"] if self.key_level_filter == "htf" else bar.l
        return any(ext < lo and bar.c > lo for _, lo in pool)

    _SESS_WINS = {"asia": (1200, 1440), "london": (120, 570), "ny": (570, 960)}

    def _sess_update(self, bar) -> None:
        """A3: running range of each session while it trades; at its first bar outside the
        window the range becomes `last` (the completed level set)."""
        m = bar.dt.hour * 60 + bar.dt.minute
        for k, (lo, hi) in self._SESS_WINS.items():
            d = self._sess[k]
            if lo <= m < hi:
                if d["cur"] is None:
                    d["cur"] = [bar.h, bar.l]
                else:
                    d["cur"][0], d["cur"][1] = max(d["cur"][0], bar.h), min(d["cur"][1], bar.l)
            elif d["cur"] is not None:
                d["last"], d["cur"] = tuple(d["cur"]), None

    def key_levels(self):
        """A3 pool standing before the current bar: [(name, high, low), ...]."""
        out = []
        if self.sweep_ref == "session_level" and self._day.get("prev") is not None:
            out.append(("pd", self._day["prev"][0], self._day["prev"][1]))
        for k, d in self._sess.items():
            if d["last"] is not None:
                out.append((k, d["last"][0], d["last"][1]))
        return out

    def _level_sweep(self, prev, cur):
        """A3: which side (if any) `cur` sets up by raiding a key level (see sweep_ref)."""
        up = dn = 0.0
        for _, hi, lo in self.key_levels():
            if prev.h < hi and cur.o < hi and cur.h > hi and cur.c < hi:
                up = max(up, cur.h - hi)
            if prev.l > lo and cur.o > lo and cur.l < lo and cur.c > lo:
                dn = max(dn, lo - cur.l)
        if up > 0 and dn > 0:
            if up == dn:
                return None
            return "short" if up > dn else "long"
        if up > 0:
            return "short"
        if dn > 0:
            return "long"
        return None

    @staticmethod
    def _fold(h, start, hi, lo) -> None:
        """Fold one 1m (hi, lo) into the forming candle h (hi None = no data this minute)."""
        if h["start"] != start:
            if h["start"] is not None:
                h["prev"] = (h["h"], h["l"]) if h["h"] is not None else None
            h.update(start=start, h=None, l=None)
        if hi is not None:
            h["h"] = hi if h["h"] is None else max(h["h"], hi)
            h["l"] = lo if h["l"] is None else min(h["l"], lo)

    def _es_htf_update(self, bar) -> None:
        """SMT-1h: fold this bar into NQ's and ES's forming smt_htf_tf_min candles (clock aligned)."""
        tf = self.smt_htf_tf_min
        m = bar.dt.replace(second=0, microsecond=0)
        start = m - timedelta(minutes=m.minute % tf)
        es = self._smt_fn(bar.dt, bar.dt)
        self._fold(self._nq_smt, start, bar.h, bar.l)
        self._fold(self._es_htf, start, es[0] if es else None, es[1] if es else None)

    def _smt_htf_ok(self, side) -> bool:
        """SMT-1h: NQ's forming htf candle took the previous one's high (short) and ES's did not."""
        n = self._nq_smt
        prev = n["prev"]
        if prev is None or n["h"] is None:
            return False                         # no NQ reference -> no divergence to read
        nq = (n["h"] > prev[0]) if side == "short" else (n["l"] < prev[1])
        if not nq:
            return False
        e = self._es_htf
        if e["prev"] is None or e["h"] is None:
            return True                          # missing ES data -> pass (as N3)
        return (e["h"] <= e["prev"][0]) if side == "short" else (e["l"] >= e["prev"][1])

    def _ltf_update(self, bar):
        """K1-5m: fold the 1m bar into the forming N-minute candle (clock aligned). Returns the
        candle COMPLETED by this bar (its last minute closed, or a new bucket started), else None.
        On completion the candle is judged against the N-minute gaps that predate it, then it
        forms / breaks gaps for the candles after it (same order as the 1m FVG)."""
        from types import SimpleNamespace
        n, L = self.iccisd_ltf_min, self._ltf
        start = bar.dt.replace(second=0, microsecond=0)
        start -= timedelta(minutes=start.minute % n)
        done = None
        if L["cur"] is not None and L["key"] != start:
            done = L["cur"]                      # bucket ended without its last minute
            L["cur"] = None
        if L["cur"] is None:
            L["cur"] = SimpleNamespace(dt=start, o=bar.o, h=bar.h, l=bar.l, c=bar.c, end=bar.dt)
            L["key"] = start
        else:
            c = L["cur"]
            c.h, c.l, c.c, c.end = max(c.h, bar.h), min(c.l, bar.l), bar.c, bar.dt
        if done is None and bar.dt.minute % n == n - 1:
            done, L["cur"] = L["cur"], None
        if done is not None:
            gd, gu = (self.fvg_down, self.fvg_up) if self.iccisd_ltf_fvg == "1m" else (L["down"], L["up"])
            L["feat"] = {sd: self._fvg_feat_from(done, sd, gd, gu) for sd in ("short", "long")}
            L["bars"].append(done)
            L["down"], L["up"] = self._fvg_advance(L["down"], L["up"], done, L["bars"])
        return done

    def _ltf_install(self, bar, C, consumed) -> list:
        """K1-5m: the IC-CISD setup on the completed N-minute candle C (see iccisd_ltf_min)."""
        if C is None or consumed:
            return []
        cs = list(self._ltf["bars"])
        if len(cs) < 2 or cs[-1] is not C:
            return []
        side = sweep_of(cs[-2], C, self.sweep_mode)
        if side is None:
            return []
        dline = C.h if side == "long" else C.l

        def filt(gate, why):
            return [{"type": "setup_filtered", "dt": bar.dt, "side": side, "line": dline,
                     "gate": gate, "why": why}]
        fvg = self._ltf["feat"][side]
        why = self._fvg_reject(fvg)
        if why is not None:
            return filt("fvg_ltf", why)
        c2_htf = self._htf_c2(C, side) if self.htf_c2_tf_min > 0 else None
        if self.htf_c2_filter and not c2_htf and self._c2_applies(bar.dt):
            return filt("htf_c2", "no_htf_c2")
        P, PP = self._htf.get("prev_full"), self._htf.get("prev2_full")
        if P is None or PP is None:
            return filt("iccisd", "no_htf_history")
        rev = (P[1] > PP[1] and P[3] < PP[1]) if side == "short" else (P[2] < PP[2] and P[3] > PP[2])
        ho = self._htf["o"]
        if not rev:
            return filt("iccisd", "prev_htf_not_reversal")
        if not ((C.c > ho) if side == "short" else (C.c < ho)):
            return filt("iccisd", "not_in_tspot")
        ext_phantom = None
        if self.ext_flags is not None:
            lab = self.ext_flags.match(side, bar.dt)
            if lab is not None:
                if self.filter_action != "phantom":
                    return filt("ext_flag", lab)
                ext_phantom = f"ext_flag:{lab}"
        if self.skip_prob > 0 and self._skip_rng.random() < self.skip_prob:
            return filt("random", "random_skip")
        rng = self._htf["h"] - self._htf["l"]
        tspot_depth = (((C.c - ho) if side == "short" else (ho - C.c)) / rng) if rng > 0 else None
        ps = self._protected_swing(side, cs)
        out = []
        if self.state and self.state[0] == "PENDING":
            out.append({"type": "pending_replaced", "dt": bar.dt, "old_side": self.state[1]["side"]})
        st = {"side": side,
              "line": ps["cisd_level"] if ps["cisd_level"] is not None else dline,
              "ext": C.l if side == "long" else C.h,
              "setup_wick": C.l if side == "long" else C.h,
              "ext_dt": bar.dt, "swing_count": None, **(fvg or {}),
              "ema_dist": None, "ema2_dist": None,
              "liq_swept": None, "liq_level": None, "liq_sweep_age": None,
              "c2_htf": c2_htf, **ps, "tspot_depth": tspot_depth, "c3_htf": True,
              "ltf_dt": C.dt, "setup_dt": bar.dt, "breakout_dt": None}
        if ext_phantom is not None:
            st["phantom"] = ext_phantom
        self.state = ("SETUP", st)
        out.append({"type": "setup", "dt": bar.dt, "side": side, "line": st["line"]})
        return out

    def nearest_prior_swing(self, side):
        """The most recent CONFIRMED swing pivot BEFORE the setup candle.

        The setup candle is self.recent[-1] (already appended by on_bar). A pivot is
        a candle whose high (short) / low (long) is strictly beyond the single candle
        on EACH side — the same definition _swing_stop / entry_stop / swing_pivots
        use. CAUSALITY: a pivot only exists once its RIGHT neighbour has closed, so
        the pivot centre can be no later than setup-2 (index n-3), whose right
        neighbour is the last completed bar before the setup candle. No lookback
        limit beyond the rolling self.recent buffer. Returns the pivot bar, or None.
        """
        bars = list(self.recent)
        n = len(bars)
        if n < 4:
            return None
        for k in range(n - 3, 0, -1):            # centre <= setup-2, down to index 1
            c, lft, rgt = bars[k], bars[k - 1], bars[k + 1]
            if side == "short":
                if c.h > lft.h and c.h > rgt.h:
                    return c
            else:
                if c.l < lft.l and c.l < rgt.l:
                    return c
        return None

    def _setup_wick_reject(self, bar, side):
        """The setup_wick_rule gate. Returns (reason_or_None, swing_bar_or_None)."""
        sw = self.nearest_prior_swing(side)
        if sw is None:
            return "no_swing", None
        if self.setup_wick_rule == "longer":
            if side == "short":
                mine, theirs = bar.h - max(bar.o, bar.c), sw.h - max(sw.o, sw.c)
            else:
                mine, theirs = min(bar.o, bar.c) - bar.l, min(sw.o, sw.c) - sw.l
            return (None if mine > theirs else "wick_not_longer"), sw
        ok = (bar.h > sw.h) if side == "short" else (bar.l < sw.l)
        return (None if ok else "not_beyond_swing"), sw

    # ------------------------------------------------------------------
    def _swing_count(self, bar, side) -> int:
        return len(self.swing_pivots(bar, side, self.swing_count_window_min))

    def swing_pivots(self, bar, side, window_min: int) -> list:
        """The swing-high candles (short) / swing-low candles (long) inside the
        last `window_min` minutes BEFORE the setup candle `bar` that the setup
        candle closed beyond — the candles the swing-count gate counts. `bar` is
        the newest entry in self.recent. A pivot needs a right neighbour that is
        itself before the setup candle (the setup candle can never confirm one:
        it closed beyond the previous candle's extreme, so it is higher/lower).
        Returns the pivot bars, newest first (charts use the same list)."""
        bars = list(self.recent)
        n = len(bars)
        if n < 4:
            return []
        cutoff = bar.dt - timedelta(minutes=window_min)
        out = []
        for k in range(n - 3, 0, -1):            # centre <= setup-2, down to index 1
            c = bars[k]
            if c.dt < cutoff:
                break
            lft, rgt = bars[k - 1], bars[k + 1]
            if side == "short":
                if c.h > lft.h and c.h > rgt.h and c.h < bar.c:
                    out.append(c)
            else:
                if c.l < lft.l and c.l < rgt.l and c.l > bar.c:
                    out.append(c)
        return out

    # ------------------------------------------------------------------ T47.VP13 (v0.51.0)

    def _vpb_dev(self, bar):
        """The completed bars of the current Globex day up to `bar` (the E.1 anchor: the day of the
        next bar's first minute), read backwards from the deque (no copy of the whole buffer)."""
        from src.volume_profile import globex_day_start
        start = globex_day_start(bar.dt + timedelta(minutes=1))
        dev = []
        for b in reversed(self.recent):
            if b.dt < start:
                break
            dev.append(b)
        dev.reverse()
        return dev

    @staticmethod
    def vpb_profile(dev, tick: float = 0.25):
        """volume_profile.build_profile's own computation (histogram + Profile, uniform) on plain arrays."""
        import numpy as np
        from src.volume_profile import histogram, Profile
        v = np.array([float(getattr(b, "v", 0.0) or 0.0) for b in dev])
        if len(dev) == 0 or v.sum() <= 0:
            return None
        prices, vols = histogram(np.array([b.h for b in dev], float), np.array([b.l for b in dev], float),
                                 np.array([b.c for b in dev], float), v, tick, "uniform")
        return Profile(prices, vols, dev[0].dt, dev[-1].dt)

    def _vpb_levels(self, bar):
        """(orders {"short","long"} | None, info) at the close of `bar` — PREREG_E §E.2 steps 1-3."""
        dev = self._vpb_dev(bar)
        info = {"n_bars": len(dev), "shape": None}
        if len(dev) < self.vp_bal_min_bars:
            info["why"] = "min_bars"
            return None, info
        prof = self.vpb_profile(dev, self.tick)
        if prof is None:
            info["why"] = "no_volume"
            return None, info
        rng = prof.high - prof.low
        pos = (prof.poc - prof.low) / rng if rng > 0 else 0.5
        shape = prof.shape(self.vp_bal_band)
        info.update(shape=shape, pos=pos, poc=prof.poc, vah=prof.vah, val=prof.val, hi=prof.high, lo=prof.low)
        if shape != "D":
            info["why"] = "shape"
            return None, info
        d = round(self.vp_bal_shift_frac * (prof.vah - prof.val) / self.tick) * self.tick
        rec = {"vpb_shape_pos": pos, "vpb_vah": prof.vah, "vpb_val": prof.val, "vpb_rng_hi": prof.high,
               "vpb_rng_lo": prof.low, "vpb_n_bars": len(dev)}
        orders, floor = {}, self._floor()
        for side in ("short", "long"):
            if side == "short":
                line, stop = prof.vah + d, prof.high + self.vp_bal_stop_pts
                r = stop - line
                tp = prof.val if self.vp_bal_target == "edge" else line - r
                ok_tp = tp < line
            else:
                line, stop = prof.val - d, prof.low - self.vp_bal_stop_pts
                r = line - stop
                tp = prof.vah if self.vp_bal_target == "edge" else line + r
                ok_tp = tp > line
            if not (r > 0) or r < floor:
                self.vpb_stats[f"floor_{side}"] += 1
                orders[side] = None
            elif not ok_tp:
                self.vpb_stats[f"no_target_{side}"] += 1
                orders[side] = None
            else:
                orders[side] = {"side": side, "line": line, "stop": stop, "r": r, "tp": tp,
                                "setup_dt": bar.dt, "breakout_dt": None, "stop_dt": None, **rec}
        info["why"] = "placed" if any(orders.values()) else "floor"
        return (orders if any(orders.values()) else None), info

    def vpb_note_exit(self, exit_dt, rr) -> None:
        """T47.VP-F (v0.55.0): the engine reports a closed vp_balance position; a losing exit (rr < 0) counts
        toward vp_bal_stop_after_loss for the Globex day of the exit."""
        if rr < 0:
            from src.volume_profile import globex_day_start
            d = globex_day_start(exit_dt)
            self._vpb_losses[d] = self._vpb_losses.get(d, 0) + 1

    def _vpb_on_bar(self, bar, prev, in_session) -> list:
        """T47.VP13 per completed bar: fill check of the orders resting during `bar`, then the
        orders for the next bar (see the vp_balance comment block in __init__)."""
        from src.volume_profile import globex_day_start
        ev: list[dict] = []
        S = self.vpb_stats
        night = globex_day_start(bar.dt)
        if night != self._vpb_night:
            self._vpb_night, self._vpb_n_place = night, 0
        N = self.vpb_nights.setdefault(night, {"bars_eval": 0, "bars_D": 0, "placements": 0, "fills": 0,
                                               "both_touch": 0})
        resting = self._vpb_orders
        gap = prev is not None and (bar.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN)
        if prev is None or gap or not in_session:
            if resting is not None:
                ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "gap" if gap else "window"})
            self._vpb_orders = None
            return ev
        filled = False
        if resting is not None and self.ext_flat and not self.ext_just_closed:
            s, l = resting.get("short"), resting.get("long")
            hs = s is not None and bar.h >= s["line"]
            hl = l is not None and bar.l <= l["line"]
            if hs and hl:
                S["both_touch"] += 1
                N["both_touch"] += 1
                ev.append({"type": "vpb_both_touch", "dt": bar.dt, "short": s["line"], "long": l["line"]})
            elif hs or hl:
                o = dict(s if hs else l)
                # v0.51.1 (PREREG_E §E.2 ruling 1): the level when the fill bar opens inside it, else
                # the OPEN (gap through); stop kept, R / target recomputed from the actual fill price
                # and the R floor applied to the actual R.
                gap_through = (bar.o >= o["line"]) if hs else (bar.o <= o["line"])
                if gap_through:
                    px = bar.o
                    r = (o["stop"] - px) if hs else (px - o["stop"])
                    o.update(vpb_gap_fill=1, vpb_gap_pts=abs(px - o["line"]), line=px, r=r)
                    if self.vp_bal_target == "1r":
                        o["tp"] = (px - r) if hs else (px + r)
                else:
                    o.update(vpb_gap_fill=0, vpb_gap_pts=0.0)
                ok_tp = (o["tp"] < o["line"]) if hs else (o["tp"] > o["line"])
                if not (o["r"] > 0) or o["r"] < self._floor() or not ok_tp:
                    S["reject_floor_gap"] += 1
                    ev.append({"type": "vpb_reject_floor_gap", "dt": bar.dt, "side": o["side"], "line": o["line"],
                               "r": o["r"], "gap_pts": o["vpb_gap_pts"]})
                    self._vpb_orders = None                # the order traded (gapped through): consumed
                else:
                    if gap_through:
                        S["gap_fill"] += 1
                    N["fills"] += 1
                    ev.append({"type": "touch", "dt": bar.dt, "bar": bar, **o,
                               "vpb_orders_night": self._vpb_n_place,
                               "vpb_losses_day": self._vpb_losses.get(night, 0)})
                    self._vpb_orders = None
                    filled = True
        if filled or not self.ext_flat:
            if self._vpb_orders is not None:
                ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "in_position"})
            self._vpb_orders = None
            return ev
        if self.vp_bal_stop_after_loss > 0 and self._vpb_losses.get(night, 0) >= self.vp_bal_stop_after_loss:
            # v0.55.0: the day's loss cap is reached -> no further orders until the next Globex day
            S["loss_cap_bars"] += 1
            if self._vpb_orders is not None:
                ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "loss_cap"})
            self._vpb_orders = None
            return ev
        S["bars_eval"] += 1
        N["bars_eval"] += 1
        new, info = self._vpb_levels(bar)
        S[f"why_{info['why']}"] += 1
        if info.get("shape") == "D":
            S["bars_D"] += 1
            N["bars_D"] += 1
        if new is None:
            if self._vpb_orders is not None:
                ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": info["why"]})
            self._vpb_orders = None
            return ev
        old = self._vpb_orders
        # v0.51.1 (ruling 1): a side rests only while the close is strictly INSIDE value for it and on the
        # near side of its own order level (short: c < VAH and c < line; long: c > VAL and c > line —
        # identical at shift 0); otherwise it is not placed and a resting order on it is cancelled.
        c = bar.c

        def inside(side, line):
            return (c < info["vah"] and c < line) if side == "short" else (c > info["val"] and c > line)
        if self.vp_bal_orders == "frozen" and old is not None:
            kept = {}
            for side in ("short", "long"):
                p = old.get(side)
                if p is not None and not inside(side, p["line"]):
                    S[f"outside_{side}"] += 1
                    ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "outside", "side": side})
                    p = None
                kept[side] = p
            self._vpb_orders = kept if any(kept.values()) else None
            return ev                                   # frozen: keep the first levels (minus outside sides)
        for side in ("short", "long"):
            o = new[side]
            if o is not None and not inside(side, o["line"]):
                S[f"outside_{side}"] += 1
                new[side] = None
                if (old or {}).get(side) is not None:
                    ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "outside", "side": side})
                    old = {**old, side: None}
        if not any(new.values()):
            self._vpb_orders = None
            return ev
        out = {}
        for side in ("short", "long"):
            o, p = new[side], (old or {}).get(side)
            if o is not None and p is not None and (o["line"], o["stop"], o["tp"]) == (p["line"], p["stop"], p["tp"]):
                out[side] = {**o, "setup_dt": p["setup_dt"]}   # unchanged level: same order (setup_dt kept,
                continue                                        # the profile record refreshed)
            out[side] = o
            if o is not None:
                self._vpb_n_place += 1
                N["placements"] += 1
                S["placements"] += 1
                ev.append({"type": "vpb_place", "dt": bar.dt, "side": side, "line": o["line"], "stop": o["stop"],
                           "tp": o["tp"], "r": o["r"], "poc": info["poc"], "vah": info["vah"], "val": info["val"],
                           "hi": info["hi"], "lo": info["lo"], "pos": info["pos"], "n_bars": info["n_bars"]})
            elif p is not None:
                ev.append({"type": "vpb_cancel", "dt": bar.dt, "reason": "side_floor", "side": side})
        self._vpb_orders = out
        return ev

    # ------------------------------------------------------------------
    def entry_stop(self, st, bars, vp: bool = True):
        """stop_mode="swing_entry": the trader's stop, decided at the ENTRY.

        `bars` = completed bars, oldest..newest, the newest being the LAST
        COMPLETED bar before the entry candle (the entry candle itself is still
        forming when the resting order fills, so it can never confirm a pivot).
        Scan back from the newest possible pivot centre (bars[-2], confirmed by
        bars[-1]) with NO lookback limit and take the FIRST swing high (short) /
        swing low (long) that lies beyond the entry price: a candle whose
        high/low strictly exceeds its single neighbour on each side. Stop =
        pivot -/+ swing_stop_ticks ticks; TP = 1R. Returns a dict
        {stop, r, tp, stop_dt} to merge into the setup, or None when no such
        pivot exists in `bars` (caller declines the entry).

        Shared by PaperSimEngine (bar touch) and HybridTickEngine (tick touch),
        which both hand in the bars before the entry bar — RULE 2.

        vp (T47.VP10, v0.50.0): with vp_tp_mode on, the target is re-decided here by
        _vp_target (the fill); vp=False for the provisional break-bar call and the T36
        shadow ledger.
        """
        self.last_stop_reject = "no_swing"
        n = len(bars)
        if n < 3:
            return None
        line, buf = st["line"], self.swing_stop_ticks * self.tick
        for k in range(n - 2, 0, -1):            # newest pivot first, down to index 1
            c, lft, rgt = bars[k], bars[k - 1], bars[k + 1]
            if st["side"] == "short":
                if c.h > lft.h and c.h > rgt.h and c.h > line:
                    stop = c.h + buf
                    r = stop - line
                    res = {"stop": stop, "r": r, "tp": self._tp(line, r, "short"), "stop_dt": c.dt}
                    if vp and self.vp_stop_mode != "off":
                        return self._vp_stop_apply(res, line, "short", bars)
                    if vp and self.vp_tp_mode != "off":
                        res.update(self._vp_target(line, r, "short", bars))
                    return res
            else:
                if c.l < lft.l and c.l < rgt.l and c.l < line:
                    stop = c.l - buf
                    r = line - stop
                    res = {"stop": stop, "r": r, "tp": self._tp(line, r, "long"), "stop_dt": c.dt}
                    if vp and self.vp_stop_mode != "off":
                        return self._vp_stop_apply(res, line, "long", bars)
                    if vp and self.vp_tp_mode != "off":
                        res.update(self._vp_target(line, r, "long", bars))
                    return res
        return None

    # ------------------------------------------------------------------ T47.VP10 (v0.50.0)
    @staticmethod
    def vp_profile(bars, tick: float = 0.25):
        """volume_profile.build_profile of a list of completed bars (.dt .h .l .c, volume .v;
        a bar without .v counts 0). None when empty / no volume."""
        if not bars:
            return None
        import pandas as pd
        from src.volume_profile import build_profile
        df = pd.DataFrame({"high": [b.h for b in bars], "low": [b.l for b in bars],
                           "close": [b.c for b in bars],
                           "volume": [float(getattr(b, "v", 0.0) or 0.0) for b in bars]},
                          index=pd.DatetimeIndex([b.dt for b in bars]))
        return build_profile(df, tick=tick)

    @staticmethod
    def vp_dev_bars(bars):
        """The bars of the current Globex day (dt >= its 18:00). The day is that of the entry
        candle's first possible minute, bars[-1].dt + 1 min (bars = completed bars before it)."""
        if not bars:
            return []
        from src.volume_profile import globex_day_start
        start = globex_day_start(bars[-1].dt + timedelta(minutes=1))
        i = len(bars)
        while i > 0 and bars[i - 1].dt >= start:
            i -= 1
        return list(bars[i:])

    @staticmethod
    def vp_prior_rth_bars(bars):
        """The prior cash session's 09:30-15:59 bars (the most recent one completed by the entry
        candle's first possible minute; days with < 60 such bars are skipped as in
        volume_profile.window). None when the slice is not fully inside `bars`."""
        if not bars:
            return None
        from datetime import datetime as _dtm, time as _t
        t = bars[-1].dt + timedelta(minutes=1)
        d = t.date() if t.time() >= _t(16, 0) else t.date() - timedelta(days=1)
        for _ in range(10):
            s, e = _dtm.combine(d, _t(9, 30)), _dtm.combine(d, _t(16, 0))
            if bars[0].dt > s:
                return None                    # the buffer does not reach this session's open
            sl = [b for b in bars if s <= b.dt < e]
            if len(sl) >= 60:
                return sl
            d -= timedelta(days=1)
        return None

    def vp_candidates(self, line, side, bars):
        """(dev profile, sorted candidate prices strictly beyond the line in the trade's direction)
        for vp_tp_cands. The profile returned is the dev one (None for "prior")."""
        prof = self.vp_profile(self.vp_dev_bars(bars), self.tick) if self.vp_tp_cands != "prior" else None
        raw = []
        if self.vp_tp_cands == "prior":
            sl = self.vp_prior_rth_bars(bars)
            pr = self.vp_profile(sl, self.tick) if sl else None
            if pr is not None:
                raw = [pr.vah, pr.poc, pr.val]
        elif prof is not None:
            raw = [prof.poc]
            if self.vp_tp_cands == "all":
                raw += [(n.upper_edge if side == "short" else n.lower_edge) for n in prof.hvns()]
        beyond = sorted({p for p in raw if (p < line if side == "short" else p > line)},
                        key=lambda p: abs(p - line))
        return prof, beyond

    def _vp_target(self, line, r, side, bars) -> dict:
        """T47.VP10 at the fill: {tp, vp_tp_src, vp_tp_px, vp_tp_r, vp_cand_r, vp_n_cand}.
        node -> tp = the nearest candidate inside [min_r, max_r] x R; record -> tp unchanged."""
        default = self._tp(line, r, side)
        _, cands = self.vp_candidates(line, side, bars)
        lo, hi = self.vp_tp_min_r * r - 1e-9, self.vp_tp_max_r * r + 1e-9
        inband = [p for p in cands if lo <= abs(p - line) <= hi]
        if not cands:
            src, px = "none", default
        elif inband:
            src, px = "node", inband[0]
        else:
            src, px = "1R", default
        out = {"vp_tp_src": src, "vp_tp_px": px,
               "vp_tp_r": (abs(px - line) / r) if r > 0 and abs(px) != float("inf") else None,
               "vp_cand_r": (abs(cands[0] - line) / r) if cands and r > 0 else None,
               "vp_n_cand": len(cands)}
        out["tp"] = px if self.vp_tp_mode == "node" else default
        return out

    # ------------------------------------------------------------------ T47.VP12-E (v0.53.0)
    VPL_KEYS = ("vpl_profile", "vpl_kind", "vpl_level", "vpl_va_width", "vpl_gap_fill", "vpl_gap_pts",
                "vpl_n_levels_day", "vpl_fill_idx_day")

    @staticmethod
    def vp_prior_on_bars(bars, at):
        """The most recent complete overnight 18:00 -> 09:29 ended by `at` (its 09:30 <= at), >= 60 bars, fully
        inside `bars` (else None) — the slice of volume_profile.window("prev_overnight")."""
        from datetime import datetime as _dtm, time as _t
        from src.volume_profile import globex_day_start
        d = at.date() if at.time() >= _t(9, 30) else at.date() - timedelta(days=1)
        for _ in range(10):
            e = _dtm.combine(d, _t(9, 30))
            s = globex_day_start(e - timedelta(minutes=1))
            if bars and bars[0].dt > s:
                return None
            sl = [b for b in bars if s <= b.dt < e]
            if len(sl) >= 60 and e <= at:
                return sl
            d -= timedelta(days=1)
        return None

    def vpl_levels(self, bars, at):
        """The day's levels from completed `bars` at `at` (the minute after the first in-window bar)."""
        out = []
        for name in self.vp_lvl_profiles:
            sl = self.vp_prior_rth_bars(bars) if name == "prior_rth" else self.vp_prior_on_bars(bars, at)
            pr = self.vp_profile(sl, self.tick) if sl else None
            if pr is None:
                continue
            tag = "rth" if name == "prior_rth" else "on"
            w = pr.vah - pr.val
            d = round(self.vp_lvl_shift_frac * w / self.tick) * self.tick
            base = {"profile": tag, "va_width": w, "poc": pr.poc}
            out.append({**base, "side": "short", "kind": "vah", "level": pr.vah, "price": pr.vah + d})
            out.append({**base, "side": "long", "kind": "val", "level": pr.val, "price": pr.val - d})
            if self.vp_lvl_add_poc:
                out.append({**base, "side": "either", "kind": "poc", "level": pr.poc, "price": pr.poc})
        return out

    def _vpl_touched(self, lv) -> bool:
        if not self.vp_lvl_first_only or self._vpl_hi is None:
            return False
        if lv["side"] == "short":
            return self._vpl_hi >= lv["price"]
        if lv["side"] == "long":
            return self._vpl_lo <= lv["price"]
        return self._vpl_hi >= lv["price"] and self._vpl_lo <= lv["price"]

    def _vpl_on_bar(self, bar, prev, in_session) -> list:
        """T47.VP12-E per completed bar: fill check of the orders resting during `bar`, the touched set, then the
        orders for the next bar (see the vp_level comment block in __init__)."""
        from datetime import datetime as _dtm, time as _t
        from src.volume_profile import globex_day_start
        ev: list[dict] = []
        S = self.vpl_stats
        gap = prev is not None and (bar.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN)
        if prev is None or gap or not in_session:
            if self._vpl_orders is not None:
                ev.append({"type": "vpl_cancel", "dt": bar.dt, "reason": "gap" if gap else "window"})
            self._vpl_orders = None
            return ev
        day = globex_day_start(bar.dt)
        if day != self._vpl_day:                          # first in-window bar of this Globex day
            self._vpl_day, self._vpl_fill_idx, self._vpl_n_place = day, 0, 0
            self._vpl_orders = None
            bars = list(self.recent)
            self._vpl_rth = _t(9, 30) <= bar.dt.time() < _t(16, 0)
            start = _dtm.combine(bar.dt.date(), _t(9, 30)) if self._vpl_rth else day
            self._vpl_levels = self.vpl_levels(bars[:-1], bar.dt)
            before = [b for b in bars[:-1] if b.dt >= start]
            self._vpl_hi = max((b.h for b in before), default=None)
            self._vpl_lo = min((b.l for b in before), default=None)
            pre = sum(1 for lv in self._vpl_levels if self._vpl_touched(lv))
            self.vpl_days[day] = {"n_levels": len(self._vpl_levels), "touched_before_window": pre,
                                  "placements": 0, "fills": 0, "both_touch": 0, "rth": self._vpl_rth}
            S["days"] += 1
            ev.append({"type": "vpl_levels", "dt": bar.dt, "n": len(self._vpl_levels), "touched_before": pre,
                       "levels": [(lv["profile"], lv["kind"], lv["price"]) for lv in self._vpl_levels]})
        D = self.vpl_days[day]
        filled = False
        rest = self._vpl_orders
        if rest is not None and self.ext_flat and not self.ext_just_closed:
            s, l = rest.get("short"), rest.get("long")
            hs = s is not None and bar.h >= s["line"]
            hl = l is not None and bar.l <= l["line"]
            if hs and hl:
                S["both_touch"] += 1
                D["both_touch"] += 1
                ev.append({"type": "vpl_both_touch", "dt": bar.dt, "short": s["line"], "long": l["line"]})
                self._vpl_orders = None
            elif hs or hl:
                o = dict(s if hs else l)
                gap_through = (bar.o >= o["line"]) if hs else (bar.o <= o["line"])
                px = bar.o if gap_through else o["line"]
                rd = o["r"]
                stop = px + rd if hs else px - rd
                tp = px - rd if hs else px + rd
                if self.vp_lvl_target == "poc" and ((o["poc"] < px) if hs else (o["poc"] > px)):
                    tp = o["poc"]
                self._vpl_fill_idx += 1
                D["fills"] += 1
                S["gap_fill"] += int(gap_through)
                o.update(line=px, stop=stop, tp=tp, vpl_gap_fill=int(gap_through),
                         vpl_gap_pts=abs(px - o["vpl_level"]) if gap_through else 0.0,
                         vpl_fill_idx_day=self._vpl_fill_idx)
                ev.append({"type": "touch", "dt": bar.dt, "bar": bar, **o})
                self._vpl_orders = None
                filled = True
        # the touched set includes this bar (a fill / both-touch kills its level)
        self._vpl_hi = bar.h if self._vpl_hi is None else max(self._vpl_hi, bar.h)
        self._vpl_lo = bar.l if self._vpl_lo is None else min(self._vpl_lo, bar.l)
        if filled or not self.ext_flat:
            if self._vpl_orders is not None:
                ev.append({"type": "vpl_cancel", "dt": bar.dt, "reason": "in_position"})
            self._vpl_orders = None
            return ev
        nxt = bar.dt + timedelta(minutes=1)
        if self._vpl_rth and nxt.hour * 60 + nxt.minute < self.vp_lvl_ny_from:
            return ev                                    # NY: orders rest only from vp_lvl_ny_from
        S["bars_eval"] += 1
        c = bar.c
        new = {"short": None, "long": None}
        for lv in self._vpl_levels:
            if self._vpl_touched(lv):
                continue
            for side in (("short", "long") if lv["side"] == "either" else (lv["side"],)):
                inside = (c < lv["price"]) if side == "short" else (c > lv["price"])
                if not inside:
                    continue
                cur = new[side]
                if cur is None or abs(lv["price"] - c) < abs(cur["line"] - c):
                    rd = self.vp_lvl_stop_pts if self.vp_lvl_stop_mode == "fixed" \
                        else max(self.vp_lvl_stop_pts, 0.5 * lv["va_width"])
                    if rd < self._floor():
                        S["floor"] += 1
                        continue
                    new[side] = {"side": side, "line": lv["price"], "r": rd, "poc": lv["poc"],
                                 "setup_dt": bar.dt, "breakout_dt": None, "stop_dt": None,
                                 "vpl_profile": lv["profile"], "vpl_kind": lv["kind"], "vpl_level": lv["price"],
                                 "vpl_va_width": lv["va_width"], "vpl_n_levels_day": len(self._vpl_levels)}
        old = self._vpl_orders or {}
        out = {}
        for side in ("short", "long"):
            o, p = new[side], old.get(side)
            if o is not None and p is not None and o["line"] == p["line"] and o["vpl_profile"] == p["vpl_profile"]:
                out[side] = p
                continue
            out[side] = o
            if o is not None:
                self._vpl_n_place += 1
                D["placements"] += 1
                S["placements"] += 1
                ev.append({"type": "vpl_place", "dt": bar.dt, "side": side, "line": o["line"], "r": o["r"],
                           "profile": o["vpl_profile"], "level_kind": o["vpl_kind"]})
            elif p is not None:
                ev.append({"type": "vpl_cancel", "dt": bar.dt, "reason": "dead_or_outside", "side": side})
        self._vpl_orders = out if any(out.values()) else None
        return ev

    # ------------------------------------------------------------------ T47.VP11 (v0.52.0)
    def vp_stop_node(self, line, side, bars):
        """(dev profile, the Node used or None): the dev HVN whose OUTER edge (upper for a short, lower for a
        long) lies beyond the line on the stop side and is nearest to it."""
        prof = self.vp_profile(self.vp_dev_bars(bars), self.tick)
        if prof is None:
            return None, None
        if side == "short":
            c = [n for n in prof.hvns() if n.upper_edge > line]
            return prof, (min(c, key=lambda n: n.upper_edge - line) if c else None)
        c = [n for n in prof.hvns() if n.lower_edge < line]
        return prof, (min(c, key=lambda n: line - n.lower_edge) if c else None)

    def _vp_stop(self, line, side, r_sw, bars) -> dict:
        """T47.VP11 at the fill: the would-be decision and the fields (see the vp_stop_mode block)."""
        _, node = self.vp_stop_node(line, side, bars)
        if node is None:
            return {"vp_stop_src": "none", "vp_stop_px": None, "vp_r_node": None, "vp_r_swing": r_sw,
                    "vp_r_ratio": None}
        stop = node.upper_edge + self.vp_stop_pts if side == "short" else node.lower_edge - self.vp_stop_pts
        r_node = abs(stop - line)
        use = r_node <= self.vp_stop_cap_r * r_sw + 1e-9 and (self.vp_stop_only == "any" or r_node < r_sw - 1e-9)
        return {"vp_stop_src": "node" if use else "swing", "vp_stop_px": stop, "vp_r_node": r_node,
                "vp_r_swing": r_sw, "vp_r_ratio": r_node / r_sw if r_sw > 0 else None}

    def _vp_stop_apply(self, res, line, side, bars):
        """Merge the VP11 fields into a stop plan; under "node" take the node stop (new R, target on the
        new R) and decline it below the R floor. Returns the plan or None."""
        f = self._vp_stop(line, side, res["r"], bars)
        res.update(f)
        if self.vp_stop_mode == "node" and f["vp_stop_src"] == "node":
            r = f["vp_r_node"]
            if not (r > 0) or r < self._floor():
                if self.vp_stop_floor == "fallback":       # v0.52.1 cousin (c): keep the swing stop
                    res["vp_stop_src"] = "swing_floor"
                    return res
                self.last_stop_reject = "below_floor_node"
                return None
            # v0.52.1 vp_stop_tp: "node" (default) = 1R of the node R; "swing" = the swing plan's target kept
            res.update(stop=f["vp_stop_px"], r=r, tp=self._tp(line, r, side) if self.vp_stop_tp == "node" else res["tp"])
        return res
