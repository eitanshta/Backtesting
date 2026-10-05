# Brainstorm brief — turning S6's losing months into winners (2026-10-05)

Strategy: S6 (config/trader_ict_asia_london.yaml; plain-language rules in docs/START_HERE.md §2 and docs/VERSIONS.md).
Window: 2020-01-01 → 2026-10-01, 1m bars, pessimistic fills (same_bar_tp defer), net of costs. 2,097 trades, +123.7R.

## Files
- `s6_monthly.csv` (this folder): one row per month — trades, WR, net R, Asia/London split, long/short R,
  avg stop, and NQ context: month return %, avg overnight-day range (pts and % of price), avg 1m range,
  trendiness (avg |close-open| / range of each overnight day).
- `dashboard/data/trades_S6.json` + `dashboard/data/versions.json` (`trade_fields` = column names; times are
  minutes since 2020-01-01 ET; prices in ticks = price*4; `net` = net R; `market` index into `markets`).
- Bars: `data/NQ_1m_10yr.csv` stitched with `data/NQ_1m_oos.csv` (scripts/bar_window.py `load_window`).
  Other data on disk: `data/ES_1m_2020_2026-10.csv`, 12-month files for 6E, 6J, CL, GC, HG, ZN, ZB, YM, RTY, BTC.
- What was already tried and how it ended: research/POSITIVES.md, research/BACKLOG_RESEARCH.md,
  research/IDEAS.md (lab notebook), and memory notes in
  ~/.claude/projects/-Users-eitanshtainkort-Documents-Backtesting/memory/ (P&L-reactive gates, regime/vol, cross-ticker).

## First look (81 full months; Oct 2026 has one day and no trades)
46 winning months, 35 losing.

| mean per month | winning | losing |
|---|---|---|
| trades | 28.4 | 22.5 |
| win rate | 65.0% | 39.0% |
| net R | +5.08 | −3.14 |
| Asia R / London R | +2.55 / +2.53 | −1.28 / −1.86 |
| long R / short R | +2.85 / +2.23 | −1.12 / −2.02 |
| avg stop (pts) | 17.3 | 17.3 |
| NQ month return | +1.03% | **+2.70%** |
| overnight range (% of price) | 1.78% | 1.65% |
| trendiness (body/range) | 0.479 | 0.481 |

Net R by month:
2020 01:-1.1 02:+0.8 03:+19.7 04:-9.8 05:+6.7 06:-4.2 07:+1.2 08:-4.8 09:+6.2 10:-4.5 11:+1.6 12:-0.7
2021 01:-1.2 02:+2.8 03:+3.3 04:+5.8 05:-2.3 06:+1.1 07:+1.2 08:+3.0 09:+0.7 10:+5.7 11:+3.3 12:+2.6
2022 01:+1.1 02:+11.6 03:+9.1 04:-8.7 05:-0.2 06:+0.1 07:+0.0 08:+0.4 09:+9.2 10:+3.0 11:-1.6 12:+2.8
2023 01:-4.3 02:-0.5 03:-2.9 04:+4.0 05:-1.5 06:+5.9 07:-4.4 08:+1.9 09:-4.1 10:-1.3 11:+2.8 12:-0.1
2024 01:+1.3 02:+4.8 03:-4.5 04:-3.5 05:-1.0 06:+3.8 07:-0.6 08:+12.7 09:-3.4 10:+4.2 11:+5.8 12:-2.5
2025 01:-4.9 02:+6.2 03:-3.8 04:-1.0 05:+9.0 06:+4.1 07:-7.3 08:+12.2 09:-0.1 10:-2.2 11:+2.4 12:+2.4
2026 01:+4.6 02:-5.0 03:+10.6 04:-3.3 05:-7.2 06:+12.6 07:+3.9 08:-1.5 09:+15.1

Caution: this is a first look over 81 months, not a test. Monthly win/loss is mostly a win-rate story (a 1R
target makes WR ≈ the whole result). Earlier findings to respect: P&L-reactive gates (pause after losses,
monthly/weekly momentum) failed; the edge looked serially unpredictable month to month; a volatility/regime gate
was the one exploitable dimension; post-hoc labels screen but only the engine decides (one-position substitution).
