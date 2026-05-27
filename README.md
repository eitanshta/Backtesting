# MTLS v1.0 Backtester

Backtester for the **Micro-Timeframe Liquidity Sweep** strategy on 1-minute QQQ.
Full spec: [`mtls_v1_spec.md`](mtls_v1_spec.md).

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy your Alpaca credentials into `.env` (template in `.env.example`):

```
APCA_API_KEY_ID=your_key_here
APCA_API_SECRET_KEY=your_secret_here
```

## Fetch data

```bash
python scripts/fetch_qqq_data.py \
    --ticker QQQ \
    --start 2025-05-26 \
    --end 2026-05-26 \
    --output data/QQQ_1m_2025-05-26_2026-05-26.csv
```

Uses Alpaca's free IEX feed. Filters to RTH only; no forward-fill of missing minutes.

## Run a backtest

```bash
python -m src.runner \
    --config config/mtls_v1.yaml \
    --data data/QQQ_1m_2025-05-26_2026-05-26.csv
```

Outputs land in `runs/<timestamp>/`:

- `config.yaml` — snapshot of the config used
- `trades.csv` — per-trade ledger
- `equity.csv` — per-bar equity curve
- `summary.json` — aggregate metrics + funnel counters

## Tests

```bash
pytest tests/ -v
```

Unit tests cover setup detection, trailing re-sweep, invalidation, and order-math
rejection paths (max-SL cap, insufficient cash). Synthetic OHLCV fixtures only —
no Alpaca access required.

## Project layout

```
config/             YAML config
data/               CSVs (gitignored)
scripts/            Alpaca fetch script
src/
  logic.py          Pure decision logic (unit-tested)
  strategy.py       bt.Strategy state machine S0→S3
  data_feed.py      CSV loader
  analyzers.py      Equity curve analyzer
  reporting.py      Output writers
  runner.py         Cerebro orchestration (CLI entry)
runs/               Per-run outputs (gitignored)
tests/              Pytest unit tests
```

## Scope

v1 only — see spec §12 for items intentionally deferred to v2 (risk-based sizing,
extended hours, live trading, plotting, multi-symbol, parameter sweep, etc.).
