# T32 — Sweep 3: volatility-relative thresholds, K1 on 5m, C2 on 15m/30m, key-level setups, hourly SMT (2026-10-03)

Executor: autonomous subagent (no Fable manager available in this run — the pre-registration below
stands in for the work orders and every verdict is mechanical against it). Linked from
`research/IDEAS.md`. Window 2020-01-01 → 2026-10-01 (RULE 4), 1m bars, `same_bar_tp: defer`,
IS < 2023-06-01 ≤ HO; three markets always (RULE 3). **Fresh reserve: no bar from 2026-10-02 on is
loaded** (`t27_c1.py` asserts it). Code **v0.43.0** (options default OFF, anchor green, 213 tests).

## Base B2 and the per-market cells (OFF arms)

| cell | config | trades / net R (T31, v0.42) |
|---|---|---|
| ASIA | `config/t31_asia.yaml` | 1,044t +72.3 |
| LONDON | `config/t31_london.yaml` | 1,053t +51.4 |
| NY (filters) | `config/t31_ny_c2.yaml` (S6 rules + 1h C2, the better NY reference) | 1,772t −38.4 |
| NY (K1) | `config/t31_ny_noc2.yaml` (as T31.K1 was run) | 6,450t −261.0 |

The OFF arms are re-run on v0.43.0 before any ON arm (identity check: must reproduce T31 exactly).

## Pass rules (unchanged from T31 / the skill — pre-registered)

- **P2 stage 1** (per market, ON vs OFF): ① net ≥ OFF in IS and HO (±3R), strictly better in one;
  ② ≥ 4/7 years not worse (±0.5R tolerance per year); ③ gross R/t of ON > 0. **New York** counts
  only if ON is net-positive in both halves (NY has no accepted rule).
- **P2 stage 2** (stage-1 passes only): 25-seed in-engine `skip_prob` null on the OFF cell at
  q = 1 − installed_ON / installed_OFF; if the null's mean trade count differs from ON's by > 10%, a
  trade-matched q is decisive (both reported). Pass: p ≤ .05 pooled AND ≤ .10 in each half,
  p = (k+1)/(n+1), k = seeds with net ≥ ON. When ON installs MORE setups than OFF (a loosened rule)
  no thinning null exists; stage 2 is then the cousin + per-year signs only, and the verdict says so.
  Cousin must agree in sign (ON − OFF) in both halves.
- **P2-X** (exit changes — V2 and the no-target K1 variant): P2 ①② + concentration (top 5% of trades
  by R supply ≤ 50% of the gain over OFF; ≥ OFF without the best year) + drawdown (IS and HO ≤ 2× OFF)
  + cousins monotone/plateau + judged on engine numbers.
- **Verdict wording:** PASS / DID NOT PASS / UNJUDGEABLE for *this definition, on this base, in this
  market, over this window*. Never "dead / closed".
- **Multiple testing.** 9 tests × 3 markets = 27 primary cells (+ cousins + probes). ~1-2 false
  stage-1 passes are expected by chance; that is what stage 2 is for.

## Volatility measure (shared by V1-V3)

`vol24` = the engine's existing 24-hour volatility: mean 1m true range over the last 1,440 bars
(`PaperSimEngine.vol24()`, also in paper_sim / hybrid; 0 until 200 bars). Causal: updated on the
completed bar before the state machine reads it. **Calibration (IS bars only, before any ON run):**
median vol24 over all IS hours = **5.71 pt**; median R / vol24 of B2's IS trades = 1.78 (Asia),
2.15 (London). Per-year median vol24: 2020 5.3, 2021 4.6, 2022 7.7, 2023 4.9, 2024 6.0, 2025 7.8, 2026 11.1.

## The tests

### T32.V1a — volatility-relative stop floor, REPLACING the 12-point floor
- Hypothesis: the 12pt floor is a fixed-point filter; a floor that scales with volatility keeps the
  "stop must be wide relative to noise" idea constant across 2020 (NQ ~9k) and 2026 (~25k).
