# T37.C_tilts — results (2026-10-05)

Ideas 3 and 4 from the 2026-10-05 brainstorm, tested as exact size re-scores of the S6 OFF trade lists.
Pre-registration: `prereg.md`, sha256 `6e01d563fe6bffa7fb5d0d3b235f53d5db6b8118bbd325f640d56f9e93713805`.
The hash was computed before the first run and still matches the file.
Code: `v0.47.0+06ff4b3`, no `-dirty`. Window 2020-01-01 to 2026-10-01; last bar loaded 2026-10-01 19:47.
No bar or external value dated 2026-10-02 or later was used; the 2026-10-02 row of the DIX/GEX file is dropped.
IS is before 2023-06-01 and HO is from that date on.
Re-scores do not change which trades are taken, so they do not need the engine. The only engine runs are
the three OFF cells.

Files:
- `runs/OFF_{asia,london,ny}.{json,csv,log}`: the base runs.
- `scripts/features.py`: the causal features.
- `scripts/smoke.py`: the mechanics checks.
- `scripts/tilts.py`: the re-score and both nulls.
- `out/results.json`: every number below.
- `out/tilts_stdout.txt`: the summary lines.
- `pertrade/<cell>.csv`: one file per cell. Columns: fill_dt, exit_dt, setup_dt, side, market, r, rr, outcome, IS,
  year, size_raw, size_norm, net_off, net_on_raw, net_on_norm, flag. These are for the family-wise bootstrap.

## 0. Mechanics

- **OFF reproduces S6.** Asia 1044 trades, WR 54.6, +72.3R (IS +32.8 / HO +39.4). London 1053 trades, WR 53.6,
  +51.4R (+25.9 / +25.5). NY (t31_ny_c2) 1772 trades, WR 49.7, −38.4R (−24.6 / −13.8). Asia and London match the
  T37 identity runs exactly.
- **GEX at lag 2.** 177 Asia longs are flagged, the same count as the brainstorm's lag-2 table. For all 1044 Asia
  trades, the GEX value used was published (about 05:30 ET on the next business day) before the night started.
  In 0 of 1044 cases was a fresher value already public, so the lag-2 rule is the freshest value that is safe
  to use live. I recomputed the trailing percentile independently for 5 trades and it matched.
- **PWL (setup swept the prior-week low).** I printed 20 flagged trades (`scripts/smoke.py`) and checked 5 against
  the raw `NQ_1m_oos.csv`. In each one the prior-week low was the minimum of Sunday 18:00 to Friday close, and the
  setup-candle low was below it. This includes the 2026-06-19 early close.
- **r20 (NQ 20-day drift).** Checked by hand on 5 London trades: it uses the 15:59 close before the night. London
  has 528 trades with the drift, 524 against it and 1 neutral.
- **ES 20-day bottom tercile.** It uses a causal trailing percentile with min_periods 60, so it is missing for the
  first sessions of 2020 (67 Asia trades, which keep size 1.0). I found no roll jumps in the ES daily series; the
  largest residuals against NQ are March 2020 and 2020-11-09.
- **BOCPD.** P(run ≥ 3) has a median of 0.87, and the tilt is inactive on 50 London trades. When it is active, its
  sign agrees with r20 on 79.7% of London trades.

## 1. Base (three markets)

| market | n | WR | net | IS | HO | dd IS | dd HO | long | short |
|---|---|---|---|---|---|---|---|---|---|
| Asia | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 9.4 | 15.2 | +63.5 | +8.7 |
| London | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 | 14.9 | +28.0 | +23.4 |
| New York (t31_ny_c2) | 1772 | 49.7 | −38.4 | −24.6 | −13.8 | 50.7 | 39.1 | −14.9 | −23.5 |

Win rate does not change with sizing; it is the base outcome in every cell.

## 2. Stage 1: normalised R is the decision metric; raw R is reported alongside it

Normalised means the sizes are divided by their mean over the tilted pool: Asia longs for C3x, and all trades of
the tilted market for C4x. Raw means the sizes stated in the prereg, with every other trade at 1.0. "Gain" is
normalised ON minus OFF.

