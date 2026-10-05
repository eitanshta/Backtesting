# T37.F — Asia fractional runner (`tp_fraction`): results

Pre-registration: `prereg.md`, sha256 `0441d37fa99604a4edede85dcd46aea0ef70cef2d9144311e4469a5eb33e3f1b`
(`prereg_sha256.txt`, computed before the first run). Code: every run stamped **v0.47.0+06ff4b3** (no `-dirty`).
Window 2020-01-01 → 2026-10-01; every run printed last bar 2026-10-01 19:47 (reserve untouched).
`same_bar_tp: defer` unless the cell is prefixed `A_` (`allow`, the optimistic fill-bar bound; run through
`scripts/t27_c1_allow.py`, which only changes the keyword passed to `backtest_sim.run`). Net R includes the
bar_window friction; runner trades are charged stop/flatten slippage only on the runner share (`slip_frac`).

## Verdicts (pre-registered rule)

- **T37.F1 / ASIA (PRIMARY, f = 0.6667, runner to the swing stop or the 00:00 window close): DID NOT PASS (stage 1).**
  +55.0R (IS +44.5 / HO +10.5) vs S6 Asia +72.3R (+32.8 / +39.4): HO −28.9R, far outside the 3R tolerance;
  3/7 years not worse. The `allow` bound agrees (HO −36.4R). Cousin F1c (f = 0.5) has the same shape, worse
  (IS +20.9 / HO −36.4).
- **T37.F1L / LONDON (report row, f = 0.6667): DID NOT PASS.** +60.9R (+23.9 / +37.0) vs +51.4R (+25.9 / +25.5).
  The halves condition holds (−2.0 / +11.5) but only 3/7 years are not worse, and the tail guards fail: 2026 alone
  gives 174% of the gain (kill rule), top-5% trades +127R against a +9.5R gain, HO drawdown 21.0 vs 14.9.
- **T37.F1N / NEW YORK (report row): does not count.** −153.2R (−78.8 / −74.5) vs −261.0R. It loses less money
  because there are fewer trades and a fatter right tail, but it is not positive in either half.
- **T37.F2 / ASIA (numbered separately: f = 0.6667, runner held past 00:00 to 09:30 / 8h, the brainstorm's
  re-score definition): passed stage 1, DID NOT PASS the P2-X tail guards.** +84.7R (IS +47.7 / HO +37.0) vs
  +72.3R. Stage 1: HO −2.4 is inside the tolerance, 4/7 years, gross/t +0.119. Four tail guards fail:
  - concentration: the top-5% trades add +142.2R against a +12.4R gain;
  - HO drawdown 19.4 vs the 19.0 limit (1.25 × 15.2);
  - 2020 supplies 130% of the gain, and the gain without 2020 is −3.7R;
  - the HO slippage stress is 31.0 vs 33.0.

  Under `allow` the HO gain is −9.8R, outside the tolerance, so stage 1 also fails under the optimistic bound.
  The cousin F2c has the opposite HO sign (+2.9 vs −2.4). Stage 2 was not reached under the rule. The
  diagnostic paired-night null is p .34 pooled, .20 IS, .54 HO.
- **T37.F2c / ASIA (cousin, f = 0.5, held to 09:30): passed stage 1, DID NOT PASS P2-X.**
  - Result: +99.4R (+57.1 / +42.3).
  - Concentration: top-5% trades +218R against a +27.1R gain.
  - Drawdown: 16.6 / 28.7 vs 9.4 / 15.2, nearly double in both halves.
  - Under `allow` the HO gain turns negative (−7.2), so it is UNJUDGEABLE on bars in HO in any case.
  - Diagnostic null p: .27 / .17 / .47.

Plain language: keeping a third of the position past the 1R target does make extra money on the trades that
are taken (+18 to +31R in-sample on the same trades). But the open runner blocks the slot, so the night's later
setups are not taken (196 of 1,044 Asia trades). In the 2023-26 holdout those skipped trades were worth more
than the runner added. With the work order's 00:00 close the runner loses money in the holdout. Holding to
09:30 roughly breaks even in the holdout, and its extra money comes from a few big nights, mostly in 2020.

## Mechanics checks

