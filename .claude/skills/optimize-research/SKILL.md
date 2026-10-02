---
name: optimize-research
description: Test strategy-improvement ideas one at a time against the proven NQ baseline. Use when the user wants to research, screen, or run experiments on the trading strategy — e.g. "test this idea", "try a trailing stop", "run the next batch of ideas", "can we improve performance". Each idea must beat the baseline in-engine on BOTH halves of the 2020+ window (2020-23 / 2023-26) and in both markets, or it is scrapped.
---

# optimize-research

A disciplined loop for improving the strategy WITHOUT breaking what's proven.
Ideas live in `research/IDEAS.md`; each is screened in-engine by a sub-agent;
only ones that clear the gate get promoted into the deployed config. **NQ only.**

**Data window (CLAUDE.md RULE 4, 2026-10-02): bars from 2020-01-01 on ONLY.**
Train = 2020-01-01 -> 2023-06-01, test = 2023-06-01 -> latest (10yr CSV stitched with
the oos CSV). Pre-2020 NQ had a different price level and volume, so fixed-point stops
and friction meant something else. Any result quoted over 2016+ ("decade", "11 years")
is stale until re-run on 2020+. Every half is reported PER MARKET (RULE 3).

## The non-negotiables (why this skill exists)

1. **Judged in-engine, never post-hoc.** The strategy is single-position, so a filter
   that "removes bad trades" on paper usually does nothing live — the freed slot
   takes the next setup (substitution). Every idea is JUDGED by re-running the
   real engine via `scripts/test_idea.py` (which calls `scripts.backtest_sim.run`).
   A post-hoc label screen (`scripts/location_features.py`, T26) is allowed only as a
   cheap Stage 0 to KILL ideas before building them — never to promote one.
2. **One idea = one hypothesis.** Test exactly one change at a time so the result
   is attributable. (Bundling exception below.)
3. **Beat the baseline in BOTH halves AND both markets (Asia / London), or it's
   scrapped.** No exceptions, no
   "looks promising so let's keep it." The ledger records scrapped ideas so we
   never retry them.

## Step 1 — pick the idea(s) and judge any bundle request

Read `research/IDEAS.md`. Take the idea(s) the user named (or the next `proposed`
ones). A sub-agent may request to combine 2–3 indicators as one change — **you**
(main agent) judge it:
- **Allow** only if the parts are mechanically inseparable in a single mechanism
  (e.g. ATR driving both the stop buffer and the target = one "ATR-regime" idea;
  partial-take + breakeven = one "scale-out" mechanism).
- **Reject** stacking independent hypotheses (EMA + RSI + time gate). A winning
  stack can't be attributed; a losing one scraps ideas that might work alone.

## Step 2 — spawn one sub-agent per idea (parallel, worktree-isolated)

Use the Agent tool, `isolation: "worktree"` (the agents write engine code, so
they MUST be isolated to run in parallel without clobbering each other). One
agent per idea.

