# NQ sweep-reversion research (backtest + paper trading)

Personal research project: an ICT-style 1-minute liquidity-sweep reversion strategy on NQ futures,
traded overnight (Asia and London sessions), backtested on 2020-2026 data and paper-traded against
IBKR. One engine drives the backtest and the live simulation.

- **New session? Read [`docs/START_HERE.md`](docs/START_HERE.md)** — where we stand, what the
  strategy does, the project map, the working rules, every known bug and trap, what to do next.
- **Strategy versions and results:** [`docs/VERSIONS.md`](docs/VERSIONS.md) — every version, plain
  language, config, results per market and year on one yardstick, latest first.
- Working rules: [`CLAUDE.md`](CLAUDE.md). Parameter evidence: [`CONFIG.md`](CONFIG.md).
  Trader questions and incidents: [`BACKLOG.md`](BACKLOG.md). Lab notebook: [`research/IDEAS.md`](research/IDEAS.md).

## Setup

```bash
# Python 3.14 only; Poetry builds .venv from poetry.lock (add --without classes to skip the 1 GB of audio/AI packages)
poetry env use python3.14 && poetry install
.venv/bin/python -m pytest -q tests    # anchor green
```

Data lives under `data/` (git-ignored): `NQ_1m_10yr.csv` (to 2026-05-31) stitched with
`NQ_1m_oos.csv` (to 2026-10-01); `ES_1m_2020_2026-10.csv`. Fetchers: `scripts/fetch_databento.py`,
`scripts/fetch_nq_data.py`. Bars from 2026-10-02 on are a fresh reserve — research runs never load them.

## Run

```bash
# current best config on the standard yardstick (three markets, per year)
.venv/bin/python scripts/t27_c1.py --config config/trader_ict_asia_london.yaml --keep-session \
    --cell S6 --output reports/grid_sweep/S6.json

# a plain backtest over one bar file, with a persisted report under reports/
.venv/bin/python scripts/backtest_sim.py data/NQ_1m_oos.csv --config config/trader_ict_asia_london.yaml --label demo

# live self-simulation against IBKR (TWS/Gateway on 7497) — the forward test
.venv/bin/python scripts/paper_sim.py --config config/trader_ict_asia_london.yaml
```

`scripts/paper_bot.py` (real paper orders) is stale and must be rewired before use — see START_HERE §6.

The original QQQ/Alpaca MTLS v1.0 backtester this repo started as is documented in
[`mtls_v1_spec.md`](docs/archive/mtls_v1_spec.md) (historical).
