"""Streaming single-position fill simulator — the backtest's gen_fills+walk,
driven ONE completed bar at a time so it can run on a LIVE candle feed without
ever touching a broker.

Why this exists: IBKR paper *fills* are simulated by IBKR against whatever
market-data feed the account has. On the delayed feed those fills are fiction
(instant through-fills at stale prices). During the data bridge we instead take
fill simulation into our own hands: feed live (even delayed) CLOSED candles
through the SAME SweepStateMachine the backtest/live bot use, and resolve the
bracket against the candle OHLC exactly as the backtester does. Delay can't
corrupt this — a candle arriving late just means we act late; the OHLC, and
therefore the P&L, are exact.

This is single-position (model B in scripts/backtest_overnight.py) — what a real
single-contract bot does. It is anchored to the backtest by a replay test:
    NQ_1m_3mo.csv, raw (no R-floor, no vol-gate, overnight session)
      -> 3930 trades / +211.0R   (== backtest_overnight model B)
See tests/test_sim_engine.py. Any change here that breaks that number means the
sim has drifted from the backtest and must be reconciled.

Fill/exit rules mirrored from backtest_overnight.walk():
  - entry: touch == fill at the line (the backtest assumption being validated).
  - same-bar on the fill bar: SL checked before TP (pessimistic), no gap/session
    check (the bar that produced the touch is by definition in-session).
  - subsequent bars: session gap (>90m) -> flat at PRIOR bar close;
    bar leaves session -> flat at THIS bar's open; else SL-before-TP; then a
    MAX_HOLD_BARS cap -> flat at this bar's close.
  - SL outcome books exactly -1R, TP exactly +1R (stop/tp are 1R by construction);
    flattens book the marked-to-market fraction.
"""
from __future__ import annotations

from collections import deque
from datetime import timedelta
from typing import Callable

from src.liquidity import LiquidityLevels
from src.state_machine import SweepStateMachine

SESSION_GAP_MIN = 90
MAX_HOLD_BARS = 480
VOL_WIN = 1440          # ~24h of 1m bars
VOL_MIN_SAMPLES = 200   # below this, vol24 is not yet meaningful (matches paper_bot)


