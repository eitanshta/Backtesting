# Backlog

Deferred ideas and decisions. Newest first.

## Tick-data incident (2026-10-02) — the 3 purchased tick months are GONE
_Added 2026-10-02._ `data/orderflow/NQ_trades_2022-09.dbn.zst`, `NQ_trades_2026-03.dbn.zst` and
`NQ_tbbo_2026-06.dbn.zst` (+ `NQ_tbbo_2026-06_1m.parquet`) were **symlinks into an orca worktree**
(`~/orca/workspaces/Backtesting/taniwha/...`) that was deleted; its trash was emptied 2026-09-24.
Not on disk, no Time Machine, no Databento batch copies (they were timeseries pulls). Only the
`.manifest.json` files survive (request, cost, sha256). Re-buying: Sep 2022 trades $12.49,
Mar 2026 trades $11.00, Jun 2026 trades $11.55 / tbbo $19.25; ~$17 credit left.
**Rule from now on: purchased data lives under `data/` as REAL files, never symlinks into a
worktree.** `scripts/tick_months.py` now exits with a readable error when a tick file is missing
(v0.35.2). T27 manager: tick months not required for C1 (avgR ~20pt); if one is re-bought, Mar 2026.

## TODO with the trader — pin down the 2026-10-02 chart notes
_Added 2026-10-02. The trader graded six exported charts; we are moving ahead without
them (T26 screen) and need these answered when they are free._

**First, tell them:** charts 1-4 (03-01, 03-05, 03-12, 03-25) came from
`reports/setup_charts/A_wick_tests_gap/` — the `fvg_mode: test` reading T19 already rejected
(-152.7R vs +17.8R). Under the current rules those trades do not exist. Only charts 5 and 6
are from the current Asia config.

**Blind grading pack (to build, then send):** ~40 trades from the current Asia config, 20 W /
20 L, outcomes hidden. They mark pass/fail on their location rule and draw the range used.
Kill the location claim if pass-rate(wins) - pass-rate(losses) < 15pt.

**Questions:**
1. Which range: nearest swing high/low (which timeframe), the Asia session range, or the
   prior day? On a breakout, expand to the next swing or redraw from the new leg?
2. Is premium/discount judged at the setup candle or at the entry (retest) price?
3. Chart 6 (03-10 22:26 win): the exact high and low you measured. From the 25,065 low the
   entry is premium; from the nearer 25,078 low it is at/below equilibrium and gets filtered.
4. Note 1 says avoid ranges until breakout; note 4 says trade premium/discount inside the
   range. Which — and what makes a range "rangebound" (points? candles?)?
5. Range vs trend: BOS/MSS on which timeframe? Would you blind-label 20 charts?
6. C2: which timeframe candle; closed or forming; must it match the 1m direction?
7. Chart 5: what made it a "clear reversal long" — the higher lows, or the gap 64% eaten?
8. "Big FVG -> wait for 50%": the size threshold, in points or relative to range/ATR?
9. "Sometimes the bot looks at the wrong candle" — which chart(s), which candle should it be?
10. HTF candles (1h / 4h for C2): where does your chart start them — at the 18:00 ET futures
    open (what our code does), at midnight, or on the clock hour? A different anchor gives a
    different candle.
11. The ICT source trades NQ at 09:30-10:30 and 12:00-13:00 ET (New York hours); you excluded
    09:30-16:00. Rule or preference — would you trade this model there? (T27.W1 measures it.)
12. CISD: is the level the LOWEST LOW of the green-candle run (cheat sheet) or the OPEN of its
    first candle? Does the run include the sweep candle itself?
13. Stop: 1-2 ticks beyond the protected swing (source) or your 3 points?
14. Full T27 question list: research/T27_ict_test_cases.md sections 6 and 7.
15. You excluded 05:00-09:30 ET because it lost. With the T27.C1 rule (1h candle already swept
    the previous hour + stop >= 12pt) that block is the ONLY profitable one: 730 trades, +52R,
    positive 6 of 7 years 2020-26 (Asia killzone keeps 12-24 trades/yr, flat). Would you trade it
    there? Config: config/trader_ict_c2_floor12.yaml.
16. (Q1 follow-up, T27.A1) Sweeps of SESSION highs/lows (Asia/London block H/L, PDH/PDL) won 56%
    vs 49% — but only ~60 trades a year and only in London. Which levels do you actually mark,
    and how far beyond them must price go to count as a sweep?
17. (T31.X1) Holding Asia trades overnight with NO target (exit only at the stop or 09:30 / 8 hours) doubled the
    backtest profit but with ~4x deeper drawdowns and the gain from a few trend nights. Would you hold like that,
    and with what stop?
18. (T31.N2c) Short rejection wick on the setup candle (≤ 3pt) helps in London. Do you judge the wick in points or
    as a share of the candle, and on the 1m setup candle or the hourly C2 candle?
19. scripts/paper_bot.py (real IBKR paper orders) is STALE: it does not read sweep_mode, fvg_mode, fvg_side_mode,
    setup_wick_rule, entry_mode, htf_c2_*, tp_r_mult — must be wired and checked vs the backtest before any
    real-order run. paper_sim.py (self-sim) reads everything.

## Report every run split by TRADING SESSION (Asia / London / New York), never pooled
_Added 2026-09-23. **BUILT the same day** — `src/sessions.py` + `bar_window.py --by-session`
(v0.31.1), disjoint windows in v0.32.0. Findings in `research/IDEAS.md` T24._

**Ask.** Every run should break its results out by which market is actually trading —
Asia, London, and the US/NY hours — and report them as separate lines, not one
aggregate. The point is to see whether the markets behave differently and whether the
strategy works in one and not the others.

**Why it matters.** The deployed session is the overnight window 16:00 -> 09:30 ET,
which spans ALL THREE: Asia (roughly 18:00-03:00 ET), London (03:00-08:00 ET) and the
NY pre-open (08:00-09:30 ET). Every number in `research/IDEAS.md` pools them, so a
session that works could be hidden inside two that do not (or vice versa). The ICT
killzone lines in the trader's own chart use the same split.

**Scope when built.** A session label on every trade (from its fill time in ET),
per-session rows in `src/perf.py` / `scripts/analyze.py` output and in the grid-sweep
harnesses, and the split carried into the per-year and per-side views that already
exist. Same both-halves gate applies per session — a session that only works in one
window is the usual artifact, not a finding.

## Tiebreak long vs short when BOTH setups are executable (trend filter)
_Added 2026-06-24._

**Context.** A single candle can be *both* the breakout of a carried setup *and* a
fresh opposite-side sweep (a new setup). Example, MNQ 2026-06-24 02:52: the bar
closed above the carried **long** setup's line (→ long breakout) *and* above the
prior candle's high (→ fresh **short** setup). The trader took the short and won
(+1R); the bot armed the long and lost (−1R). Same collision recurred at 02:56.

**Current behaviour (accepted as correct for now).** The single-track state
machine resolves the tie deterministically by per-bar order **touch → breakout →
new-sweep**: the breakout fires and marks the candle "consumed," so the fresh
opposite sweep is discarded (`src/state_machine.py`, the `not consumed` gate in
the install/replace block). Breakout always wins.

**Future idea.** When both a long and a short setup are simultaneously
executable, decide the side by the **prevailing market trend** (trade in the
trend direction) rather than always letting the carried setup's breakout win.
Needs: a trend signal (e.g. higher-timeframe slope / moving-average regime),
and a rule for how it overrides the breakout-vs-new-sweep ordering. Validate on
the 9-month backtest before trusting it (like `stop_mode` / `same_side_replace`).