| cell | role | mkt | flagged / pool | raw IS | raw HO | norm IS | norm HO | gain IS | gain HO | yrs not worse | gross/t | dd IS (norm) | dd HO (norm) | stage 1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **C3P** | primary | Asia | 217/520 | +45.7 | +50.0 | +38.6 | +42.0 | **+5.79** | **+2.58** | 7/7 | +0.093 | 9.1 | 15.1 | **PASS** |
| **C3C** | cousin | Asia | 282/520 | +42.7 | +56.3 | +34.6 | +45.1 | +1.79 | +5.67 | 5/7 | +0.093 | 10.0 | 15.1 | pass |
| C3G (GEX only) | report | Asia | 177/520 | +46.3 | +45.8 | +40.3 | +39.7 | +7.47 | +0.28 | 6/7 | | 9.3 | 14.7 | (pass) |
| C3W (PWL only) | report | Asia | 115/520 | +37.7 | +48.4 | +34.5 | +44.0 | +1.64 | +4.52 | 7/7 | | 9.9 | 15.2 | (pass) |
| C3E (ES-20d only) | report | Asia | 253/520 | +39.9 | +55.0 | +33.0 | +45.0 | +0.18 | +5.58 | 5/7 | | 10.3 | 15.1 | (pass) |
| C3P on London | report | London | 220/534 | +29.3 | +29.7 | +26.9 | +26.0 | +0.99 | +0.48 | 6/7 | | 24.5 | 14.5 | – |
| C3P on NY | report | NY | 310/909 | −26.1 | −21.2 | −24.0 | −19.9 | +0.60 | −6.02 | 3/7 | | 51.4 | 41.0 | – |
| C3C on London | report | London | 301/534 | +28.3 | +30.4 | +25.4 | +25.5 | −0.48 | +0.01 | 5/7 | | | | – |
| C3C on NY | report | NY | 435/909 | −35.9 | −26.1 | −31.2 | −23.3 | −6.62 | −9.50 | 1/7 | | | | – |
| C3P + R1 (2x2) | report | Asia | 217 L up, 176 S at 0 | +46.8 | +60.8 | | | (+14.0) | (+21.4) | 6/7 | +0.116 | 9.0 | 12.0 | – (raw) |
| **C4P** | primary | London | 1052/1053 | +32.0 | +45.6 | +32.0 | +45.5 | **+6.06** | **+20.00** | 6/7 | +0.089 | 19.6 | 22.2 | **PASS** |
| **C4C** | cousin | London | 1003/1053 | +24.2 | +32.8 | +24.5 | +33.2 | **−1.47** | +7.69 | 5/7 | +0.071 | 17.3 | 13.1 | pass |
| C4P on Asia | report | Asia | 1044 | +28.6 | +35.4 | +27.7 | +34.3 | −5.08 | −5.13 | 2/7 | | 13.9 | 16.8 | – |
| C4P on NY | report | NY | 1772 | −6.3 | +19.7 | −6.1 | +19.3 | +18.44 | +33.14 | 6/7 | +0.021 | 44.0 | 24.3 | – (NY rule: IS still < 0) |
| C4C on Asia | report | Asia | 997/1044 | +23.0 | +22.2 | +22.3 | +21.6 | −10.49 | −17.89 | 0/7 | | | | – |
| C4C on NY | report | NY | 1701/1772 | −0.6 | −0.6 | −0.6 | −0.6 | +23.97 | +13.20 | 7/7 | | 44.5 | 34.1 | – |

For C3P + R1 the gain is raw, against base, at the normalised C3P long sizes. Its R1 part is the separately
measured phantom identity (−27.0R on 176 Asia shorts). It is reported as the brainstorm's 2x2 and is not a
judged cell.

### Per year (normalised R; base / ON)

