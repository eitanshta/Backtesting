# T38 — phantom trades when price is far below the fast MA (pre-registration, 2026-10-06, BEFORE any result)

User's idea: make trades PHANTOM (hold the slot, send no order, book nothing — T37 `filter_action: phantom`) on
sessions when price is below the fast moving average by more than a threshold, with the MA rising or falling,
and sweep the threshold.

## Definitions (fixed now)
- Daily CME-session candles from `dashboard/data/daily.json` (18:00 ET starts the next trading day).
- Fast MA = 20-session SMA of session closes. Judged on the PRIOR session p = day − 1 (live-safe):
  dist = (close[p] − SMA20[p]) / SMA20[p] × 100 (%).
- Condition C(t, slope): dist ≤ −t, and slope ∈ {any; rising: SMA20[p] > SMA20[p−5]; falling: SMA20[p] < SMA20[p−5]}.
- Thresholds t ∈ {0, 0.5, 1, 1.5, 2, 3} %. Sides phantomed ∈ {long, short, both}. → 54 conditions.
- Markets: Asia and London from S6 (`dashboard/data/trades_S6.json`, identical to config/trader_ict_asia_london.yaml
  on v0.42.2…v0.47.0 — verified by the dashboard build), New York from one run of `config/t31_ny_c2.yaml`
  (S6 rules + 1h C2, the NY reference row since T36). → 162 cells.
- Phantom identity (T37): the trade sequence equals the base, so cell gain G = −Σ net R of the flagged trades,
  and the phantom result = base − flagged. Verified in-engine on ONE pre-named cell before results are read:
  Asia, t = 1%, any slope, both sides, via `ext_flags_file` + `filter_action phantom` (must match the re-score
  to 0.1R).
- Window 2020-01-01 → 2026-10-01; IS < 2023-06-01 ≤ HO; per-year 2020…2026. No reserve data.

## Pass rules (per cell)
- Stage 1: G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4/7 years with G_year ≥ −0.5; NEW YORK also needs
  the phantom result positive in both halves.
- Stage 2: trade-matched phantom null (random same-size subsets of the same market × side pool, 2,000 draws,
  seed 1): p ≤ .05 pooled, ≤ .10 IS, ≤ .10 HO; and the neighbouring threshold(s) of the same side/slope/market
  have G > 0 in both halves.
- Family: single-step max-T over all 162 cells with a joint null built by circularly shifting the daily
  condition series against the trades (every shift ≥ 20 sessions; each cell standardised by its null SD).
  A cell passes only with family-adjusted p ≤ .10, plus stages 1 and 2.
- Report win rate and net R. Nothing adopted; a pass is a forward-test candidate.
