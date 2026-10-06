# T39 — win-rate trailing gate with phantom tracking (pre-registration, 2026-10-06, BEFORE any result)

User's idea (2026-10-06): track a win rate per side over the trades S6 takes PLUS the ones made phantom; when
it drops from its trailing peak, accept only phantom positions until it climbs back with momentum; add a
cooldown so the gate cannot flip again for X trades.

## Definitions (fixed now)
- Trades: S6 per-market base runs (code v0.47.0) — `research/T38_ma_distance/runs/OFF_asia.csv`,
  `OFF_london.csv`, and NY reference `OFF_ny.csv` (t31_ny_c2). Phantom identity (T37, re-verified T38): a phantom
  holds the slot and resolves exactly like the trade, so the trade sequence and every outcome are unchanged
  and the tracker sees the same stream whether the gate is open or closed. Gain of a cell = −Σ net R of the
  trades it makes phantom.
- Streams (gate scope), user choice "try both":
  - per side per market: Asia long, Asia short, London long, London short (+ NY long, NY short reference);
  - per side pooled over Asia + London: all longs, all shorts (one gate; results reported per market).
- Tracker: rolling win rate over the last N RESOLVED trades of the stream (exit_dt ≤ the new trade's setup_dt;
  time exits excluded). Fewer than N resolved → gate open (warm-up).
- Gate, evaluated at each new trade of the stream (at its setup):
  OPEN: peak = max(peak, WR); if WR ≤ peak − d and trades since last change ≥ C → CLOSE, trough = WR.
  CLOSED: trough = min(trough, WR); if WR ≥ trough + u and trades since last change ≥ C → OPEN, peak = WR.
  The trade is phantom iff the gate is CLOSED after this evaluation; the counter then increments.
- Grid: N ∈ {20, 40}; d ∈ {5, 10} WR points; u ∈ {5, 10}; C ∈ {0, 5, 15} trades → 24 settings.
- Cells: 6 per-market streams × 24 + 2 pooled streams × 24 × 2 markets = 240 cells (each judged in its market).
- Window 2020-01-01 → 2026-10-01, IS < 2023-06-01 ≤ HO, years 2020-2026. No reserve data.
- Pre-named stream of interest (from the 2026-10-06 look: Asia shorts after a weak N=20 stretch −0.14 R/trade):
  Asia short, per-market scope, N = 20 — reported separately; it gets no special pass rule.

## Pass rules
- Stage 1: gain IS ≥ −3 and HO ≥ −3, max > 0; ≥ 4/7 years with gain ≥ −0.5; ≥ 1 trade phantomed in each half;
  NEW YORK also needs the result positive in both halves.
- Stage 2: circular-shift null — the cell's open/closed sequence is rotated against the trades by a fraction
  f ∈ {0.05 … 0.95} of the stream length (181 shifts; keeps the gate's clustering); p = share of shifts with gain
  ≥ observed, pooled and per half: p ≤ .05 pooled, ≤ .10 IS, ≤ .10 HO; AND among the settings that differ by one
  step in exactly one of N/d/u/C, a majority have gain > 0 in both halves.
- Family: single-step max-T over the 240 cells with the same shifts (each cell standardised by its own null);
  pass requires family-adjusted p ≤ .10 plus stages 1 and 2.
- Report rows (not judged): contrarian sizing — 1.5× size instead of phantom while the gate is closed
  (gain = +0.5 × Σ net R of the gated trades); win rate before/after; share of trades phantomed.
Nothing is adopted; a pass is a forward-test candidate.
