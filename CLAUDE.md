# Backtesting / live-trading project — working rules

> **New session? Read `docs/START_HERE.md` first** (state, strategy, map, bugs, next steps);
> **strategy versions and results are in `docs/VERSIONS.md`** (latest first).

Personal-use ICT sweep-reversion strategy for NQ futures (overnight, Asia + London). Doesn't
need to scale — but it MUST be accurate and report exactly what it did. The rules
below are non-negotiable; each exists because it was violated and caused a real bug.

## RULE 1 — Bump the version before running after code changes
- `src/version.py` `STRATEGY_VERSION` is the **single source of truth**, formal
  **MAJOR.MINOR.PATCH**. It is stamped (with the git short-hash) into every
  persisted report so a run maps to the exact code.
- **Always bump `STRATEGY_VERSION` (and commit) before running a backtest or live
  session after ANY code change.** Editing the changelog comment is NOT a bump —
  change the constant.
- `code_version()` appends `-dirty` when the working tree differs from HEAD
  (staged or unstaged); a `-dirty` run is a draft, not a loggable result.
  `backtest_sim` warns on `-dirty`. PATCH = fix/param, MINOR = new feature, MAJOR = rule change.

## RULE 2 — Backtest and live MUST share the same logic & config
- Both `scripts/backtest_sim.py` (backtest) and `scripts/paper_sim.py` (live) drive
  the **same engine**: `src/state_machine.py` (setup → breakout → replace → stop)
  and `src/sim_engine.py` (fills, exits, position, vol). Do NOT fork strategy
  behaviour into backtest-only or live-only code.
- Any new engine option MUST be read from config and passed into the
  `PaperSimEngine(...)` constructor in **BOTH** files (or neither). If one side
  reads a config key the other ignores, backtest no longer predicts live — a bug.
- The ONLY allowed differences are the price/data source (live IBKR candles vs
  historical CSV) and fill *timing* — never the setup/entry/stop/exit *logic*.
- Keep `trades.csv` columns identical across both writers so runs are directly comparable.

## RULE 3 — Report PER MARKET, never pooled — always THREE rows: Asia, London, New York
- **Every backtest / sim run reports Asia, London AND New York (`src/sessions.py`:
  ASIA 16:00-02:00, LONDON 02:00-09:30, NEWYORK 09:30-16:00 ET) as well as the total**
  (user, 2026-10-02). The trader does not trade New York; its row is still measured —
  run that window explicitly when the main window excludes it. Combine the sessions only
  deliberately, after looking at the split.
- `scripts/bar_window.py` and `scripts/tick_months.py` do this by DEFAULT; `--pooled-only`
  suppresses it. A new harness must do the same.
- Why: pooling hides a session that works inside two that do not. Measured 2026-09-23 on
  four independent configs — Asia +18.9R vs London -37.8R on the same config, and the
  05:00-09:30 ET NY pre-open block was the worst bucket in every one (IDEAS.md T24).
  Every result before that date pooled all three and is stated at the wrong resolution.

## RULE 4 — Data from 2020-01-01 onward ONLY
- Every backtest, screen and sweep uses bars from **2020-01-01** on — never the full
  2016+ decade. Default window: **2020-01-01 → latest** (`data/NQ_1m_10yr.csv` stitched
  with `data/NQ_1m_oos.csv`; the 10yr file stops at 2026-05-31).
- Validation split inside it: **in-sample 2020-01-01 → 2023-06-01**, **holdout
  2023-06-01 → latest**, plus per-year signs. A change is kept only if it helps (or is
  neutral) in **both** halves AND both markets (RULE 3). The 3 tick-exact months
  (Sep 2022, Mar 2026, Jun 2026) remain the check for small-stop configs.
- Why (user, 2026-10-02): pre-2020 NQ traded at a much lower price and different volume,
  so a fixed-point stop or friction meant something else; T26b found 96% of wide-stop
  trades fall in 2020+. Results quoted before this date over 2016-2026 ("decade",
  "11 years") are at the old window — re-run on 2020+ before comparing.
- `data/NQ_1m_train.csv` / `NQ_1m_test.csv` (2025-05 → 2026-05) are the legacy 12-month
  split; do not use them as the validation halves any more.

