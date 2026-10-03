# T33 — Sweep 4: the T32 leads re-tested as primaries, long-only, NY stacks, A3 overlay, Asia C2 4h, K1 4h→15m (2026-10-03)

Executor: autonomous subagent (no Fable manager in this run — this pre-registration stands in for the work
orders; every verdict is mechanical against it). Backlog: `research/BACKLOG_RESEARCH.md`. Window
2020-01-01 → 2026-10-01 (RULE 4), 1m bars, `same_bar_tp: defer`, IS < 2023-06-01 ≤ HO; three markets
(RULE 3). **Fresh reserve: no bar from 2026-10-02 on is loaded** (`t27_c1.py` asserts it).
Code **v0.44.0** (new options default OFF, anchor green, 218 tests). Runner: `scripts/sweep_tools.py`.

**Written before any T33 run.** The OFF cells were re-run on v0.43.0 for the side split (that split is
how B14/B15 were chosen — declared in the backlog).

## Base cells (OFF arms; must reproduce T31/T32 exactly on v0.44.0)

ASIA `config/t31_asia.yaml` 1,044t +72.3 · LONDON `config/t31_london.yaml` 1,053t +51.4 ·
NY-C2 `config/t31_ny_c2.yaml` 1,772t −38.4 · NY-noC2 `config/t31_ny_noc2.yaml` 6,450t −261.0 ·
K1-NY (noC2 + `strategy_mode iccisd`, `htf_c2_filter false`, `stop_mode protected_swing`) −18.6 ·
N2c-London (London + `setup_wick_max_pts 3.0`) 593t +62.9.

## Pass rules (unchanged from T31/T32)

- **P2 stage 1** (per market, ON vs OFF): ① net ≥ OFF in IS and HO (±3R), strictly better in one;
  ② ≥ 4/7 years not worse (0.5R tolerance); ③ gross R/t of ON > 0. **New York** counts only if ON is
  net-positive in both halves.
- **P2 stage 2** (stage-1 passes only): 25-seed in-engine `skip_prob` null on the OFF cell at
  q = 1 − installed_ON/installed_OFF; trade-matched q decisive when the null's mean trade count differs
  from ON's by > 10%. Pass: p ≤ .05 pooled AND ≤ .10 each half (p = (k+1)/(n+1)). Cousin agrees in sign
  (ON − OFF) in both halves. A rule that installs MORE setups than OFF has no thinning null (cousin +
  per-year only, said so).
- **P2-X** (exit changes — V2b): P2 ①②③ + concentration (top 5% of trades by R ≤ 50% of the gain over
  OFF; gain survives dropping the best year) + drawdown (IS and HO ≤ 2× OFF) + cousin agrees in sign in
  both halves + slippage stress (2 ticks on stops, 4 on flattens: still ≥ OFF under the same stress).
- Verdicts: PASS / DID NOT PASS / UNJUDGEABLE for this definition, base, market, window.

## The tests

### T33.V2b — take-profit = 1.5 × vol24 (exit) — the one re-test of the T32 cousin lead
- Rule: `tp_vol_mult: 1.5` → TP distance = 1.5 × vol24 points (tick-rounded) instead of 1R; stop unchanged.
- **One parameter, k = 1.5.** Cousin: k = 1.25. Markets: LONDON (the lead), ASIA, NY (C2 cell). P2-X.
- Honest note: the k = 1.5 cells are bit-identical re-runs of T32's cousin cells (deterministic engine),
  so stage-1 numbers are already known (London +60.9 vs +51.4; Asia +72.4 vs +72.3). The new evidence
  is the P2-X guards and the 1.25 cousin. **Anti-churn:** if V2b fails, no further vol-target variants
  (incl. session-vol targets, backlog B05) in this program.
- Prior: low-moderate in London, low in Asia.

### T33.LOA — Asia long-only
- Rule: `side_mode: long` — short setups are filtered before every gate (they neither install nor replace).
- No free parameter. Cousin: shorts allowed only below the 20-day SMA (`trend_ema_len 20`,
  `trend_ma_type sma`, `trend_ma_tf_min 1440`, `trend_short_rule below`, `trend_long_rule any`).
- Markets: ASIA (primary, the side gap); LONDON and NY (C2 cell) on the same rule.
- Honest note: chosen from the base side split (Asia longs +63.6R vs shorts +8.7R, both halves) — stage 1
  is close to pre-determined; the evidence that matters is stage 2 and the 2020-26 uptrend caveat
  (a long bias on an index that tripled is the obvious confound; forward data decides).

