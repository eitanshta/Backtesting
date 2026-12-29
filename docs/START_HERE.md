# START HERE — the state of the project (updated 2026-10-11)

Read this first in any new session. It says where we stand, what the strategy does, how the
repo is organised, how we work, and every bug or trap we have found. Version history and the
results tables live in **[VERSIONS.md](VERSIONS.md)** (latest first). Research detail lives in
`research/` (see the map below).

---

## 0. Where we left off (2026-10-11) — read this first

- **Update 2026-12-21 — research after T48 (all independent of S6; S6 unchanged):**
  - **T49** 5m turtle soup + displacement at 1:1 (a video's "70% WR" claim): did not pass on any of 16
    mechanical definitions; WR 48–52%, coin-flip side on the same entries does as well. `research/T49_turtle_soup_video/REPORT.md`.
  - **T50** daily ATR(20) fade on 1h: did not pass on this base (NQ −26.2R, ES −34.2R, worse than coin flip).
    `research/T50_atr_daily_reversion/REPORT.md`.
  - **T51** Dirk's class methods as standalone strategies (5 waves, ~75 cells, `research/T51_dirk_classes/REPORT*.md`):
    the one-candle 1R scalp, fair-price lines, 9:30 bias and the "core reversal model" all did not pass. **One
    candidate: CPI 8:30 straddle, no target, flat at 08:35** — passes 2020+ both halves, ES, walk-forward and a
    21-release MNQ/MES tick check. Caveats: ~11 trades/year, some choices post-hoc, inflation-cycle dependent.
    Next step is forward only (1 MNQ on each CPI from here). Tick files are local-only (git-ignored).
- **Strategy unchanged:** S6 (`config/current.yaml`) is still the current best, research only, not deployed.
- **Blocking step:** the forward test (`scripts/paper_sim.py` on S6) still needs the user's go and TWS running.
  It also starts the confirmation clock for the leads below. Log nightly: VIX9D/VIX and VIX/VIX3M at the 16:15 ET
  close, the 20-day drift sign, event flags; per trade: stop/vol24 and the T37.B flag as a phantom shadow.
- **Best unconfirmed lead:** T37.B: Asia shorts made PHANTOM on VIX9D/VIX ≥ 1.00 nights (+99.2 vs +72.3).
  The 2016-19 one-time look is spent (inconclusive), so only the fresh reserve can confirm it (≥ 40 flagged Asia shorts).
- **Rule adopted 2026-10-05: phantom beats skip.** A deployed veto holds the slot and sends no order. Skipping
  lets opposite-side substitutes in, and they lose (T37). With phantom, a filter's gain = −(net R of the flagged
  trades), so filter ideas can be screened exactly from a base trade list (T38/T39 did this).
