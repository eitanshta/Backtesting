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
