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

# Results

(filled in after the runs; raw JSONs in `research/results/T32/`)
