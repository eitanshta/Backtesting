# T44 — phantom when the forming HOURLY candle has already run far against the trade (pre-registration)

Written 2026-10-26, BEFORE any outcome of a flagged trade is computed. Base trade lists were re-run on
v0.47.0+8d45338 (clean) and reproduce S6 exactly (Asia 1044t +72.3R, London 1053t +51.4R; NY c2 1772t −38.4R;
NY no-c2 6450t −261.0R). The thresholds below were computed by `thresholds.py`, which reads only
`setup_dt / side / fill_dt` of those lists (no outcome column).

**Source.** TTrades, "Fractal Model – Trading Candle 2": a reversal off a higher-timeframe candle works when that
candle's opposing wick is SMALL at entry ("small wick supports expansion"); if the HTF candle has already made a
LARGE opposing run from its open, it has used its range. Open trader question Q18 (wick of the forming hour).
Earlier wick tests looked only at the 1m setup candle (T27.E2, T31.N2c); the hourly wick has never been tested.

**Hypothesis.** S6 trades whose forming clock-hour candle has a LARGE opposing run at decision time earn less
than the rest, so making them PHANTOM (slot held, no order, T37 rule adopted 2026-10-05) raises net R.

## Feature (fixed now; code `features.py`)
- **Decision time = the CLOSE of the setup candle** (the 1m rejection candle, `setup_dt`). This is the moment the
  engine decides to install the setup, and it is what the engine's `ext_flags_file` keys on, so the screen can be
  confirmed in-engine exactly. The fill comes later; bars after the setup candle are never read.
- **Hour** = the ET clock hour containing the setup candle, `floor(setup_dt, 60 min)` — the same boundary as the
  engine's `htf_c2_tf_min: 60` (anchor 0). Hour open = open of the first 1m bar of that hour in the data.
- **Short:** run = (highest high of that hour's bars up to AND including the setup candle) − hour open.
  **Long:** run = hour open − (lowest low of those bars).
- **vol24** = mean 1m true range of the last 1440 bars ending with the setup candle (the engine's `vol24`, which
  the engine updates before the state machine sees the bar); < 200 samples → undefined (no trade had this).
- **Primary form:** rel = run / vol24 (volatility-relative; NQ trebled in price over 2020-26, so a fixed point
  threshold means different things in IS and HO — RULE 4's reason). **Cousin form:** run in points.

## Thresholds (from the IN-SAMPLE feature distribution of each market's own base trades, both sides pooled)
Phantom when feature ≥ the IS quantile q (top tercile q = 2/3; top quartile q = 3/4). Values (`thresholds.json`):

| market (cell) | rel q67 | rel q75 | pts q67 | pts q75 |
|---|---|---|---|---|
| Asia (`t31_asia.yaml`) | 2.7188 | 3.6072 | 23.75 | 30.75 |
| London (`t31_london.yaml`) | 3.5743 | 3.9459 | 27.8333 | 31.8125 |
| New York (`t31_ny_c2.yaml`) | 6.2611 | 7.2508 | 44.0 | 51.75 |
| New York no-c2 (`t31_ny_noc2.yaml`, report only) | 5.6172 | 6.8668 | 40.0 | 50.0 |

## Cells
- **Primary cells (verdict): 3 markets × rel × {q67, q75} = 6.** Both sides phantomed (the hypothesis is
  side-symmetric); long/short split is reported, not a cell.
- **Cousins: 3 markets × pts × {q67, q75} = 6.** NY no-c2: 4 report-only rows. Total 16 rows, 6 verdict cells.
- Phantom identity (T37): the trade sequence equals the base, so cell gain G = −Σ net R of the flagged trades.

## Pass rule (per primary cell)
- **Stage 1:** G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4 of 7 years (2020-2026) with G_year ≥ −0.5;
  gross R/trade of the kept trades > 0; NEW YORK also needs the phantom result net-positive in both halves.
- **Stage 2:** trade-matched null — random flags of the same count drawn from the same market × half pool,
  2,000 draws (seed 1), separately per half; pooled draw = IS draw + HO draw. p = (k+1)/(n+1), k = draws with
  G_null ≥ G. Need p ≤ .05 pooled, ≤ .10 IS, ≤ .10 HO. **And** the cousin (pts, same market, same q) has G > 0
  in both halves, **and** the neighbouring threshold (rel, other q) has G > 0 in both halves.
- **Family:** Bonferroni over the 6 primary cells: 6 × p_pooled ≤ .10.
- **PASS = stage 1 ∧ stage 2 ∧ family.** A pass is a forward-test candidate, not an adoption (reserve, trader).
- The reverse direction (phantom the SMALL-run trades / keep only large runs) is not a cell; if the flagged
  trades are better than the rest it is reported as a post-hoc sign only.

## Checks
- **Leak / prefix test (done, before outcomes):** for every base trade the feature recomputed on arrays truncated
  right after the setup candle equals the full-array value (0 mismatches in 1044 + 1053 + 1772 + 6450 trades);
  the vectorised all-bar arrays equal the per-trade computation and are unchanged on a truncated prefix.
- **Engine confirmation:** pre-named cell **Asia rel q67** (plus the best primary cell if different): a flag file
  of every (1m bar, side) in the market window with rel ≥ threshold, built from bars alone, run with
  `filter_action: phantom` + `ext_flags_file`. Must equal the re-score (same flagged count, net within 0.1R).
- Window 2020-01-01 → 2026-10-01; IS < 2023-06-01 ≤ HO by fill date; bars from 2026-10-02 never loaded.

## Honest prior
Low (~10 %). The London cell already requires the hour to have swept the previous hour's extreme (C2), which
forces part of the opposing run, so London's flagged set leans on the C2 mechanism; earlier wick and
"range-used" ideas on the 1m candle gave little; filters on S6 have 1 unconfirmed pass in ~800 cells.

## Wording
A failure reads "this definition did not pass on this base". Not tried by this test (named now): decision at the
bar before the fill; other quantiles; side-specific thresholds; a 4h / 15m candle; the HTF wick as a size tilt.
