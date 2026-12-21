# T51 — Dirk's class methods as complete strategies (wave 1) — REPORT (2026-11-22)

Rules: `PREREG.md` (written before any run). Code: `run.py` (+ `stats_930.py`), code v0.55.0+422d803,
no src/ change. Window **2025-10-01 → 2026-10-01**, NQ 1m, full-size friction ($20/pt, $2.86 RT, 1 tick on
stop/flatten exits) plus 1 tick adverse slippage on every entry. Contract-roll splices (2025-12-16 19:00,
2026-03-17 20:00, 2026-06-16 20:00, 2026-09-15 20:00) flatten everything and rebuild all levels.

## Results (net R after friction; pess = stop first on ambiguous bars = headline)

| Strategy | Trades | Win % | Net R (pess) | Net R (opt) | Net R (opt, 1-tick through) | Asia / London / NY net (pess) |
|---|---|---|---|---|---|---|
| A1 One-candle 1R, Dirk level | 13464 | 46.3 | -1406.4 | +482.1 | -163.6 | -621.9 / -468.3 / -316.2 |
| A2 One-candle 1R, Moshe level | 14493 | 45.4 | -1806.6 | +1402.5 | +699.6 | -668.8 / -627.9 / -509.9 |
| I  A1 macro-only | 5449 | 47.0 | -492.7 | +310.4 | +71.8 | -242.3 / -143.6 / -106.8 |
| C  Fair-price lines, break-retest | 3774 | 13.5 | -588.9 | -404.6 | -554.2 | -33.8 / -122.1 / -433.0 |
| E  9:30 midnight-open bias | 12 | 60.0 | +18.6 | +18.6 | — | 0 / 0 / +18.6 |
| E2 E, stop behind the FVG (post-hoc) | 20 | 44.4 | +21.5 | +21.5 | — | 0 / 0 / +21.5 |
| F  Untaken session level | 6 | 25.0 | +8.5 | +8.5 | — | 0 / 0 / +8.5 |
| F2 F, stop behind the FVG (post-hoc) | 8 | 16.7 | +7.9 | +7.9 | — | 0 / 0 / +7.9 |
| H  1h sweep vs close | 608 | 31.3 | -41.6 | -35.5 | -36.1 | -20.4 / +3.7 / -24.9 |

Months (pess net R): A1 negative in all 12 months. H: 5 positive / 7 negative. E2: 6 positive / 5 negative.

## Verdicts (pre-registered rule: net positive on the pessimistic bound, not one market, not one month)

- **A1 / A2 / I — one-candle 1R scalp: did not pass on this definition.** Negative in every market and every
  month. The win rate is 45–47%, against Dirk's claimed ~90%. The optimistic column is not a plausible
  reading: its gain comes almost entirely from fill bars (1,181 for A1, 1,805 for A2) that touched BOTH the stop
  and the target. A short filled at the level from below can only win there if, inside one minute, price rose
  to the level, fell 1R to the target, then rose 2R to the stop. Only ~80–150 trades per strategy have the
  genuinely ambiguous later-bar case; crediting all of those as wins still leaves A1 ≈ −1,250R.
  Macro-only (I) loses less per trade (−0.09 vs −0.10 R) but is still clearly negative.
- **C — fair-price lines: did not pass.** 13% win rate at ≥2R targets, negative in both bounds and all three
  markets. The lines' body is often only 1–3 points thick, so the break-retest stop is small and gets run.
- **E / F — 9:30 bias: not judgeable as trades (6–20 trades a year).** Most signals were skipped because the
  natural stop (the 9:30 extreme) is wider than Dirk's own 30-point maximum (123 of 136 E attempts).
  The claim itself was checked directly (`stats_930.py`, 245 / 92 days): price at 9:30 reaches the
  midnight open by 11:10 on **52%** of bias days vs **51%** for a control level the same distance on the
  other side; the single untaken session level is reached on **32%** vs **32%** control. **No directional
  information** in this year — the "all but one of six" in class was small-sample.
- **H — 1h sweep vs close: did not pass.** −0.07 R/trade, London slightly positive (+3.7R, 266 trades), Asia
  and NY negative; win rate 31% at 2R targets ≈ random.

## Caveats
- One year is a screen. Nothing here passed, so no 2020→2026 halves run was needed.
- Several rules are my mechanical reading of discretion (Dirk's soft filters such as "liquidity taken" or
  "conflicting signals" are not in these versions). A failure means "this definition did not pass".
- Small-stop scalps are where 1-minute bars are least reliable; there is no tick data on disk.
  The argument above (entry-bar paths) is why I read the pessimistic bound as close to the truth for A.