### T33.LOL — London long-only on the N2c base
- Rule: London + `setup_wick_max_pts 3.0` + `side_mode long`; OFF = the N2c cell (593t +62.9).
- Cousin: the 20-day-SMA short restriction (as LOA's cousin) on the N2c base. Market: LONDON only.
- Same post-hoc caveat (N2c longs +44.8 vs shorts +18.1).

### T33.SMTS — NY: SMT on the hourly candle + 20-day SMA "with"
- Rule: NY-C2 cell + `smt_htf_filter true` + `trend_ema_len 20`, `trend_ma_type sma`, `trend_ma_tf_min 1440`,
  `trend_short_rule with`, `trend_long_rule with`. OFF = NY-C2 (−38.4). No free parameter.
- Cousin: `smt_htf_tf_min 30` with the same SMA rule. Market: NY (positive in both halves required).

### T33.SMTK — NY: K1 (IC-CISD, 1R) + SMT on the hourly candle
- Rule: the K1-NY cell + `smt_htf_filter true` (1h). OFF = K1-NY (−18.6). Cousin: `smt_htf_tf_min 30`.
- Market: NY only.

### T33.A3o — key-level raid as an OVERLAY on the normal sweep
- Rule: `key_level_filter: htf` — the B2 setup (prev-candle sweep + gap + everything else) qualifies only if
  the FORMING clock-hour candle (incl. the setup bar) has traded beyond a pool level and the setup closed
  back inside it (short: hour high > L and setup close < L for some pool high L; long mirrors). Pool = the
  A3 pool: previous trading day's high/low + the last completed Asia (20-00), London (02-09:30), NY
  (09:30-16:00) highs/lows. Empty pool → stands down. No free parameter.
- Cousin: `key_level_filter: bar` (the setup candle itself raids L: high > L > close).
- Markets: ASIA, LONDON (keeps its 1h C2), NY (C2 cell).

### T33.C2A4 — Asia: the C2 filter on the 4-hour candle
- Rule: Asia cell + `htf_c2_tf_min 240`, `htf_c2_filter true`, `htf_c2_windows [["20:00","00:00"]]`
  (4h candles anchored at 18:00 ET). One parameter (candle = 240), fixed. Cousin: 120 (2h). Market: ASIA.
- Prior: low (1h C2 cuts Asia +72 → +16).

### T33.K1H4 — K1 on 4h → 15m structure (1m trigger)
- Rule: `strategy_mode iccisd`, `htf_c2_tf_min 240`, `htf_c2_filter false`, `stop_mode protected_swing`,
  `swing_stop_ticks 12`, `iccisd_ltf_min 15`, floor 12, 1R: the previous completed 4h candle is a reversal
  closure in the trade direction, the setup is a completed 15m sweep candle closing in a 15m gap in the
  4h T-spot, CISD/protected swing on 15m, trigger + retest entry on 1m. **Deviation declared: the
  trader's 3m trigger is not built — the trigger is the 1m close.**
- Cousin: `iccisd_ltf_min 5` (4h → 5m). Markets: ASIA, LONDON (vs the B2 cells — K1 replaces the setup),
  NY (noC2 cell; must be positive in both halves).

### B06 plumbing (not a test)
`config/t33_b2_v3_scoped.yaml` / `config/t33_b2_n2c_scoped.yaml` = B2 + the London wick gate scoped with
`setup_wick_windows [["02:00","09:30"]]`. Identity expectation: ASIA row = Asia OFF exactly, LONDON row =
the London V3 / N2c cell exactly. Research configs only (forward-shadow material; nothing adopted).

## Multiple testing

Primary cells this sweep: V2b 3 + LOA 3 + LOL 1 + SMTS 1 + SMTK 1 + A3o 3 + C2A4 1 + K1H4 3 = **16**.
Chance expectation: ~1 false stage-1 pass per 15-20 cells → ~1 here; stage 2 exists for that.

### Clarification written before any V2b result was read (P2-X concentration, operational)
tail_gain = the top-5% trades' rr sum in ON minus the same in OFF; pass if gain > 0 and tail_gain ≤ 0.5 × gain.
Best year: the gain with the year of the largest ON − OFF removed must stay ≥ 0. Slippage stress from the
trade CSVs (2 ticks on stop losses, 4 on flattens). Tool: `scripts/p2x_guards.py`.

---

# Results (code v0.44.0+890b7c5, all stamps clean, reserve assertion printed in every run)

**Identity:** all six OFF cells reproduce T31/T32 exactly (ASIA 1,044t +72.3 · LONDON 1,053t +51.4 · NY-C2
1,772t −38.4 · NY-noC2 6,450t −261.0 · K1-NY 1,135t −18.6 · N2c 593t +62.9). **B06:** the scoped combined
configs reproduce Asia-OFF exactly in the ASIA row and the V3 / N2c London cells exactly in the LONDON row —
`setup_wick_windows` works; `config/t33_b2_n2c_scoped.yaml` is the single-config form of S6 + S6c's London
gate (forward-shadow material, nothing adopted).

## Verdicts

| test | market | ON net (IS / HO) vs OFF | verdict | plain words |
|---|---|---|---|---|
| V2b TP 1.5×vol24 | LONDON | +60.9 (+32.1 / +28.7) vs +51.4 (+25.9 / +25.5); dd 16.0 vs 22.8; 4/7 yrs; cousin 1.25 +57.2 (+31.4 / +25.8) agrees | **passed stage 1; DID NOT PASS P2-X**: concentration — the top-5% trades supply +33.1R more than OFF's against a +9.4 gain (ex-tail ON is 23.7R worse); cousin's gain dies without its best year. Stress (2/4 ticks) and drawdown pass. | The volatility-sized target makes London a bit more money with a smaller drawdown, but the extra money comes from a handful of large wins (targets far above 1R in busy tape). Anti-churn: the vol-target family is not re-opened in this program (B05, B20 dropped). |
| V2b | ASIA | +72.4 (+31.4 / +41.0) vs +72.3; cousin 1.25 +61.4 | passed stage 1 (neutral within tolerance); DID NOT PASS P2-X (gain +0.2; concentration; −5.8 without 2020; IS stress) | No change in Asia. |
| V2b | NY | −43.0 vs −38.4 | DID NOT PASS | — |
| LOA long-only | ASIA | +40.1 (+24.0 / +16.0), 705t vs +72.3; dd 14.5 | DID NOT PASS | Removing the shorts loses a third of Asia's profit in the engine, although the shorts' own trades net only +8.7R post-hoc: with the shorts gone the slot fills with longs that the shorts used to pre-empt, and those are worse. A clean example of "labels screen, the engine decides". |
| LOA cousin (shorts below 20d SMA) | ASIA | +66.1 (+38.3 / +27.8) | — | Better in-sample, worse holdout. |
| LOA | L / NY | +30.1 vs +51.4 · −5.3 (−5.3 / −0.0) vs −38.4 | DID NOT PASS | NY long-only nearly flat — a big loss-cutter, not positive. |
| LOL long-only on N2c | LONDON | +41.5 (+12.8 / +28.7), 302t, dd 8.4 vs +62.9, dd 12.8 | DID NOT PASS | Cousin (shorts below the 20d SMA): +58.9 (+23.6 / **+35.3**), dd 9.9 — HO above N2c, IS below. |
| SMTS SMT-1h + 20d SMA | NY | **+21.7 (+3.4 / +18.3)**, 254t, WR 55.2, dd 8.8, 5/7 yrs; cousin (30m SMT) +11.9 (+2.2 / +9.7) agrees | **passed stage 1; DID NOT PASS stage 2**: installed-ratio null (q .8705, 296t, +16% → not decisive) p .115 / .346 / .077; **trade-matched null (q .89, 255t) p .192 ALL / .346 IS / .115 HO** | The first NY filter stack positive in both halves, but random thinning of the NY cell to ~250 trades reaches +30R in one seed of 25 and beats it in 4 — not distinguishable from luck. (T31: C2 + 20d SMA alone was +26.1, HO +1.2.) |
| SMTK K1 + SMT-1h | NY | +11.5 (−3.9 / +15.4), 102t vs K1-NY −18.6 | DID NOT PASS (IS < 0) | Thin; cousin (30m) −2.1. |
| A3o key-level raid by the forming hour | A / L / NY | −18.3 · −8.9 (+7.7 / −16.6) · −16.4 | DID NOT PASS (all) | Requiring the hour to have raided a day/session level removes 75-85% of trades and the profit with them. Cousin (setup bar raids) the same. |
| C2A4 C2 on the 4h candle | ASIA | −3.3 (241t) vs +72.3; 2h cousin −2.4 | DID NOT PASS | Every C2 candle size tried so far cuts Asia. |
| K1H4 4h → 15m | A / L / NY | −2.3 (37t) · +15.4 (+10.7 / +4.6, 121t, WR 58.3) vs +51.4 · −0.2 | DID NOT PASS (all) | London's K1-4h is positive in both halves on its own but far below B2. Cousin 4h→5m: A +6.4, L +1.9, NY +16.7 (+24.5 / −7.8). |

## Raw stage-1 table (each market cell alone; ON vs its OFF cell)

`yrs` = years not worse than OFF (0.5R tolerance). Per year 2020 → 2026.

| cell | trades | WR | net | IS | HO | dd (IS/HO) | g/t | yrs | per year |
|---|---|---|---|---|---|---|---|---|---|
| OFF_asia | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 22.7 (9.4/15.2) | +0.086 | – | +11.3 +7.9 +18.7 −10.9 +4.9 +5.2 +35.1 |
| V2b_asia | 1063 | 56.9 | +72.4 | +31.4 | +41.0 | 19.6 (10.0/15.3) | +0.084 | 4 | +17.2 +1.0 +18.0 −9.1 +7.5 +10.2 +27.5 |
| V2bc_asia | 1074 | 61.0 | +61.4 | +26.2 | +35.2 | 15.4 (8.2/15.4) | +0.072 | 4 | +16.9 −0.1 +11.8 −7.1 +4.8 +8.4 +26.7 |
| LOA_asia | 705 | 53.6 | +40.1 | +24.0 | +16.0 | 14.5 (10.9/14.5) | +0.073 | 2 | +18.6 +5.3 +1.7 −2.2 −1.6 +3.9 +14.2 |
| LOAc_asia | 913 | 54.7 | +66.1 | +38.3 | +27.8 | 23.1 (8.8/19.0) | +0.088 | 4 | +17.2 +8.0 +15.9 −6.4 −4.6 −1.1 +37.1 |
| A3o_asia | 142 | 44.6 | −18.3 | −4.1 | −14.1 | 22.2 | −0.111 | 1 | −1.6 +0.1 −2.6 +0.1 +4.1 −8.1 −10.4 |
| A3oc_asia | 46 | 40.5 | −8.6 | −3.6 | −5.0 | 9.6 | −0.170 | 1 | |
| C2A4_asia | 241 | 49.8 | −3.3 | −6.2 | +2.9 | 20.1 | +0.003 | 1 | −6.1 +0.2 +0.3 −0.6 −4.0 +0.3 +6.6 |
| C2A4c_asia | 271 | 51.1 | −2.4 | −5.8 | +3.4 | 23.8 | +0.008 | 1 | |
| K1H4_asia | 37 | 42.9 | −2.3 | +1.4 | −3.6 | 5.7 | −0.044 | 1 | |
| K1H4c_asia | 80 | 56.1 | +6.4 | +2.0 | +4.4 | 6.6 | +0.095 | 1 | |
| OFF_london | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 (22.8/14.9) | +0.065 | – | −0.2 +18.2 +8.1 +6.4 +12.2 +12.0 −5.2 |
| V2b_london | 1064 | 61.0 | +60.9 | +32.1 | +28.7 | 16.0 (16.0/14.8) | +0.072 | 4 | +6.1 +14.9 +14.9 −1.9 +10.3 +20.5 −3.9 |
| V2bc_london | 1067 | 65.2 | +57.2 | +31.4 | +25.8 | 14.4 (14.4/14.1) | +0.068 | 4 | +7.0 +7.9 +18.1 +1.2 +7.9 +16.5 −1.2 |
| LOA_london | 560 | 53.8 | +30.1 | +9.4 | +20.7 | 18.7 | +0.070 | 3 | |
| LOAc_london | 830 | 53.9 | +45.4 | +22.2 | +23.2 | 20.2 | +0.070 | 4 | |
| A3o_london | 238 | 49.1 | −8.9 | +7.7 | −16.6 | 23.5 | −0.022 | 1 | |
| A3oc_london | 61 | 54.2 | +3.5 | −2.8 | +6.2 | 5.2 | +0.072 | 1 | |
| K1H4_london | 121 | 58.3 | +15.4 | +10.7 | +4.6 | 7.3 (3.1/5.2) | +0.137 | 1 | −0.9 +2.5 +6.3 −2.3 +5.7 +3.3 +0.7 |
| K1H4c_london | 278 | 50.6 | +1.9 | +6.4 | −4.6 | 18.1 | +0.021 | 3 | |
| OFF_n2c | 593 | 56.8 | +62.9 | +29.3 | +33.7 | 12.8 (10.4/12.8) | +0.122 | – | +10.3 +12.8 +9.5 +3.4 +13.5 +18.5 −5.1 |
| LOL_london | 302 | 58.5 | +41.5 | +12.8 | +28.7 | 8.4 (8.4/7.5) | +0.153 | 1 | +5.5 +5.3 +7.4 −0.6 +10.5 +15.9 −2.4 |
| LOLc_london | 445 | 58.2 | +58.9 | +23.6 | +35.3 | 9.9 (9.9/8.6) | +0.148 | 3 | +10.3 +8.0 +11.6 +0.4 +12.2 +17.2 −0.7 |
| OFF_nyc2 | 1772 | 49.7 | −38.4 | −24.6 | −13.8 | 66.6 | −0.008 | – | +10.3 −1.8 −26.4 +0.8 +3.8 −8.7 −16.4 |
| V2b_nyc2 | 1820 | 63.5 | −43.0 | −31.4 | −11.6 | 65.8 | −0.011 | 3 | |
| V2bc_nyc2 | 1828 | 67.6 | −33.9 | −22.0 | −11.9 | 52.0 | −0.007 | 5 | |
| LOA_nyc2 | 953 | 50.4 | −5.3 | −5.3 | −0.0 | 34.7 | +0.008 | 5 | |
| LOAc_nyc2 | 1300 | 50.4 | −8.8 | −0.5 | −8.3 | 35.4 | +0.006 | 6 | |
| A3o_nyc2 | 610 | 49.3 | −16.4 | +1.3 | −17.7 | 51.2 | −0.014 | 3 | |
| A3oc_nyc2 | 195 | 49.0 | −6.2 | +2.0 | −8.2 | 16.3 | −0.020 | 4 | |
| SMTS_nyc2 | 254 | 55.2 | +21.7 | +3.4 | +18.3 | 8.8 (8.8/6.4) | +0.099 | 5 | +1.5 −4.6 +3.8 +9.4 +7.0 +10.0 −5.4 |
| SMTSc_nyc2 | 135 | 55.3 | +11.9 | +2.2 | +9.7 | 9.6 | +0.102 | 4 | +2.7 −4.3 −2.1 +10.6 +1.4 +1.8 +1.8 |
| OFF_k1ny | 1135 | 49.9 | −18.6 | −38.5 | +19.9 | 53.2 | −0.003 | – | +1.2 −24.2 −6.9 −16.7 +5.7 +14.6 +7.8 |
| SMTK_ny | 102 | 57.3 | +11.5 | −3.9 | +15.4 | 10.8 | +0.125 | 5 | +5.0 −4.7 −2.1 +2.8 +6.8 +3.5 +0.3 |
| SMTKc_ny | 101 | 50.5 | −2.1 | −7.9 | +5.8 | 9.0 | −0.006 | 3 | |
| K1H4_ny | 115 | 51.8 | −0.2 | −3.5 | +3.3 | 9.5 | +0.004 | 3 | |
| K1H4c_ny | 330 | 52.5 | +16.7 | +24.5 | −7.8 | 16.2 | +0.059 | 3 | −5.8 +19.9 +12.5 −7.1 +1.0 −3.3 −0.4 |

P2-X detail (`scripts/p2x_guards.py`): V2b-L gain +9.4, top-5% ON 85.1 vs OFF 52.0 (tail +33.1) FAIL; without 2025 +0.8
PASS; stress IS +28.7 vs +21.6, HO +24.7 vs +20.9 PASS; dd IS 16.0 vs 22.8, HO 14.8 vs 14.9 PASS. V2b-A gain +0.2,
tail +39.2 FAIL; without 2020 −5.8 FAIL; stress IS +28.2 vs +29.0 FAIL. Nulls: `research/results/T33/null_SMTS*.json`.

## Multiple-testing accounting (T33)

16 primary cells → 3 stage-1 passes (V2b-A within tolerance, V2b-L, SMTS-NY; ~1 expected by chance) → 0 survived
stage 2 / P2-X. Program running count (T33 →): **16 cells, 3 stage-1 passes, 0 full passes.**

## Not tried / next
Session-vol wick and floor (B03, B04), K1m5 with the 1m gap (B12), X1 long-only (B16, conditional), D4 vol
sizing (B17), max-hold neighbourhood (B18), Asia full block (B19), London 02:00-05:00 probe (B21) → T34.
Dropped under anti-churn: session-vol target (B05) and N2c + V2b stack (B20).