| cell | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| C3P Asia | 11.3 / 13.8 | 7.9 / 9.8 | 18.7 / 19.4 | −10.9 / −10.2 | 4.9 / 6.1 | 5.2 / 5.8 | 35.1 / 35.8 |
| C3C Asia | 11.3 / 10.4 | 7.9 / 9.0 | 18.7 / 19.6 | −10.9 / −10.1 | 4.9 / 4.9 | 5.2 / 6.8 | 35.1 / 39.1 |
| C4P London | −0.2 / 5.7 | 18.2 / 16.0 | 8.1 / 10.5 | 6.4 / 9.6 | 12.2 / 18.6 | 12.0 / 21.7 | −5.2 / −4.7 |
| C4C London | −0.2 / 1.6 | 18.2 / 13.6 | 8.1 / 10.5 | 6.4 / 6.6 | 12.2 / 9.7 | 12.0 / 18.7 | −5.2 / −3.2 |
| C4P NY (report) | 10.3 / 20.0 | −1.8 / −7.8 | −26.4 / −17.2 | 0.8 / 4.7 | 3.8 / 15.9 | −8.7 / −3.5 | −16.4 / 1.1 |

### Gains by period (normalised, IS | 2023-H2 | 2024 | 2025 | 2026) and concentration

| cell | IS | 23H2 | 2024 | 2025 | 2026 | share of gain from 2025-26 | top-5% trades' share of gain |
|---|---|---|---|---|---|---|---|
| C3P | +5.8 | −0.0 | +1.2 | +0.7 | +0.7 | 17% | 149% |
| C3C | +1.8 | 0.0 | −0.0 | +1.6 | +4.1 | 76% | 153% |
| C4P | +6.1 | +3.3 | +6.4 | +9.8 | +0.5 | 39% | 105% |
| C4C | −1.5 | +1.4 | −2.5 | +6.8 | +2.0 | 141% | 440% |
| C4P NY | +18.4 | −1.7 | +12.0 | +5.3 | +17.5 | 44% | 91% |

R/trade by size class:
- C3P, flagged Asia longs: IS +0.273 (n 94), HO +0.171 (n 123). Unflagged longs: IS +0.027, HO +0.033.
- C4P, London: with the drift, IS +0.087 (n 214), HO +0.105 (n 314). Against it, IS +0.026 (n 241), HO −0.026 (n 283).

## 3. Stage 2: run for the stage-1 passes C3P and C4P (the other rows are for information)

Each null has 3,000 draws, permuted within each half. Each p is shown as pooled / IS / HO. A pass needs
p ≤ .05 pooled and ≤ .10 in each half on BOTH nulls, and the cousin's gain must be > 0 in both halves.

| cell | weekly-block p | circular-shift p | null sd pooled / IS / HO | cousin same sign both halves | stage 2 |
|---|---|---|---|---|---|
| **C3P** | 0.043 / 0.042 / **0.190** | 0.021 / 0.030 / **0.127** | 4.60 / 2.61 / 3.78 | yes (C3C +1.8 / +5.7) | **DID NOT PASS** (HO) |
| C3C (cousin) | 0.058 / 0.283 / 0.074 | 0.032 / 0.259 / 0.040 | 4.53 / 2.40 / 3.93 | – | – |
| C3G | 0.047 / 0.013 / 0.355 | 0.032 / 0.031 / 0.357 | | | info |
| C3W | 0.073 / 0.405 / 0.056 | 0.058 / 0.352 / 0.042 | | | info |
| C3E | 0.113 / 0.459 / 0.086 | 0.080 / 0.515 / 0.042 | | | info |
| **C4P** | 0.041 / **0.257** / 0.040 | 0.046 / **0.255** / 0.058 | 15.20 / 10.10 / 11.43 | **no** (C4C IS −1.5) | **DID NOT PASS** (IS, cousin) |
| C4C (cousin) | 0.304 / 0.567 / 0.224 | 0.350 / 0.562 / 0.259 | | – | – |
| C4P on NY (report) | 0.010 / 0.104 / 0.014 | 0.007 / 0.093 / 0.007 | 20.35 / 14.20 / 14.42 | C4C on NY +24.0 / +13.2 | not judged (post-hoc NY row) |
| C4C on NY (report) | 0.036 / 0.050 / 0.162 | 0.035 / 0.049 / 0.165 | | | info |
| C3P on London | 0.353 / 0.413 / 0.378 | 0.371 / 0.368 / 0.374 | | | info |
| C4P on Asia | 0.730 / 0.752 / 0.613 | 0.744 / 0.730 / 0.645 | | | info |