class PaperSimEngine:
    """Drive completed bars through .on_bar(); read .trades / .realized_r.

    in_session: callable(dt_et_naive) -> bool. The live runner passes its
    config window predicate; the replay test passes the overnight predicate so
    it matches the backtest exactly.
    on_trade(trade_dict): called once per closed virtual trade (for logging).
    on_event(kind, data_dict): called for setup/armed/open/gated/skipped/reset.
    """

    def __init__(self, *, in_session: Callable, in_day: Callable | None = None,
                 tick: float = 0.25,
                 min_successive: int = 1, min_r_pts: float = 0.0,
                 max_r_pts: float = 0.0, max_r_vol_mult: float = 0.0,
                 vol_gate_pts: float = 0.0,
                 max_hold_bars: int = MAX_HOLD_BARS,
                 max_concurrent: int = 1,
                 stop_mode: str = "extreme",
                 swing_stop_ticks: int = 1,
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
                 liq_sweep_tf_min: int = 0, liq_sweep_filter: bool = False, liq_sweep_lookback: int = 0,
                 wick_stop_ticks: int = 1,
                 same_side_replace: bool = False,
                 overext_filter: bool = False,
                 entry_embargo_bars: int = 0,
                 embargo_mode: str = "wait",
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
                 skip_prob: float = 0.0, skip_seed: int = 0,
                 filter_action: str = "skip", ext_flags_file=None, ext_flags_labels=None,
                 tp_fraction: float = 1.0,
                 vp_exit_mode: str = "off", vp_exit_confirm: int = 1, vp_exit_wording: str = "accept",
                 vp_exit_poc: str = "developing",
                 be_r: float = 0.0,
                 same_bar_tp: str = "allow", same_bar_tp_frac: float = 0.5,
                 liq_filter: bool = False,
                 liq_tf_min: int = 5,
                 liq_pivot_k: int = 2,
                 trail_after_r: float = 0.0,
                 trail_buffer_r: float = 0.0,
                 trail_mode: str = "adverse",
                 cooldown_loss_rate: float = 0.0,
                 cooldown_window_h: float = 6.0,
                 cooldown_min_trades: int = 8,
                 cooldown_pause_h: float = 6.0,
                 on_trade: Callable | None = None,
                 on_event: Callable | None = None):
        self.in_session = in_session          # when a trade may be OPENED
        # when an OPEN position is force-flattened. Defaults to in_session, which is
        # the historical behaviour; session.flatten="day" widens it so a position
        # opened inside one market runs through the dead hours to its stop or target.
        self.in_day = in_day if in_day is not None else in_session
        self.vol_gate_pts = vol_gate_pts
        self.max_hold_bars = max_hold_bars
        # breakeven stop: once price runs +be_r*R in favour, move the stop to
        # entry (0 disables). A trade later stopped at entry books a ~0R scratch
        # (outcome "flatten") instead of -1R, removing it from the loss count.
        self.be_r = be_r
        # SAME-BAR TP resolution (Z1, 2026-08-07). On the FILL bar the engine has
        # only that bar's OHLC, so it cannot know whether the favourable extreme
        # printed BEFORE or AFTER the entry filled. Booking a TP off a high that
        # predates the fill credits a win that was never reachable. Measured: such
        # trades are 16-18% of all trades but 64-70% of ALL backtest R, and a live
        # replay (2026-08-05) found only 2 of 7 survived. Same class of
        # unobservable-path problem as trail_mode — so the same treatment: three
        # explicit bounds, pick one deliberately.
        #   "allow"  (default = legacy behaviour, OPTIMISTIC upper bound): any fill
        #     bar whose range reaches the TP books +1R. What every result before
        #     v0.9.17 was measured with.
        #   "guard"  (PRINCIPLED middle): credit the fill-bar TP only when the bar
        #     OPENED at/through the entry — then the fill is immediate at the open
        #     and every later tick, including the favourable extreme, is post-fill.
        #     If the bar opened on the far side, price had to travel to the entry
        #     first and the extreme may well have preceded it -> defer to later bars.
        #   "defer"  (PESSIMISTIC lower bound): never book a TP on the fill bar.
        # The fill-bar SL is NEVER suppressed by any mode: skipping it would make
        # the model MORE optimistic, and the engine's convention on an unobservable
        # path is always to take the pessimistic branch (cf. trail_mode="adverse").
        #   "frac"   (RANGE view, 2026-09-02): credit exactly `same_bar_tp_frac` of the
        #            ambiguous fill-bar TPs, deterministically (the k-th ambiguous case
        #            is credited when floor(k*p) advances), so 0.0 == "defer"-like and
        #            1.0 == "allow"; measured on tick data the true share is ~51%.
        self.same_bar_tp = same_bar_tp
        self.same_bar_tp_frac = same_bar_tp_frac
        self._ambiguous_tp_cases = 0
        self._ambiguous_tp_credited = 0
        # L1 LIQUIDITY FILTER (research option, default OFF). The trader's concept:
        # a swing high holds resting buy-side liquidity, so price reaching it should
        # reverse. Screened 2026-08-11 across ~90 variants on 4 halves of 2 years x
        # both same_bar_tp modes; the only formulation that held was:
        #   level  = latest CONFIRMED pivot on liq_tf_min-minute bars (high above its
        #            liq_pivot_k neighbours each side), 5m/k=2 strongest
        #   flag   = our SETUP candle CLOSES THROUGH the OPPOSING level (a long setup
        #            closing above the latest swing high, a short below the swing low)
        #   action = skip the entry (post-hoc: +67.3R over 4 halves under "guard",
        #            +34.3R restricted to verifiable multi-bar trades, 4/4 both times)
        # Timeframe gradient was monotonic (5m strong -> 30m zero -> 60m INVERTED) and
        # it beat plain-momentum controls, so it is not merely a trend proxy. NOT yet
        # established: coverage is only 7-9.5% (below the 10-15% method-law floor) and
        # the post-hoc gain concentrates in 2024-25. THIS OPTION IS THE SUBSTITUTION
        # TEST the screen could not do: skipping in-engine frees the single slot for a
        # later setup, which is how A3/overext washed out.
        # Levels are strictly causal: a pivot is usable only once the k-th right
        # neighbour TF bar has CLOSED, and the level compared against a setup candle
        # always predates that candle.
        self._liq_on = bool(liq_filter) and liq_tf_min > 0 and liq_pivot_k > 0
        # ONE implementation, shared with scripts/paper_bot.py (RULE 2) — see
        # src/liquidity.py. Two copies of a filter would drift, and a drifted
        # filter means the backtest stops predicting live.
        self._liq = LiquidityLevels(liq_tf_min, liq_pivot_k) if self._liq_on else None
        self.n_liq_gated = 0
        self.n_entry_bar_ambiguous = 0      # T27.B4 fill-bar stop+TP cases
        # Trailing exit (0 disables). Once favourable excursion reaches
        # +trail_after_r*R the fixed 1R TP is dropped and the stop trails
        # trail_buffer_r*R behind the high-water mark, ratcheting only toward
        # profit. The intrabar path is UNOBSERVABLE on OHLC, so a trailing exit
        # has two defensible bounds, set by trail_mode:
        #   "adverse" (default, HONEST gate): assume high-then-low every bar — the
        #     trail arms/ratchets on THIS bar's high BEFORE the low is tested, so a
        #     runner can be stopped on the SAME bar it extends. Pessimistic; cuts
        #     runners early. Lower bound on the strategy's performance.
        #   "lagged" (optimistic): ratchet only AFTER the exit checks, so a runner
        #     rides each bar on the PRIOR stop and never exits at a level this bar
        #     just created. Upper bound. Use only to measure the spread.
        # If the two bounds diverge materially, the idea is NOT verifiable on 1m
        # data (it needs tick/second bars) and must NOT be promoted. See the skill
        # and tests/test_sim_engine.py::test_trailing_whipsaw_*.
        self.trail_after_r = trail_after_r
        self.trail_buffer_r = trail_buffer_r
        self.trail_mode = trail_mode
        # Loss-rate cooldown (all default OFF -> anchor test unaffected). When
        # >= cooldown_loss_rate of the trades that CLOSED within the trailing
        # cooldown_window_h hours (min cooldown_min_trades) were losers, suppress
        # NEW entries for cooldown_pause_h hours. Evaluated CAUSALLY on closed
        # trades (a trade's win/loss is known only at exit). Screened 2026-07-21:
        # a rolling loss-RATE trigger cut max-DD ~28% and held in both time-halves
        # AND with June-2026 removed, unlike a consecutive-loss COUNT (which
        # carries no predictive signal — streaks are random clustering of a ~53%
        # process). It is a drawdown reducer, not an edge-booster (WR ~unchanged).
        self.cooldown_loss_rate = cooldown_loss_rate
        self.cooldown_window_h = cooldown_window_h
        self.cooldown_min_trades = cooldown_min_trades
        self.cooldown_pause_h = cooldown_pause_h
        self._cd_on = cooldown_loss_rate > 0 and cooldown_pause_h > 0
        self._cd_window: deque = deque()   # (exit_dt, is_loss) of recent closed trades
        self.cooldown_until = None
        self.on_trade = on_trade
        self.on_event = on_event
        # T37 (v0.47.0) tp_fraction (default 1.0 = the whole position exits at the target).
        # f < 1: at the target only the fraction f closes (booked at the target's R); the
        # remaining (1-f) runs with the stop UNCHANGED (no breakeven move) to the stop, the
        # window/day flatten, a session gap, the hold cap or data end. ONE trade row, rr =
        # f * target_R + (1-f) * runner_R; exit_kind "TP+<runner exit>". Intrabar bound: a
        # bar whose range holds both the stop and the target is resolved stop-first (the
        # engine's pessimistic convention on every walked bar, so such a bar books -1R for the
        # whole position); on the FILL bar the target is credited only per same_bar_tp
        # (allow / guard / frac / defer), so the optimistic and pessimistic fill-bar bounds
        # are both evaluable via same_bar_tp=allow vs defer.
        assert 0.0 < tp_fraction <= 1.0, tp_fraction
        self.tp_fraction = float(tp_fraction)
        # vp_exit_mode (T47.VP-X1, v0.54.0; PREREG_F §F.1): the "reason dies" early exit. While a position is
        # open, at each walked bar b AFTER the fill bar and AFTER the bar's stop / target checks (SL, then TP,
        # then this, then the hold cap — the max_hold order), poc_b = the POC of the developing Globex-day
        # profile of the completed bars since 18:00 THROUGH b (the E.1 anchor; vp_exit_poc "frozen" (report
        # row f): the POC at the fill instead). Qualifying close:
        #   "accept"  (primary): the POC sits on the STOP side of the entry and the close is beyond it
        #             (short: poc_b > entry and c_b > poc_b; long: poc_b < entry and c_b < poc_b);
        #   "recross" (cousin b): the POC sits on the TARGET side of the entry, price has traded through it
        #             since the fill (short: the lowest low of the bars after the fill bar through b < poc_b)
        #             and the close is back on the entry side (short: c_b > poc_b); long mirrors.
        # vp_exit_confirm consecutive qualifying closes fire it. "reclaim" -> flatten at c_b (kind
        # "vp_reclaim", slippage as any flatten); "record" -> no exit, the first firing bar is recorded.
        # POC at the fill = the dev profile of the completed bars BEFORE the fill bar (E.1's fill-time view).
        # Recorded on the trade: vpx_poc_fill, vpx_poc_side (target | stop | at), vpx_reclaim_dt,
        # vpx_reclaim_px (c_b), vpx_bars_to_reclaim (bars after the fill bar), vpx_fired (0 / 1).
        # Not combined with vp_tp_mode / vp_stop_mode (Wave F keeps them apart), the tp_fraction runner, or the
        # two standalone families. HybridTickEngine refuses it. Live: needs `recent` back to 18:00 (as E.1).
        assert vp_exit_mode in ("off", "record", "reclaim"), vp_exit_mode
        assert vp_exit_wording in ("accept", "recross"), vp_exit_wording
        assert vp_exit_poc in ("developing", "frozen"), vp_exit_poc
        assert int(vp_exit_confirm) >= 1, vp_exit_confirm
        assert vp_exit_mode == "off" or (vp_tp_mode == "off" and vp_stop_mode == "off" and tp_fraction == 1.0
                                          and strategy_mode in ("default", "iccisd")), \
            "vp_exit_mode is not combined with vp_tp_mode / vp_stop_mode / tp_fraction / the vp families"
        self.vp_exit_mode = vp_exit_mode
        self.vp_exit_confirm = int(vp_exit_confirm)
        self.vp_exit_wording = vp_exit_wording
        self.vp_exit_poc = vp_exit_poc
        self._vpx_cache = (None, None)
        # T37 phantoms: positions whose setup the state machine tagged phantom=<why> (ext flag
        # or vol cap under filter_action="phantom"). They run the full lifecycle and hold the
        # slot, but are recorded in self.phantoms (event kind "PHANTOM") — never in self.trades,
        # realized_r, the win/loss counters or on_trade.
        self.phantoms: list[dict] = []
        self.sm = SweepStateMachine(tick=tick, min_successive=min_successive,
                                    min_r_pts=min_r_pts, max_r_pts=max_r_pts,
                                    max_r_vol_mult=max_r_vol_mult, vol_fn=self.vol24,
                                    stop_mode=stop_mode, wick_stop_ticks=wick_stop_ticks,
                                    swing_stop_ticks=swing_stop_ticks,
                                    swing_count_window_min=swing_count_window_min,
                                    swing_count_min=swing_count_min,
                                    fvg_filter=fvg_filter, fvg_max_eaten=fvg_max_eaten,
                                    fvg_min_size_pts=fvg_min_size_pts,
                                    fvg_reject_wick_break=fvg_reject_wick_break,
                                    fvg_min_attempts=fvg_min_attempts, fvg_max_attempts=fvg_max_attempts,
                                    fvg_mode=fvg_mode, fvg_side_mode=fvg_side_mode,
                                    trend_ema_len=trend_ema_len,
                                    setup_gate_mode=setup_gate_mode,
                                    trend_short_rule=trend_short_rule, trend_long_rule=trend_long_rule,
                                    trend_ma_type=trend_ma_type, trend_ma_tf_min=trend_ma_tf_min,
                                    trend2_len=trend2_len, trend2_ma_type=trend2_ma_type, trend2_tf_min=trend2_tf_min,
                                    trend2_short_rule=trend2_short_rule, trend2_long_rule=trend2_long_rule,
                                    liq_sweep_tf_min=liq_sweep_tf_min, liq_sweep_filter=liq_sweep_filter,
                                    liq_sweep_lookback=liq_sweep_lookback,
                                    same_side_replace=same_side_replace,
                                    overext_filter=overext_filter,
                                    entry_embargo_bars=entry_embargo_bars,
                                    embargo_mode=embargo_mode,
                                    sweep_mode=sweep_mode, entry_mode=entry_mode,
                                    setup_wick_rule=setup_wick_rule,
                                    line_mode=line_mode,
                                    fvg_inversion=fvg_inversion,
                                    fvg_inversion_max_age_min=fvg_inversion_max_age_min,
                                    fvg_inversion_side=fvg_inversion_side,
                                    fvg_inversion_min_age_min=fvg_inversion_min_age_min,
                                    vp_tp_mode=vp_tp_mode, vp_tp_min_r=vp_tp_min_r,   # T47.VP10 (v0.50.0)
                                    vp_tp_max_r=vp_tp_max_r, vp_tp_cands=vp_tp_cands,
                                    vp_bal_band=vp_bal_band, vp_bal_min_bars=vp_bal_min_bars,   # T47.VP13
                                    vp_bal_stop_pts=vp_bal_stop_pts, vp_bal_target=vp_bal_target,
                                    vp_bal_orders=vp_bal_orders, vp_bal_shift_frac=vp_bal_shift_frac,
                                    vp_bal_stop_after_loss=vp_bal_stop_after_loss,   # T47.VP-F (v0.55.0)
                                    vp_stop_mode=vp_stop_mode, vp_stop_cap_r=vp_stop_cap_r,   # T47.VP11
                                    vp_stop_pts=vp_stop_pts, vp_stop_only=vp_stop_only,
                                    vp_stop_floor=vp_stop_floor, vp_stop_tp=vp_stop_tp,   # v0.52.1
                                    vp_lvl_profiles=vp_lvl_profiles, vp_lvl_stop_pts=vp_lvl_stop_pts,   # T47.VP12-E
                                    vp_lvl_stop_mode=vp_lvl_stop_mode, vp_lvl_target=vp_lvl_target,
                                    vp_lvl_add_poc=vp_lvl_add_poc, vp_lvl_shift_frac=vp_lvl_shift_frac,
                                    vp_lvl_first_only=vp_lvl_first_only, vp_lvl_ny_from=vp_lvl_ny_from,
                                    htf_c2_tf_min=htf_c2_tf_min, htf_c2_filter=htf_c2_filter,
                                    htf_c2_windows=htf_c2_windows, htf_c2_anchor_min=htf_c2_anchor_min,
                                    trig_body_min=trig_body_min, setup_wick_ratio_max=setup_wick_ratio_max,
                                    trig_late_skip_min=trig_late_skip_min,
                                    pdh_sweep_filter=pdh_sweep_filter,
                                    cancel_on_close_back=cancel_on_close_back,
                                    smt_es_filter=smt_es_filter, smt_fn=smt_fn,
                                    strategy_mode=strategy_mode,
                                    tp_r_mult=tp_r_mult, setup_wick_max_pts=setup_wick_max_pts,
                                    min_r_vol_mult=min_r_vol_mult, tp_vol_mult=tp_vol_mult,
                                    setup_wick_max_vol_mult=setup_wick_max_vol_mult,
                                    iccisd_ltf_min=iccisd_ltf_min, sweep_ref=sweep_ref,
                                    smt_htf_filter=smt_htf_filter, smt_htf_tf_min=smt_htf_tf_min,
                                    side_mode=side_mode, setup_wick_windows=setup_wick_windows,
                                    key_level_filter=key_level_filter, vol_measure=vol_measure,
                                    iccisd_ltf_fvg=iccisd_ltf_fvg,
                                    # T36 (v0.46.0): shadow ledger + setup-flow gate; the ledger
                                    # resolves with this engine's hold cap and fill-bar TP bound
                                    setup_flow_source=setup_flow_source, setup_flow_gate=setup_flow_gate,
                                    setup_flow_window_min=setup_flow_window_min, setup_flow_min=setup_flow_min,
                                    max_hold_bars=max_hold_bars, same_bar_tp=same_bar_tp,
                                    skip_prob=skip_prob, skip_seed=skip_seed,
                                    filter_action=filter_action, ext_flags_file=ext_flags_file,
                                    ext_flags_labels=ext_flags_labels)
        self.tr_window: deque[float] = deque(maxlen=VOL_WIN)
        self.prev_close: float | None = None
        self.last_bar = None
        # Concurrency: up to max_concurrent virtual positions open at once (default
        # 1 = the single-position book the +211R anchor is pinned to). The state
        # machine is single-track (one PENDING at a time), so max_concurrent>=2 lets
        # a NEW setup's touch OPEN a second position instead of being skipped
        # "in_position" — it takes MORE of the same ~53% setups, it does not select
        # among them. Each position carries its own "span" (bars held).
        self.max_concurrent = max_concurrent
        self.positions: list[dict] = []
        self.trades: list[dict] = []
        self.realized_r = 0.0
        self.n_win = self.n_loss = self.n_flat = 0

    # backward-compat single-position views (paper_sim logging/heartbeat read these)
    @property
    def pos(self):
        return self.positions[0] if self.positions else None

    @property
    def span(self) -> int:
        return self.positions[0]["span"] if self.positions else 0

    # ----------------------------------------------------------------- vol
    def vol24(self) -> float:
        if len(self.tr_window) < VOL_MIN_SAMPLES:
            return 0.0
        return sum(self.tr_window) / len(self.tr_window)

    def _update_vol(self, bar) -> None:
        if self.prev_close is not None:
            tr = max(bar.h - bar.l, abs(bar.h - self.prev_close),
                     abs(bar.l - self.prev_close))
            self.tr_window.append(tr)
        self.prev_close = bar.c

    def _emit(self, kind: str, **data) -> None:
        if self.on_event:
            self.on_event(kind, data)

    # ----------------------------------------------------------------- bar
    def on_bar(self, bar, warmup: bool = False) -> None:
        """Advance one COMPLETED bar (needs .dt/.o/.h/.l/.c). warmup=True only
        seeds the machine + vol buffer (no trading, no logging) — used to rebuild
        context from history before going live."""
        self._update_vol(bar)
        if self._liq_on:
            self._liq.note(bar)
        if warmup:
            self.sm.on_bar(bar, in_session=self.in_session(bar.dt))
            self.last_bar = bar
            return

        # 1) walk each already-open position by one bar (walk's k > fill_idx path).
        #    _walk_one closes via _close, which removes it from self.positions;
        #    iterate a copy so removal mid-loop is safe.
        closed_this_bar = False
        for p in list(self.positions):
            if self._walk_one(p, bar):
                closed_this_bar = True

        # 2) advance the shared state machine and react to its events.
        # T47.VP13 (v0.51.0) / VP12-E (v0.53.0): the vp_balance / vp_level families rest orders only while
        # the book is flat; tell the machine the book after this bar's exits (read only by those modes).
        self.sm.ext_flat, self.sm.ext_just_closed = not self.positions, closed_this_bar
        events = self.sm.on_bar(bar, in_session=self.in_session(bar.dt))
        for ev in events:
            t = ev["type"]
            if t == "touch":
                self._on_touch(ev, bar, just_closed=closed_this_bar)
            else:
                self._emit(t, **{k: v for k, v in ev.items() if k != "bar"})

        self.last_bar = bar

    def _walk_one(self, p, bar) -> bool:
        """One k>fill_idx iteration of backtest walk() for position p. Returns True
        if it closed p on this bar."""
        p["span"] += 1   # this bar == k = fill_idx + (span-1)
        # session gap -> flatten at the PRIOR bar's close
        if (bar.dt - self.last_bar.dt) > timedelta(minutes=SESSION_GAP_MIN):
            self._close(p, self.last_bar.c, "flatten", "session_gap", self.last_bar.dt)
            return True
        # left the trading session -> flatten at THIS bar's open
        if not self.in_day(bar.dt):
            self._close(p, bar.o, "flatten", "session_end", bar.dt)
            return True
        # ADVERSE mode: arm/ratchet the trail on THIS bar's high BEFORE testing the
        # low against it (worst-case high-then-low path). LAGGED mode defers the
        # ratchet to after the checks (best-case low-then-high).
        if self.trail_mode == "adverse":
            self._update_trail(p, bar)
        if p["side"] == "long":
            sl_hit, tp_hit = bar.l <= p["stop"], bar.h >= p["tp"]
            be_trig = self.be_r > 0 and not p["be_armed"] and bar.h >= p["entry"] + self.be_r * p["r"]
        else:
            sl_hit, tp_hit = bar.h >= p["stop"], bar.l <= p["tp"]
            be_trig = self.be_r > 0 and not p["be_armed"] and bar.l <= p["entry"] - self.be_r * p["r"]
        # once the trail is armed the fixed 1R TP is gone — the runner exits only
        # via the trailing stop (booked as a marked-to-market "flatten"/"trail").
        if p["trail_armed"] or p["tp_done"]:
            tp_hit = False
        if sl_hit:
            # which kind of exit depends on what moved the stop to this level:
            if p["trail_armed"]:
                self._close(p, p["stop"], "flatten", "trail", bar.dt)
            elif p["be_armed"]:        # stop already at breakeven -> ~0R scratch
                self._close(p, p["stop"], "flatten", "breakeven", bar.dt)
            else:
                self._close(p, p["stop"], "loss", "SL", bar.dt)
            return True
        if tp_hit:
            if self.tp_fraction >= 1.0:
                self._close(p, p["tp"], "win", "TP", bar.dt)
                return True
            self._partial_tp(p, bar)      # T37: the runner carries on (hold cap still checked)
        if be_trig:                       # arm breakeven AFTER this bar's checks
            p["stop"], p["be_armed"] = p["entry"], True
        if self.trail_mode == "lagged":   # optimistic: ratchet only after checks
            self._update_trail(p, bar)
        if self.vp_exit_mode != "off" and self._vpx_step(p, bar):   # T47.VP-X1 (v0.54.0): after SL / TP
            self._close(p, bar.c, "flatten", "vp_reclaim", bar.dt)
            return True
        if p["span"] >= self.max_hold_bars:
            self._close(p, bar.c, "flatten", "max_hold", bar.dt)
            return True
        return False

    # ------------------------------------------------------------- T47.VP-X1 (v0.54.0)
    def _vpx_dev_poc(self, bars_before, extra=None):
        """POC of the developing Globex-day profile of `bars_before` (+ `extra`, the bar being walked), the
        day being that of the minute after the last bar (the E.1 anchor); None when no bar / no volume."""
        from src.volume_profile import globex_day_start
        last = extra if extra is not None else (bars_before[-1] if bars_before else None)
        if last is None:
            return None
        start = globex_day_start(last.dt + timedelta(minutes=1))
        dev = []
        for x in reversed(bars_before):
            if x.dt < start:
                break
            dev.append(x)
        dev.reverse()
        if extra is not None and extra.dt >= start:
            dev.append(extra)
        prof = self.sm.vpb_profile(dev, self.sm.tick) if dev else None
        return None if prof is None else prof.poc

    def _vpx_poc_at(self, bar):
        """poc_b through `bar` (cached per bar dt; the machine's recent does not hold `bar` yet when walked)."""
        if self._vpx_cache[0] != bar.dt:
            self._vpx_cache = (bar.dt, self._vpx_dev_poc(self.sm.recent, bar))
        return self._vpx_cache[1]

    def _vpx_open(self, p) -> None:
        """At the fill: the POC of the completed bars before the fill bar and its side vs the entry."""
        poc = self._vpx_dev_poc(list(self.sm.recent)[:-1])
        p["vpx_poc_fill"] = poc
        if poc is None or poc == p["entry"]:
            side = "at" if poc is not None else None
        elif p["side"] == "short":
            side = "target" if poc < p["entry"] else "stop"
        else:
            side = "target" if poc > p["entry"] else "stop"
        p.update(vpx_poc_side=side, vpx_reclaim_dt=None, vpx_reclaim_px=None, vpx_bars_to_reclaim=None,
                 vpx_fired=0, _vpx_run=0, _vpx_ext=None)

    def _vpx_step(self, p, bar) -> bool:
        """One walked bar after the fill bar: update the qualifying-close run; True when the exit fires
        (reclaim mode). In record mode the first firing bar is recorded and the walk continues."""
        if p.get("vpx_fired"):
            return False
        sd, e = p["side"], p["entry"]
        ext = p["_vpx_ext"]
        p["_vpx_ext"] = (bar.l if ext is None else min(ext, bar.l)) if sd == "short" else \
            (bar.h if ext is None else max(ext, bar.h))
        poc = p["vpx_poc_fill"] if self.vp_exit_poc == "frozen" else self._vpx_poc_at(bar)
        if poc is None:
            q = False
        elif self.vp_exit_wording == "accept":
            q = (poc > e and bar.c > poc) if sd == "short" else (poc < e and bar.c < poc)
        else:
            q = (poc < e and p["_vpx_ext"] < poc and bar.c > poc) if sd == "short" \
                else (poc > e and p["_vpx_ext"] > poc and bar.c < poc)
        p["_vpx_run"] = p["_vpx_run"] + 1 if q else 0
        if p["_vpx_run"] >= self.vp_exit_confirm:
            p.update(vpx_fired=1, vpx_reclaim_dt=bar.dt, vpx_reclaim_px=bar.c, vpx_bars_to_reclaim=p["span"] - 1)
            return self.vp_exit_mode == "reclaim"
        return False

    def _update_trail(self, p, bar) -> None:
        """Ratchet the trailing stop using THIS bar's favourable extreme — called
        only AFTER the bar's exit checks, so the level it sets can affect future
        bars but never lets the position exit at this bar's high (the pessimistic
        intrabar convention). No-op unless trail_after_r is set. Arms once the
        high-water excursion reaches +trail_after_r*R, then moves the stop to
        hwm -/+ trail_buffer_r*R, never backwards."""
        if self.trail_after_r <= 0:
            return
        r = p["r"]
        if p["side"] == "long":
            p["hwm"] = max(p["hwm"], bar.h)
            if (p["hwm"] - p["entry"]) / r >= self.trail_after_r:
                p["trail_armed"] = True
                new_stop = p["hwm"] - self.trail_buffer_r * r
                if new_stop > p["stop"]:
                    p["stop"] = new_stop
        else:
            p["hwm"] = min(p["hwm"], bar.l)
            if (p["entry"] - p["hwm"]) / r >= self.trail_after_r:
                p["trail_armed"] = True
                new_stop = p["hwm"] + self.trail_buffer_r * r
                if new_stop < p["stop"]:
                    p["stop"] = new_stop

    def _on_touch(self, ev, bar, just_closed: bool) -> None:
        """A PENDING line was touched. Single-position: open only if flat and we
        did not just close a position on this same bar (mirrors model B's
        busy_until: a fill on the exit bar is skipped)."""
        if len(self.positions) >= self.max_concurrent or just_closed:
            self._emit("skipped", side=ev["side"], line=ev["line"],
                       reason=("at_capacity" if len(self.positions) >= self.max_concurrent
                               else "just_exited"))
            return
        if self._cd_on and self.cooldown_until is not None and bar.dt < self.cooldown_until:
            self._emit("cooldown", side=ev["side"], line=ev["line"],
                       until=self.cooldown_until)
            return
        if self.vol_gate_pts > 0 and self.vol24() < self.vol_gate_pts:
            self._emit("gated", side=ev["side"], line=ev["line"],
                       vol24=round(self.vol24(), 2), gate=self.vol_gate_pts)
            return
        if self._liq_on:
            lvl = self._liq.blocks(ev["side"], ev["setup_dt"])
            if lvl is not None:
                self.n_liq_gated += 1
                self._emit("liq_gated", side=ev["side"], line=ev["line"],
                           level=lvl, setup_dt=ev["setup_dt"])
                return
        self._open(ev, bar)

    def _open(self, ev, bar) -> None:
        p = {"side": ev["side"], "entry": ev["line"], "stop": ev["stop"],
             "tp": ev["tp"], "r": ev["r"], "setup_dt": ev["setup_dt"],
             "breakout_dt": ev["breakout_dt"], "stop_dt": ev.get("stop_dt"),
             "swing_count": ev.get("swing_count"), "ema_dist": ev.get("ema_dist"), "ema2_dist": ev.get("ema2_dist"),
             **{k: ev.get(k) for k in ("fvg_in", "fvg_tested", "fvg_kind", "fvg_lo", "fvg_hi", "fvg_size", "fvg_eaten", "fvg_wick_broke", "fvg_age_min", "fvg_attempts", "liq_swept", "liq_level", "liq_sweep_age", "c2_htf", "prot_swing", "prot_body", "cisd_run_len", "cisd_level", "at_open_entry", "trigger_line", "tspot_depth", "c3_htf", "flow_n_same", "flow_n_opp", "flow_w_same", "flow_l_same", "flow_w_opp", "flow_l_opp",
                                       "vp_tp_src", "vp_tp_px", "vp_tp_r", "vp_cand_r", "vp_n_cand",
                                       "vpb_shape_pos", "vpb_vah", "vpb_val", "vpb_rng_hi", "vpb_rng_lo",
                                       "vpb_n_bars", "vpb_orders_night", "vpb_gap_fill", "vpb_gap_pts", "vpb_losses_day",
                                       "vp_stop_src", "vp_stop_px", "vp_r_node", "vp_r_swing", "vp_r_ratio",
                                       "vpl_profile", "vpl_kind", "vpl_level", "vpl_va_width", "vpl_gap_fill",
                                       "vpl_gap_pts", "vpl_n_levels_day", "vpl_fill_idx_day")},
             "fill_dt": bar.dt, "vol24": round(self.vol24(), 2),
             "be_armed": False, "trail_armed": False, "hwm": ev["line"],
             "tp_done": False, "phantom": ev.get("phantom"),
             "span": 1}   # the fill bar is bar #1 (walk's k == fill_idx)
        if self.vp_exit_mode != "off":
            self._vpx_open(p)                     # T47.VP-X1: the POC at the fill + the record fields
        self.positions.append(p)
        self._emit("phantom_open" if p["phantom"] else "open",
                   **{k: p[k] for k in ("side", "entry", "stop", "tp", "r",
                                        "setup_dt", "breakout_dt", "stop_dt")}, fill_dt=bar.dt,
                   **({"phantom": p["phantom"]} if p["phantom"] else {}))
        # fill-bar check: SL before TP, NO gap/session check (walk's k==fill_idx).
        if self.trail_mode == "adverse":   # ratchet on this bar's high before testing low
            self._update_trail(p, bar)
        if p["side"] == "long":
            sl_hit, tp_hit = bar.l <= p["stop"], bar.h >= p["tp"]
        else:
            sl_hit, tp_hit = bar.h >= p["stop"], bar.l <= p["tp"]
        if p["trail_armed"]:
            tp_hit = False
        # T27.B4: a market entry at THIS bar's open (entry_mode trigger_close) makes
        # the whole bar post-fill, so a fill-bar TP is genuinely reachable; when the
        # stop is ALSO inside the bar the order is unknowable on 1m -> adverse (the
        # stop wins below) and the case is counted.
        if p.get("at_open_entry"):
            if sl_hit and tp_hit:
                self.n_entry_bar_ambiguous += 1
                p["entry_bar_ambiguous"] = True
        # Z1: the fill-bar TP may be unreachable (see self.same_bar_tp).
        elif tp_hit and self.same_bar_tp != "allow":
            if self.same_bar_tp == "defer":
                tp_hit = False
            else:   # "guard" | "frac"
                # Opened at/through the entry => filled at the open => the whole
                # bar is post-fill, so the TP is genuinely reachable. Otherwise
                # the extreme may predate the fill: don't credit it here ("guard"),
                # or credit a fixed share of such cases ("frac").
                opened_through = ((bar.o <= p["entry"]) if p["side"] == "long"
                                  else (bar.o >= p["entry"]))
                if opened_through:
                    tp_hit = True
                elif self.same_bar_tp == "frac":
                    self._ambiguous_tp_cases += 1
                    k, q = self._ambiguous_tp_cases, self.same_bar_tp_frac
                    tp_hit = int(k * q + 1e-9) > int((k - 1) * q + 1e-9)
                    self._ambiguous_tp_credited += int(tp_hit)
                else:
                    tp_hit = False
        if sl_hit:
            self._close(p, p["stop"], "flatten" if p["trail_armed"] else "loss",
                        "trail" if p["trail_armed"] else "SL", bar.dt)
        elif tp_hit:
            if self.tp_fraction >= 1.0:
                self._close(p, p["tp"], "win", "TP", bar.dt)
            else:
                self._partial_tp(p, bar)
        elif self.trail_mode == "lagged":
            self._update_trail(p, bar)   # optimistic: ratchet for FUTURE bars only

    def _tp_rr(self, p) -> float:
        # TP at tp_r_mult * R (v0.42.0); exactly 1.0 for the default 1R target
        rr = abs(p["tp"] - p["entry"]) / p["r"]
        return 1.0 if abs(rr - 1.0) < 1e-9 else rr

    def _partial_tp(self, p, bar) -> None:
        """T37 tp_fraction < 1: book the fraction at the target; the runner keeps the stop."""
        p["tp_done"] = True
        p["tp_part_rr"] = self.tp_fraction * self._tp_rr(p)
        p["tp_dt"] = bar.dt
        self._emit("partial_tp", side=p["side"], entry=p["entry"], tp=p["tp"],
                   fraction=self.tp_fraction, fill_dt=p["fill_dt"], dt=bar.dt,
                   **({"phantom": p["phantom"]} if p.get("phantom") else {}))

    def _close(self, p, px, outcome: str, kind: str, exit_dt) -> None:
        if p.get("tp_done"):
            # T37 runner exit: blend the booked fraction with the runner's own exit
            if outcome == "loss":
                runner = -1.0
            else:
                runner = ((px - p["entry"]) if p["side"] == "long" else (p["entry"] - px)) / p["r"]
            rr = p["tp_part_rr"] + (1.0 - self.tp_fraction) * runner
            outcome = "win" if rr > 1e-12 else ("loss" if rr < -1e-12 else "flatten")
            kind = f"TP+{kind}"
            p["slip_frac"] = 1.0 - self.tp_fraction   # src/perf.py: only the runner slips
            self._finish(p, px, outcome, kind, rr, exit_dt)
            return
        if outcome == "loss":
            rr = -1.0
        elif outcome == "win":
            # TP at tp_r_mult * R (v0.42.0); exactly 1.0 for the default 1R target
            rr = abs(p["tp"] - p["entry"]) / p["r"]
            if abs(rr - 1.0) < 1e-9:
                rr = 1.0
        else:
            rr = ((px - p["entry"]) if p["side"] == "long"
                  else (p["entry"] - px)) / p["r"]
        self._finish(p, px, outcome, kind, rr, exit_dt)

    def _finish(self, p, px, outcome: str, kind: str, rr: float, exit_dt) -> None:
        trade = {**p, "exit_px": px, "exit_kind": kind, "outcome": outcome,
                 "rr": rr, "exit_dt": exit_dt, "bars_held": p["span"]}
        if self.sm.strategy_mode == "vp_balance":
            self.sm.vpb_note_exit(exit_dt, rr)      # T47.VP-F (v0.55.0): the per-day loss cap
        if p.get("phantom"):
            # T37: the slot is released and the lifecycle is identical, but NO P&L is booked.
            # (The loss-rate cooldown, default off, still sees it so the sequence equals the
            # unfiltered run — it is a virtual outcome observable live.)
            self.phantoms.append(trade)
            if p in self.positions:
                self.positions.remove(p)
            self._cooldown_note(exit_dt, rr)
            self._emit("PHANTOM", **{k: v for k, v in trade.items() if k != "bar"})
            return
        self.realized_r += rr
        if outcome == "win":
            self.n_win += 1
        elif outcome == "loss":
            self.n_loss += 1
        else:
            self.n_flat += 1
        self.trades.append(trade)
        if p in self.positions:
            self.positions.remove(p)
        self._cooldown_note(exit_dt, rr)
        if self.on_trade:
            self.on_trade(trade)

    def _cooldown_note(self, exit_dt, rr) -> None:
        # Loss-rate cooldown bookkeeping: record this closed trade, prune the
        # window to cooldown_window_h, and (if enough trades) trigger a pause when
        # the trailing loss rate crosses the threshold. Cleared on trigger so the
        # pause starts from a fresh window.
        if self._cd_on:
            self._cd_window.append((exit_dt, rr < 0))
            cut = exit_dt - timedelta(hours=self.cooldown_window_h)
            while self._cd_window and self._cd_window[0][0] < cut:
                self._cd_window.popleft()
            if len(self._cd_window) >= self.cooldown_min_trades:
                lr = sum(1 for _, isl in self._cd_window if isl) / len(self._cd_window)
                if lr >= self.cooldown_loss_rate:
                    self.cooldown_until = exit_dt + timedelta(hours=self.cooldown_pause_h)
                    self._cd_window.clear()

    # ------------------------------------------------------------- finalize
    def finalize(self) -> None:
        """Mark an open position to the last seen bar's close, mirroring walk's
        data-end flatten. The live runner does NOT call this (a position carries
        forward); the replay test does, to match the backtest's final trade."""
        if self.last_bar is not None:
            for p in list(self.positions):
                self._close(p, self.last_bar.c, "flatten", "data_end", self.last_bar.dt)
