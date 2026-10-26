# scripts/ — which ones are current

The current strategy is S6 (`config/current.yaml`, `docs/VERSIONS.md`); the engine is `src/state_machine.py` +
`src/sim_engine.py`. Full guide: `docs/START_HERE.md` §3-§4.

## Current — research harnesses (2026-10)
| script | what |
|---|---|
| `t27_c1.py` | one engine run of a config ("cell"): IS/HO, ASIA/LONDON/NEWYORK, per year, by month, gate counts; asserts the fresh reserve |
| `version_report.py` | every strategy version (S1-S6c) on one yardstick → `research/results/versions.json` → `docs/VERSIONS.md` |
| `power_check.py` | pre-registration power statement for a phantom screen: MDE per market × half + positive control (planted effect vs the trade-matched null) |
| `definition_sample.py` | definition-check sample (~10 flagged + ~10 unflagged base trades, no outcomes) for the trade-review dashboard |
| `test_idea.py` | ON vs OFF on the RULE 4 halves with a per-market gate |
| `t27_labels.py` | post-hoc labels (Stage 0) with leak checks and a year-stratified null |
| `t27_rescore.py`, `t31_k6c.py`, `t31_x1.py` | exit re-scores (identity replay first; engine numbers are the judged ones) |
| `location_features.py` | T26 labeller (imported by t27_labels) |
| `bar_window.py` | named variants over any bar window, per session |
| `tick_months.py`, `backtest_hybrid.py` | tick-exact replay (tick files currently LOST — see BACKLOG) |
| `backtest_sim.py` | the shared `run()` used by every harness; also a CLI |
| `fetch_databento.py` | buy/download 1m bars (check the cost first) |
| `paper_sim.py` | forward test on live IBKR candles, self-simulated fills (reads every engine key) |

## Live / broker (read START_HERE §6 first)
`paper_bot.py` (real IBKR paper orders — STALE, does not read the new keys; BACKLOG Q19), `session_supervisor.py`,
`session_report.py`, `live_view.py`, `ib_smoke_test.py`, `replay_session.py`, `fill_audit.py`, `z1_audit.py`.

## Exports / analysis still in use
`export_setup_charts.py`, `export_session_trades.py`, `export_candle_flags.py`, `analyze.py`, `sweep_param.py`,
`sweep_swing_count.py`, `sweep_grid.py`, `signal_scanner.py`, `generate_trade_report.py`.

## Legacy (MTLS v1.0 / QQQ era and the 2026-06..09 MTLS sweeps)
Everything else (`fetch_qqq_data.py`, `sweep_*` filter sweeps, `validate_nq*.py`, `scale_*`, `ml_*`, `multi_ticker*`,
`oos_update.py`, `run_one.py`, `*_breakdown.py`, …). Kept runnable in place (many read `config/mtls_v1.yaml` via
`src/runner.py`); their results are on legacy yardsticks — see `research/IDEAS.md` banner.