- OFF reproduces S6: Asia 1044t, WR 54.6, +72.3R (32.8 / 39.4); London 1053t, WR 53.6, +51.4R (25.9 / 25.5).
- The option fires: F1_asia exit kinds are SL 361, TP+session_end 239, TP+SL 184, session_end 63, session_gap 1.
  TP+SL rows are exactly +0.333R; TP+session_end rows range from +0.45 to +4.66R.
- 20 trades were checked by hand against the 1m bars (`scripts/smoke.py`): 8 TP+session_end, 8 TP+SL, 2 SL,
  2 session_end. All 20 match (0 mismatches).
  - In every TP+ row the target was touched before the stop.
  - In TP+session_end rows the stop was never touched before the exit.
  - The flatten price is the open of the first bar outside the window. The first check assumed the close and
    showed 9 mismatches; the engine was right.
- Occupancy: every Asia ON trade is also an OFF trade (848 shared, 196 dropped, 0 new). The runner only blocks
  later setups the same night. F1 and F2 have identical trade lists, because the next window does not open until
  20:00.
- The walked-bar bound is pessimistic only: a bar that holds both stop and target books −1R on the whole
  position. The engine has no target-first switch (see needs_code).

## Where the gain comes from (paired per-trade files)

| cell | IS: runner effect on shared trades | IS: R of trades lost to occupancy | HO: runner effect | HO: R lost |
|---|---|---|---|---|
| F1_asia (00:00) | +18.4 (n 298) | −6.7 (59 trades worth +6.7) | **−14.9** (n 550) | −14.1 (137) |
| F1c_asia | +27.6 | −6.7 | −22.3 | −14.1 |
| F2_asia (09:30) | +21.6 | −6.7 | +11.7 | −14.1 |
| F2c_asia | +31.0 | −6.7 | +17.0 | −14.1 |
| F1L_london | −1.9 (n 418) | −0.1 (38) | +6.8 (n 549) | +4.7 (48 trades worth −4.7) |

The re-score (power pre-check in `prereg.md`) predicted the runner effect on shared trades well: F2 HO +11.7 in
the engine vs +27.8 in the re-score. What the re-score cannot see is the occupancy cost. That is the rule
"exits are judged in the engine" at work.

### Main table (net R with friction, `defer` unless prefixed A_ = `allow`)