**Worktree environment (tell every agent — it's bitten us):** the worktree may be
checked out at a STALE commit, and `.venv/` + `data/*.csv` are gitignored so they
aren't present. Each agent must, first thing: `git checkout main -- src scripts
tests config research .claude` to sync tracked files to the latest, then symlink
the data it needs from the main repo
(`ln -s /Users/eitanshtainkort/Documents/Backtesting/data/NQ_1m_10yr.csv /Users/eitanshtainkort/Documents/Backtesting/data/NQ_1m_oos.csv data/`),
and use the ABSOLUTE interpreter `/Users/eitanshtainkort/Documents/Backtesting/.venv/bin/python`.
Before spawning, YOU run the baseline once in the main repo
(`test_idea.py --set <any no-op key>=<its current value>`) and give every agent its
train/test baseline net-R and trade counts; each agent must reproduce them before
trusting any variant number — that's the proof the environment is correct.

Give each agent this contract:

> You are screening ONE idea (`<ID>: <hypothesis>`) for the NQ trading strategy.
> This is Stage-1 screening in a throwaway worktree — your code is a prototype to
> get faithful in-engine numbers, not a release.
>
> 1. If the idea is expressible with an EXISTING strategy knob, skip to step 3.
>    Otherwise add it as a NEW config-gated option, **default OFF**, in
>    `src/state_machine.py` and/or `src/sim_engine.py`, and plumb the new kwarg
>    into `scripts/backtest_sim.py`'s `run()` → `PaperSimEngine(...)` call so
>    `--set <key>=<val>` reaches the engine. Do NOT touch `paper_sim.py` (that's
>    promotion-time parity, not needed for screening). Keep `tests/test_sim_engine.py`
>    green — the option defaulting OFF guarantees this; run `pytest -q` to confirm.
> 2. Implement the mechanism faithfully to the hypothesis. If you believe it needs
>    2–3 inseparable indicators, STOP and report the bundle request instead of
>    guessing — the main agent must approve it first.
> 3. Run: `python scripts/test_idea.py --label <ID>_<slug> --set <key>=<val> [--set ...]`
>    (defaults are already RULE 4: bars 2020-01-01 -> latest stitched from
>    data/NQ_1m_10yr.csv + data/NQ_1m_oos.csv, config/trader_ict_reject.yaml,
>    same_bar_tp=defer, $20/pt, $2.86/RT, split 2023-06-01, per-market rows).
>    Never pass a --start earlier than 2020-01-01. If the idea's stops are small
>    (avg R < ~10pt), ALSO run it on the 3 tick months with scripts/tick_months.py.
>    Do NOT bump STRATEGY_VERSION, do NOT commit to main, do NOT merge.
> 4. Return ONLY: the `VERDICT_JSON` line from test_idea.py, a 2-line description
>    of the mechanism you implemented, the exact `--set` overrides used, and which
>    files you edited. Nothing else.

Prefer the `schema` option so each agent returns structured JSON (verdict, deltas,
override, files_edited, mechanism, bundle_request?).

## Step 3 — apply the gate (both-halves, R-or-drawdown)

For each returned verdict:
- **PROMOTE** = net-R >= baseline in BOTH train AND test (within tol), no market
  (Asia / London) regressing beyond tol in either half, AND
  (strictly better net-R in >=1 half) OR (neutral net-R both + strictly lower
  drawdown in BOTH). `test_idea.py` computes this; trust its verdict but eyeball
  the raw deltas.
- **SCRAP** = anything else. Don't rationalize a near-miss into a pass.

**A screen-PROMOTE is a CANDIDATE, not a winner.** Before Step 4, any idea with a
free parameter or an indicator/proxy MUST survive a robustness re-check: re-run with
2–3 alternative formulations (a different trend proxy, neighbouring parameter values,
an alternate measure). If the both-halves pass hinges on ONE specific choice while
the alternatives regress a half, it's an artifact — SCRAP. (A1 died exactly here: the
momentum proxy passed both halves, but sma + ema both regressed the train half, so
the only robust signal was a hot-test-window gain — the overfit signature.)

**Path-dependent exits (trailing stops, dynamic targets) — bound the intrabar
assumption.** The within-bar price path is UNOBSERVABLE on 1m OHLC, so any exit
whose trigger level moves with the same bar's extreme has two defensible answers.
The engine exposes both via `trail_mode`: `adverse` (worst-case high-then-low, the
honest DEFAULT) and `lagged` (best-case). Run BOTH. If they diverge materially the
idea is NOT verifiable on 1m data — SCRAP it (or get tick/second bars); do not pick
the flattering bound. (C1 trailing: lagged +180R vs adverse −270R on the same config
— a ~450R swing — proves trailing exits are unjudgeable here.)

## Step 4 — record, then promote or scrap

ALWAYS update `research/IDEAS.md`:
- **Scrap:** move the row to the "Scrapped" section with `train dR / test dR` and
  the version it was tested at. The worktree is discarded.
- **Promote (Stage 2 — do this cleanly on a branch off `main`, not the worktree):**
  1. Re-implement the option properly, config-gated default OFF, read from config
     and passed into `PaperSimEngine(...)` in **BOTH** `scripts/backtest_sim.py`
     **AND** `scripts/paper_sim.py` (RULE 2 — backtest must predict live).
  2. Turn it ON in the working config (`config/trader_ict_reject.yaml` and the
     session variant it was validated on, e.g. `trader_ict_reject_asia.yaml`)
     with a comment citing the 2020-23 / 2023-26 evidence per market.
  3. `pytest -q` stays green (anchor test +211.0R / 3930 trades). Bump
     `STRATEGY_VERSION` (PATCH=param, MINOR=new lever) per RULE 1 + changelog.
  4. Update `CONFIG.md`'s candidate ledger (PROMOTED + evidence) and `research/IDEAS.md`
     (status → promoted). Commit with the Co-Authored-By trailer.

## Don't waste an idea re-discovering (see IDEAS.md T1-T26b)
WR sits at ~49-51% under nearly every filter: gates change WHICH coin-flips are taken,
not the coin. Already dead: MA/EMA trend gates on every timeframe, BOS-direction,
premium/discount vs 15m/60m/day range (T26), swing counts, P&L-reactive gates,
entering at the rejection candle, holding across the market gap. Real but small
selectors: FVG close_in (the base), Asia over London (T24), 1h C2 at stops >= 12pt
(T26b). Screen the friction arithmetic FIRST (gross edge per trade vs cost in R —
cost falls as the stop widens). The open ICT battery is `research/T27_ict_test_cases.md`.