- **Recent user ideas tested, did not pass on this base:** T36 setup-flow gates; T38 phantom below the 20-day SMA
  (0/162 — Asia longs below the MA are S6's BEST trades, +0.17 R/trade); T39 win-rate trailing gate with phantom
  tracking + cooldown (0/240 — after weak stretches the next trades are BETTER: contrarian). Open lead, untested:
  contrarian sizing (size up after a weak stretch), positive as a T39 report row on every stream but Asia shorts.
- **T40/T41 (2026-10-12, user idea: predict long vs short at S6's triggers).** T40: after a stop, price is a coin flip
  (51.5 % run 1R further vs 47.7 % back to entry; London shorts 57 %). T41 ML side model (meta-labeling, plan in
  `research/T41_ml_side_model/PLAN.md`): Phase 0 audits pass (identity 0 mismatches, prefix test 0 leaks); Phase 1
  IN-SAMPLE verdict **K1** — AUC .508 vs null .512 (p .41) on 21 logistic/tree configs over sweep, flow and daily
  features; trees and even market×side base rates ANTI-predict across purged folds (regime reversal). No holdout
  look was spent. T41.2 (multi-timeframe TA-Lib panel on 1m-daily + raw 1m/5m return windows, 216 inputs): also K1,
  AUC .501 vs null .524 (p .49). T42 (Gaussian-HMM regime states on 5m + daily, causal filter; + a win/loss×speed
  model): K1 both rows (HMM AUC .502 vs null .503, p .40; out-of-fold 'skip the losing state' cut Asia/London R in
  11/12 variants). T43 (user idea: phantom when the frozen 5m HMM state changed / was volatile in the last 15-60
  min; 54 cells): 0 full passes; in Asia the flagged trades are BETTER (+.22 vs +.08 R/t IS, +.17 vs +.03 HO, post-hoc),
  NY switch rules stage-1 only (best family p .135). The named untested carrier is order flow (purchase — user's decision).
- **T44/T45 (2026-10-26, from TTrades 'Fractal Model – Candle 2'):** phantom when the forming 1h candle's opposing run
  at the setup close is large (T44, Q18) or when the trading day has used much of its ADR20 (T45) — both 0 passes. Both are
  REVERSED in London: those trades are London's best (T44 WR 57-59 % vs 52 %, reverse p .039-.059; T45 monotone in both
  halves, reverse p .036). The two flag sets overlap only ~1/3 (117 of ~335, +25.3R) — two near-independent 'London likes a
  big move' signals. Post-hoc; needs its own pre-registration and the fresh reserve. `research/T44_htf_wick/`, `research/T45_range_used/`.
- **T46 (2026-10-26/27, TTrades' 10 most-viewed videos → 3 Fable lanes → `research/T46_ttrades_playbook/PLAYBOOK.md`):**
  Wave 1 = 9 phantom screens (one-tick sweep, CE-invalidated gap, Power of 3 / AMD, daily bias, PD draw, Silver Bullet
  hour, OB body quality, weekly bias, open as premium/discount) — **24 cells, 0 passes**, all underpowered (full-rule MDE
  35-62R). Leads (post-hoc): A2 in New York (veto trades against the day's PD draw) is the first NY phantom positive in
  both halves (+15.5 / +0.7, failed stage 2 in HO); London's ICT-vetoed trades are its BETTER ones in six wordings (P29);
  Asia "sell above the 18:00 open" is strongly reversed. Verdicts `research/T46_ttrades_playbook/wave1/VERDICTS.md`;
  **Wave 2 (2026-10-27, engine v0.48.0-0.49.1, all options default OFF, S6 identity proven at each):** B1 order-block-open
  line worse than S6's in every market (Asia +22 vs +72, London +6 vs +51; Q12: S6's setup extreme beats both OB readings);
  C4 (setup must be the hour's first raid) REVERSED in London — the raided HOUR carries London, the raid candle loses;
  C2 inverted-FVG setups are coin flips in Asia/London. **Program: 30 cells, 0 passes.** NY leads (not rules): A2 draw veto,
  C4 fresh-raid slice (68t +13R), C2 `only` (735t +23.8R both halves). Verdicts `wave1/` + `wave2/VERDICTS.md`.
  **Wave 3 (2026-10-27):** C6 `flatten: day` did not pass (Asia held trades −1.8R, never displaced a London trade;
  London hold-into-NY worse). Independent audit of Waves 1-2: 7/7 PASS (reserve never loaded, fresh-seed re-scores within
  ±.02, A2-NY engine run reproduced byte-for-byte at v0.49.1). **T46 closed: 33 cells, 0 passes, S6 unchanged.** Two
  reserve-only looks pre-registered (not run, need the user's go): NY C2 `only` package; London T44 rel-q67 keep-only.
- **T47 volume profile (2026-10-27 overnight, `research/T47_volume_profile/battery/`):** Wave L = the playlist's ideas as
  phantom overlays on S6 (node on the path, balance shape, acceptance, POC compass, POC/VWAP premium-discount, confluence
  sizing, first tap) — **11 verdict cells + 10 sign rows, 0 passes**, all underpowered. Same three patterns as T46: London's
  vetoed trades are its better ones (P29 family), Asia "sell premium / buy discount" reversed on every anchor (P31), NY
  points the source's way without paying (VP5 extremes-only keep set positive both halves, p .12 — lead).
  **Wave E (engine, the ideas in their own roles):** VP10 node target (`vp_tp_mode`, v0.50.0), VP13 standalone Asia
  balance fade (`strategy_mode: vp_balance`, v0.51.x), VP11 node stop (`vp_stop_mode`, v0.52.x), first-tap entry at a
  prior value level (`strategy_mode: vp_level`, v0.53.0) — **11 verdict cells, 0 passes**; all options default OFF,
  S6 identities exact, hybrid refuses the two resting-order families. Node target/stop = distance effects (random
  target/stop as good); both standalone families lose in every market. Leads P39-P42 (reserve only).
  **Wave F (leftovers):** POC-reclaim "reason dies" exit (`vp_exit_mode`, v0.54.0) — best-powered test of the program
  (MDE 20-26R), signed negative in all three markets; value-migration / broken-level retests (H, C) never coincide with
  S6 setups (UNJUDGEABLE); stop-after-first-loss on the balance fade (`vp_bal_stop_after_loss`, v0.55.0) worse (−61R vs
  −39R). **Wave G:** reclaim as stop-tightening (re-score screen, MDE ~15R) negative in Asia/London, NY IS-only;
  stacked-level entries a less-bad corner of the losing E.4 family. **T47 program (L+E+F+G): 0 passes, six options
  v0.50-0.55 default OFF, S6 unchanged; the on-disk list is exhausted.** Pending the user's go: X13 second slot,
  reserve looks for the four leads, VP15 (ticks); moving-POC target, prior-week levels, 16:00 anchor and
  stop-after-first-win were skipped with reasons (PREREG_G §G.0). TradingView visual check not done. `src/volume_profile.py` tie-break fixed (e6f724e).
- **T48 (2026-10-27 overnight, backlog leftovers B27 / B29 / B33, `research/T48_backlog_leftovers/`):** three phantom re-scores on S6 with side-stratified nulls, 6 verdict cells, 0 adoptions. B27 drift veto: London DID NOT PASS, NY stage-1 pass / IS null .103 (lead P43). B29 London opex-week shorts: DID NOT PASS, underpowered. B33 floor-relative stop cap: the backlog wording max(12, k·vol24) is vacuous (every base trade is ≥ the floor); re-derived as max(18, 2·vol24) at the fill — Asia / London DID NOT PASS, **NY PASS on 2020-26 (ON +23.1 / +24.7 vs −24.6 / −13.8, p .0005 / .007 / .016, 7/7 yrs, engine identity exact) — lead P44, unconfirmed**: mostly an absolute 18-pt cap, its kept set is 12-18-pt stops (needs ticks), NY untraded. NY now has three near-independent vetoes positive in both halves (A2 draw, drift, wide stop) — a NY package is the next pre-registration, judged only on the reserve (run NY explicitly) and ticks. Verdicts `T48_backlog_leftovers/VERDICTS.md`.
- **No data purchases for now** (user, 2026-10-05): Databento tick data deferred; tick-dependent ideas are blocked.
- **Tools for the user:** the dashboard (https://claude.ai/artifact/Dr5D9QyiFwfgQ4YXSfDMGW; source
  `dashboard/index.html`, data built by `scripts/build_dashboard.py`, plain-language rules in
  `dashboard/content.yaml`): versions, per-market results, every trade on its chart with shared notes, an account
  simulator, and a zoomable full-screen Pattern explorer (1D/1h/15m/5m, MAs, markers, rolling WR, a condition table
  for the range on screen). Rebuild after any new S-version; `--daily-only` refreshes only the explorer candles.

## 1. Where we stand

| item | state |
|---|---|
| **Current best known config** | **`config/current.yaml`** = `config/trader_ict_asia_london.yaml` ("B2", strategy version **S6**, code v0.38+). 2020-01 → 2026-10-01, 1m bars, pessimistic fill convention: **2,097 trades, WR 54.1%, +123.7R** (in-sample +58.7 / holdout +65.0), max drawdown 14.7R. Asia +72.3R, London +51.4R, New York not traded (it loses with every rule tried). |
| **Status** | Research config, **not deployed**. The next step is a forward test (`scripts/paper_sim.py` on B2 — needs the user's go). The real-order bot `scripts/paper_bot.py` is stale (see Known bugs) and must not be used. |
| **Adopt-candidate** | **S6c**: B2's London cell + `setup_wick_max_pts: 3.0` (only setup candles with a rejection wick ≤ 3 points). +62.9R vs +51.4R in London, drawdown 12.8 vs 22.8, beat a trade-matched random-thinning null 0/25 in every split. **Forward-test only** — small (+1.7R/yr), third wording of one idea, hurts Asia (needs a London-only scope before it can live inside B2). |
| **Held leads** (not adopted; forward-sample material) | Asia **no-target hold** (exit only at stop / 09:30 / 8h) doubles backtest profit with 4× drawdown from a few trend nights; **K1 (TTrades sequence) in New York with no target** is the first NY cell positive in both halves (two years and the short side carry it); Asia trigger-body ≥ 0.6 and London next-candle re-touch cancel keep the profit on fewer trades. Details: `research/T31_sweep2.md`. |
| **Last sweeps** | T27 (ICT battery on the old base), T28-T30 (new base found), T31 Sweep 2 (the IC-CISD sheet + every earlier idea re-opened, per market), **T32 Sweep 3** (vol-relative floor/target/wick, K1 on 5m, C2 15m/30m, key-level setups, hourly SMT — 0 passes; `research/T32_sweep3.md`), **T33 Sweep 4** (V2b TP 1.5×vol24, long-only, NY SMT stacks, A3 overlay, Asia C2 4h, K1 4h→15m — 0 passes, 3 stage-1 passes failed stage 2/P2-X; `research/T33_sweep4.md`), **T34 Sweep 5** (session-only vol wick/floor, K1 with the 1m gap, vol-tilted sizing, max-hold, Asia full block — 0 passes, 2 stage-1 passes failed in-sample; `research/T34_sweep5.md`), **T35** (D4 tercile sizing re-test on N2c — did not pass; `research/T35_sweep6.md`), **T36** (the user's setup-flow idea on a new shadow setup ledger — 4 gates × Asia/London + NY, 2 stage-1 passes, 0 full passes; `research/T36_setup_flow.md`), **T37 Sweep 7** (2026-10-05: the brainstorm's ideas in six parallel lanes on v0.47.0 — stop cap, VIX short veto, size tilts, event calendar, yen/BoJ veto, 1/3 runner; 19 primaries, 6 stage-1 passes, **1 full pass that also survives the Romano-Wolf family: Asia shorts made PHANTOM on VIX9D/VIX ≥ 1.00 nights, +99.2 vs +72.3, IS +41.0 / HO +58.2, adj p .049 — unconfirmed, it is the pick of a 400-cell screen; 2016-19 one-time RULE 4 look spent 2026-10-05: INCONCLUSIVE (5 flagged trades — S6 Asia is nearly empty pre-2020); waits for the reserve (≥ 40 flagged Asia shorts)**; the phantom arm (hold the slot, send nothing) recovered the gains the skip arm lost to opposite-side substitutes; `research/T37_sweep.md`). **T38** (2026-10-06, user idea: phantom when the prior close is ≥ t% below the 20-day SMA × slope × side; 162 cells, 0 passes; `research/T38_ma_distance/`), **T39** (2026-10-06, user idea: win-rate trailing gate on taken + phantom trades with cooldown; 240 cells, 0 passes; `research/T39_wr_gate/`), **T41** (2026-10-12, ML side model at S6's triggers, Phase 1 in-sample: K1, AUC .508, null p .41; T41.2 and T42 HMM regimes also K1; T43 HMM state-change gate 0/54; `research/T41_ml_side_model/`). T33-T39: 56 primaries + 402 sweep cells, 1 full pass (unconfirmed). Untested ideas: `research/BACKLOG_RESEARCH.md`; every positive sign: `research/POSITIVES.md`. 0 adoptions from backtests alone, by design. |
| **Fresh-data reserve** | Bars from **2026-10-02** onward are never loaded by research runs (`t27_c1.py` asserts it). They are the one-shot sign-check for any candidate before adoption. |
| **Yardstick** | Every number in this doc and in VERSIONS.md: bars 2020-01-01 → 2026-10-01, `same_bar_tp: defer`, NQ $20/pt, $2.86 round trip, 1 tick slippage on non-TP exits, IS < 2023-06-01 ≤ HO, three markets. Numbers quoted elsewhere (IDEAS.md before 2026-10-02, CONFIG.md's legacy section) were measured on other windows/conventions and are **not comparable**. |

---

## 2. What the strategy does (plain language)

NQ futures, 1-minute candles, one position at a time, overnight only. Every rule below is the
trader's, as confirmed in person; the two additions marked (+) came from our own tests.

1. **Setup candle (the sweep).** A 1m candle whose HIGH pokes above the PREVIOUS candle's high and
   whose CLOSE comes back below that previous high (`sweep_mode: reject_high`). Mirror for longs
   (low under the previous low, close back above). Body colour does not matter.
2. **Gap gate.** That candle must CLOSE inside a fair-value gap (a 3-candle gap: candle 1's wick
   range and candle 3's share no price; `fvg_filter`, `fvg_mode: close_in`). The gap may have formed
   in either direction (`fvg_side_mode: any` — (+) measured better than "right side only" over 2020-26).
3. **Line.** The setup candle's LOW (short) / HIGH (long).
4. **Trigger.** A later candle CLOSES through the line.
5. **Entry.** A resting limit order AT the line, filled when price comes back to it (the retest).
6. **Stop.** 3 points beyond the nearest confirmed swing high (short) / low (long) to the left of
   the entry candle (`stop_mode: swing_entry`, `swing_stop_ticks: 12`). No swing → no trade.
7. **Target.** 1R (`tp_r_mult: 1.0`).
8. **(+) Stop-size floor.** Trades with a stop under 12 points are skipped (`min_r_pts: 12`):
   friction is ~$5.4 a trade, so small stops cannot pay.
9. **Sessions.** Asia **20:00-00:00 ET** and London **02:00-09:30 ET** (`session.mode: windows`);
   the dead hours 00:00-02:00 and New York 09:30-16:00 are not traded. A position still open when
   its window closes is flattened there (`flatten: window`).
10. **(+) London only: the hourly-sweep filter.** In London a setup counts only if the FORMING
    1-hour candle has already swept the previous hour's high (short) / low (long) and the setup
    closed back inside (`htf_c2_tf_min: 60`, `htf_c2_filter: true`, `htf_c2_windows: [["02:00","09:30"]]`).
    This is Candle Range Theory's "C2". It helps London and hurts Asia, hence the scope. The effect
    is specific to the clock-hour candle (shifting the boundary 30 min removes it).
11. **Hidden until 2026-10-02, now explicit: 8-hour maximum hold** (`max_hold_bars: 480`) — a
    position is force-flattened after 480 one-minute bars. Every result ever reported included it.
12. A newer qualifying setup replaces a waiting one (`same_side_replace: false`).

Win rate is ~54% on ~310 trades a year; profit ≈ +18R/yr ≈ $7k/yr per NQ contract at 20-point stops.
The edge is small and lives in the setup selection (gap + session + hourly sweep), not in exits.

---

## 3. Project map (what matters, what it is for)

**Engine (one copy of the logic — RULE 2)**
- `src/state_machine.py` — setup → trigger → entry → stop; every strategy option lives here.
- `src/sim_engine.py` — fills, exits, position, flatten rules, `max_hold_bars`, trailing bounds.
- `src/hybrid_engine.py` — tick-exact replay (needs tick data; the three bought months are LOST — see bugs). `backtest_hybrid.build_engine` crashed for every config from v0.35 to v0.42 (options not accepted); fixed v0.43.0.
- `src/sessions.py` — the three market labels (ASIA 16:00-02:00, LONDON 02:00-09:30, NEWYORK 09:30-16:00) and the window predicate.
- `src/liquidity.py` — HTF pivot/liquidity trackers (used by the `liq_*` options).
- `src/shadow_ledger.py` — T36: every setup of both sides resolved without the one-position constraint (`setup_flow_source`), the causal flow features and gates; `scripts/t36_flow_labels.py` is its label screen / hand-check printer.
- `src/version.py` — `STRATEGY_VERSION` + CHANGELOG (code versions). Stamped into every report.

**Drivers**
- `scripts/backtest_sim.py` — the backtest (`run()`), used by every harness.
- `scripts/paper_sim.py` — live self-simulation against IBKR data, same engine. The forward-test tool.
- `scripts/paper_bot.py` — real IBKR paper ORDERS. **Stale, do not run** (BACKLOG Q19).

**Research harnesses (use these)**
- `scripts/t27_c1.py` — the cell runner: one config/override → ALL/IS/HO, three markets, per year, gate counts; `--window`, `--keep-session`, `--flatten`; asserts the fresh reserve.
- `scripts/test_idea.py` — ON-vs-OFF harness with the RULE 4 defaults and per-market verdict.
- `scripts/version_report.py` — re-runs every strategy version S1…S6c on the yardstick → `research/results/versions.json` → `docs/VERSIONS.md`.
- `scripts/t27_labels.py` — post-hoc labels on a trade stream (cheap screening; never for adoption).
- `scripts/t27_rescore.py`, `scripts/t31_x1.py`, `scripts/t31_k6c.py` — exit re-scorers (diagnostic only; see "engine, not re-score").
- `scripts/bar_window.py`, `scripts/tick_months.py` — variants over a bar window / the tick months.
- `scripts/location_features.py` — the T26 labeller (superseded by t27_labels).

**Configs**
- `config/current.yaml` — **the current best (S6)**, the stable name for paper_sim; identical to `config/trader_ict_asia_london.yaml` except its log folder (RULE 5: update both).
- `config/trader_ict_asia_london.yaml` — B2 = S6 under its research name.
- `config/t31_asia.yaml`, `t31_london.yaml`, `t31_ny_noc2.yaml`, `t31_ny_c2.yaml` — B2's single-market cells (per-market tests run these).
- `config/trader_ict_c2_floor12.yaml` (S5), `trader_ict_reject.yaml` (S3), `trader_ict_reject_asia.yaml` (S4), `trader_basics.yaml` (S2), `paper_sim_nq.yaml` (S1) — earlier strategy versions, kept so VERSIONS.md can replay them.
- `config/archive/` — one-off research variants and unused MTLS configs (nothing reads them; README inside). `config/mtls_v1.yaml`, `mtls_nq_futures.yaml`, `mtls_volume_rsi.yaml` stay in place because legacy scripts / `src/runner.py` read them. `config/paper_*.yaml` are LEGACY S1 (labelled).
- `scripts/README.md` — which scripts are current and which are legacy.

**Documents**
- `docs/START_HERE.md` (this), `docs/VERSIONS.md` (version results, latest first), `docs/IB_GATEWAY_IBC_SETUP.md`.
- `dashboard/` — the user's dashboard (see §0); `research/brainstorm_2026-10-05/REPORT.md` — the losing-months brainstorm (ranked ideas, risk budget ≤ 0.5%/trade, forward-test logging list).
- `CLAUDE.md` — the working rules. `CONFIG.md` — parameter evidence (legacy section + current banner). `BACKLOG.md` — trader questions Q1-Q19, incidents.
- `research/IDEAS.md` — the full lab notebook (T1…T31; older numbers on old yardsticks). `research/T27_ict_test_cases.md` — the ICT battery design + status. `research/T31_sweep2.md` — Sweep 2 verdicts, leads, not-tried list.
- `research/results/` — archived key JSONs (`reports/` is git-ignored).
- `.claude/skills/optimize-research/SKILL.md` — how a research sweep is run.

---

## 4. Standard checks — how to run them

Python 3.14, one `.venv` built by `poetry install` from `poetry.lock`; it also runs `Trader Classes /_pipeline`.
Since 3.12 `sum()` rounds floats more exactly, so a total on a rounding edge can print 0.1 apart from a 3.11 report.

```bash
# the engine still pins to its anchor (241 tests; run on tests/ — `pytest -q` at the root trips on scripts/ib_smoke_test.py)
.venv/bin/python -m pytest -q tests

# current best on the yardstick, three markets, per year (same numbers as VERSIONS.md S6)
.venv/bin/python scripts/t27_c1.py --config config/trader_ict_asia_london.yaml --keep-session \
    --cell S6 --output reports/grid_sweep/check_S6.json

# one idea ON vs OFF, per-market verdict (RULE 4 defaults)
.venv/bin/python scripts/test_idea.py --config config/t31_london.yaml --label demo --set setup_wick_max_pts=3.0

# a per-market cell with an override (how Sweep 2 cells were run)
.venv/bin/python scripts/t27_c1.py --config config/t31_asia.yaml --keep-session --cell X \
    --set tp_r_mult=0 --flatten day --output reports/grid_sweep/X.json

# in-engine random-thinning null for a filter (25 seeds): q = 1 - installed_ON / installed_OFF
.venv/bin/python scripts/t27_c1.py --config config/t31_london.yaml --keep-session --cell null1 \
    --set skip_prob=0.51 --set skip_seed=1 --output reports/grid_sweep/null1.json

# T37 (v0.47.0) phantom / external flags / partial target — all default OFF:
#   filter_action=skip|phantom   applies to the ext-flag gate and the max_r_vol_mult cap; a phantom
#                                trades its full lifecycle (holds the slot) but books no P&L
#   ext_flags_file=<csv> [ext_flags_labels=a,b]   csv start_et,end_et,side(long|short|both),label,
#                                naive ET, half-open, matched on the SETUP-candle time (src/ext_flags.py).
#                                Live: paper_sim reads the same file once at start-up — write it in advance.
#   tp_fraction=f                f out at the target, the rest runs to stop / flatten / hold cap
.venv/bin/python scripts/t27_c1.py --config config/t31_asia.yaml --keep-session --cell PH \
    --set filter_action=phantom --set ext_flags_file=research/T37/flags/vix_flags.csv \
    --set ext_flags_labels=vix9d_vix_ge_1.00 --output X.json --trades-out X.csv --phantoms-out X_ph.csv
# trade-matched phantom null (no engine run): base trades + the flagged set
.venv/bin/python scripts/sweep_tools.py phantom-null --trades OFF.csv --flagged X_ph.csv --draws 5000 --seed 1

# regenerate the version doc data (10-15 min)
.venv/bin/python scripts/version_report.py --output research/results/versions.json
```

Before any run after a code change: bump `STRATEGY_VERSION`, commit, confirm the report stamp has
no `-dirty`. Archive the JSONs you will cite into `research/results/` (reports/ is git-ignored).

---

## 5. How we work (the rules, short form)

- **RULE 1** bump `STRATEGY_VERSION` + commit before running after any code change; `-dirty` = draft.
- **RULE 2** one engine: every option is read from config and passed to `PaperSimEngine(...)` in
  `backtest_sim.py`, `backtest_hybrid.py` AND `paper_sim.py`; an option a live engine cannot honour must raise, not be ignored.
- **RULE 3** three market rows always (Asia / London / New York), never pooled verdicts.
- **RULE 4** data 2020-01-01 → latest; IS < 2023-06-01 ≤ HO; per-year signs.
- **RULE 5** every strategy change updates `docs/VERSIONS.md` (new S-version in `version_report.py`, rerun, paste).
- **Pre-registration.** Definitions, parameter values, pass rules and cousins are written down before
  the first run; a second parameter value is a new numbered test.
- **Before any outcome is computed (added 2026-10-26, `optimize-research` skill):** (1) **definition check** —
  plain-language rule, what the source says, every interpretation choice and the alternatives not taken, and a
  ~20-trade sample (`scripts/definition_sample.py`, no outcomes) the user confirms on the trade-review dashboard;
  (2) **power statement** — `scripts/power_check.py` gives the MDE per market × half and a positive control
  (planted effect found by the same null); a test that cannot see a plausible effect is labelled underpowered,
  and every non-pass reports the MDE it ruled out (T44/T45 London: full-rule MDE ≈ 0.24 R/trade ≈ 12 WR pts ≈ +54R);
  (3) **role of the idea** (filter / selection / sizing / exit) tested in that role, and a confluence package
  pre-registered as ONE whole-model hypothesis rather than only as separate pieces.
- **Stage 1 → Stage 2.** Stage 1 = ON vs OFF per market (net ≥ OFF in IS and HO ±3R, strictly better in
  one; ≥ 4/7 years not worse; gross/t > 0). Stage 2 = 25-seed in-engine `skip_prob` null at
  **q = 1 − installed_ON / installed_OFF** (p ≤ .05 pooled and ≤ .10 per half); when the null's trade
  count diverges from the cell's by >10%, use a **trade-matched q**; a **cousin** (neighbouring value or
  alternative wording) must agree in sign in both halves; then the reserve sign-check.
- **Exits are judged in the engine, not by re-score.** A re-score keeps the same trades; the engine
  takes fewer when positions are held longer (slot occupancy). Re-scores are diagnostics
  (concentration, streaks, cousin shape). Path-dependent exits (trailing) need both intrabar bounds
  to agree, else "unjudgeable on bars".
- **Tail guards for exit changes (P2-X):** top-5% of trades must not supply > 50% of the gain;
  drawdown ≤ 2× base in each half; cousins monotone/plateau; slippage stress.
- **Smoke-test mechanics before believing numbers:** identity replay for any re-scorer (0 mismatches),
  20 printed trades for any new entry/stop mode (fill price, stop, levels), option verified to fire.
- **Workflow:** pre-register the battery, run one test at a time, judge each only against its pre-registered
  rule; the user gets a plain-language report per test.
- **No premature closure.** A failed test is reported only as "this definition, on this base, over this
  window, did not pass", with what was NOT tried and what to try next. Never "dead / closed / nothing
  helps". The guardrails protect against luck; they are not a reason to stop looking. Old "CLOSED"
  verdicts (MTLS program, P&L-reactive gates, embargo, cross-ticker, setup-candle, trend gates, exits,
  SMT…) are "failed under that base", re-testable — several were re-tested in T31 and most failed
  again on B2, which is a result about B2, not about the ideas.

---

## 6. Known bugs & traps (everything we have been bitten by)

**Data / environment**
- **Tick data lost.** The three purchased tick months (Sep 2022, Mar 2026, Jun 2026) were symlinks into an
  orca worktree that was deleted. Only the `.manifest.json` files remain. Rule: purchased data lives
  under `data/` as real files. `tick_months.py` now fails with a readable message. Re-buy only for a
  specific question (first: trailing stop R10d); ~$17 credit.
- **`data/NQ_1m_10yr.csv` stops at 2026-05-31.** Always stitch with `data/NQ_1m_oos.csv` (to 2026-10-01);
  `bar_window.load_window` does this. A single-file run silently yields a short window.
- **`reports/` is git-ignored.** Anything cited must be copied to `research/results/` (or the test's own
  `research/T*/results/`). A fresh clone has none of the per-run dirs — re-run to get raw trade lists.
- **Lookahead trap: intrabar entry + close-based filter.** If a trade enters INSIDE a bar but a filter reads that
  same bar's close (or anything computed from it), the filter sees the future. Measured at +0.18 to +0.57 R/trade of
  fake edge (swing-sweep probe). Filters may only use bars closed BEFORE the entry instant.
- **Worktrees** check out stale commits and lack `.venv/` and `data/`; sync tracked files and symlink
  data (into the worktree, never the other way round).
- **zsh and `$VAR` in launch commands:** zsh does not word-split an unquoted variable the way bash does,
  so a command string held in a variable runs as ONE argument; use arrays or `eval`, and watch `=word`
  (zsh's equals expansion) at the start of an argument. Also: an UNQUOTED glob such as `--include=*.py` is expanded by
  zsh and errors with "no matches found" — quote every pattern (`--include='*.py'`).
- `code_version()` returns `-dirty` if ANY tracked file (even a .md) is edited while a run is in flight —
  commit docs before launching long runs, or accept a draft stamp.

**Engine / logic**
- **`max_hold_bars` 480 was a hidden 8-hour time-stop** in every result until v0.42.0; it is now read from
  config (default 480) and is a live parameter. The no-target hold's result depends on it (peak 360-480, collapses at 720).
- **Re-score ≠ engine.** Exit re-scores keep the baseline's trade set; the engine takes fewer trades
  when exits are longer. Judge exits on engine numbers (P2-X ⑦ amendment).
- **Null over-trading.** `skip_prob` acts at the install step; for gates that also change occupancy,
  q = 1 − installed ratio gives a null with up to 40% more trades than the cell. Use the trade-matched q
  as the decisive null; report both.
- **K5 is vacuous with a limit at the line:** "cancel if a candle closes back through the line before
  the fill" can never fire — price must trade through the line (= fill) first. Only meaningful with
  deeper entry modes (`fvg_edge`, `trigger_mid`).
- **`trigger_close` was routed into the `sweep_mid` branch** when first built (caught by the smoke test
  before any run; fixed in v0.36.0). Always print 20 trades of any new entry mode.
- **RULE 1 failure in history:** v0.24.0 → v0.26.1 reports are stamped `v0.23.0+<hash>` because the bump
  edited the changelog, not the constant; the hash still identifies the code.
- **The old single-slot gap** (pre v0.30.0) let a short be judged against a bullish gap below price; fixed
  with two tracked gaps (`fvg_side_mode`). Note the "directional" setting then chosen on 3 tick months
  turned out WORSE than `any` over 2020-26 once the floor and C2 were added — under-tested early choices
  are not settled.
- **Same-bar TP optimism (Z1/Z2, T18, T20):** crediting a take-profit inside the fill bar inflated every
  result before 2026-08; the credit share is a function of R (13-20% at 2-5pt, ~0 at 17pt). Use `defer`
  on bars; judge small-stop configs on ticks (currently impossible — see tick data).
- **Flatten-at-window vs hold-through:** disjoint windows flatten at the window close; `flatten: day`
  holds through the dead hours. Results differ materially for no-target exits.
- **One-position substitution:** a filter that drops trades frees the slot for the next setup, so
  post-hoc label gains do not transfer to the engine. Labels screen; the engine decides.
- **Legacy numbers:** IDEAS.md T1-T26 and CONFIG.md's "proven baseline" were measured on 2016+ with
  `allow`/`guard` and 12-month splits; the +206R / +211R anchor numbers are convention artifacts (the
  anchor test still pins the engine, it is not a performance claim).

**Live / broker (from earlier sessions; still true)**
- `paper_bot.py` does not read `sweep_mode`, `fvg_*`, `setup_wick_*`, `entry_mode`, `htf_c2_*`,
  `tp_r_mult`, `max_hold_bars` — it would trade a different strategy. Wire and verify vs backtest first.
- IBKR paper invents the 2nd lot of a split multi-lot stop (~30pt offset) → `max_contracts: 1`.
- An un-placeable stop once stranded a naked position (fixed v0.8.1: reconcile bot vs broker).
- TWS auto-logs-off nightly 23:45 IL; Sunday needs a manual login; real-time CME data needs ≥$500 funded.
- Rejection messages used to name the wrong rule (fixed v0.14.1 — one shared `reject_msg`).

---

## 7. Open questions for the trader

`BACKLOG.md` Q1-Q19. The decision-relevant ones now: **Q15** trade 05:00-09:30 with the hourly-sweep
rule (that block carries London's profit); **Q10/Q16** where their 1h/4h candles start and which
session levels they mark; **Q12/Q13** CISD level (lowest low vs first open) and stop (1-2 ticks vs 3pt);
**Q17** would they hold overnight with no target; **Q18** wick rule in points or share, on the 1m
setup or the hourly candle; **Q19** paper_bot must be rewired before any real order.

---

## 8. What to do next

1. **Forward test S6** with `paper_sim.py` (user's go + TWS), logging the nightly/per-trade fields in §0. Shadows
   (never applied): T37.B VIX phantom, N2c London wick (`config/t33_b2_n2c_scoped.yaml`), London/NY 20-day drift tilt.
2. **Keep the reserve clean** (2026-10-02 →). Sign-checks: T37.B at ≥ 40 flagged Asia shorts; S6 at ≥ 6 months.
3. **Open, pre-registrable, on-disk data** (`research/BACKLOG_RESEARCH.md`, `research/T37_sweep.md` "next"):
   contrarian sizing after weak stretches (T39 report row; judge against the rotated-gate null); NY/London
   with-drift tilt; London opex-week shorts; stop cap floored at 12 pt; NY longs below the 20 SMA (T38 near-miss,
   only relevant for a future NY rule set).
4. **Engine work orders** (each a MINOR version): a second position slot (non-blocking runner), fill-time flag
   matching, a side-restricted thinning null.
5. **Rewire `paper_bot.py`** before any real-order session (Q19).
6. On any strategy change: new S-version in `scripts/version_report.py`, rerun, update `docs/VERSIONS.md`,
   `dashboard/content.yaml`, and rebuild the dashboard (RULE 5).