| cell | market | n | WR | net | IS | HO | dd IS | dd HO | gain IS | gain HO | yrs not worse | stage 1 | P2-X | null p pooled / IS / HO (diagnostic) | cousin gain IS / HO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF_asia (S6) | ASIA | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 9.4 | 15.2 | | | | | | | |
| F1_asia | ASIA | 848 | 54.0 | +55.0 | +44.5 | +10.5 | 9.5 | 15.9 | +11.7 | -28.9 | 3/7 | fail | fail | 0.7714 / 0.1974 / 0.947 | 20.9 / -36.4 |
| F1c_asia | ASIA | 848 | 39.8 | +56.7 | +53.7 | +3.0 | 11.0 | 20.6 | +20.9 | -36.4 | 2/7 | fail | fail | 0.6869 / 0.1504 / 0.9434 | 11.7 / -29.0 |
| F2_asia | ASIA | 848 | 54.1 | +84.7 | +47.7 | +37.0 | 11.4 | 19.4 | +14.9 | -2.4 | 4/7 | PASS | fail | 0.3449 / 0.196 / 0.5435 | 24.3 / 2.9 |
| F2c_asia | ASIA | 848 | 26.9 | +99.4 | +57.1 | +42.3 | 16.6 | 28.7 | +24.3 | +2.9 | 5/7 | PASS | fail | 0.2659 / 0.1662 / 0.4701 | 14.9 / -2.5 |
| OFFday_asia | ASIA | 1044 | 54.2 | +70.5 | +35.0 | +35.5 | 9.6 | 17.7 | +2.2 | -3.9 | 4/7 | fail | fail | 0.6113 / 0.3197 / 0.786 | 2.2 / -4.0 |
| OFFday_asia (ref) | ASIA | 1044 | 54.2 | +70.5 | +35.0 | +35.5 | 9.6 | 17.7 | | | | | | | |
| F2vsDay_asia | ASIA | 848 | 54.1 | +84.7 | +47.7 | +37.0 | 11.4 | 19.4 | +12.7 | +1.5 | 4/7 | PASS | fail | 0.3193 / 0.2274 / 0.4777 | 22.1 / 6.8 |
| OFF_london (S6) | LONDON | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 | 14.9 | | | | | | | |
| F1L_london | LONDON | 967 | 54.1 | +60.9 | +23.9 | +37.0 | 24.8 | 21.0 | -2.0 | +11.5 | 3/7 | fail | fail | 0.3493 / 0.5429 / 0.2905 | -3.0 / 14.9 |
| F1cL_london | LONDON | 967 | 34.4 | +63.3 | +22.9 | +40.4 | 30.6 | 28.0 | -3.0 | +14.9 | 3/7 | fail | fail | 0.3641 / 0.5413 / 0.3067 | -2.1 / 11.5 |
| OFF_ny (noc2 ref) | NEWYORK | 6450 | 48.6 | -261.0 | -133.4 | -127.7 | 165.1 | 142.6 | | | | | | | |
| F1N_ny | NEWYORK | 4390 | 48.2 | -153.2 | -78.8 | -74.5 | 117.5 | 87.9 | +54.6 | +53.2 | 5/7 | fail | fail | 0.0832 / 0.1412 / 0.1772 | 54.6 / 53.2 |
| A_OFF_asia | ASIA | 1044 | 55.6 | +92.4 | +34.8 | +57.6 | 9.4 | 15.2 | | | | | | | |
| A_F1_asia | ASIA | 848 | 55.0 | +65.7 | +44.5 | +21.2 | 9.5 | 15.9 | +9.7 | -36.4 | 3/7 | fail | fail | 0.8746 / 0.2478 / 0.9778 | 18.9 / -46.5 |
| A_F1c_asia | ASIA | 848 | 40.4 | +64.8 | +53.7 | +11.1 | 11.0 | 19.6 | +18.9 | -46.5 | 2/7 | fail | fail | 0.8038 / 0.18 / 0.9792 | 9.7 / -36.4 |
| A_F2_asia | ASIA | 848 | 55.0 | +95.5 | +47.7 | +47.8 | 11.4 | 19.4 | +12.9 | -9.8 | 2/7 | fail | fail | 0.4669 / 0.239 / 0.6541 | 22.3 / -7.2 |
| A_F2c_asia | ASIA | 848 | 27.3 | +107.5 | +57.1 | +50.4 | 16.6 | 28.7 | +22.3 | -7.2 | 5/7 | fail | fail | 0.3627 / 0.188 / 0.5775 | 12.9 / -9.9 |

### Per year net R (ON, with OFF in the first row of each base)

| cell | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| OFF for F1_asia | +11.3 | +7.9 | +18.7 | -10.9 | +4.9 | +5.2 | +35.1 |
| F1_asia | +25.3 | +1.4 | +23.1 | -12.1 | -4.7 | +5.5 | +16.6 |
| F1c_asia | +33.2 | -0.7 | +26.5 | -12.7 | -7.6 | +2.4 | +15.7 |
| F2_asia | +27.4 | +4.2 | +19.3 | -10.4 | +2.6 | +2.9 | +38.6 |
| F2c_asia | +35.0 | +3.4 | +21.4 | -10.8 | +6.1 | -2.7 | +47.1 |
| OFFday_asia | +14.0 | +8.7 | +16.5 | -9.6 | -0.4 | +3.5 | +37.6 |
| OFF for F2vsDay_asia | +14.0 | +8.7 | +16.5 | -9.6 | -0.4 | +3.5 | +37.6 |
| F2vsDay_asia | +27.4 | +4.2 | +19.3 | -10.4 | +2.6 | +2.9 | +38.6 |
| OFF for F1L_london | -0.2 | +18.2 | +8.1 | +6.4 | +12.2 | +12.0 | -5.2 |
| F1L_london | +11.9 | +16.2 | -0.3 | +3.6 | +3.7 | +14.7 | +11.3 |
| F1cL_london | +17.6 | +15.1 | -4.6 | +3.2 | +1.8 | +15.4 | +14.8 |
| OFF for F1N_ny | -24.9 | +5.2 | -116.7 | -13.3 | -39.6 | -21.8 | -49.8 |
| F1N_ny | -8.3 | +3.1 | -83.9 | -23.6 | +3.4 | -15.4 | -28.6 |
| OFF for A_F1_asia | +11.3 | +7.9 | +20.7 | -10.9 | +4.9 | +7.2 | +51.2 |
| A_F1_asia | +25.3 | +1.4 | +23.1 | -12.1 | -4.7 | +6.9 | +26.0 |
| A_F1c_asia | +33.2 | -0.7 | +26.5 | -12.7 | -7.6 | +3.4 | +22.8 |
| A_F2_asia | +27.4 | +4.2 | +19.3 | -10.4 | +2.6 | +4.2 | +48.1 |
| A_F2c_asia | +35.0 | +3.4 | +21.4 | -10.8 | +6.1 | -1.7 | +54.1 |

