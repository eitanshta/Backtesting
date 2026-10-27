"""Execution-code version — stamped into every backtest/sim report so a report
maps back to the exact code that produced it.

BUMP `STRATEGY_VERSION` on every commit that changes execution behaviour, and put
the new version in the commit message. `code_version()` also appends the short
git hash (+ "-dirty" if the tree has uncommitted changes), so a report can be
traced to an exact commit even between version bumps.

CHANGELOG
  0.55.0 T47.VP-F build, default OFF (S6, the anchor and the E.2 family unchanged): vp_bal_stop_after_loss k (0 = off)
         for strategy_mode vp_balance (PREREG_F §F.4) — after the k-th losing exit (rr < 0) of the Globex day no new
         orders until the next day (per-day counter, 18:00 reset; resting orders cancelled, vpb_cancel loss_cap).
         PaperSimEngine._finish reports each vp_balance exit to the machine (vpb_note_exit). vpb_losses_day (losses
         of the day before the fill) appended to VPB_COLS (trades.csv in backtest_sim AND paper_sim). Wired in
         backtest_sim, backtest_hybrid (forwarded; HybridTickEngine still refuses vp_balance), paper_sim.
  0.54.0 T47.VP-X1 build, default OFF (S6 and the anchor unchanged): PaperSimEngine vp_exit_mode off | record |
         reclaim, vp_exit_confirm 1, vp_exit_wording accept | recross, vp_exit_poc developing | frozen (PREREG_F
         §F.1). In the per-bar position walk, after the bar's stop / target checks (SL, TP, then this, then the
         hold cap), poc_b = POC of the developing Globex-day profile through b (frozen: the fill POC); accept:
         POC on the stop side of the entry and the close beyond it; recross: POC on the target side, traded
         through since the fill, close back on the entry side; vp_exit_confirm consecutive closes -> reclaim
         flattens at the close (kind vp_reclaim), record only records. vpx_poc_fill / vpx_poc_side /
         vpx_reclaim_dt / vpx_reclaim_px / vpx_bars_to_reclaim / vpx_fired appended to trades.csv (backtest_sim
         AND paper_sim; t27_c1 only when on). Not combined with vp_tp_mode / vp_stop_mode / tp_fraction / the vp
         families. Wired in backtest_sim, paper_sim; backtest_hybrid forwards and HybridTickEngine REFUSES a
         non-off vp_exit_mode (NotImplementedError).
  0.53.0 T47.VP12-E build, default OFF (S6 and the anchor unchanged): strategy_mode vp_level — first tap of a prior
         value level with the LEVEL as the entry (PREREG_E §E.4). Levels once per Globex day at the first in-window
         bar: prior-RTH (vp_prior_rth_bars) and prior-overnight (new vp_prior_on_bars) VAH (short) / VAL (long),
         vp_lvl_add_poc adds the POCs; a level touched by the day (from 18:00; from 09:30 in an RTH window) is dead
         (vp_lvl_first_only). While flat, a short limit at the nearest untouched short level above the close and a
         long at the nearest untouched long level below, only while the close is inside (E.2 ruling 1); NY orders
         from vp_lvl_ny_from 10:00; vp_lvl_shift_frac = the level null. Fill by touch at the level, or at the open
         on a gap (vpl_gap_fill); both-touch bar = no fill; stop = fill +/- vp_lvl_stop_pts 12 (vp_lvl_stop_mode
         fixed | va_half = max(12, VA/2)); target 1r | poc. Fills are the engine's normal touch; PaperSimEngine's
         ext_flat flag now also read by vp_level. vpl_* columns appended to trades.csv (backtest_sim AND paper_sim;
         t27_c1 only under vp_level). Wired in backtest_sim, paper_sim; backtest_hybrid forwards and
         HybridTickEngine REFUSES vp_level (NotImplementedError). config/t47_vp12e_{asia,london,ny}.yaml (research).
  0.52.1 T47.VP11 PATCH (PREREG_E §E.3 ruling 3), defaults = v0.52.0: vp_stop_floor reject (default; a node
         stop under the R floor declines the entry) | fallback (cousin (c): the trade keeps the swing stop,
         vp_stop_src = swing_floor); vp_stop_tp node (default; target 1R of R_node) | swing (report run (r): the
         node stop with the swing plan's target). Wired in backtest_sim, backtest_hybrid, paper_sim (RULE 2).
  0.52.0 T47.VP11 build, default OFF (S6 and the anchor unchanged): vp_stop_mode off | record | node with
         vp_stop_cap_r 2.0, vp_stop_pts 3.0, vp_stop_only any | tighter (PREREG_E §E.3). At the fill, after the
         swing stop (R_sw), the dev Globex-day profile's HVN with the nearest OUTER edge beyond the line on the
         stop side gives stop_node = edge +/- 3 pt, R_node; node -> taken when R_node <= cap x R_sw (tighter:
         and R_node < R_sw), target = _tp on R_node, R_node under the R floor declines the entry at the fill
         (rejected "below_floor_node"; the swing_entry floor itself sits at the ARM on the provisional stop and
         is unchanged); record -> swing stop kept, fields recorded. vp_stop_src / vp_stop_px / vp_r_node /
         vp_r_swing / vp_r_ratio appended to trades.csv (backtest_sim AND paper_sim; backtest_hybrid's writer;
         t27_c1 only when on). Not combinable with vp_tp_mode. Wired in backtest_sim, backtest_hybrid (forward;
         HybridTickEngine reports the reject reason), paper_sim (RULE 2).
  0.51.1 T47.VP13 PATCH (PREREG_E §E.2 mechanics ruling 1): vp_balance places / refreshes a side only while
         the bar's close is strictly inside value for it (short c < VAH, long c > VAL, and on the near side of
         its own level for the shift cousins), else not placed / cancelled (vpb_cancel reason outside); fill
         at the level when the fill bar opens inside it, else at the OPEN (vpb_gap_fill, vpb_gap_pts) with R and
         a 1r target recomputed from the actual fill, the R floor on the actual R (else vpb_reject_floor_gap);
         stop and an edge target unchanged. vpb_gap_fill / vpb_gap_pts appended to VPB_COLS (trades.csv).
  0.51.0 T47.VP13 build, default OFF (S6 and the anchor unchanged): strategy_mode vp_balance — a standalone
         Asia balance-fade family (PREREG_E §E.2). Per in-session bar while the book is flat, the developing
         Globex-day profile (>= vp_bal_min_bars 120 bars, not roll-adjusted) with shape D (vp_bal_band 0.30)
         rests a short limit at VAH and a long at VAL (vp_bal_shift_frac x VA width outward = the level null),
         stop = dev range edge +/- vp_bal_stop_pts 3, R < the R floor -> that side not placed, target the
         opposite VA edge (vp_bal_target edge) or 1R; vp_bal_orders refresh (re-placed each bar) | frozen.
         A bar touching both levels fills nothing. A fill is the engine's ordinary "touch", so fills / exits /
         window flatten / hold cap are the existing PaperSimEngine code; the engine tells the machine whether
         the book is flat (sm.ext_flat / ext_just_closed). S6 setup keys are not consulted. Trade record
         vpb_shape_pos / vpb_vah / vpb_val / vpb_rng_hi / vpb_rng_lo / vpb_n_bars / vpb_orders_night appended
         to trades.csv (backtest_sim AND paper_sim; t27_c1 --trades-out only under vp_balance). Wired in
         backtest_sim, paper_sim; backtest_hybrid forwards the keys and HybridTickEngine REFUSES vp_balance
         (NotImplementedError: no two-sided resting-order tick path). config/t47_vp13_asia.yaml (research).
  0.50.0 T47.VP10 build, default OFF (S6 and the anchor unchanged): vp_tp_mode off | record | node with
         vp_tp_min_r 0.7 / vp_tp_max_r 2.0 / vp_tp_cands all | poc | prior. At the FILL (entry_stop for
         swing_entry, _entry_plan's other fill-time stop paths) the developing volume profile of the
         current Globex day (completed bars >= 18:00, build_profile, NOT roll-adjusted) gives candidates
         strictly beyond the line in the trade's direction: dev POC + near edges of dev HVNs ("all"), POC
         only ("poc"), or the prior-RTH VAH/POC/VAL ("prior"); node -> tp = the nearest candidate within
         [min_r, max_r] x R, else the default target; record -> tp unchanged. vp_tp_src / vp_tp_px /
         vp_tp_r / vp_cand_r / vp_n_cand recorded on the setup and the trade; appended to trades.csv in
         backtest_sim AND paper_sim (paper_sim moves an old-schema trades.csv aside) and to backtest_hybrid's
         trades.csv; t27_c1 --trades-out appends them only when vp_tp_mode is on. Wired in backtest_sim,
         backtest_hybrid, paper_sim (RULE 2); paper_sim logs how far the warm-up primes `recent` vs the
         current Globex day's 18:00. The T36 shadow ledger and the provisional break-bar stop do not use it.
  0.49.1 T46.C2 cousin: fvg_inversion_min_age_min (default 0 = v0.49.0) — an inverted zone gates only once it is
         at least that many minutes old. Wired in backtest_sim, backtest_hybrid, paper_sim (RULE 2).
  0.49.0 T46.C2 build, default OFF (S6 and the anchor unchanged): fvg_inversion off | or | only — a gap first
         closed through its far edge flips role (broken up-gap -> resistance for shorts, broken down-gap ->
         support for longs; one slot per kind, dies on a close back through or after
         fvg_inversion_max_age_min, 240); "or" installs a setup if fvg_in OR ifvg_in, "only" on ifvg_in alone;
         fvg_inversion_side directional | any. Judged on state that predates the bar; gate_source + ifvg_* on
         the setup. Wired in backtest_sim, backtest_hybrid, paper_sim (RULE 2).
  0.48.0 T46.B1 build, default OFF (S6 and the anchor unchanged): line_mode setup_extreme | ob_open |
         cisd_low — the trigger line / retest entry at the setup candle's extreme (default), the OPEN of the
         first candle of the order-block run (_protected_swing's up-close run for a short), or that run's
         lowest low; no run -> the S6 line. A setup candle that already closed through the new line arms on
         itself (trigger_at_setup) via _arm_on_break, the SETUP branch's arming step factored out unchanged.
         Wired in backtest_sim, backtest_hybrid and paper_sim (RULE 2); trades.csv columns unchanged.
  0.47.0 T37 build, all default OFF (S6 and the anchor unchanged; OFF t31_asia / t31_london reproduce
         S6 to the trade: 1044t +72.3R / 1053t +51.4R). filter_action skip | phantom (applies to the new
         external-flag gate and to the max_r_vol_mult cap): a phantom setup lives on exactly like a real
         one (replaces / is replaced, triggers, fills, holds the one slot to its virtual exit) but the
         engine books no P&L — PaperSimEngine.phantoms / event "PHANTOM" (open = "phantom_open"),
         never trades / realized_r / on_trade, so trades.csv is unchanged (RULE 2); backtest_sim writes
         phantoms.csv, paper_sim logs PHANTOM and appends phantoms.csv. Identity: phantom on all shorts
         = S6 longs (Asia +63.5R, London +28.0R); Asia shorts flagged VIX9D/VIX >= 1 at the prior close
         = 176 phantoms -27.0R. ext_flags_file (+ ext_flags_labels): CSV start_et,end_et,side,label, naive
         ET, half-open, matched on the setup-candle time (src/ext_flags.py, one implementation); paper_sim
         reads the file once at start-up (prepare it in advance). tp_fraction (default 1.0): f closes at
         the target, the runner keeps the original stop (no breakeven) to stop / window flatten / gap /
         hold cap; one trade row, rr blended, exit_kind "TP+<runner exit>", slip_frac = 1-f read by
         src/perf.py; a bar holding both stop and target is stop-first (whole position -1R), fill-bar
         target per same_bar_tp. Wired in backtest_sim, backtest_hybrid (phantoms honoured; tp_fraction
         != 1 raises), paper_sim; paper_bot (legacy order bot) refuses all three. t27_c1: --phantoms-out,
         PHANTOM block (per market x half x year), trades-out gains setup_dt + net_rr columns.
         sweep_tools phantom-null: trade-matched phantom null (strata market x side x half, seedable).
         research/T37/flags/build_vix_flags.py -> vix_flags.csv (VIX9D/VIX >= 1.00 / 0.95, VIX/VIX3M >= 0.95).
  0.46.0 T36: shadow setup ledger (src/shadow_ledger.py) + setup-flow gates, all default OFF (anchor
         green, 225 tests). setup_flow_source off | setups | sweeps: every qualifying setup (or every
         sweep candle) of either side is resolved by the strategy's own rules (trigger, retest fill,
         swing_entry stop, R floor, 1R target, hold cap, window flatten) WITHOUT the one-position
         constraint; an outcome exists only from the bar it resolved on (prefix-invariance test).
         setup_flow_gate opp_flow | same_flow | same_loss | opp_win with setup_flow_window_min /
         setup_flow_min; features flow_* recorded on setups and trades. Wired in backtest_sim,
         backtest_hybrid, paper_sim (RULE 2; computable live from 1m bars). backtest_sim.run takes a
         research hook (_on_engine). scripts/t36_flow_labels.py: stage-0 label screen + hand-check print.
  0.45.0 T34: iccisd_ltf_fvg (ltf default | 1m: the K1 N-minute setup candle must close inside a standing
         1m gap instead of an N-minute gap; RULE 2 wiring in backtest_sim / backtest_hybrid / paper_sim).
         scripts/d4_vol_sizing.py (vol24-tilted sizing re-score + year-stratified shuffle null),
         scripts/p2x_guards.py (exit tail guards from trade CSVs). Default OFF; anchor green.
  0.44.0 T33 options, all default OFF (anchor green): side_mode (both|long|short — the other side's
         setups are filtered before every gate), setup_wick_windows (ET scope for the setup-wick gates,
         same pattern as htf_c2_windows), key_level_filter (A3 as an overlay: htf = the forming clock
         hour raided a pool level — previous day H/L, last completed Asia/London/NY H/L — and the setup
         closed back inside; bar = the setup candle itself raided it), vol_measure (what the T32
         vol-relative options read: vol24 | tr120 = mean 1m TR of the last 120 bars | pdr = previous
         trading day's range). Wired in backtest_sim, backtest_hybrid, paper_sim (RULE 2; all computable
         live from 1m bars). t27_c1: side x market x half block. scripts/sweep_tools.py: parallel cell
         runner + stage-1 judge + null scorer.
  0.43.0 T32 sweep-3 options, all default OFF (anchor green, 213 tests): min_r_vol_mult (V1: R floor
         = max(min_r_pts, k*vol24)), tp_vol_mult (V2: TP distance = k*vol24 pts), setup_wick_max_vol_mult
         (V3: setup own-side wick <= k*vol24), iccisd_ltf_min (K1 on N-minute structure: setup/T-spot/
         CISD/protected swing on completed clock-aligned N-min candles, trigger+entry on 1m), sweep_ref
         session_level / session_only (A3: the setup candle raids a key level — previous-day high/low and
         the last completed Asia/London/NY ranges — instead of the previous candle), smt_htf_filter +
         smt_htf_tf_min (SMT on the hourly candle vs ES; backtest only, live engines refuse it).
         Wired in backtest_sim, backtest_hybrid, paper_sim (RULE 2). FIX: HybridTickEngine never
         accepted the v0.35+ state-machine options, so backtest_hybrid.build_engine raised TypeError
         for every config; it now forwards them (**sm_opts). t27_c1: --trades-out, top5pct block.
  0.42.2 Consolidation (2026-10-03): config/current.yaml = the current best (S6, identical to
         trader_ict_asia_london.yaml but its log folder); docs/START_HERE.md (entry point: state,
         strategy, map, commands, rules, known bugs) and docs/VERSIONS.md (every strategy version
         S1-S6c, latest first, results per market x year) + CLAUDE.md RULE 5; optimize-research skill
         rewritten for the per-market / pre-registered / Fable-manager workflow; README rewritten;
         legacy paper configs labelled; unused research/MTLS configs moved to config/archive/;
         superseded handoff docs to research/archive/ and docs/archive/; dangling tick-data
         symlinks removed. No engine change (208 tests green, current.yaml reproduces S6 exactly).
  0.42.1 scripts/version_report.py: re-runs every strategy version (S1-S6c) on one yardstick
         (2020-01 -> 2026-10-01, defer, three markets, per year) for docs/VERSIONS.md.
  0.42.0 tp_r_mult (default 1.0; 0 = no target): TP at line -/+ k*R in every stop path; a win
         books |tp - entry| / R (exactly 1.0 at the default). setup_wick_max_pts (N2c: setup
         own-side wick <= x points, 0 = off). max_hold_bars is now read from config (default
         480 = the old fixed cap) in backtest_sim, backtest_hybrid and paper_sim (RULE 2).
  0.41.0 strategy_mode "iccisd" (T31.K1, default "default"): the IC-CISD model as its own
         setup rule — previous 1h candle a reversal closure in the trade direction, setup in
         the T-spot (beyond the forming hour's open), trigger + retest entry at the CISD level
         (lowest low of the up-close run); stop/TP from stop_mode. Wired in backtest_sim,
         backtest_hybrid, paper_sim. The htf tracker keeps the previous two candles' OHLC.
         t27_labels: K8 labels (forming-1h own-side wick share <= 0.4 / 0.5; setup wick <= 3pt).
         scripts/t31_k6c.py: K6c stage-2 re-score (exit kinds, target distance, cousins).
  0.40.0 T31 order #3 options, all default OFF (anchor green): pdh_sweep_filter (K2: the
         trading day swept the previous day's high/low and the setup closed back inside);
         entry_mode fvg_edge / trigger_mid (K3: resting entry at the gap's near edge / the
         trigger candle's 50%); cancel_on_close_back (K5, only meaningful with those modes);
         stop_mode protected_body + protected_swing allowed with the retest entry (K4);
         smt_es_filter (N3: ES did not confirm the sweep) — ES feed in backtest_sim only, the
         live engines (paper_sim, backtest_hybrid) refuse the option explicitly (RULE 2: no
         silent divergence).
  0.39.1 t27_c1.py: long / short split in every cell. Harness only.
  0.39.0 T31 sweep-2 order #2 options, all default OFF, wired in backtest_sim, backtest_hybrid,
         paper_sim (RULE 2): trig_body_min (breakout-candle body share), setup_wick_ratio_max
         (setup own-side wick share), trig_late_skip_min (skip a trigger late in the clock hour),
         htf_c2_anchor_min (shift the C2 candle boundaries). Swing-count filter events now carry
         gate="swing_count". cancel_on_close_back NOT built: with a resting limit AT the line a
         close back through the line always touches it first, so the rule can never fire.
  0.38.2 T31 sweep 2 setup: per-market configs t31_{asia,london,ny_noc2,ny_c2}.yaml; t27_c1
         asserts the fresh-data reserve (no bar >= 2026-10-02 unless --allow-reserve); t27_rescore
         --config flattens at that config's window closes. No engine change.
  0.38.1 t27_labels.py: --window and --market (analyse one market's trades), NEWYORK rows.
         Comment fix in trader_ict_asia_london.yaml. No engine change.
  0.38.0 htf_c2_windows (default None = everywhere): the 1h C2 filter applies only to
         setups inside the listed ET windows — wired in backtest_sim, backtest_hybrid and
         paper_sim (RULE 2). config/trader_ict_asia_london.yaml: Asia 20:00-00:00 without C2
         + London 02:00-09:30 with C2, floor 12, gap either side (T29). Research, not deployed.
  0.37.0 RULE 3 is now three markets: src/sessions adds new_york (09:30-16:00 ET) ->
         NEWYORK, so every split shows ASIA / LONDON / NEWYORK. t27_c1.py --window HH:MM-HH:MM
         and NEWYORK rows. No engine behaviour change (session labels are reporting only).
  0.36.0 T27.B4 (ICT Track A), default OFF, anchor green: entry_mode "trigger_close" —
         the breakout candle is the signal, market fill at the next bar's open, no retest;
         stop_mode "protected_swing" — stop beyond the extreme of the up-close (down-close)
         run into the setup candle + the setup candle, +/- swing_stop_ticks. A market fill
         at the open makes the fill bar post-entry: a fill-bar TP counts, stop+TP in the
         same bar resolves as a loss and is counted (entry_bar_ambiguous). Setups record
         prot_swing / cisd_run_len / cisd_level. Options pass through every engine that
         already forwards entry_mode / stop_mode (backtest_sim, backtest_hybrid, paper_sim).
  0.35.2 config/trader_ict_c2_floor12.yaml (T27.C1 research config: min_r_pts 12 + 1h C2
         gate, full 16:00-09:30). tick_months.py exits with a readable message when a tick
         file is missing (the three tick months were symlinks into a deleted worktree).
  0.35.1 scripts/t27_c1.py: --keep-session (run a config's own window, e.g. the Asia
         killzone), monthly and market x year tables. Harness only; no engine change.
  0.35.0 Two engine options, default OFF (anchor green), wired into backtest_sim,
         backtest_hybrid AND paper_sim (RULE 2): htf_c2_tf_min / htf_c2_filter — the
         Candle-Range-Theory C2 gate (forming htf candle swept the previous one's extreme,
         setup closed back inside; identical to T26's c2_60 on all 788 trades of a check
         window), recorded as c2_htf on setups and trades; skip_prob / skip_seed — a
         seeded random drop of setups that passed every gate, the in-engine null for T27.
  0.34.1 scripts/t27_rescore.py (T27 work order #2 part 1): re-scores the B0 trade stream
         under a 2R target, a structural target, a close-beyond-protected-swing exit and a
         3-bar time stop. Its identity replay reproduces all 20,345 recorded outcomes
         (gap / session-end / 480-bar hold rules mirror sim_engine._walk_one). No engine change.
  0.34.0 scripts/t27_labels.py — T27 Stage-L labelling pass (work order #1): key-level
         sweep, equal highs, CISD at the trigger (lowest-low reading), trigger body,
         trade inside the hour after a 1h C2, early trigger, FVG+BOS, displacement,
         midnight-open side, 5m FVG, setup wick class, room to 2R, SMT vs ES / YM, with a
         year-stratified random null and a per-label leak check. Research only, no engine
         change. Configs trader_ict_reject_rth_{open,lunch}.yaml for T27.W1.
  0.33.5 scripts/test_idea.py follows RULE 4: defaults to bars 2020-01-01 -> latest
         (10yr + oos CSVs stitched), split 2023-06-01, config trader_ict_reject.yaml,
         same_bar_tp defer; reports each half PER MARKET and scraps an idea that
         regresses Asia or London beyond tol. optimize-research skill updated to match.
  0.33.4 location_features --trades-csv: one row per trade with stop size r, gross rr,
         net R after friction (bar_window FR) and every feature label, for the T26b
         stop-size split. Research only; no engine change.
  0.33.3 scripts/location_features.py (T26 screen): labels every trade of one config
         with the trader's 2026-10-02 confluences (premium/discount vs a 15m/60m/day
         range, gap 50% reached, gap intact before the fill, HTF C2, BOS side) and
         reports allowed vs forbidden per market and per year. Research only; no
         engine change.
  0.33.2 export_session_trades --mode bars: export a session's trades over ANY bar
         window (stitching the 1m CSVs, --same-bar-tp defer by default) instead of
         only the 3 purchased tick months. Each trade is charted from the earliest
         source file that contains it, so the chart's 3000-bar warm-up has history.
  0.33.1 export_setup_charts: --outcome "all", a `chart_name` column in the trades CSV
         to fix the output filename (so a set can be numbered across several bar
         files), and --subdir-by-outcome to split win/ loss/ flatten/. Adds
         scripts/export_session_trades.py, which exports every trade of one trading
         session from the tick months as numbered charts plus a review CSV.
  0.33.0 session.flatten "day": a position opened inside a trading window is no longer
         force-flattened when that window closes — it runs through the dead hours
         between markets to its stop or target, and is flattened only when the trading
         DAY ends (trader, 2026-09-23). Entries stay confined to the windows. Both
         engines keep WALKING a live position through the dead hours, so its stop and
         target still fire there; only the forced exit moves. Default "window" keeps
         the old behaviour. FIX: scripts/paper_sim.py carried a FOURTH private copy of
         the window predicate that understood only one start->end block, so a live bot
         on a disjoint-window config would have traded the dead hours the backtest
         skipped — it now delegates to src.sessions like everything else (RULE 2).
  0.32.1 RULE 3 (CLAUDE.md): every run reports PER MARKET, never pooled. bar_window and
         tick_months now print the session split by DEFAULT; --pooled-only suppresses it.
  0.32.0 session mode "windows": SEVERAL DISJOINT trading blocks, so the dead hours
         between sessions are not traded (trader, 2026-09-23: "when UK trading hours
         are over there is a gap until Asia begins, we do not trade those hours").
         window_pred now lives ONCE in src/sessions.py and is imported by
         backtest_sim, backtest_hybrid and replay_session — they had three separate
         copies, which is exactly the drift RULE 2 exists to prevent. bar_window takes
         "session.windows=20:00-00:00|02:00-05:00" and reports `cut`, the number of
         trades flattened at a window close instead of reaching stop or target.
  0.31.2 bar_window variants can override the TRADING WINDOW ("session.end_et=05:00"),
         so a session split can be re-run as a real shortened window instead of being
         inferred by adding up buckets — leaving the session flattens an open position
         at the next bar's open, so the rows are not additive.
  0.31.1 src/sessions.py + `bar_window.py --by-session`: every run can now be split by
         WHICH MARKET was trading instead of pooling them. The 16:00->09:30 window
         spans Asia, London and the NY pre-open, and every result before this pooled
         all three. Buckets are contiguous and cover the whole window so the rows add
         up; the `asia` (20:00-00:00) and `london` (02:00-05:00) rows are exactly the
         ICT killzones the trader's own chart marks. Reporting only — no execution
         change. (BACKLOG item, requested 2026-09-23.)
  0.31.0 setup_wick_rule — a SETUP gate comparing the setup candle's wick to the
         NEAREST PREVIOUS CONFIRMED swing high (short) / low (long). "longer" = wick
         LENGTH (the trader's own wording, 2026-09-23): short needs
         high - max(open, close) strictly greater than that swing candle's upper
         wick. "beyond" = price LEVEL: the setup high must sit above the swing high.
         "off" is the default. Causality: the pivot centre is at most setup-2, so its
         confirming right neighbour is the last completed bar before the setup candle.
         Screened in a worktree (IDEAS.md T22): "longer" only helps ON TOP of
         v0.30.0 directional gaps — on the old single-slot gaps the two readings
         ranked the other way round, which is logged as a stability caution.
  0.30.0 fvg_side_mode — the engine now tracks TWO fair-value gaps independently
         instead of one slot holding "the last gap, any direction". A DOWN-move gap
         (zone ABOVE price) is the short's gap; an UP-move gap (zone BELOW price) is
         the long's. Each is broken and counts its own attempts separately, and a new
         gap of one direction no longer erases a live gap of the other.
         fvg_side_mode "directional" (trader, 2026-09-23) judges a SHORT only against
         the down gap and a LONG only against the up gap; "any" (DEFAULT) keeps the
         pre-0.30.0 single-slot behaviour that every earlier result was measured with.
         NOTE this REVERSES the trader's 2026-09-02 answer that the gap counts
         regardless of the direction it formed in (see IDEAS.md T3/T19).
         `last_fvg` survives as a read-only property returning the most recently
         formed gap, so the chart/flag exporters and "any" mode are byte-identical.
  0.29.2 Chart README no longer hardcodes "SL = that swing +/- 3 points" — it reads the
         configured buffer, so a swing_stop_ticks: 0 run reads "SL = that swing exactly".
         Adds config/trader_ict_reject_sl0.yaml: the trader's rule set with the ORIGINAL
         stop (on the swing wick, no buffer).
  0.29.1 Reporting/charting parity for the three new levers: the tick engine now carries
         fvg_tested onto the trade record (and trades.csv writes it), and
         export_candle_flags.build_machine — which export_setup_charts uses to redraw a
         setup — now reads sweep_mode / entry_mode / fvg_mode from the config. Without
         this a chart of a reject_high setup was annotated by a default "close" machine.
  0.29.0 fvg_mode — WHAT the FVG gate asks of the setup candle. "close_in" (default,
         what every result before today was measured with) = its CLOSE sits inside
         the gap. "test" (trader, re-confirmed in person 2026-09-23) = its WICK
         reaches into the gap and its CLOSE does not pass through the far edge —
         "tests it but does not break it" — which is strictly WIDER: a candle that
         pokes into the gap and closes back out on the NEAR side is the cleanest
         rejection of all and close_in threw it away. This matters most in exactly
         the configuration we now want: a reject_high setup candle must close BELOW
         the previous candle's high, so it can only ALSO close inside a gap above
         when price had already rallied into that gap on an earlier candle —
         close_in was structurally excluding most clean sweeps. New feature
         fvg_tested recorded on every setup/trade. Read from config in backtest_sim,
         paper_sim AND backtest_hybrid (tick). config/trader_ict_reject.yaml holds
         the trader's rule set as confirmed 2026-09-23.
  0.28.2 sweep_mode + entry_mode reach the TICK engine (src/hybrid_engine.py,
         scripts/backtest_hybrid.py) — without this the two new levers could not be
         checked against tick-exact execution, which is the only way to settle a
         config whose R is small enough that the fill-bar TP assumption dominates
         (entry_mode sweep_mid at a 1pt stop swings from -$5.23 to +$14.00 gross per
         trade between the 0% and 100% credit bounds). A "fill_at_open" pending
         fills on the minute's FIRST print, the tick analogue of the bar engine's
         bar.o entry, with the same stop plan and R gates.
  0.28.1 FIX (entry_mode "sweep_mid", caught before any result was believed): a limit
         can only REST on the correct side of the market. When the rejection candle
         already closed at/through its own 50% level the order is MARKETABLE — a
         broker fills it at once — but the machine was queuing it and filling at the
         midpoint on a later bar, i.e. at a WORSE price than the market offered, one
         bar late. Such setups now take the same next-bar-open market entry as
         sweep_close. It matters most where the idea makes least sense: 91.7% of
         "close" (expansion) setups are marketable this way (that cell had printed a
         37.7% win rate), 24% of reject_high, 1.1% of reject_low.
  0.28.0 entry_mode: WHEN a setup candle is traded. "break_retest" (default, what
         every result to date was measured with) = wait for a close through the
         setup candle's far extreme, then fill a resting limit at that extreme on a
         later touch. "sweep_close" = the rejection candle IS the trigger, market
         entry at the OPEN of the next bar (a close-of-bar decision cannot fill
         inside its own bar; entry at the open also makes the whole fill bar
         post-entry, so there is no same-bar TP ambiguity). "sweep_mid" = resting
         limit at 50% of the rejection candle's range (ICT equilibrium of the raid
         leg), filled on a later touch, replaced by a newer sweep like any pending.
         With no breakout bar the stop comes from _entry_plan(): the swing scan for
         stop_mode swing/swing_entry, else beyond the setup candle's own far wick.
         R gates are applied where R becomes known. Read from config in BOTH
         backtest_sim and paper_sim (RULE 2); default OFF. NOTE: scripts/paper_bot.py
         places live orders off the `armed` event and is NOT wired for a market
         entry — do not switch a live bot to sweep_close without doing that first.
  0.27.0 sweep_mode: the SETUP-CANDLE definition is now a lever. "close" (default,
         the original +211R-anchored rule) = the candle CLOSES beyond the previous
         candle's extreme (an EXPANSION close). The new "reject_*" modes are the ICT
         liquidity sweep the trader described (2026-09-11): the candle's WICK takes
         the previous extreme and the close is REJECTED back — reject_high (close
         back inside the prior range), reject_close (below/above the prior close),
         reject_low (a full engulf of the previous candle), reject_body (the sweep
         candle itself closes against its own open). Outside bars resolve to the
         side with the larger excursion beyond the prior extreme. Read from config
         in BOTH backtest_sim and paper_sim (RULE 2); default OFF.
  0.26.4 Chart layout rules: tags above key candles only, prices labelled once in the
         right margin (collision-spaced), no arrows, phase shading, outlined key
         candles, dimmed pre-context, fixed width per candle, legend of symbols.
  0.26.3 export_setup_charts: machine rebuilt from --config, both moving averages drawn
         (orange main / navy second, off-screen note), per-candle role row, FVG zone,
         stop swing; config/trader_fvg_1h_1m.yaml (research, best in-sample, fails OOS).
  0.26.2 FIX: STRATEGY_VERSION had been stuck at 0.23.0 since the 0.24.0 commit (the
         bump edited the changelog, not the constant — the exact failure RULE 1 warns
         about). Reports persisted between commits 02316a7 (0.24.0) and e9f7e68 (0.26.1)
         are stamped "v0.23.0+<hash>"; the git hash still identifies the code exactly.
         The constant is now asserted on every bump.
  0.26.1 Trend-average candles (N-minute) align to the 18:00 ET session start so 4h /
         12h candles never straddle the daily break.
  0.25.0 trend_ma_tf_min: the trend average can be built on N-minute or DAILY (1440,
         18:00 ET session boundary) candle closes, so "SMA20" can mean the 20-DAY
         line a trader sees, not 20 one-minute closes. Completed candles only.
  0.24.1 trend_ma_type "ema" | "sma" for the trend gate (trader: check SMA20 too).
  0.23.0 Liquidity-sweep indicator (trader, 2026-09-02): LiquiditySweeps tracker
         (src/liquidity.py) — HTF swing high/low = liquidity price; 1m close through
         it = break -> replaced by the closest swing beyond price; 1m wick to it with
         close inside = sweep. Setup gate liq_sweep_filter (+ liq_sweep_tf_min,
         liq_sweep_lookback), features liq_swept/level/age on every trade, per-candle
         flags. Owned by the state machine so all entry points feed it identically.
  0.22.0 same_bar_tp="frac" + same_bar_tp_frac: credit a fixed, deterministic share
         of the AMBIGUOUS fill-bar TPs (TP in range, bar did not open through the
         entry) so bar-only runs can show a pessimistic RANGE (0/20/50/100%) instead
         of one bound. Tick data on the 3 months says the true share is 51% (93 of
         184 ambiguous cases printed the TP after the fill; 12% hit the SL; 38% ran on).
  0.21.0 FVG attempts (trader's indicator): count of candles that wicked into the
         active gap without closing through it; recorded per trade (fvg_attempts),
         gates fvg_min_attempts / fvg_max_attempts (default OFF). Per-candle flag
         export (scripts/export_candle_flags.py): is_setup, target, swings, sweep,
         trigger, touch, active FVG + attempts, in_fvg, ema, reset — ET-stamped.
  0.20.0 setup_gate_mode "or": with BOTH the swing-count gate and the FVG gate on, a
         sweep is a setup if it passes EITHER (trader: "3 swing highs OR a close
         inside the FVG"). Default "and" keeps every prior result byte-identical.
  0.19.0 Trend gate (trader's request 2026-09-02): trend_ema_len>0 -> no SHORT setup
         with the sweep close above the EMA of closes, no LONG below it; ema_dist
         recorded on every trade. Default OFF (anchor untouched). scripts/sweep_grid.py
         sweeps several keys at once on tick-resolved execution.
  0.18.2 scripts/sweep_param.py — generic one-key tick-resolved sweep. Stop-buffer
         sweep (swing_stop_ticks 0/1/4/12) on the 3 tick months: 12 ticks best net
         in every month; tighter buffers raise gross in Sep but lose more to friction.
  0.18.1 scripts/export_setup_charts.py — annotated 1m charts of individual setups
         (setup, counted swings, last FVG, trigger, entry, stop swing, SL/TP, exit)
         for review with the trader; SweepStateMachine.swing_pivots() exposes the
         counted pivots (same list the gate counts). sweep_swing_count event
         counter tolerates non-swing setup_filtered events. No execution change.
  0.18.0 Fair-value-gap setup gate (trader's indicator, 2026-09-02): the machine
         tracks THE LAST gap between the wicks of candles 1 and 3 (any direction)
         and marks it broken on a close through its far side; a setup of either
         side qualifies when it closes inside the unbroken gap. Features recorded
         on every trade (fvg_in/kind/size/eaten/wick_broke/age); gates fvg_filter,
         fvg_max_eaten, fvg_min_size_pts, fvg_reject_wick_break, all default OFF.
         scripts/sweep_fvg.py sweeps them on tick-resolved execution. Anchor untouched.
  0.17.0 Swing-count setup gate (trader's indicator, 2026-09-02): a setup candle
         qualifies only if it closes beyond >= swing_count_min swing highs/lows
         inside swing_count_window_min minutes before it; a failing sweep is not a
         setup (not installed, does not replace). Default OFF; count recorded on
         every trade (swing_count). scripts/sweep_swing_count.py sweeps the grid
         on tick-resolved execution, loading each month once. Anchor untouched.
  0.16.0 stop_mode="swing_entry" — the trader's stop as re-confirmed in person on
         2026-09-02: decided at the ENTRY (not the break), swing_stop_ticks (12 =
         3pt) beyond the FIRST swing high/low to the left of the entry candle, no
         lookback limit, no fallback (no swing -> entry declined). Resolved by the
         shared SweepStateMachine.entry_stop() from the bar engine, the tick engine
         AND the live bot at fill time (RULE 2). config/trader_basics.yaml = the
         trader's rules with every one of OUR filters off. Anchor untouched.
  0.1.0  first versioned build: winning config (extreme stop, same_side_replace,
         vol-cap 2.0, vol-gate 7.75, R-floor 8); per-run persistence; perf module.
  0.1.1  OOS/cross-config analysis tool (scripts/analyze.py), backtest_sim OOS
         date-slicing, overext_filter research option (off; didn't bank in-engine).
  0.1.2  be_r breakeven-stop research option (off). 60%-win-rate goal concluded a
         structural ceiling: WR is ~53-55%; no lever reaches 60% without cutting R.
  0.1.3  scripts/multi_ticker.py (cross-ticker generalization via Databento).
         OOS: edge survives but config partly overfit; cross-ticker: works on
         NQ+ES, marginal GC, FAILS on RTY+YM (large-cap-index edge, not universal).
  0.1.4  Clean proven baseline: every param OOS-justified one-at-a-time (CONFIG.md).
         Dropped redundant max_r_pts; swing REJECTED, vol-cap PROMOTED (lower DD).
  0.2.0  Fix: STRATEGY_VERSION had been stuck at 0.1.1 (0.1.2-0.1.4 only updated
         this changelog, not the constant) -> reports were mislabeled; corrected
         and this constant is now the single source of truth. Plumb overext_filter
         + be_r from config through BOTH backtest and live (parity). Accurate
         dirty detection (vs HEAD, incl. staged). Unified trades.csv schema.
  0.3.0  optimize-research system (test_idea.py harness + research/IDEAS.md +
         optimize-research skill). Honest trailing-exit primitive (trail_after_r/
         trail_buffer_r, OFF by default), plumbed into BOTH backtest and live.
         Its intrabar fill is UNOBSERVABLE on 1m bars, so trail_mode exposes both
         bounds: "adverse" (worst-case, the honest default) and "lagged"
         (optimistic) — any path-dependent exit whose bounds diverge materially is
         unverifiable on 1m data and must not be promoted. Batch-1 research: A1/A3/
         C1/C2/C4 all tested, NONE promoted (A1 failed proxy-robustness; C1 shown
         unverifiable, lagged +180R vs adverse -270R). Anchor still +211.0R (OFF).
  0.4.0  FIRST research-driven strategy improvement DEPLOYED: stop_mode="wick" (B2)
         — stop at the SETUP candle's own far wick + wick_stop_ticks (default 1),
         a tighter structural stop than "extreme". Turned ON in paper_sim_nq.yaml +
         paper_sim.yaml; plumbed into BOTH backtest and live (RULE 2). Validated
         in-sample (2025-26: train +29.5/test +38.6R, full +268 vs +206) AND
         out-of-sample on an untouched year (2024-25: train +8.7/test +40.3R, full
         +188 vs +139) — both halves of two independent years, lower drawdown,
         intrinsic at floor 0. Mirror of the SCRAPPED B1 (widening the stop hurt).
         Anchor unchanged at +211.0R (the +211 replay uses stop_mode="extreme").
  0.4.1  Report: added an account simulation to src.perf — starting balance,
         average trade size ($/contract), and ending balance (fixed-fractional at
         risk_pct% of start, no compounding). backtest_sim takes --start-balance
         (default $10k). Reporting only; engine + strategy unchanged, anchor +211.0R.
  0.4.2  F1 constant-$ position sizing (research batch 3). Opt-in realistic
         integer-contract account sim in src.perf (risk_per_trade_usd / contract_cap),
         exposed via backtest_sim --risk-per-trade-usd / --contract-cap; reports the
         $-equity + max-$ drawdown when sizing each trade to a fixed $ risk. R-stream
         is byte-identical (WR/net-R/R-drawdown unchanged) — sizing/reporting ONLY,
         NOT a strategy change, so no engine edit and no paper_sim parity needed (the
         live path has no account sim). Validated: at equal $-exposure, constant-$
         cuts max-$ drawdown ~20% in BOTH halves (train 11.2->8.6%, test 8.6->6.8% of
         peak) vs naive flat-1-contract, same R-edge. Adopted as the LIVE sizing
         policy (CONFIG.md). Default OFF; anchor unchanged at +211.0R.
  0.4.3  Ops fix: oos_update.py clamps the Databento pull `end` to the end the API
         will actually serve and retries — utcnow() trips 422s from BOTH publishing
         lag (data_end_after_available_end) AND the license embargo on recent ~hours
         (dataset_unavailable_range, serves up to ~now-8h); the allowed end is parsed
         from the error. Engine + strategy UNCHANGED, anchor +211.0R. First OOS
         forward record is produced under this version.
  0.5.0  New engine option: loss-rate cooldown (cooldown_loss_rate / _window_h /
         _min_trades / _pause_h) — pause NEW entries for _pause_h hours when the
         trailing-_window_h closed-trade loss rate crosses _loss_rate (min
         _min_trades). Default OFF (loss_rate=0) so behaviour + anchor +211.0R are
         unchanged; wired into backtest_sim, paper_sim, oos_update (RULE 2). Under
         evaluation via the train/test both-halves gate — NOT yet in the deployed
         config.
  0.6.0  New engine option: retest-delay entry embargo (entry_embargo_bars +
         embargo_mode) in state_machine — a PENDING touch within k bars of the
         breakout is an instant slice-through (trending-tape failure mode); mode
         "wait" holds the pending for a later retest, "cancel" voids it. Default
         entry_embargo_bars=0 => OFF, anchor +211.0R unchanged; wired into
         PaperSimEngine + backtest_sim/paper_sim/oos_update (RULE 2; paper_bot.py
         still to wire on promotion). Under train/test both-halves evaluation.
  0.7.0  New engine option: max_concurrent (default 1) — generalizes the single
         self.pos to a list of up to N simultaneous virtual positions; the
         single-track state machine still emits one PENDING, so N>=2 lets a new
         setup's touch open a 2nd position instead of being skipped "in_position"
         (takes MORE of the same setups, no selection). Default 1 reproduces the
         single-position book byte-for-byte -> anchor +211.0R unchanged. Wired
         into backtest_sim/paper_sim/oos_update (RULE 2). Under evaluation
         (matched-$-risk); NOT deployed.
  0.7.1  Live-bot alignment (RULE 2): scripts/paper_bot.py (the real-order IBKR bot)
         now reads stop_mode / wick_stop_ticks / same_side_replace from config and
         passes them to BOTH SweepStateMachine constructions; config/paper_bot.yaml
         updated to the deployed v0.4.3 params (wick stop, same_side_replace,
         max_r_vol_mult 2.0). Before this, paper_bot silently traded the old
         extreme-stop baseline — a RULE 2 gap. No engine/strategy logic change;
         backtest/paper_sim/anchor unaffected.
  0.8.0  paper_bot risk-based position sizing (sizing.mode "risk_pct"): contracts =
         (account_usd * risk_pct%) / (R_pts * $/pt), capped at max_contracts. Scales
         $ exposure only — R accounting (WR, R-multiples) unchanged; entry/exit/stop
         logic untouched (anchor unaffected). Live-bot-only; backtest/paper_sim keep
         their fixed-fractional perf model. Configured for a pretend $10k @ 2%/trade.
  0.8.1  Live-bot safety fix (paper_bot only): an un-placeable protective stop no
         longer strands a NAKED position. When a re-attach would place a STP whose
         price is already through the market (short SL <= price / long SL >= price),
         IBKR cancels it instantly (Error 202) and the watchdog looped forever with
         the position unprotected — observed live 2026-07-29 (short 2 MNQ @ 27971
         ran naked to 28060 after its OCA was cancelled). _place_protection now
         detects stop-through-market (vs prev_close) and FLATTENS at market instead
         of re-attaching a doomed stop; _check_protection short-circuits when that
         flatten fires; and cancelled/inactive protective legs are now logged.
         Live-execution robustness only — no engine/strategy change, backtest/
         paper_sim/anchor (+211.0R) unaffected, no RULE-2 parity needed (backtest
         has no broker/OCA; its sim fills a breached stop at the stop level).
  0.8.2  TRUE root-cause fix for the naked-position incident (paper_bot only).
         _cancel_resting_entry unconditionally cancelled self.bracket_trades —
         but once in a position those ARE the live TP/SL protection (placed post-
         fill), so a pending_replaced/reset event WHILE HOLDING a position
         cancelled the OCA and left the position naked (observed 2026-07-29: a
         pending_replaced fired inside the short @ 27971, killed its protection,
         Error 202, then the un-placeable re-attach loop). Now bracket_trades is
         only cleared when FLAT (position_side is None); while in a position the
         cancel path touches the resting ENTRY only, never the protection. v0.8.1
         (flatten on un-placeable re-attach) remains the backstop; this removes
         the cause. Live-execution only — no engine/strategy change, anchor
         +211.0R green, backtest/paper_sim unaffected, no RULE-2 parity needed.
  0.8.3  Bot-side STOP ENFORCEMENT backstop (paper_bot only). IBKR's stop is held+
         triggered on IBKR's servers, but the trigger engine needs live data: on
         2026-07-30 a TWS<->IBKR data-farm blip (Error 1100/1102) starved it exactly
         as price crossed the SL, so a valid, still-working SL (PreSubmitted) never
         fired and a short ran ~60pt (-2.9R vs -1R planned) past its stop before a
         manual flatten. New _enforce_stop (called each bar from _reconcile): if a
         COMPLETED bar CLOSES beyond our stop yet the broker still shows the position
         open, the broker stop did not honor -> force-flatten at market; if the
         broker shows flat, the stop/TP filled and we only missed the event ->
         reconcile to flat. Close-based (not wick) to avoid false-flattening a
         pierce-and-recover and the in-flight-fill race. Complements v0.8.1
         (protection never placed) and v0.8.2 (protection cancelled in position);
         this covers protection present-but-not-triggered. Live-execution only — no
         engine/strategy change, anchor +211.0R green, backtest/paper_sim unaffected.
  0.9.0  Live Telegram notifications wired into paper_bot (src/notify.py, added
         earlier standalone). paper_bot.log now mirrors routed events to Telegram;
         messages enriched with the data the trader asked for: session start
         ("STARTING TRADES"), ORDER PLACED (candle ts / stop / qty / $ notional),
         ORDER FILLED (+ fill price), TP+SL PLACED, POSITION CLOSED (R + $ PnL),
         BOT DONE, and real IBKR errors + code exceptions (benign 21xx/202 codes
         filtered). Every trade message carries a TradingView deep link
         (CME_MINI:<sym>1!) to eyeball the setup. At shutdown the bot generates the
         day's session_report and attaches it (zipped) to Telegram. Notifier is
         non-raising + throttled on a background thread (never blocks trading);
         config logging.telegram.enabled gates it (now true). Live-execution
         observability only — no engine/strategy change, anchor +211.0R green,
         backtest/paper_sim unaffected.
  0.9.1  Fix broken-bracket vs naked-watchdog race (paper_bot only). On 2026-07-30
         (a 99pt/min bar) a BUY limit through-filled BELOW its own stop; the correct
         broken-bracket flatten kicked in, but _market_flatten's ib.sleep pumps the
         event loop, so _check_protection ran RE-ENTRANTLY mid-flatten, saw a
         position with no protection, fired a spurious "NAKED -> re-attaching" alert
         and re-attached a bracket that instantly stopped out -> "re-attach FAILED"
         safety flatten. End state was flat/safe but the alerts were contradictory
         (order filled + NAKED + closing at once). Fix: a self._flattening guard set
         around _flatten so the watchdog stands down while a flatten is in-flight;
         and _check_protection re-checks broker position after the re-attach wait so
         it reconciles to flat instead of a scary safety-flatten when the position
         already closed. Live-execution only — no engine/strategy change, anchor
         +211.0R green, backtest/paper_sim unaffected.
  0.9.2  Fix reconnect-to-NAKED crash loop + Telegram repeat-spam (2026-07-30: a
         ~21min TWS outage left a long whose OCA didn't survive; on reconnect
         _resync rebuilt self.active WITHOUT tp/stop, so _place_protection did
         self.active["tp"] -> KeyError('tp') every ~1s — an infinite NAKED->error
         loop that never protected/closed the position and flooded Telegram).
         Fixes (paper_bot): (a) _resync flattens a position that reconnected with
         no surviving protection (levels are unrecoverable; holding/guessing is
         unsafe); (b) _place_protection flattens instead of KeyError when active
         has no tp/stop. (notify) dedup: repeated warn/error alerts collapse by
         digit-normalized signature, re-alerting at most once per
         logging.telegram.dedup_sec (default 300s) — reconnect/naked-loop spam is
         silenced while distinct trade events always send. Live-execution only —
         no engine/strategy change, anchor +211.0R green, backtest/paper_sim
         unaffected.
  0.9.3  Fix _enforce_stop FALSE POSITIVES (paper_bot only). Root cause (agent
         review, confirmed): ib.positions() is a LAGGING local cache fed by a push
         stream that trails the fill by seconds (worse on paper); every normal
         stop-out is "price closes through the stop", so deciding on the FIRST
         breaching bar off that cache preempted stops that were about to fill —
         2026-07-30 overnight, 12 of 27 trades (44%) were force-flattened by market
         orders that filled a few pts past the intended stop (the market order
         filling each time proved the SL was still working). Fix: on a breach, pump
         the loop (ib.sleep) so in-flight fills land + re-check position_side; check
         the mtls-sl order's OWN status==Filled; reconcile if the broker shows flat;
         flatten IMMEDIATELY only for a genuine non-fire (breach > max(R, FAR_STOP_PTS=8)
         OR data degraded within 120s of a 1100/1102 — the real data-farm-blip
         signature); otherwise require the marginal breach to persist a 2nd
         consecutive bar (self._stop_breach_bar latch) so the resting SL fills at its
         trigger. New tests/test_paper_enforce_stop.py (6 cases). Live-execution only
         — no engine/strategy change, anchor +211.0R green, backtest/paper_sim
         unaffected.
  0.9.4  Two live-bot fixes (paper_bot only). (1) OCA group-name COLLISION: the
         protection group was named by fill price alone (mtls-prot-{int(px*100)}),
         so a second position filling at a price already used tonight reused an
         already-resolved OCA group -> IBKR marked both legs Inactive -> naked ->
         watchdog flatten (2026-07-31: 28484.5 filled twice). Now a monotonic
         self._oca_seq makes every OCA group unique. (2) SL triggerMethod=2 (LAST
         price) instead of the default (double bid/ask), which can miss a stop
         trigger in thin overnight liquidity even as trades print through it —
         suspected cause of the overnight paper-stop non-fires; a diagnostic (the
         _enforce_stop backstop still covers a genuine non-fire; easy to revert).
         Live-execution only — no engine/strategy change, anchor +211.0R green,
         backtest/paper_sim unaffected.
  0.9.5  Likely ROOT-CAUSE fix for overnight stop non-fires + force-flatten
         accounting (paper_bot only). (1) outsideRth=True on ALL orders (entry / TP /
         SL / market-flatten): the strategy trades 16:00-09:30 ET, almost entirely
         OUTSIDE the index-future RTH, and a STP without this flag does not
         activate/trigger in extended hours — price runs through the stop and
         nothing fires. This (not a "broken paper sim", which was an unverified
         claim) is the leading explanation for stops failing overnight while limits
         fill fine; web research on IBKR stop-non-trigger outside RTH prompted the
         check. (2) Force-flattens are now SCORED: _flatten computes realized R from
         entry vs the market-flatten fill, adds it to session_realized_r, writes it
         to trades.csv, and reports a POSITION CLOSED — marked exit_kind
         "FORCED:<why>" (never TP/SL) so the trade data shows it was a forced
         flatten. Previously force-flattens were silently dropped from the session R
         + trades.csv, overstating results. Live-execution only — no engine/strategy
         change, anchor +211.0R green, backtest/paper_sim unaffected.
  0.9.6  Telegram messages redesigned to the trader's spec (paper_bot only) —
         curated phone alerts DECOUPLED from the verbose log() stream (which still
         feeds the jsonl + session report). Sent via new _tg() raw-send: (a) order
         submitted (submitted_order + entry/tp/sl + stop_price, minimal); (b)
         POSITION CREATED on entry fill (entry/tp/sl/expected-R) replacing the
         separate "order filled" alert; (c) POSITION CLOSED headline with R result,
         margin risked ($=1R), pnl $, total notional $, and session_total_r out of N
         positions — for TP, SL, AND forced flattens (tagged FORCED); (d) TradingView
         link shared ONLY on a closed-position alert. notify_kinds reduced to
         [run,warn,error,KILL] so order/FILL/EXIT/flatten no longer double-route the
         verbose line; the grace "arming" log moved to kind "arm" (not pushed). No
         engine/strategy change, anchor +211.0R green, backtest/paper_sim unaffected.
  0.9.7  Kill switch DISABLED (max_daily_loss_r: 0). A 10yr sweep (13,137 trades
         2018-2026, both calendar halves) showed NO kill-switch config robustly
         beats "no kill switch": the deployed daily -3R cap cut net R ~24% (-234R)
         and didn't reliably improve ret/DD (worse in the first half); loss-COUNT
         triggers were strictly harmful (delete good trades in a stationary ~53%-WR
         process). The edge is stationary +EV, so trade through drawdowns. Code
         treats max_daily_loss_r<=0 as OFF (guarded so 0 can't fire on a loss).
         Live-only guard change; no engine/strategy change, anchor +211.0R green.
  0.9.8  session_supervisor --restart: auto-relaunch the bot for the remainder of
         the session after an UNEXPECTED death (a clean BOT DONE stays terminal),
         so an overnight run survives a crash without a human. Safe because
         paper_bot.start() clean-slates (cancel leftovers + market-flatten strays)
         before warming up. Guards: never relaunch while the CME is closed (weekend
         / Fri 17:00+ / the Mon-Thu 17:00-18:00 ET maintenance halt — a clean-slate
         flatten cannot fill in a halt and left stuck orders on 2026-07-31), never
         while TWS is unreachable (alert + poll the port; that needs a human), and
         bail out on a crash loop (N deaths within crash-window-sec of launch).
         Launcher-only change; no engine/strategy change, anchor +211.0R green.
  0.9.10 Alerting truthfulness (paper_bot only; no engine/strategy change). Four
         fixes, all so that a pushed alert MEANS something:
         - Reconnect spam: a multi-hour TWS outage pushed a warn every 30s (~240
           alerts on 2026-08-03). Per-attempt failures now log at kind "retry"
           (NOT in notify_kinds) — one alert on disconnect, one on reconnect, which
           is now kind "run" so the recovery actually reaches the phone (it was
           "startup", i.e. silent — you were told it broke but never that it healed).
         - IBKR 1102 (connectivity RESTORED) logged as "run" instead of "warn"; good
           news should not arrive styled as a problem. 1100 (lost) stays "warn".
         - False naked-position push on EVERY closed trade: when a protective leg
           fills, OCA cancels its sibling, and if that is processed before the fill
           is booked, position_side is still set -> "protective mtls-sl Cancelled
           while in short position". Log-only, but it trains the reader to ignore
           protective-order alerts. Now kind "prot" (not pushed). Coverage intact:
           _check_protection decides NAKED from broker truth every ~1s and alerts.
         - touch log claimed "resting limit fills at broker" whenever we were flat,
           without checking an entry order existed — which reads in a post-mortem as
           proof of a live order that could fill unattended. Now states the truth.
  0.9.11 Telegram now pushes ONLY the two events that represent real money: entry
         FILL ("position created", carrying the entry price + the TP/SL it is about
         to attach + expected R) and exit fill ("position closed", carrying R, $ PnL,
         margin, notional and the session total). The submitted-entry alert is gone —
         most resting entries never fill (same_side_replace rolls the line to a newer
         sweep and cancels them; 4 of 5 on 2026-08-03), so pushing them buried the
         alerts that matter. Submissions are still logged + persisted to
         events.jsonl. Alerting only; no engine/strategy change, anchor +211.0R.
  0.9.12 Every Telegram message now carries the ET time OF THE EVENT. send_event
         (run/warn/error/KILL) already stamped via _format, but raw send() did not
         — which covered the three alerts that matter most (position created,
         position closed, forced close) AND every session_supervisor alert, all of
         which arrived with no time at all. send() now appends the stamp, with
         add_time=False for callers that carry their own (the --test CLI line), and
         the session-report caption is stamped explicitly since send_document
         bypasses send(). The stamp is taken on the CALLER's thread, not in the
         worker: sends are queued and rate-limited and critical events jump the
         queue, so a delivery-time stamp could be many seconds late and would
         misreport when a fill happened. +2 tests (69 total) pinning the stamp
         format, the add_time opt-out, and that stamping precedes dispatch.
         Alerting only; no engine/strategy change, anchor +211.0R.
  0.9.13 Closed-position alert now separates the three dollar figures that were
         being conflated. The line "margin risked: $48" showed the $ AT RISK while
         calling it margin — the real requirement for that trade was ~$19,000, so
         the label was off by ~400x and prompted a genuine "why is 3 MNQ worth
         $173k?" question. Now:
           risk: $48 (8.00pt stop x 3 contracts)   <- what a stop-out costs
           init margin: $19,086                     <- cash IBKR reserves (broker)
           total notional: $173,559                 <- index value controlled
         notional was never wrong: MNQ is $2/index point, so 3 @ 28,926.5 really is
         $173,559 of exposure — it is leverage, not cash. init margin is read from
         IBKR accountValues at ENTRY-FILL time and stashed in self.active, because
         the strategy holds one position at a time (so the account-level figure IS
         this position's) and reading it at close would return ~0 with the position
         already liquidated. Best-effort: an unavailable value just omits the line.
         Alerting only; no engine/strategy change, anchor +211.0R.
  0.9.14 Idle heartbeat (logging.telegram.heartbeat_min, default 20; 0 = off): an
         "alive" ping after that many minutes of TOTAL Telegram silence, carrying
         setups-since-the-last-update, position/resting-entry state, vol24 and the
         session R. ANY trade alert resets the clock (via _tg), so a heartbeat can
         never land beside a fill — it speaks only when there is nothing to report.
         Suppressed outside the trading window and when killed. Needed because
         v0.9.11 stopped pushing submitted entries, which makes a resting order
         invisible on the phone: without this, "quiet market" and "dead bot" are
         indistinguishable (a real 24-minute silent stretch prompted exactly that
         question, while a BUY limit was in fact working 6.25pt below market).
         +9 tests (78 total) pinning the interval, the fill-resets-the-clock rule,
         the window/kill/disabled guards, and the state lines. Live-bot alerting
         only — no engine/strategy change and no RULE 2 parity need (backtest has
         no notifier); anchor +211.0R.
  0.9.15 PULL-based fill reconciliation — fixes a NAKED-POSITION hole that all the
         v0.8.x/v0.9.x hardening missed because it assumed the bot KNOWS it holds a
         position. On 2026-08-04 a resting entry filled DURING an IBKR<->TWS 1100
         blackout; the orderStatus push event was lost, so position_side stayed
         None, which silently DISABLED the naked watchdog (_check_protection returns
         early when flat) while a real unprotected short ran to ~-1.5R. _resync()
         would have caught it but only runs on a SOCKET reconnect — the socket never
         dropped, only the IBKR link. Compounding it, _cancel_resting_entry() clears
         entry_trade even when the cancel FAILS because the order already filled
         (Error 10147), discarding the last handle to it.
         Now, every safety.reconcile_sec (default 20; 0 = off) the bot re-reads its
         OWN fills from the broker via reqExecutions and finishes anything the push
         missed — entry (adopt + attach protection) or exit (book it). Keyed on our
         orders, deliberately NOT on ib.positions(), which LAGS: a phantom there
         could provoke a market order that OPENS an opposite position. Uses
         reqExecutions rather than cached Trade objects because a missed push leaves
         Trade.orderStatus stale at "Submitted", and reqAllOpenOrders cannot see a
         filled order at all. _seen_fills (permIds, written by BOTH the push and pull
         paths, primed at start/resync) makes every fill process exactly once and
         stops a historical fill being re-adopted once flat. A fill whose levels no
         longer match self.active is FLATTENED, never protected from guessed levels.
         1102 forces an immediate reconcile. Entry/exit booking refactored into
         _adopt_missed_entry/_book_exit so push and pull share one code path.
         +13 tests (91 total). Live-bot only; no engine/strategy change, anchor
         +211.0R green.
  0.9.16 A SESSION IS A TRADING DAY, not a process run. session_date_for() buckets
         wrap-aware (window 16:00->09:30, so a 02:00 ET fill belongs to the 16:00
         session of the PREVIOUS calendar day), and the event log, a new
         runs/paper/session-<day>.json state file and the report folder are all
         keyed on it instead of the process start time. A restart inside the same
         trading day now RESUMES session_realized_r / session_trades / closed_count
         (logged as "RESUMED session ... carrying NR"); counters are persisted after
         every entry fill, exit and forced flatten. Two bugs this kills, both hit on
         2026-08-03/04 across six restarts in one night: (a) every restart zeroed
         the running total, so Telegram's "session_total_r out of N" restarted from
         zero and the day's real figure had to be reassembled by hand; (b) the
         00:19 restart crossed midnight and split the night across
         events-20260803.jsonl + events-20260804.jsonl, so the generated report
         covered only the post-midnight half. session_report.py now buckets by the
         EVENT FILE's date rather than each run's calendar start date, so one
         overnight session reports as one day. A state file tagged with a different
         day is ignored and a corrupt one is harmless; saving never raises.
         +17 tests (108 total). Live-bot/reporting only; no engine/strategy change,
         anchor +211.0R green.
  0.9.9  supervisor pre-flight gate. The 2026-08-02 18:00 ET launch fired into a
         dead TWS (weekly Sunday logoff — TWS auto-logs-off 23:45 IL daily and
         AutoRestart only re-authenticates on weeknights) and dumped a raw
         ConnectionRefusedError traceback, because the market/TWS checks only ran
         AFTER a death, not before the first launch. wait_until_launchable() now
         runs before EVERY launch. It also reports whether it waited out a TWS
         outage, and that resets the crash counter: "TWS wasn't there" says
         nothing about the bot's health, so it must not consume the crash-loop
         budget (4 such deaths would previously have ended the night).
         Launcher-only change; no engine/strategy change, anchor +211.0R green.
  0.10.0 Z1 — `same_bar_tp` fill-bar TP resolution bound (research option,
         DEFAULT "allow" = legacy behaviour, so every prior result and the
         +211.0R anchor are byte-unchanged). On the FILL bar the engine has only
         that bar's OHLC and cannot know whether the favourable extreme printed
         BEFORE or AFTER the entry filled; "allow" credits it (optimistic),
         "guard" credits it only when the bar OPENED at/through the entry (so the
         fill is at the open and the whole bar is post-fill), "defer" never
         credits it (pessimistic). The fill-bar SL is never suppressed in any mode.
         WHY: a live replay (2026-08-05, 26/26 setups matched) showed the engine
         booking TPs off highs that had already printed before the fill. Measured
         spread on the deployed config, AFTER costs: train +22.6R -> -91.6R,
         test +109.3R -> -100.5R; WR 53.5/54.8% -> 50.3/50.7%. By the project's
         OWN C1 rule (bound path-dependent exits; material divergence = not
         verifiable on 1m data) the strategy's profitability is UNRESOLVED and
         rests on this assumption. Also reverses the B2 wick promotion: it
         PROMOTEs under "allow" but SCRAPs under both honest bounds in the test
         half. Plumbed into backtest_sim + paper_sim (RULE 2); paper_bot has real
         fills so no ambiguity exists there. tests/test_same_bar_tp.py (14).
  0.11.0 L1 — `liq_filter` liquidity-level entry skip (research option, DEFAULT
         OFF, anchor +211.0R byte-unchanged). Trader's concept: a swing high holds
         resting buy-side liquidity. Of ~90 screened variants (level def x event x
         pairing x window x timeframe, on 4 halves of 2 independent years x both
         same_bar_tp modes) the only formulation that held was: level = latest
         CONFIRMED pivot on `liq_tf_min`-minute bars (high above its `liq_pivot_k`
         neighbours each side; 5m/k=2 strongest), flag = our SETUP candle CLOSES
         THROUGH the OPPOSING level, action = skip the entry. Post-hoc: +67.3R
         over 4 halves under "guard" (+34.3R restricted to verifiable multi-bar
         trades), 4/4 both times, WR deficit -3.8 to -13.7pt; it beat plain
         momentum controls and showed a monotonic timeframe decay (5m strong ->
         30m zero -> 60m INVERTED), so it is not a trend proxy. Levels are
         strictly causal (a pivot is usable only once its k-th right neighbour TF
         bar CLOSED; the level compared to a setup candle predates it). Blocked
         entries emit "liq_gated" and leave the slot free — this option exists to
         test SUBSTITUTION, which the post-hoc screen could not. Plumbed into
         backtest_sim + paper_sim (RULE 2). tests/test_liq_filter.py (12); 134 green.
  0.12.0 Z1 LIVE AUDIT — paper_bot now measures the same-bar-TP assumption from
         REAL fills, so no tick data is needed to settle the question that decides
         the strategy's sign. When a filled trade's own 1m bar completes, the bot
         logs a `z1` record: did that bar's range reach the TP without reaching the
         stop (i.e. would the BACKTEST book +1.00R), did the bar open at/through
         the entry (the subset v0.10.0 "guard" credits), and did we ACTUALLY exit
         at TP inside that bar. verdict = CONFIRMED | ILLUSORY | n/a.
         scripts/z1_audit.py pools the records across sessions and reports the
         credit fraction the backtest implicitly assumes to be 100%, with a CI and
         a refusal to read anything into n<30.
         Rationale: the same-bar cases are 16-18% of trades but 64-70% of all
         backtest R, and 1m OHLC cannot order the entry against the extreme —
         but a live fill can, for free, every session.
         INSTRUMENTATION ONLY: no trading decision reads it, it cannot raise into
         the trading loop, and a bar arriving BEFORE the fill minute does not
         consume the record (a post-blackout backlog can arrive out of order).
         Engine untouched; anchor +211.0R green; tests/test_z1_audit.py (11),
         full suite 145 green.
  0.13.0 L1 wired into the LIVE bot + extracted to src/liquidity.py (RULE 2).
         paper_bot.py drives SweepStateMachine directly, NOT PaperSimEngine, so the
         v0.11.0 liq_filter had NO effect on real orders — setting the key would
         have done nothing. Fixed: the level tracker now lives in ONE place
         (src/liquidity.py, class LiquidityLevels) and BOTH sim_engine and
         paper_bot drive it, so a live decision is computed by the same code the
         backtest was validated with. Two copies would drift, and a drifted filter
         means the backtest stops predicting live.
         The veto POINT differs by necessity: the engine vetoes at touch, the bot
         must decide BEFORE placing the resting order. The flag depends only on the
         SETUP candle, which is already complete at arm time, so the decision is
         identical; a test pins both paths.
         Still DEFAULT OFF (no `liq_filter` key in config/paper_bot.yaml). Refactor
         verified behaviour-preserving: guard+liq reproduces train -76.3R / test
         -82.0R with identical trade counts (1626 / 2323). Anchor +211.0R green;
         tests/test_liq_filter.py now covers the shared tracker AND the live-bot
         veto; full suite 147 green.
  0.14.0 DEPLOY L1 + single-lot sizing + automatic fill-quality audit (F2).
         (a) `liq_filter: true` (5m pivots, k=2) turned ON in config/paper_bot.yaml
             AND config/paper_sim*.yaml — RULE 2, the live bot and the backtest must
             trade the same rules. Evidence: in-engine 7/8 cells positive over 4
             halves of 2 independent years; 4/4 under the honest same_bar_tp=guard
             bound (+15.3/+18.5/+26.4/+31.0R net), beating a random-skip null in all
             four and plain-momentum controls. LIMITS ON THE RECORD: under the legacy
             `allow` bound it FAILS one half (test25 -9.7R), coverage is 8-9% (below
             the 10-15% method-law floor), and it reduces the loss rather than making
             the strategy profitable.
         (b) `sizing.max_contracts: 5 -> 1`. IBKR paper fabricates the 2nd lot of a
             SPLIT multi-lot stop at a fixed ~30pt offset: 12 of 81 stops = -21.74R,
             75% of the ENTIRE live-vs-backtest gap. A split needs qty>=2, so one lot
             makes it structurally impossible. R accounting is per-R, so nothing we
             measure changes — only $ exposure.
         (c) NEW `fill_audit` event: when each exit's own 1m bar closes, paper_bot
             compares the fill against that bar's range and logs whether it was even
             possible, with a truthful clamped-to-the-bar R bound and the implied
             fiction. Booked R is NEVER modified — our accounting faithfully reports
             what the broker said; the broker is what is wrong. scripts/fill_audit.py
             pools it and shouts if an impossible fill ever appears on a 1-LOT exit
             (which would falsify the single-lot theory).
         Instrumentation only for (c): cannot raise into the trading loop, and a bar
         arriving BEFORE the exit minute does not consume the record. same_bar_tp is
         pinned to "allow" in the configs so backtest reports stay comparable with the
         reports/ archive; L1's evidence rests on "guard", so evaluate under BOTH.
         Engine untouched; anchor +211.0R green; tests/test_fill_audit.py (10);
         full suite 157 green.
  0.14.1 LOG-TRUTHFULNESS FIX: rejection messages named the wrong rule. Both
         paper_bot and paper_sim hardcoded "R=... < floor" for EVERY rejection,
         ignoring the `reason` the state machine already puts in the event. Caught
         live 2026-08-17 02:05: "long R=17.50 < floor" against a floor of 8.0 — the
         real cause was max_r_vol_mult 2.0 x vol24 7.44 = 14.88, so the setup was
         too WIDE, not too tight. The log stated the opposite of what happened, and
         it had already been used to characterise which gate was filtering a quiet
         session. Now one shared `REJECT_REASONS` + `reject_msg()` in
         src/state_machine.py (one definition, so the two loggers cannot drift)
         distinguishes below_floor / above_cap / above_vol_cap / filter / overext,
         surfaces an unknown reason instead of swallowing it, and emits `reason` as
         a structured field for aggregation. Logging only — no strategy, engine or
         order behaviour changes; anchor +211.0R green; tests/test_reject_msg.py
         (11), full suite 168 green.
  0.15.0 HYBRID TICK EXECUTION (ported from the execution-audit worktree).
         `src/hybrid_engine.py` replays the SAME completed-bar decisions with
         Databento trade-event ordering, so the fill-bar TP is credited only when
         it actually printed AFTER the resting-limit fill — the question Z1
         (v0.10.0) opened and could not settle from 1m OHLC. Purchased ticks
         (Sept 2022 / Mar 2026 / Jun 2026, ~$43) show tick truth sits ON or just
         above the `same_bar_tp="guard"` bound and FAR below "allow": March 2026
         reports +77.1R on legacy bars and +6.3R on ticks. Applied to the decade,
         guard turns 13,137 trades / 53.67% / +663.0R into 13,108 / 50.40% /
         -199.8R — independently reproduced here digit-for-digit, and matched
         trade-for-trade against the tick replay on all 200 Sept-2022 trades.
         Engine additions are research-only: HybridTickEngine is a separate class,
         PaperSimEngine is untouched and still defaults to same_bar_tp="allow",
         so the +211.0R anchor is byte-unchanged. L1 is wired into the hybrid
         engine at the same call sites as the bar engine (RULE 2), which is what
         makes the deployed-config re-run possible.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

# SINGLE SOURCE OF TRUTH for the running code version. MAJOR.MINOR.PATCH.
# BUMP THIS before running a backtest/live session after any code change (see
# CLAUDE.md) — it is stamped into every persisted report so a run maps to code.
STRATEGY_VERSION = "0.55.0"
_ROOT = Path(__file__).resolve().parent.parent


def git_hash() -> str | None:
    try:
        h = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=_ROOT,
            stderr=subprocess.DEVNULL).decode().strip()
        # dirty vs HEAD catches BOTH staged and unstaged tracked changes (plain
        # `git diff --quiet` would miss staged-but-uncommitted edits).
        dirty = subprocess.call(
            ["git", "diff", "--quiet", "HEAD"], cwd=_ROOT,
            stderr=subprocess.DEVNULL) != 0
        return h + ("-dirty" if dirty else "")
    except Exception:
        return None


def code_version() -> str:
    """e.g. 'v0.1.0+21b8201' or 'v0.1.0+21b8201-dirty' or 'v0.1.0' (no git)."""
    h = git_hash()
    return f"v{STRATEGY_VERSION}" + (f"+{h}" if h else "")