**Power, as checked before the runs:** null sd for C3P is 4.6R pooled and 3.8R in HO. The expected HO gain was
about +0.4R, so the test had no power to detect an HO effect. The observed HO gain was +2.6R, which is 0.7 sd.
For C4P the null sd is 15.2R pooled and 10.1R in IS. The observed IS gain was +6.1R, which is 0.6 sd. Both
results are in line with the pre-check that the tests were underpowered.

## 4. Verdicts (mandatory wording)

- **T37.C3P / ASIA: DID NOT PASS.** Definition: Asia longs sized 1.5x when the GEX trailing-252d percentile at
  the live-safe lag 2 is below 0.20, OR the setup swept the prior-week low. Base S6 (t31_asia), window
  2020-01 to 2026-10-01.
  - Stage 1 passed: normalised gain IS +5.8 / HO +2.6, 7/7 years.
  - Stage 2 failed in the holdout: block p HO 0.190, circular-shift p HO 0.127. Pooled p was 0.043 / 0.021.
  - The ES-20d cousin agreed in sign in both halves, and the PWL leg carries the HO part.
  - The GEX leg on its own is IS-only (HO +0.3), as the brainstorm predicted at the live-safe lag.
  - Not tried: a GEX threshold other than 0.20, a tilt other than 1.5, NDX-specific gamma (paid), and the
    composite on the London or NY long side as primaries.
  - Next: forward shadow log of the C3P sizes (already on the brainstorm's logging list), and a re-check once the
    reserve has about 100 flagged Asia longs.
  - In plain words: Asia longs after a sell-off did earn more per trade in both halves, but in 2023-2026 the
    extra was too small to tell apart from luck.
- **T37.C4P / LONDON: DID NOT PASS.** Definition: London trades sized 1.5x with and 0.5x against the sign of the
  NQ 20-day return at the prior close. Base S6 (t31_london), same window.
  - Stage 1 passed: gain IS +6.1 / HO +20.0, 6/7 years, raw R +32.0 / +45.6 against +25.9 / +25.5.
  - Stage 2 failed in-sample: block p IS 0.257, circular p IS 0.255. Pooled p was 0.041 / 0.046 and HO p was
    0.040 / 0.058.
  - The BOCPD cousin was negative in IS (−1.5).
  - The gain is spread across periods (+6.1 | +3.3 | +6.4 | +9.8 | +0.5; 39% from 2025-26), so it is not a 2025-26
    artefact. It is underpowered (IS gain 0.6 null sd).
  - Not tried: other drift windows (10d / 40d), a tilt of 1.25, and an equal-weight with/against split by side.
  - Next: forward shadow log (already listed), and an out-of-sample look on another instrument (ES London).
  - In plain words: London trades with the 20-day trend did better than those against it in both halves, but
    the in-sample gap is too small to be sure, and the alternative trend detector did not agree in-sample.

## 5. Positives (honest strength)

- C3P is positive in 7/7 years and both halves. Flagged Asia longs earn +0.27 / +0.17 R/trade against
  +0.03 / +0.03 for the rest. The pooled nulls pass at .05. The cousin agrees, and C3W and C3E (the PWL-only and
  ES-only legs) are each positive in HO.
- Raw R (the 1.5x tilt plus R1 shorts at size 0, the 2x2 report row) gives Asia +107.6R against +72.3R, and HO
  drawdown falls from 15.2 to 12.0. This is a report row, not judged.
- C4P has HO p 0.040 (block) on London and is positive in 6/7 years and in every period of the split.
- **Not pre-registered as a primary: the 20-day drift tilt on NEW YORK** (report row C4P_ny).
  - Normalised gain is IS +18.4 / HO +33.1, block p 0.010 pooled / 0.104 IS / 0.014 HO, circular p 0.007 /
    0.093 / 0.007.
  - The BOCPD cousin on NY agrees (+24.0 / +13.2).
  - NY stays net-negative in IS (−6.1), so under the NY rule it does not count.
  - The drift tilt helps the daytime sessions (London, NY) and hurts Asia in both halves (C4P_asia −5.1 / −5.1),
    which is the sign flip the brainstorm recorded. This is a candidate for a new pre-registered test:
    "with-drift tilt, London + NY", or a with-drift side filter for NY. It must be counted against the family,
    since it was found here post hoc.