### P2-X tail guards (all cells; gating only for stage-1 passes)

| cell | gain | tail_gain (top-5% ON − OFF) | conc. | dd IS ON/OFF | dd HO ON/OFF | dd ≤1.25× | max year share | ex-best-year | 2026 share | stress IS ON/OFF | stress HO ON/OFF | periods IS / 23H2 / 24 / 25 / 26 | max consec loss ON/OFF | worst 3 months ON |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1_asia | -17.3 | +85.4 | FAIL | 9.5/9.4 | 15.9/15.2 | ok | None | -31.3 (2020) | None | 39.3/29.0 | 2.4/33.0 | +11.7 / -1.2 / -9.6 / +0.3 / -18.5 | 8/8 | 2026-08 -6.7, 2020-04 -6.6, 2021-01 -4.7 |
| F1c_asia | -15.6 | +133.2 | FAIL | 11.0/9.4 | 20.6/15.2 | FAIL | None | -37.5 (2020) | None | 47.6/29.0 | -6.4/33.0 | +20.9 / -1.8 / -12.5 / -2.8 / -19.4 | 8/8 | 2026-08 -8.9, 2020-04 -6.9, 2026-06 -5.1 |
| F2_asia | +12.4 | +142.2 | FAIL | 11.4/9.4 | 19.4/15.2 | FAIL | 1.298 | -3.7 (2020) | 0.282 | 43.9/29.0 | 31.0/33.0 | +14.9 / -1.4 / -2.3 / -2.3 / +3.5 | 8/8 | 2026-02 -11.0, 2026-08 -10.7, 2025-11 -7.3 |
| F2c_asia | +27.1 | +218.2 | FAIL | 16.6/9.4 | 28.7/15.2 | FAIL | 0.875 | +3.4 (2020) | 0.443 | 52.5/29.0 | 35.2/33.0 | +24.3 / -2.4 / +1.2 / -7.9 / +12.0 | 8/8 | 2026-02 -14.7, 2026-08 -14.7, 2025-11 -8.6 |
| OFFday_asia | -1.8 | +0.0 | FAIL | 9.6/9.4 | 17.7/15.2 | ok | None | -4.5 (2020) | None | 32.4/29.0 | 30.8/33.0 | +2.2 / +0.4 / -5.3 / -1.7 / +2.5 | 8/8 | 2020-04 -7.3, 2025-11 -5.7, 2026-05 -5.6 |
| F2vsDay_asia | +14.2 | +142.2 | FAIL | 11.4/9.6 | 19.4/17.7 | ok | 0.944 | +0.8 (2020) | 0.07 | 43.9/32.4 | 31.0/30.8 | +12.7 / -1.8 / +3.0 / -0.6 / +1.0 | 8/8 | 2026-02 -11.0, 2026-08 -10.7, 2025-11 -7.3 |
| F1L_london | +9.5 | +127.4 | FAIL | 24.8/22.8 | 21.0/14.9 | FAIL | 1.737 | -7.0 (2026) | 1.737 | 17.8/21.6 | 30.2/20.9 | -2.0 / +0.9 / -8.5 / +2.7 / +16.5 | 10/10 | 2026-07 -9.5, 2026-08 -6.2, 2022-05 -6.2 |
| F1cL_london | +11.9 | +193.1 | FAIL | 30.6/22.8 | 28.0/14.9 | FAIL | 1.681 | -8.1 (2026) | 1.681 | 15.8/21.6 | 32.3/20.9 | -3.0 / +1.9 / -10.4 / +3.4 / +20.0 | 10/10 | 2026-07 -12.0, 2026-08 -7.1, 2022-05 -5.8 |
| F1N_ny | +107.8 | +580.8 | FAIL | 117.5/165.1 | 87.9/142.6 | ok | 0.399 | +64.8 (2024) | 0.197 | -103.1/-157.4 | -97.4/-150.6 | +54.6 / -17.4 / +43.0 / +6.4 / +21.2 | 10/12 | 2022-09 -22.9, 2022-03 -21.2, 2022-02 -20.6 |
| A_F1_asia | -26.7 | +85.4 | FAIL | 9.5/9.4 | 15.9/15.2 | ok | None | -40.7 (2020) | None | 39.3/31.0 | 13.3/51.3 | +9.7 / -1.2 / -9.6 / -0.3 / -25.2 | 8/8 | 2020-04 -6.6, 2026-08 -5.4, 2021-01 -4.7 |
| A_F1c_asia | -27.6 | +133.2 | FAIL | 11.0/9.4 | 19.6/15.2 | FAIL | None | -49.5 (2020) | None | 47.6/31.0 | 1.8/51.3 | +18.9 / -1.8 / -12.5 / -3.8 / -28.4 | 8/8 | 2026-08 -7.9, 2020-04 -6.9, 2026-06 -5.1 |
| A_F2_asia | +3.1 | +142.2 | FAIL | 11.4/9.4 | 19.4/15.2 | FAIL | 5.194 | -13.0 (2020) | -1.0 | 43.9/31.0 | 41.8/51.3 | +12.9 / -1.4 / -2.3 / -3.0 / -3.1 | 8/8 | 2026-08 -9.3, 2026-02 -8.3, 2025-11 -7.3 |
| A_F2c_asia | +15.1 | +218.2 | FAIL | 16.6/9.4 | 28.7/15.2 | FAIL | 1.57 | -8.6 (2020) | 0.192 | 52.5/31.0 | 43.4/51.3 | +22.3 / -2.4 / +1.2 / -8.9 / +2.9 | 8/8 | 2026-08 -13.7, 2026-02 -12.7, 2025-11 -8.6 |