- Rule change: `min_r_pts: 0`, `min_r_vol_mult: 2.1` → reject the arm when R < 2.1 × vol24
  (2.1 × 5.71 ≈ 12.0 at the IS median — the 12pt floor's equivalent). Applied where the 12pt floor is
  (the arm, provisional swing stop). One parameter, value fixed: **k = 2.1**.
- Cousin: k = 2.5. Stage: engine. Markets: all three.
- Honest prior: LOW. The floor was introduced as a *friction* lever (friction is fixed dollars per
  trade, so a fixed-point floor is the matched design); in 2025-26 vol24 is 8-11 so the floor rises
  to 17-23pt and removes most of the trades that carry B2's recent profit.

### T32.V1b — volatility-relative floor STACKED on the 12-point floor
- Rule: `min_r_pts: 12` + `min_r_vol_mult: 2.1` → floor = max(12, 2.1 × vol24). Keeps the friction
  floor, adds a noise floor in high-vol regimes. **k = 2.1**; cousin k = 2.5. All three markets.
- Prior: low-moderate (it only removes trades; a stricter floor in high vol).

### T32.V2 — volatility-relative take-profit (exit change)
- Rule: `tp_vol_mult: 2.0` → TP distance = 2.0 × vol24 points (tick-rounded), measured at the arm
  and re-set at the fill (the swing_entry final stop), instead of 1R. Stop unchanged. At B2's median
  IS trade this is ≈ 1R; in quiet tape relative to the stop it is < 1R, in active tape > 1R.
  **k = 2.0** (median R/vol24 of IS trades, pooled ≈ 2.0).
- Cousins: k = 1.5 and k = 2.5 (P2-X monotone check). Judged on engine numbers. All three markets.
- Prior: low (1R has survived every exit test on this base).

### T32.V3 — volatility-relative setup wick (the N2c idea in vol units)
- Rule: `setup_wick_max_vol_mult: 0.53` → setup only if its own-side rejection wick ≤ 0.53 × vol24
  (0.53 × 5.71 ≈ 3.0pt = N2c's value at the IS median). **k = 0.53**. Cousin k = 0.61 (≈ 3.5pt, N2c's cousin).
- Main market London (where N2c lives); Asia and NY reported (N2c hurt Asia).
- Prior: moderate in London (the wick idea passed stage 2 there in points); question is whether the
  scale-free wording holds in 2025-26 when vol24 doubles.

### T32.K1m5 — K1 (IC-CISD) on 5-minute structure, target 1R
- Rule: `strategy_mode: iccisd`, `htf_c2_tf_min: 60`, `htf_c2_filter: false`, `stop_mode: protected_swing`,
  `swing_stop_ticks: 12` (= T31.K1) + **`iccisd_ltf_min: 5`**: HTF = the previous completed 1h candle is a
  reversal closure in the trade direction; the SETUP is a completed clock-aligned 5m candle that sweeps
  the previous 5m candle (`reject_high`) and closes inside a 5m fair-value gap (`close_in`, either side),
  in the T-spot (short: 5m close above the forming hour's open); CISD = lowest low (short) of the up-close
  5m run into it (its own low when no run); trigger = a 1m close through the CISD; entry = resting limit
  at the CISD (1m retest); stop = protected swing on 5m (run high incl. the setup candle) + 3pt; floor 12; 1R.
  A setup is installed on the 1m bar that completes the 5m candle; no 1m setups in this mode.
- OFF arm: the B2 cell of the market (K1 replaces the setup). Reference: T31.K1 (1m): A −7.2 / L −32.4 / NY −18.6.
- Cousin: `iccisd_ltf_min: 15` (15m structure). Markets: all three (NY on the no-C2 cell, as K1).
- Prior: low for A/L (they must beat B2); NY just needs to be positive in both halves.

### T32.K1m5X — K1 on 5m with NO target (the NY lead)
- Same as K1m5 + `tp_r_mult: 0` (exit at the stop, the window flatten or the 480-bar cap).
- P2-X for A/L vs B2 cells; NY: net > 0 in IS and HO, ≥ 4/7 years ≥ 0, top 5% ≤ 50% of the net,
  max DD ≤ 2× T31's K1-NY-X1 (103R). Reference T31 K1-1m-NY no-target: +69.2 (IS +50.9 / HO +18.3), dd 103.
- Cousin: `iccisd_ltf_min: 15` + no target.

### T32.C15 / T32.C30 — the C2 filter on the 15-minute / 30-minute candle
- Rule: `htf_c2_tf_min: 15` (C15) or `30` (C30) with the C2 filter ON in the market's window, replacing the
  1h candle. London OFF = B2 London (C2 on 1h). Asia OFF = B2 Asia (no C2) → ON = C2 on 15m/30m in the
  Asia window. NY OFF = the NY C2-1h cell → ON = C2 on 15m/30m.
- One parameter each (the candle size), fixed. Cousins: C15 ↔ C30 (neighbouring candle size).
- **Phase probes (descriptive, like T31.K7, not tests):** London C30 with `htf_c2_anchor_min` 15;
  London C15 with anchor 5 and 10.
- Prior: low — T31.K7 found the edge specific to the clock-hour candle.

### T32.A3 — setup re-anchored on a key level (session / previous-day levels)
- Rule: `sweep_ref: session_level` replaces "the previous 1m candle's extreme" as the swept reference.
  A SHORT setup = for some level L in the pool: prev.high < L, setup.open < L, setup.high > L, setup.close < L
  (long mirrors); both sides → the larger raid wins. Pool (all fixed before the setup candle): previous
  trading day's high/low (18:00→17:00 ET) and the high/low of the last COMPLETED Asia (20:00-00:00),
  London (02:00-09:30) and New York (09:30-16:00) sessions. Everything else as B2 (FVG close_in gate,
  line = setup low/high, trigger, retest entry, swing stop, floor 12, 1R; London keeps its 1h C2).
- No free parameter. Cousin: `sweep_ref: session_only` (same pool without the previous-day levels).
- Markets: all three (NY on the C2 cell). Prior: low-moderate; trade count will fall ~10×.

### T32.SMT — SMT divergence on the hourly candle (ES)
- Data: `data/ES_1m_2020_2026-10.csv` (local, used by T31.N3).
- Rule: `smt_htf_filter: true` → a short setup qualifies only if NQ's forming 1h candle (to the setup bar)
  has traded above the previous 1h candle's high AND ES's forming 1h candle has NOT traded above ES's
  previous 1h high (long mirrors with lows). Missing ES data → pass. Backtest only (live engines refuse).
- No free parameter (the candle = 1h). Cousin: `smt_htf_tf_min: 30` (the same divergence on 30m candles).
- Markets: all three (London cell = C2 + SMT; Asia cell; NY C2 cell).
- Prior: low (1m SMT, T31.N3, removed 60% of London's trades and profit).

### Skipped (pre-declared)
Trailing stop (needs tick data — lost). 4h → 15m → 3m K1 variant (not built). Long-only variants (not in scope).

## Run order and why
V1a, V1b, V2, V3 (priority 1, cheap, one engine option each) → K1m5, K1m5X (priority 2) → C15, C30 + probes
(priority 3, config only) → A3 (priority 4) → SMT (priority 5). Stage 2 only for stage-1 passes.

---

# Results (code v0.43.0+af535fd, all stamps clean, reserve assertion printed in every run)

**Identity check:** the four OFF cells on v0.43.0 reproduce T31 exactly (ASIA 1,044t +72.3 · LONDON 1,053t
+51.4 · NY-C2 1,772t −38.4 · NY-noC2 6,450t −261.0). 64 stage-1 cells + 1 reference (N2c) + 59 null/probe runs.

## Verdicts

| test | market | ON net (IS / HO) vs OFF | verdict | plain words |
|---|---|---|---|---|
| V1a vol floor 2.1×vol24 replacing 12pt | A / L / NY | +2.6 (+6.3/−3.7) vs +72.3 · −18.8 (−9.3/−9.5) vs +51.4 · −38.1 vs −38.4 | DID NOT PASS (all) | A floor that follows volatility removes 2025-26, where the profit is; cousin 2.5 the same. |
| V1b max(12, 2.1×vol24) | A / L / NY | +5.0 vs +72.3 · −0.3 vs +51.4 · −40.7 vs −38.4 | DID NOT PASS (all) | Raising the floor in busy tape throws away good trades; cousin 2.5 the same. |
| V2 TP = 2.0×vol24 (exit) | A | +78.2 (+43.1/+35.1) vs +72.3 (+32.8/+39.4); top-5% trades 111.8R vs a +5.9 gain | DID NOT PASS (HO −4.3 beyond tolerance; concentration) | Same money, more of it from a few big wins. |
| V2 | L / NY | +48.4 (+33.1/+15.3) vs +51.4 · −62.9 vs −38.4 | DID NOT PASS | — |
| V2 cousins 1.5 / 2.5 | A / L | 1.5: A +72.4, L **+60.9 (+32.1/+28.7), WR 61%, dd 16.0** · 2.5: A +79.7, L +27.5 | not tests — **1.5 is a lead** (stage-1 shape in A and L) | A volatility-sized target a bit *under* 1R looks better in London; must be pre-registered as its own test (T33.V2b). Cousins are not monotone across markets (A rises with k, L falls) → by P2-X ⑤ the family is unjudgeable as a rule today. |
| **V3 setup wick ≤ 0.53×vol24** | **L** | **+67.9 (+28.0/+39.9) vs +51.4 (+25.9/+25.5), 801t, WR 55.6, dd 12.5 vs 22.8, 5/7 yrs; cousin 0.61 +79.8 (+29.8/+49.9) agrees** | **passed stage 1; DID NOT PASS stage 2**: trade-matched null (q .30, 798t) p .038 ALL / **.192 IS** / .038 HO; installed-ratio null (q .19, 894t, over-trades 12%) p .077 / .308 / .077 | The vol-scaled wick is the N2c idea again (94% of N2c's trades are inside it) plus extra 2025-26 trades; in-sample it is not distinguishable from random thinning. Held together with N2c, not instead of it. |
| V3 | A / NY | +59.8 vs +72.3 · −37.6 vs −38.4 | DID NOT PASS | Hurts Asia, as N2c did. |
| K1m5 IC-CISD on 5m, 1R | A / L / NY | +1.7 (98t) · −0.1 (−22.8/+22.7) · −5.6 (−7.9/+2.3) | DID NOT PASS (all) | Far fewer trades; NY loses in-sample. 15m cousin NY +5.5 (+0.7/+4.8, 87t) — too thin to mean anything. |
| K1m5X same, no target | A / L / NY | −2.2 · +5.8 (−33.5/+39.3) · +7.8 (**+19.7/−11.9**) | DID NOT PASS (all) | The NY no-target lead does not carry over to 5m structure (1m version: +69.2). |
| C15 C2 on the 15m candle | A / L / NY | −2.0 · −42.0 vs +51.4 · −101.8 vs −38.4 | DID NOT PASS (all) | — |
| C30 C2 on the 30m candle | A / L / NY | +17.1 · +8.3 vs +51.4 · −108.1 | DID NOT PASS (all) | — |
| probes: L C30 @:15, C15 @:05, @:10 | L | −68.7 · −32.2 · −22.3 | probe | Consistent with T31.K7: the London C2 effect belongs to the clock-hour candle; smaller candles do not reproduce it. |
| A3 key-level setup (PD + session ranges) | A / L / NY | −8.8 (54t) · −3.5 (78t) · −18.6 (178t, vs −38.4) | DID NOT PASS (all) | Raids of the big levels are rare (≈10-25 a year) and lose; cousin without PD the same. |
| SMT on the hourly candle vs ES | A / L | +10.7 (75t) · +3.2 (242t) vs +51.4 | DID NOT PASS | Removes ~¾ of London's trades and nearly all its profit. |
| SMT | NY | **+20.0 (−5.2/+25.2), 495t, dd 13.1, 5/7 yrs; 30m cousin +3.0 (+0.3/+2.7)** | DID NOT PASS (NY needs both halves positive) — **lead** | Turns NY from −38.4 to +20.0 but the in-sample half is still negative. |

## Raw stage-1 tables (each market cell alone; ON vs its OFF cell)

`years ≥ OFF` uses a 0.5R tolerance per year. NY cells are judged on being positive in both halves.

| cell | trades | WR | net R | IS | HO | maxDD (IS/HO) | gross R/t | years ≥ OFF | per year 2020→2026 |
|---|---|---|---|---|---|---|---|---|---|
| OFF_asia | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 22.7 (9.4/15.2) | +0.086 | – | +11.3 +7.9 +18.7 -10.9 +4.9 +5.2 +35.1 |
| OFF_london | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 (22.8/14.9) | +0.065 | – | -0.2 +18.2 +8.1 +6.4 +12.2 +12.0 -5.2 |
| OFF_nyc2 | 1772 | 49.7 | -38.4 | -24.6 | -13.8 | 66.6 (50.7/39.1) | -0.008 | – | +10.3 -1.8 -26.4 +0.8 +3.8 -8.7 -16.4 |
| OFF_nynoc2 | 6450 | 48.6 | -261.0 | -133.4 | -127.7 | 277.2 (165.1/142.6) | -0.026 | – | -24.9 +5.2 -116.6 -13.3 -39.6 -21.8 -49.8 |
| V1a_asia | 546 | 51.1 | +2.6 | +6.3 | -3.7 | 15.8 (15.8/15.2) | +0.031 | 1/7 | +0.1 -3.2 +5.8 -1.4 -3.1 +1.4 +3.0 |
| V1a_london | 745 | 50.0 | -18.8 | -9.3 | -9.5 | 29.3 (17.9/29.3) | -0.005 | 1/7 | +2.9 -4.8 -2.1 +1.4 -0.9 -6.6 -8.8 |
| V1a_nyc2 | 1546 | 49.7 | -38.1 | -21.4 | -16.6 | 64.5 (47.9/29.1) | -0.009 | 3/7 | +9.0 -1.3 -27.1 -0.1 +6.3 -12.5 -12.4 |
| V1a_cous_asia | 283 | 50.6 | +2.1 | -13.4 | +15.5 | 20.2 (19.0/8.2) | +0.033 | 2/7 | -11.7 -3.3 +0.7 +1.2 +2.6 +8.2 +4.4 |
| V1a_cous_london | 457 | 48.8 | -21.4 | -26.5 | +5.1 | 30.0 (30.0/22.8) | -0.028 | 0/7 | -2.8 -13.3 +0.5 -0.4 +4.2 +2.0 -11.5 |
| V1a_cous_nyc2 | 1170 | 49.0 | -43.1 | -22.8 | -20.3 | 59.6 (40.3/36.9) | -0.023 | 3/7 | +3.8 -4.9 -23.1 +10.2 -1.6 -16.5 -11.0 |
| V1b_asia | 306 | 51.1 | +5.0 | +7.1 | -2.0 | 18.7 (8.6/12.3) | +0.032 | 1/7 | +0.8 +3.5 +5.8 -8.7 +2.0 -1.3 +3.0 |
| V1b_london | 519 | 51.1 | -0.3 | +5.0 | -5.4 | 24.8 (10.0/24.8) | +0.014 | 1/7 | -2.7 +10.7 -3.0 +6.6 +3.0 -6.3 -8.8 |
| V1b_nyc2 | 1315 | 49.2 | -40.7 | -29.5 | -11.2 | 52.7 (41.4/28.0) | -0.018 | 5/7 | -1.8 +2.7 -25.9 +3.2 +4.9 -11.4 -12.4 |
| V1b_cous_asia | 178 | 54.7 | +14.9 | -0.3 | +15.2 | 11.0 (9.7/8.2) | +0.098 | 3/7 | -2.9 +2.3 +0.7 -3.0 +5.0 +8.4 +4.4 |
| V1b_cous_london | 367 | 50.6 | -3.7 | -3.5 | -0.2 | 22.1 (13.0/22.1) | +0.004 | 0/7 | -4.3 +2.1 +1.5 +5.8 +1.4 +1.1 -11.5 |
| V1b_cous_nyc2 | 1058 | 49.4 | -30.0 | -13.2 | -16.8 | 53.4 (35.0/36.8) | -0.016 | 4/7 | +5.0 +5.2 -22.1 +7.7 +0.7 -15.4 -11.0 |
| V2_asia | 1044 | 49.8 | +78.2 | +43.1 | +35.1 | 18.1 (14.9/16.5) | +0.092 | 4/7 | +11.8 +5.7 +29.9 -9.3 +10.8 +3.8 +25.6 |
| V2_london | 1056 | 53.3 | +48.4 | +33.1 | +15.3 | 19.5 (15.7/19.5) | +0.062 | 4/7 | +0.4 +21.5 +13.5 -3.0 +4.5 +17.9 -6.5 |
| V2_nyc2 | 1811 | 56.4 | -62.9 | -41.6 | -21.4 | 79.1 (58.8/51.1) | -0.021 | 2/7 | +7.0 -15.2 -32.4 +7.3 +6.4 -11.5 -24.4 |
| V2_c15_asia | 1063 | 56.9 | +72.4 | +31.4 | +41.0 | 19.6 (10.0/15.3) | +0.084 | 4/7 | +17.2 +1.0 +18.0 -9.1 +7.5 +10.2 +27.5 |
| V2_c15_london | 1064 | 61.0 | +60.9 | +32.1 | +28.7 | 16.0 (16.0/14.8) | +0.072 | 4/7 | +6.1 +14.9 +14.9 -1.9 +10.3 +20.5 -3.9 |
| V2_c15_nyc2 | 1820 | 63.5 | -43.0 | -31.4 | -11.6 | 65.8 (57.6/40.3) | -0.011 | 3/7 | +17.7 -22.7 -27.8 +11.2 +11.4 -14.7 -18.1 |
| V2_c25_asia | 1026 | 43.8 | +79.7 | +56.3 | +23.4 | 23.2 (11.6/19.9) | +0.096 | 4/7 | +16.0 +9.8 +34.9 -10.7 +2.1 +1.6 +25.8 |
| V2_c25_london | 1051 | 46.7 | +27.5 | +10.6 | +16.9 | 28.2 (28.2/15.4) | +0.043 | 2/7 | -1.2 +16.4 -4.2 +1.4 +0.8 +14.1 +0.0 |
| V2_c25_nyc2 | 1796 | 51.4 | -57.3 | -33.9 | -23.4 | 74.4 (50.6/38.6) | -0.018 | 2/7 | +6.9 -5.2 -30.7 +7.6 -10.0 -10.4 -15.5 |
| V3_asia | 883 | 54.5 | +59.8 | +34.3 | +25.5 | 16.6 (6.9/15.2) | +0.084 | 3/7 | +15.3 +5.0 +17.2 -6.9 +3.1 +11.9 +14.3 |
| V3_london | 801 | 55.6 | +67.9 | +28.0 | +39.9 | 12.5 (12.5/8.7) | +0.100 | 5/7 | +0.8 +12.6 +17.0 +3.4 +13.3 +17.6 +3.3 |
| V3_nyc2 | 708 | 48.2 | -37.6 | -15.5 | -22.1 | 49.1 (27.9/29.1) | -0.038 | 3/7 | +10.4 -13.8 -7.4 -11.2 -4.1 +10.6 -22.0 |
| V3_cous_asia | 929 | 54.3 | +60.7 | +27.7 | +32.9 | 16.5 (10.3/12.1) | +0.082 | 3/7 | +9.8 +4.0 +18.1 -7.8 +6.1 +6.5 +24.1 |
| V3_cous_london | 849 | 56.0 | +79.8 | +29.8 | +49.9 | 15.7 (15.7/8.5) | +0.110 | 6/7 | +2.6 +13.5 +15.1 +6.3 +16.7 +22.3 +3.2 |
| V3_cous_nyc2 | 851 | 47.9 | -50.7 | -17.5 | -33.3 | 61.9 (28.7/36.9) | -0.045 | 3/7 | +11.0 -15.0 -7.8 -9.4 -6.6 +7.3 -30.2 |
| A3_asia | 54 | 42.9 | -8.8 | -1.1 | -7.7 | 8.8 (3.1/8.7) | -0.146 | 1/7 | -2.9 +1.0 -1.1 +2.9 -1.7 -3.4 -3.6 |
| A3_london | 78 | 48.7 | -3.5 | -4.9 | +1.4 | 7.8 (7.8/4.3) | -0.030 | 1/7 | -4.2 +0.0 +1.4 -2.2 -0.1 +3.8 -2.2 |
| A3_nyc2 | 178 | 45.5 | -18.6 | -3.4 | -15.2 | 25.4 (7.3/20.0) | -0.092 | 3/7 | -2.1 -0.3 +3.8 -12.1 -1.4 -9.4 +2.8 |
| A3_cous_asia | 48 | 38.6 | -11.5 | -3.1 | -8.4 | 11.5 (4.0/8.4) | -0.222 | 1/7 | -2.9 -0.0 -1.1 +1.0 -1.7 -4.2 -2.6 |
| A3_cous_london | 76 | 48.0 | -4.1 | -4.5 | +0.4 | 7.4 (7.4/4.3) | -0.039 | 1/7 | -4.2 +0.0 +1.8 -2.2 -0.1 +3.8 -3.2 |
| A3_cous_nyc2 | 169 | 44.9 | -19.5 | -1.3 | -18.2 | 26.1 (6.1/22.0) | -0.102 | 3/7 | -1.1 +0.8 +2.8 -12.1 -1.4 -10.3 +1.9 |
| SMT_asia | 75 | 58.2 | +10.7 | +3.6 | +7.1 | 6.1 (3.3/6.1) | +0.158 | 1/7 | +2.8 +0.3 +0.5 -0.9 -1.0 +4.0 +4.9 |
| SMT_london | 242 | 51.9 | +3.2 | -1.6 | +4.8 | 17.3 (13.4/8.3) | +0.029 | 1/7 | -1.4 +6.3 -1.2 -3.4 -0.9 +6.2 -2.4 |
| SMT_nyc2 | 495 | 52.9 | +20.0 | -5.2 | +25.2 | 13.1 (12.8/10.5) | +0.054 | 5/7 | +2.2 -3.7 -1.2 +5.9 +3.5 +19.1 -5.9 |
| SMT_cous_asia | 81 | 48.6 | -1.4 | -2.4 | +1.0 | 10.2 (7.8/9.4) | +0.001 | 1/7 | +1.1 -0.7 -3.3 +0.5 +3.0 +0.8 -2.8 |
| SMT_cous_london | 127 | 54.4 | +8.4 | -4.7 | +13.1 | 9.2 (9.2/6.2) | +0.082 | 1/7 | -2.1 +0.9 -1.4 -1.2 +1.6 +5.9 +4.6 |
| SMT_cous_nyc2 | 271 | 51.3 | +3.0 | +0.3 | +2.7 | 17.4 (15.6/17.4) | +0.025 | 4/7 | +3.6 -5.6 -3.3 +9.3 -5.0 +2.6 +1.5 |
| C15_asia | 346 | 50.6 | -2.0 | -6.9 | +4.9 | 17.2 (17.2/11.5) | +0.012 | 2/7 | -1.3 -6.0 -0.0 -1.7 -1.8 +7.1 +1.7 |
| C15_london | 1221 | 49.2 | -42.0 | -14.7 | -27.3 | 71.5 (44.6/36.4) | -0.018 | 1/7 | +11.1 +12.9 -20.6 -12.2 -6.2 -2.4 -24.5 |
| C15_nyc2 | 2130 | 48.2 | -101.8 | -49.4 | -52.4 | 107.7 (72.2/73.6) | -0.034 | 3/7 | -6.2 -22.1 -26.5 +22.2 -28.1 -4.9 -36.2 |
| C30_asia | 303 | 54.0 | +17.1 | +5.9 | +11.1 | 12.8 (11.3/11.2) | +0.073 | 1/7 | +2.0 +0.6 +2.9 -0.7 +1.0 -5.2 +16.4 |
| C30_london | 1097 | 51.4 | +8.3 | +7.9 | +0.4 | 28.9 (19.9/20.3) | +0.024 | 2/7 | +11.0 -0.2 +7.1 -6.3 -2.0 -2.4 +1.1 |
| C30_nyc2 | 1983 | 47.9 | -108.1 | -59.0 | -49.2 | 121.8 (70.7/65.1) | -0.040 | 2/7 | -15.8 +6.0 -31.5 -16.7 +5.8 -27.0 -28.8 |
| K1m5_asia | 98 | 52.1 | +1.7 | -0.6 | +2.3 | 8.6 (8.6/5.3) | +0.033 | 2/7 | -4.8 -0.3 +5.8 -1.2 -1.0 +5.5 -2.3 |
| K1m5_london | 305 | 50.5 | -0.1 | -22.8 | +22.7 | 27.1 (27.1/5.1) | +0.013 | 1/7 | -14.6 -2.5 -6.9 +3.6 +3.9 +10.1 +6.3 |
| K1m5_nynoc2 | 307 | 48.7 | -5.6 | -7.9 | +2.3 | 24.3 (15.4/11.2) | -0.009 | 6/7 | -3.8 +2.5 -2.1 -7.0 -2.2 +7.2 -0.2 |
| K1m5_cous_asia | 29 | 44.4 | -2.2 | +0.2 | -2.4 | 2.7 (2.0/2.7) | -0.061 | 1/7 | -0.6 +0.1 +0.7 -0.3 -0.5 -1.0 -0.7 |
| K1m5_cous_london | 83 | 48.5 | -5.0 | +6.6 | -11.6 | 14.9 (3.3/13.5) | -0.048 | 1/7 | -1.4 +2.9 +3.6 -2.3 -3.2 -2.3 -2.2 |
| K1m5_cous_nynoc2 | 87 | 53.4 | +5.5 | +0.7 | +4.8 | 7.2 (5.8/7.2) | +0.069 | 6/7 | -1.4 -3.4 +7.4 +1.3 -0.5 -2.0 +4.1 |
| K1m5X_asia | 96 | 0.0 | -2.2 | -0.1 | -2.1 | 8.0 (7.2/6.4) | -0.002 | 1/7 | -0.6 +0.7 +1.0 -3.2 +0.9 -0.1 -1.0 |
| K1m5X_london | 295 | 0.0 | +5.8 | -33.5 | +39.3 | 46.2 (46.2/16.0) | +0.039 | 3/7 | -13.7 -7.1 -22.3 +21.9 -9.1 +23.1 +13.1 |
| K1m5X_nynoc2 | 301 | 0.0 | +7.8 | +19.7 | -11.9 | 18.2 (15.1/18.2) | +0.038 | 6/7 | -4.1 +2.1 +20.7 +2.3 -3.3 -6.7 -3.2 |
| K1m5X_cous_asia | 29 | 0.0 | +3.5 | +6.2 | -2.6 | 3.0 (1.8/3.0) | +0.139 | 1/7 | +0.8 +3.9 +1.5 -0.3 -0.5 -1.2 -0.7 |
| K1m5X_cous_london | 83 | 0.0 | +7.8 | +22.3 | -14.5 | 17.6 (8.6/17.6) | +0.110 | 3/7 | -4.8 +5.9 +11.0 +8.3 -9.2 -2.4 -0.9 |
| K1m5X_cous_nynoc2 | 87 | 0.0 | -1.4 | -3.9 | +2.4 | 10.7 (5.8/10.7) | -0.010 | 6/7 | -1.7 -3.4 +3.3 +3.4 -3.2 -5.4 +5.6 |
| P_C30a15_london | 1082 | 47.8 | -68.7 | -38.9 | -29.8 | 75.6 (43.8/39.1) | -0.047 | 1/7 | -9.3 +0.8 -16.9 -14.2 -12.6 -16.9 +0.3 |
| P_C15a5_london | 1159 | 49.6 | -32.2 | -16.4 | -15.9 | 51.5 (30.5/33.9) | -0.011 | 1/7 | +7.0 -5.5 -3.3 -9.1 -2.8 +5.3 -23.9 |
| P_C15a10_london | 1183 | 49.9 | -22.3 | -22.7 | +0.4 | 41.5 (38.0/27.1) | -0.002 | 2/7 | +6.9 +1.7 -29.2 -4.8 +14.8 -2.6 -9.1 |
| REF_N2c_london | 593 | 56.8 | +62.9 | +29.3 | +33.7 | 12.8 (10.4/12.8) | +0.122 | 5/7 | +10.3 +12.8 +9.5 +3.4 +13.5 +18.5 -5.1 |

## Stage 2 — V3 / London (the only primary stage-1 pass)

| null | q | null trades (mean) | null net mean / max (ALL) | p ALL | p IS | p HO |
|---|---|---|---|---|---|---|
| installed ratio (1 − 4053/5004) | 0.190 | 894 (ON 801, +12% → not decisive) | +41.2 / +68.7 | .077 | .308 | .077 |
| **trade-matched (decisive)** | 0.30 | 798 | +30.5 / +53.8 | **.038** | **.192** | **.038** |
| same null vs the 0.61 cousin (849t) | 0.30 | 798 | — | .038 | .154 | .038 |

Rule: p ≤ .05 pooled AND ≤ .10 in each half → **fails in IS**. Raw seeds: `research/results/T32/V3_london_nulls.json`.
For comparison, T31.N2c (3.0 pt, 593t) beat its trade-matched null 0/25 in ALL / IS / HO. V3 shares 556 of N2c's
593 trades and adds 245 more, 137 of them in 2025-26 (vol24 8-11 lets 4-6pt wicks through) and 41 in 2022.

## Multiple-testing accounting

27 primary cells → 1 primary stage-1 pass (V3-London), which did not survive stage 2. Two cousin cells showed a
stage-1 shape (V2 k=1.5 in A and L; K1m5 15m and SMT 30m in NY, both thin). About what chance alone produces.

## What this sweep says (and does not say)

- These definitions, on base B2, over 2020-01 → 2026-10-01, did not pass. Nothing is adopted; no S-version changes.
- **Fixed points beat volatility units for the floor**: the 12pt floor is a friction lever (fixed dollars per trade),
  and its vol-scaled versions fail in every market. That is a statement about these two k values and vol24
  (a 24h window that includes the NY session), not about every vol measure.
- The London wick idea holds its shape in vol units in both halves but loses its in-sample separation from random
  thinning — weaker evidence than N2c in points, so the points version stays the candidate.
- **Leads (for a new pre-registration or the forward sample, not adoptions):** (1) V2b — TP = 1.5×vol24 in London
  (+60.9 vs +51.4, WR 61%, dd 16.0; and Asia neutral); (2) SMT-1h in NY (+20.0, HO +25.2, IS −5.2) — the second
  NY idea after K1-NY-X1 to turn NY around in one half; (3) V3 as a second wording beside N2c in the forward shadow.

## Not tried yet (next-sweep candidates)

V2b (TP 1.5×vol24) as its own pre-registered test with a 1.25 cousin · vol measures other than vol24 (session-only
ATR, previous-day range, 14-bar 5m ATR) for floor / wick / target · V3 scoped to London inside B2 (needs the
`setup_wick_windows` scope) · K1 4h → 15m → 3m · K1m5 with the 1m FVG kept instead of the 5m FVG · A3 as a FILTER on
top of the prev-candle sweep (A1-engine) instead of a replacement · A3 with London-killzone (02:00-05:00) levels ·
SMT-1h in NY with a stacked rule (SMT + K1, SMT + 20d SMA) · SMT measured against YM/RTY (no local data) · C2 on 2h/4h
in Asia · long-only variants · trailing stop (tick data) · every DID-NOT-PASS above re-run on whatever base the
forward sample confirms.

## Bugs and traps found in this sweep

- **`scripts/backtest_hybrid.py` was broken since v0.35**: `build_engine` passed htf_c2 / T31 options that
  `HybridTickEngine` never accepted → `TypeError` for every config. Fixed in v0.43.0 (options forwarded to the
  state machine; unknown keys still raise). Not caught earlier because the tick data is lost and nothing ran it.
- **`pytest -q` from the repo root fails at collection** (`scripts/ib_smoke_test.py` matches `*_test.py` and parses
  `sys.argv` at import). Run `.venv/bin/python -m pytest -q tests` (213 green).
- **zsh word-splitting** (START_HERE §6) hit once in a table loop; `${=var}` / arrays fix it. No result affected.
- The swing_entry floor (fixed or vol-relative) is applied at the arm on the PROVISIONAL stop and not re-checked at
  the fill — pre-existing behaviour, unchanged; noted because V1's floor inherits it.
