# Backtesting / live-trading project — working rules

Personal-use MTLS sweep-reversion strategy for index futures (overnight). Doesn't
need to scale — but it MUST be accurate and report exactly what it did. Two rules
below are non-negotiable; they exist because both were violated and caused real bugs.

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

## Config & reporting
- The deployable config follows **CONFIG.md**: a few OOS-proven params only. Add
  candidates **one at a time**, validate on `data/NQ_1m_train.csv` AND
  `data/NQ_1m_test.csv`, and keep only what helps/neutral in **both** halves.
- `backtest_sim` persists each run to `reports/<ts>__<version>__<label>/`
  (report.txt + events.jsonl + trades.csv + config.json). Use `scripts/analyze.py`
  (`--compare`) to compare configs / runs / versions.

## Conventions
- End git commit messages with the Co-Authored-By trailer (see global ~/.claude/CLAUDE.md).
- The anchor test (`tests/test_sim_engine.py`, +211.0R / 3930 trades) must stay green —
  it pins the engine to the validated backtest. New options default OFF so it holds.
