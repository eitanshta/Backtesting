# T44 — phantom when the forming hourly candle has already run far against the trade: **DID NOT PASS** (0 of 6)

Pre-registration `PREREG.md` (commit 8091c50, written before any flagged outcome). Base lists re-run on
v0.47.0+8d45338 and reproduce S6 (Asia 1044t +72.3R, London 1053t +51.4R; NY c2 1772t −38.4R; NY no-c2 6450t
−261.0R). Window 2020-01-01 → 2026-10-01, no reserve bar loaded. Scripts: `features.py`, `thresholds.py`,
`screen.py` (→ `results.json`, `screen.log`), `confirm.py` + `compare_engine.py` (→ `engine_confirmation.json`).

**Feature.** At the setup candle's close: short = (hour high so far − hour open), long = (hour open − hour low so
far), over the ET clock hour containing the setup candle (the engine's 60-min C2 boundary), the setup candle
included. Primary = run / vol24 (mean 1m true range of the last 1440 bars); cousin = points. Phantom when ≥ the
market's IS tercile (q67) / quartile (q75) of its own trades. Both sides phantomed.

## Results (gain G = −net R of the flagged trades; p = trade-matched random-flag null, 2,000 draws)

Columns: flagged n ALL / IS / HO | flagged net R ALL / IS / HO | WR flagged vs kept | G ALL / IS / HO |
null p ALL / IS / HO | years with G ≥ −0.5 | phantom result IS / HO | stage 1.

| cell | flagged n | flagged net R | WR | G | p | yrs | result | s1 |
|---|---|---|---|---|---|---|---|---|
| **ASIA rel q67** (≥ 2.72) | 361 / 119 / 242 | +16.7 / +2.3 / +14.4 | 53.4 vs 55.2 | −16.7 / −2.3 / −14.4 | .286 / .157 / .502 | 4/7 | +30.5 / +25.0 | no |
| **ASIA rel q75** (≥ 3.61) | 258 / 90 / 168 | +18.8 / +3.0 / +15.8 | 54.8 vs 54.5 | −18.8 / −3.0 / −15.8 | .523 / .242 / .712 | 4/7 | +29.8 / +23.6 | no |
| ASIA pts q67 (≥ 23.75) | 429 / 120 / 309 | +33.4 / +11.6 / +21.8 | 55.0 vs 54.2 | −33.4 / −11.6 / −21.8 | .622 / .522 / .611 | 3/7 | +21.2 / +17.7 | no |
| ASIA pts q75 (≥ 30.75) | 335 / 91 / 244 | +10.6 / +3.9 / +6.7 | 52.7 vs 55.5 | −10.6 / −3.9 / −6.7 | .213 / .292 / .281 | 4/7 | +28.9 / +32.8 | no |
| **LONDON rel q67** (≥ 3.57) | 333 / 152 / 181 | +39.4 / +14.5 / +24.9 | 57.3 vs 51.9 | −39.4 / −14.5 / −24.9 | .942 / .737 / .932 | 0/7 | +11.4 / +0.6 | no |
| **LONDON rel q75** (≥ 3.95) | 265 / 114 / 151 | +37.6 / +18.2 / +19.4 | 58.6 vs 51.9 | −37.6 / −18.2 / −19.4 | .962 / .898 / .902 | 0/7 | +7.7 / +6.1 | no |
| LONDON pts q67 (≥ 27.83) | 415 / 152 / 263 | +13.6 / +0.6 / +12.9 | 52.6 vs 54.2 | −13.6 / −0.6 / −12.9 | .361 / .212 / .563 | 3/7 | +25.3 / +12.6 | no |
| LONDON pts q75 (≥ 31.81) | 338 / 114 / 224 | +15.4 / +2.2 / +13.2 | 53.2 vs 53.8 | −15.4 / −2.2 / −13.2 | .476 / .318 / .607 | 3/7 | +23.8 / +12.3 | no |
| **NEWYORK rel q67** (≥ 6.26) | 589 / 284 / 305 | −19.0 / −12.4 / −6.5 | 49.1 vs 50.0 | +19.0 / +12.4 / +6.5 | .362 / .362 / .432 | 4/7 | −12.2 / −7.3 | no |
| **NEWYORK rel q75** (≥ 7.25) | 447 / 214 / 233 | −22.9 / −3.3 / −19.6 | 48.1 vs 50.3 | +22.9 / +3.3 / +19.6 | .229 / .597 / .107 | 4/7 | −21.2 / +5.8 | no |
| NEWYORK pts q67 (≥ 44.0) | 647 / 286 / 361 | −5.9 / −13.5 / +7.6 | 50.2 vs 49.4 | +5.9 / +13.5 / −7.6 | .658 / .355 / .810 | 4/7 | −11.1 / −21.4 | no |
| NEWYORK pts q75 (≥ 51.75) | 506 / 216 / 290 | −20.4 / −17.8 / −2.5 | 48.7 vs 50.1 | +20.4 / +17.8 / +2.5 | .298 / .183 / .545 | 4/7 | −6.8 / −11.3 | no |
| NY no-c2 rel q67 (report) | 2032 / 1033 / 999 | −134.6 / −56.6 / −78.0 | 47.3 vs 49.3 | +134.6 / +56.6 / +78.0 | .083 / .316 / .064 | 6/7 | −76.8 / −49.7 | no |
| NY no-c2 rel q75 (report) | 1547 / 775 / 772 | −132.6 / −61.2 / −71.3 | 46.3 vs 49.4 | +132.6 / +61.2 / +71.3 | .021 / .120 / .049 | 6/7 | −72.1 / −56.3 | no |
| NY no-c2 pts q67 (report) | 2240 / 1035 / 1205 | −179.7 / −88.5 / −91.2 | 46.5 vs 49.8 | +179.7 / +88.5 / +91.2 | .006 / .043 / .055 | 6/7 | −44.9 / −36.4 | no |
| NY no-c2 pts q75 (report) | 1724 / 777 / 947 | −134.3 / −68.8 / −65.4 | 46.7 vs 49.4 | +134.3 / +68.8 / +65.4 | .032 / .069 / .126 | 7/7 | −64.5 / −62.2 | no |

Per-year G, long/short split per half and the post-hoc reverse-sign p are in `results.json`.

## Verdicts (pre-registered rule)
- **T44 / ASIA: DID NOT PASS** — rel q67 and q75 lose in both halves (−2.3/−14.4, −3.0/−15.8). The flagged
  Asia longs are good trades (q67: IS +5.5 / HO +22.2, WR 56-60 %); the flagged Asia shorts are weak
  (IS −3.3 / HO −7.7, WR 47 %) — a side split that was not a pre-registered cell (post-hoc).
- **T44 / LONDON: DID NOT PASS** — and in the **reverse** direction: trades whose forming hour has already run
  far against them win 57-59 % vs 52 % for the rest, every year 2020-2026 (G < 0 in 7/7 years for both rel
  cells), both sides. Post-hoc reverse-sign p (flagged better than random): q67 .059 ALL / .26 IS / .07 HO;
  q75 .039 / .10 / .10. Likely tied to S6's London C2 filter (the hour must already have swept the previous
  hour's extreme, and a deeper sweep = a larger opposing run). Post-hoc; not a rule.
- **T44 / NEW YORK (c2): DID NOT PASS** — the hypothesis sign holds (G > 0 in both halves for rel q67, rel q75,
  pts q75) but no cell beats the null (best p .229) and NY stays net-negative in IS (−12.2 / −21.2), failing the
  NY rule. NY no-c2 (report only): the large-run trades lose clearly (G +130-180R, null p down to .006, 6-7/7
  years) but NY no-c2 stays far below zero after the phantom (−36 to −77R per half).
- Family (Bonferroni × 6) not reached by any cell. **0 of 6 verdict cells pass; 0 stage-1 passes.**

Plain language: on S6 the hourly candle's "used range" at the setup does not separate bad trades from good ones in
the two traded markets; in London the trades taken after a large opposing run are actually the better ones.

## Checks
- **Leak / prefix test:** feature recomputed on bars truncated right after the setup candle equals the full-array
  value for all 10,319 base trades (0 mismatches); vectorised all-bar arrays equal the per-trade values and are
  unchanged on a truncated prefix (`thresholds.json` → `leak_test`).
- **Engine confirmation** (`filter_action: phantom` + `ext_flags_file` built from bars alone, every 1m bar × side
  over the threshold): Asia rel q67 (pre-named) 361 phantoms +16.69R = screen 361 / +16.69R; NY rel q75 (best
  verdict-cell G) 447 / −22.95 = screen; London rel q67 333 / +39.37 = screen. Kept trades + phantoms = the base
  sequence exactly in all three. Engine stamp `v0.47.0+8091c50-dirty`: the dirt is `screen.py` (a
  bool-serialisation fix for the NY stage-1 flag, outputs otherwise identical), engine code untouched.
  Flag CSVs (2-5 MB) not committed; `confirm.py` regenerates them.

## Not tried (next)
Decision at the bar before the fill (the hour may have moved on); side-specific thresholds (Asia shorts flagged
look weak: post-hoc); London keep-only-large-run as a PRE-REGISTERED re-test on a fresh sample (forward/reserve);
4h / 15m forming candle; the hourly run as a size tilt; the NY no-c2 effect as an input to any future NY rule set.