Null: a paired-night stationary bootstrap (mean block 5 nights, 5,000 draws, seed 0) of ON − OFF net R per
night, centred; p = (k+1)/(D+1). Under the pre-registered rule it gates only cells that passed stage 1 and the
tail guards, and no cell did, so every p above is diagnostic. NY "stage 1 fail" means it is not net-positive in
both halves.

## Power pre-check (before any run; from `prereg.md`)

Every expected gain was below 2 SD in each half. The 00:00 version was predicted negative in HO
(−15.7 ± 16.4) and came in at −28.9. The test ran because the work order asked for it, with the ceiling set in
advance: a stage-1 pass without stage 2 is at most an "underpowered lead".

## Not tried / next

- **A runner that does not hold the slot.** The runner leg would ride as a separate position while new setups
  are still taken. This removes the occupancy cost that sank F1 and F2 (HO −14.1R). It needs engine support for
  a second concurrent position (multi-slot), which does not exist (needs_code).
- A target-first walked-bar ordering for the runner. Only the pessimistic bound exists, and tick data is lost.
- R6 as a conditional cousin (runner only when VXN/VIX is in its top tercile). It was withdrawn in the
  brainstorm (p .49 IS) and not run here.
- f = 1/3 or a runner capped at 2-3R, a trailing runner (`trail_after_r` with both trail modes), and London with
  the runner held to day end. None were registered, so each would be a new numbered test.
- Live note: f = 2/3 needs 3 contracts. MNQ makes the friction about 10× worse in R, so the backtest friction
  holds only for 3 NQ.

## Files (all in this directory)

- `prereg.md`, `prereg_sha256.txt`: the pre-registration and its hash.
- `jobs_stage1.txt`, `jobs_allow.txt`: the job files. `runs/stage1_log.txt` and `runs/allow_log.txt`: the run logs.
- `runs/<cell>.json`: t27_c1 output. `runs/<cell>.csv`: per-trade lists with `setup_dt` and `net_rr`.
- `pertrade_<cell>.csv`: paired per-trade file with fill_dt, side, market, half, net_off, net_on, in_off and
  in_on (matched on fill time, side and market). Use it for the family-wise bootstrap.
- `pernight_<cell>.csv`: paired per-night file with net_off, net_on and diff.
- `judge_<cell>.json`: all stage-1, P2-X and null numbers.
- `scripts/judge.py`, `scripts/smoke.py`, `scripts/t27_c1_allow.py`: the harness. No engine code was changed.
