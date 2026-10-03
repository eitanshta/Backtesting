# MTLS v1.0 — Micro-Timeframe Liquidity Sweep Backtest Spec

**Status:** Build-ready
**Target stack:** Python 3.11+, [backtrader](https://github.com/mementum/backtrader), Alpaca free-tier historical data
**Strategy author context:** Strategy described by a day trader; refined through structured Q&A into this spec.

---

## 0. Strategy intent (plain English)

On 1-minute QQQ candles, watch for **liquidity sweeps** — a candle that closes below the lowest low of the previous N bars (long setup) or closes above the highest high (short setup). The high (long) or low (short) of that sweep candle becomes a **trigger line**. Wait for a subsequent candle to break out (by open or close) through the trigger line. After breakout, place a **limit entry order at the trigger line** waiting for a retest. If price returns, enter with SL anchored to the structural extreme and TP at a fixed R:R multiple. The strategy intentionally **only trades retests**, missing pure runaway breakouts as a filter.

---

## 1. Configuration (YAML)

```yaml
strategy_identity:
  name: "Micro-Timeframe Liquidity Sweep (MTLS)"
  version: "1.0.0"

market_data:
  ticker: "QQQ"
  timeframe: "1m"
  tick_size: 0.01

backtest:
  start_date: "2024-01-01"
  end_date: "2024-12-31"
  initial_cash: 100000

session:
  trading_hours: "RTH"                  # RTH | RTH_EXT | 24H — v1 supports RTH only
  timezone: "America/New_York"
  flatten_before_close_minutes: 5
  cold_start_each_session: true

setup_parameters:
  min_consecutive_candles: 1            # N — lookback window for sweep detection
  breakout_source: "BOTH"               # CLOSE | OPEN | BOTH

setup_invalidation:
  max_age_bars: 10                      # 0 disables time-based invalidation
  close_penetration_enabled: true       # close back through setup low (long) / high (short) kills setup

concurrency:
  allow_position_overlap: false
  on_new_setup_with_pending_limit: "cancel_and_replace"   # | keep_pending
  on_opposite_direction_setup: "replace_active"           # | ignore

risk_management:
  trade_size_dollars: 10000             # fixed notional; shares = floor(dollars / entry_price)
  risk_reward_ratio: 1.0
  stop_loss_buffer_ticks: 1
  max_stoploss_pct: 0.3                 # reject trade if structural SL distance exceeds this % of entry

order_management:
  order_type_entry: "LIMIT"
  cancel_after_bars: 5                  # bars after breakout candle close
  bracket_orders: true                  # entry + SL-stop + TP-limit as OCO bracket

costs:
  commission_per_share: 0.0
  commission_per_trade: 0.0
  limit_fill_haircut_ticks: 1           # require Low <= LimitPrice - 1 tick (long) for fill
  stop_loss_slippage_ticks: 2
  take_profit_slippage_ticks: 0

fill_model:
  intra_bar_resolution: "pessimistic"   # v1: same-bar entry+SL → SL wins; TP+SL → SL wins

logging:
  level: "normal"                       # quiet | normal | verbose
  output_dir: "runs/<timestamp>/"
```

---

## 2. State Machine

```
S0: SCANNING               — no active setup, no position
S1: SETUP_ACTIVE           — sweep detected, waiting for breakout
S2: BREAKOUT_PENDING_FILL  — bracket submitted, limit waiting
S3: POSITION_OPEN          — limit filled, SL/TP active via OCO
```

### Bar-close evaluation order (deterministic each bar):

1. If `S3`: check for SL/TP fills on this bar (pessimistic rules).
2. If `S2`: check if limit filled this bar; check `cancel_after_bars` expiry.
3. If `S1`: check for breakout (per `breakout_source`); check invalidation rules.
4. If `S0` or `S1`: evaluate new setup condition.
5. Apply state transitions.
6. Apply flatten-window rules if within `flatten_before_close_minutes` of session close.

---

## 3. Strategy Logic

### 3.1 Setup detection (S0 → S1)

- **Long setup:** `Close(C0) < min(Low(C1..CN))` → S1 long, `trigger_line = High(C0)`
- **Short setup:** `Close(C0) > max(High(C1..CN))` → S1 short, `trigger_line = Low(C0)`
- Requires ≥ N prior bars in current session (cold start applies — see §3.6).

### 3.2 Trailing rule in S1 (strict re-sweep)

A new candle replaces the active setup **only if it independently satisfies the same-direction sweep condition**:

- For an active long setup: a new candle `Cn` whose close < min low of its own preceding N candles → replace setup candle, update `trigger_line = High(Cn)`.
- For an active short setup: a new candle `Cn` whose close > max high of its own preceding N candles → replace, update `trigger_line = Low(Cn)`.

This means: a setup persists across choppy drift; only a fresh structural sweep updates it.

### 3.3 Opposite-direction signal (configurable)

If a long setup is active and a short setup condition triggers (or vice versa):

- `on_opposite_direction_setup: replace_active` (default): wipe the existing setup, install the opposite-direction setup.
- `on_opposite_direction_setup: ignore`: ignore the new signal, keep the existing setup.

### 3.4 Setup invalidation (S1 → S0)

A setup dies (without breakout) when **any** of these fire:

- **Age cap:** `bars_since_setup > max_age_bars` (skipped if `max_age_bars == 0`).
- **Close penetration:** for a long setup, any candle whose close < setup candle's low. For a short setup, any candle whose close > setup candle's high.
- **Opposite-direction replacement** (see §3.3).
- **Flatten window** entry (§3.6).

### 3.5 Breakout detection (S1 → S2)

Per `breakout_source` config:

- **Long:**
  - `CLOSE`: `Close(Cn) > trigger_line`
  - `OPEN`: `Open(Cn) > trigger_line`
  - `BOTH`: either of the above
- **Short:** mirror conditions, `<` instead of `>`.

The setup candle itself **cannot** be the breakout candle (setup is detected at C0 close; earliest breakout is C1).

**Edge case:** if breakout is by `OPEN` of `Cn`, the bracket can fill within the *same* bar as breakout if that bar's range also covers the limit price.

### 3.6 Session and cold-start handling

- **RTH only:** 09:30:00 – 16:00:00 ET (`America/New_York`).
- **Cold start each session:** at the first bar of each session, lookback buffer is empty. First setup possible at bar `N+1` of the session (with N=1, that's the 09:31 close evaluating against the 09:30 bar).
- **Cross-session lookback prohibited:** do not reach into yesterday's bars.
- **Missing bars:** if the data feed has gaps (no bar for a minute that had no trades), skip — do not forward-fill. Lookback operates on the **sequence of actual bars**, not wall-clock minutes. `max_age_bars` counts actual bars too.

### 3.7 Flatten window (last `flatten_before_close_minutes`)

Within the window (default last 5 min, so 15:55:00 – 16:00:00):

- ❌ No new setup detection.
- ❌ Cancel any active S1 setups.
- ❌ Cancel any pending S2 brackets (entry-limit and its SL/TP).
- ✅ S3 open positions retain SL/TP brackets and may close normally.
- ✅ Force-flatten at market any remaining S3 position on the last bar of the session.

---

## 4. Order Math (at breakout candle close)

```python
# Anchors — SL window narrows to setup → breakout (inclusive) for v1 (bracket OCO constraint)
SL_anchor_long  = min(Low(c) for c in [setup_candle .. breakout_candle])
SL_anchor_short = max(High(c) for c in [setup_candle .. breakout_candle])

entry_price = trigger_line

sl_price_long  = SL_anchor_long  - stop_loss_buffer_ticks * tick_size
sl_price_short = SL_anchor_short + stop_loss_buffer_ticks * tick_size

risk_distance = abs(entry_price - sl_price)

# Max SL cap — reject filter
if (risk_distance / entry_price) * 100 > max_stoploss_pct:
    REJECT  # return to S0

tp_price_long  = entry_price + risk_distance * risk_reward_ratio
tp_price_short = entry_price - risk_distance * risk_reward_ratio

# Position sizing
shares = floor(trade_size_dollars / entry_price)
if shares * entry_price > available_cash:
    REJECT  # return to S0

# Submit bracket OCO
submit_bracket(
    side=long_or_short,
    entry_limit=entry_price,
    sl_stop=sl_price,         # stop-market
    tp_limit=tp_price,        # limit
)
```

---

## 5. Fill Semantics

### 5.1 Limit entry fill (with haircut)

- **Long:** filled when `Low(C) <= entry_price - limit_fill_haircut_ticks * tick_size`. Recorded fill price = `entry_price`.
- **Short:** filled when `High(C) >= entry_price + limit_fill_haircut_ticks * tick_size`. Recorded fill price = `entry_price`.
- Implementation note: submit the limit at the haircut price for backtrader's native fill behavior; log `trigger_line` as the *logical* entry in the trade ledger.

### 5.2 Stop-loss fill

- Stop-market: when `Low(C) <= sl_price` (long) or `High(C) >= sl_price` (short), fill at `sl_price ± stop_loss_slippage_ticks * tick_size` (worse direction).

### 5.3 Take-profit fill

- Limit: when `High(C) >= tp_price` (long) or `Low(C) <= tp_price` (short), fill at `tp_price` exactly (no slippage).
- May not fill if the bar's range only just touches without crossing — pessimistic queue model.

### 5.4 Intra-bar resolution (pessimistic for v1)

When a single bar's range covers multiple price levels:

- **Same-bar entry + SL:** entry fills, then SL fills on the same bar. Trade is a full risk-distance loser (plus slippage).
- **Same-bar TP + SL on an open position:** SL fills.
- **Same-bar breakout by OPEN + retest of limit:** limit fills; if SL also reachable on the same bar, SL fills immediately after.

### 5.5 Cancellation timing

- `cancel_after_bars` counter starts on the **breakout candle's close** (bracket submission moment).
- A "bar" here means an actual data-feed bar (not wall-clock minute).
- Cancellation evaluated at the close of the Nth post-breakout bar; the Nth bar gets a chance to fill, cancellation happens after.
- On cancellation: bracket OCO cascades (SL/TP cancel automatically). Return to S0 on the next bar.

---

## 6. Costs

```yaml
costs:
  commission_per_share: 0.0          # retail $0-comm broker assumption
  commission_per_trade: 0.0
  limit_fill_haircut_ticks: 1        # require penetration
  stop_loss_slippage_ticks: 2
  take_profit_slippage_ticks: 0
  tick_size: 0.01                    # QQQ minimum increment
```

No leverage assumed in v1 (1:1 cash). Reject trades that exceed available cash.

---

## 7. Data Input Contract

**Format:** local CSV at `data/QQQ_1m_<start>_<end>.csv`

```
datetime,open,high,low,close,volume
2024-01-02 09:30:00,408.32,408.45,408.30,408.41,12453
2024-01-02 09:31:00,408.41,408.55,408.38,408.50,8921
...
```

**Requirements:**
- `datetime`: ISO 8601, timezone `America/New_York`
- RTH bars only (filtered upstream)
- Pre-sorted ascending by `datetime`
- No forward-fill of missing minutes (skip)

**Acquisition:** separate `scripts/fetch_qqq_data.py` using `alpaca-py` (`StockHistoricalDataClient`) on the free tier (IEX feed sufficient for QQQ). Script accepts ticker, start, end and writes the CSV.

---

## 8. Outputs

```
runs/<timestamp>/
  config.yaml              # snapshot of exact config used
  trades.csv               # per-closed-trade ledger
  equity.csv               # equity curve (per bar)
  summary.json             # aggregate metrics + funnel
  log.txt                  # event log (gated by logging.level)
```

### 8.1 `trades.csv` schema

```
trade_id, side, setup_time, setup_price, setup_candle_low, setup_candle_high, trigger_line,
breakout_time, breakout_source, sl_price, tp_price, risk_distance,
entry_time, entry_price, shares,
exit_time, exit_price, exit_reason, pnl_dollars, pnl_pct,
bars_setup_to_breakout, bars_breakout_to_entry, bars_held,
mfe_dollars, mae_dollars
```

`exit_reason` ∈ {`TP`, `SL`, `SESSION_FLATTEN`, `CANCELLED_LIMIT`, `INVALIDATED_PRE_FILL`}

### 8.2 `equity.csv` schema

```
datetime, equity, cash, position_value, drawdown_pct, position_open
```

### 8.3 `summary.json` schema

```json
{
  "funnel": {
    "setups_formed": 1200,
    "setups_invalidated_pre_breakout": 400,
    "breakouts": 800,
    "brackets_submitted": 750,
    "brackets_rejected_max_sl_cap": 30,
    "brackets_rejected_insufficient_cash": 20,
    "limits_filled": 350,
    "limits_cancelled_timeout": 400,
    "trades_closed": 350
  },
  "performance": {
    "total_trades": 350,
    "win_rate": 0.52,
    "expectancy_per_trade": 12.40,
    "profit_factor": 1.18,
    "sharpe_intraday_adjusted": 1.45,
    "sortino": 2.10,
    "max_drawdown_dollars": -2300,
    "max_drawdown_pct": -2.3,
    "max_drawdown_duration_days": 14,
    "avg_win_dollars": 95.20,
    "avg_loss_dollars": -82.10,
    "largest_winning_streak": 7,
    "largest_losing_streak": 6,
    "avg_bars_held": 8.3
  },
  "exit_reason_breakdown": {
    "TP": 0.50,
    "SL": 0.47,
    "SESSION_FLATTEN": 0.03,
    "CANCELLED_LIMIT": 0.00
  }
}
```

### 8.4 Logging levels

- `quiet`: summary + trade closures only
- `normal` (default): + setup, breakout, entry, exit events
- `verbose`: + every bar evaluation, state transitions, rejected setups, cap rejections

---

## 9. Build Deliverables (proposed structure)

```
mtls_backtest/
├── config/
│   └── mtls_v1.yaml
├── data/
│   └── QQQ_1m_2024.csv               # produced by fetch script
├── scripts/
│   └── fetch_qqq_data.py             # Alpaca → CSV
├── src/
│   ├── __init__.py
│   ├── strategy.py                   # bt.Strategy subclass: state machine, setup/breakout logic
│   ├── analyzers.py                  # custom analyzers: MFE/MAE, funnel counters
│   ├── data_feed.py                  # GenericCSVData wiring
│   ├── runner.py                     # cerebro setup + execution + reporting hook
│   └── reporting.py                  # trades.csv / equity.csv / summary.json writers
├── runs/
│   └── <timestamp>/                  # per-run outputs (see §8)
├── tests/
│   └── test_strategy_units.py        # unit tests for setup detection, trailing, invalidation
├── requirements.txt                  # backtrader, alpaca-py, pandas, pyyaml, pytz
└── README.md
```

---

## 10. Backtrader Implementation Notes

- **Feed:** `bt.feeds.GenericCSVData` with `dtformat="%Y-%m-%d %H:%M:%S"`, `timeframe=bt.TimeFrame.Minutes`, `compression=1`, `tzinput="America/New_York"`.
- **Broker behavior:** `cerebro.broker.set_coc(False)` and `set_coo(False)` to keep current-bar fills realistic.
- **Brackets:** `self.buy_bracket()` / `self.sell_bracket()` natively support OCO between SL and TP. Cancellation of entry cascades to SL/TP automatically.
- **SL type:** `bt.Order.Stop` (stop-market), **not** `StopLimit`.
- **Limit fill haircut:** simplest implementation — submit the limit at `entry_price - haircut_ticks * tick_size` (long) or `entry_price + haircut_ticks * tick_size` (short). Record the *logical* `trigger_line` separately in the trade log; record the executed fill price honestly.
- **SL slippage:** backtrader's `bt.brokers.BackBroker(slippage_perc=...)` works in percent; for tick-based slippage, either approximate (`slippage_perc ≈ slippage_ticks * tick_size / price`) or override the broker's fill logic. v1: percent approximation is acceptable.
- **Session detection:** detect date change in the bar's timestamp; on date change, reset internal lookback/state buffers (cold start §3.6).
- **MFE/MAE:** custom `bt.Analyzer` that hooks `notify_trade` and tracks intra-trade high/low excursions from entry price across each bar of the position.
- **Funnel counters:** strategy maintains internal counters for each funnel stage; analyzer reads them at the end of the run.
- **Determinism:** seed any randomness (there shouldn't be any, but document it). Same CSV + same config → identical outputs.

---

## 11. Key Design Decisions (resolved during refinement)

| Decision | Resolution |
|---|---|
| Trailing rule when new candle appears pre-breakout | Strict re-sweep — only a new candle that itself satisfies the sweep condition replaces the setup |
| SL anchor window | Setup candle → breakout candle (inclusive); narrowed from "setup → entry-fill" to fit bracket OCO model |
| Max SL cap behavior | Reject trade if structural SL distance > `max_stoploss_pct`; do not truncate SL |
| Setup invalidation guards | Age cap + close-penetration; both configurable, `0` disables age cap |
| Concurrency policy | Single position; new setups can cancel pending limits (configurable); opposite-direction replaces by default |
| Session policy | RTH only, cold start each session, flatten window suppresses new state and force-flattens at close |
| Position sizing | Fixed dollar notional (v1); reject if cash insufficient; risk-based sizing deferred to v2 |
| Intra-bar fill resolution | Full pessimistic — SL wins all ties |
| Order structure | Bracket OCO via backtrader's `buy_bracket`/`sell_bracket` |
| Data source | Alpaca free tier (IEX feed) via separate fetch script; CSV is the backtester input contract |
| Setup definition at N≥2 | Close below `min(Low)` of trailing N bars (clean canonical reading) |
| Outputs | trades.csv + equity.csv + summary.json + config snapshot + log; no built-in plots |

---

## 12. Open Items Deferred to v2

- Risk-based sizing (`%` of equity, with compounding modes)
- Wider SL window honoring "setup → entry fill" (requires non-bracket order model)
- Tick-level intra-bar resolution (requires tick data)
- Open-direction heuristic for same-bar TP/SL resolution
- Extended-hours support
- Live trading harness (Alpaca paper / live)
- Built-in plotting / dashboards
- Multi-symbol support
- Parameter sweep / optimization driver