## RULE 5 — Every strategy change updates `docs/VERSIONS.md`
- A strategy version = a config (+ overrides) listed in `scripts/version_report.py` `VERSIONS`.
  When a rule or parameter changes (new config, new default, adopted option): add the S-version
  there, rerun `scripts/version_report.py --output research/results/versions.json`, and add the
  section at the TOP of `docs/VERSIONS.md` (plain-language what/why, config, code versions, status,
  results per market × year). Update `docs/START_HERE.md` §1 at the same time.
- When the CURRENT BEST changes, copy it to `config/current.yaml` (the stable name the forward test
  uses) and keep the two files identical except `logging.dir`.
- Research verdicts follow the `optimize-research` skill: pre-registered rule, per-market stage 1,
  in-engine `skip_prob` null + cousin at stage 2, engine (not re-score) for exits, fresh reserve from
  2026-10-02 untouched. A failed test is "did not pass on this base" — never "closed / dead".

## Config & reporting
- Current best = `config/trader_ict_asia_london.yaml` (S6) — research, not deployed. **CONFIG.md**
  holds the parameter evidence (its first section is the legacy S1 baseline). Add candidates
  **one at a time**, validate on both RULE 4 halves and all three markets, and keep only what
  helps/neutral in **both** halves.
- `backtest_sim` persists each run to `reports/<ts>__<version>__<label>/`
  (report.txt + events.jsonl + trades.csv + config.json). Use `scripts/analyze.py`
  (`--compare`) to compare configs / runs / versions.

## Setup & data (a fresh clone has NO data)
- `data/*.csv` is git-ignored — bar files are shared out of band (Drive zip). Put them in `data/` as
  real files (not symlinks). Minimum set:
  - `NQ_1m_10yr.csv` (to 2026-05-31) + `NQ_1m_oos.csv` (to 2026-10-01) — the RULE 4 window, stitched by
    `scripts/bar_window.py` `load_window`. Never run on `NQ_1m_10yr.csv` alone (silently short window).
  - `NQ_1m_3mo.csv` — the anchor test; without it the anchor tests SKIP (not fail) — check for skips.
  - `ES_1m_2020_2026-10.csv` — cross-instrument checks. Optional 12-month files (`6E/6J/GC/CL/...`) for T50-style sanity.
- **Python 3.14** (one `.venv`, pinned by `pyproject.toml` + `poetry.lock`): `poetry env use python3.14 && poetry install`
  (`--without classes` skips the class-recording packages), then
  `.venv/bin/python -m pytest -q tests` (run on `tests/`; root `pytest` trips on `scripts/ib_smoke_test.py`).
- Tick data is not in the repo (purchased months lost; T51 IBKR tick pulls are local-only, see
  `research/T51_dirk_classes/fetch_cpi_ticks.py`). Tick-dependent checks need TWS/IBKR access.
- Bars from **2026-10-02 on are the fresh reserve** — no research run may load them, ever, without the owner's go.

## Working alongside the owner (second researcher / other agent)
- Work on your own branch; open a PR or hand back a summary. Don't push to `main`.
- Don't change `config/current.yaml`, `config/trader_ict_asia_london.yaml`, or add an S-version to
  `docs/VERSIONS.md` / `scripts/version_report.py` — those record the OWNER's adopted strategy. Put your
  candidates in new config files and your results under `research/<your-prefix>_<topic>/` (PREREG.md before
  the run, REPORT.md after, small results committed).
- `STRATEGY_VERSION` bumps still apply (RULE 1) on your branch; add a suffix (e.g. `0.56.0+ab1`) so your run
  stamps never collide with the owner's.
- **Never run `scripts/paper_sim.py`, `scripts/paper_bot.py` or anything that connects to IBKR** unless it is
  your own TWS/account. These place or simulate orders against a live session.
- `research/T*/` test numbers and `research/IDEAS.md` are the owner's ledger — read them before proposing an
  idea (most obvious ideas have been tested; see START_HERE §0 and the memory-style lessons in §6).

## Conventions
- End git commit messages with the Co-Authored-By trailer (see global ~/.claude/CLAUDE.md).
- The anchor test (`tests/test_sim_engine.py`, +211.0R / 3930 trades) must stay green —
  it pins the engine to the validated backtest. New options default OFF so it holds.
