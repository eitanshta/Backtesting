# T37.F — Asia fractional runner (`tp_fraction`), pre-registration

Written 2026-10-05, BEFORE any engine run of this test. sha256 of this file is stored in
`prereg_sha256.txt` next to it and was computed before the first run.

Owner: T37 sub-agent F (parallel sweep). Source: `research/brainstorm_2026-10-05/REPORT.md` idea 5
(quant Q3, absorbing regime R6), sweep-order row T7. Protocol: `.claude/skills/optimize-research/SKILL.md`
plus the idea-6 protocol upgrade items that apply to an exit change (power pre-check, period split,
per-trade files for a family-wise bootstrap).

## Base, window, code

- Base = S6 per-market cells: `config/t31_asia.yaml` (ASIA 20:00-00:00, flatten at the window close),
  `config/t31_london.yaml` (LONDON 02:00-09:30, C2 on), `config/t31_ny_noc2.yaml` (NEW YORK reference row).
- Runner: `scripts/t27_c1.py --keep-session`, `same_bar_tp: defer` (the yardstick), bars 2020-01-01 →
  2026-10-01 (end arg 2026-10-02 exclusive; the reserve assert must print a last bar < 2026-10-02).
- IS = fill < 2023-06-01 ≤ HO. Per year 2020…2026. Three market rows always.
- Code: v0.47.0+06ff4b3, must not be `-dirty`. No code is edited by this test.
- `max_hold_bars` = 480 (default, declared): in the Asia cell the 00:00 window close always binds first
  (a fill at 20:00 can be held at most 4h), so 480 is inert there; in London it can bind (02:00 fill → 09:30 = 7.5h, so in practice the window binds too).

## The rule that changes

Current rule (S6): full position exits at the 1R target (`tp_r_mult` 1.0) or the swing stop, or is
flattened at the window close / hold cap.

New rule (`tp_fraction = f`): at the 1R target a fraction f of the position is booked at +1R; the
remaining 1−f (the runner) keeps the original swing stop (NO breakeven move) and exits only at that stop,
the window close (Asia: 00:00 ET), a session gap, `max_hold_bars` or data end. Fully causal: every exit
decision uses only the bar being walked. A trade that hits the stop before the target loses −1R on the
whole position, as now.

## Tests (one free parameter each, value fixed)

| id | role | market cell | change | compared with |
|---|---|---|---|---|
| **F1** | **PRIMARY** | ASIA `t31_asia` | `tp_fraction=0.6667` | OFF_asia (S6 Asia) |
| F1c | cousin | ASIA `t31_asia` | `tp_fraction=0.5` | OFF_asia |
| F1L | report row | LONDON `t31_london` | `tp_fraction=0.6667` | OFF_london |
| F1cL | report row | LONDON `t31_london` | `tp_fraction=0.5` | OFF_london |
| F1N | report row | NEW YORK `t31_ny_noc2` | `tp_fraction=0.6667` | OFF_ny |
| **F2** | separately numbered test (see disclosure) | ASIA `t31_asia` + `--flatten day` | `tp_fraction=0.6667`, runner held past 00:00 to 09:30 / 8h cap | OFF_asia (S6 Asia); also shown vs OFFday_asia |
| F2c | cousin of F2 | ASIA `t31_asia` + `--flatten day` | `tp_fraction=0.5` | OFF_asia |
| OFFday_asia | reference row | ASIA `t31_asia` + `--flatten day` | `tp_fraction=1` (1R, but open trades held past 00:00) | — |

Disclosure on F2: the work order defines the runner's time exit as the Asia 00:00 window close, which is
F1. The brainstorm's re-score evidence (IS 49.7 / HO 73.1, DD 25.8) was measured with the runner held to
09:30 / 8h, which is a different definition (F2; `flatten: day` also lets ordinary 1R trades still open at
00:00 keep running, hence the OFFday reference row). Before writing this file I ran the power pre-check
below on the brainstorm's own re-score table (`research/brainstorm_2026-10-05/work/quant/trades_hold.pkl`,
no new bars) and saw that the 00:00 version re-scores NEGATIVE in the holdout while the 09:30 version
re-scores positive. F1 stays the primary as ordered; F2 is registered as its own numbered test with the
same pass rules and counts as an extra cell in the family. Neither result can rescue the other.

## Intrabar bounds

- Fill bar: `same_bar_tp=defer` (yardstick, judged) and `same_bar_tp=allow` (optimistic bound, reported
  for OFF_asia, F1, F1c, F2, F2c, OFFday_asia via a wrapper in `scripts/` of this directory that only
  changes the keyword passed to `backtest_sim.run`). The verdict is on `defer`; if `allow` reverses the
  sign of the gain in either half the verdict is "UNJUDGEABLE on bars" instead of PASS.
- Walked bars: the engine takes the stop first when a bar holds both stop and target. There is no
  target-first switch in the engine (recorded in needs_code); only the pessimistic walked-bar bound exists.

## Power pre-check (idea 6, done before any run, re-score only)

Analogue for an exit change: per-trade difference d = runner − 1R on the base trades, from the brainstorm
re-score (win: f·net + (1−f)·hold; loss: unchanged). Noise SD of the summed gain = sd(d)·√N.

| f | runner time exit | market | IS gain / SD | HO gain / SD |
|---|---|---|---|---|
| 0.667 | 00:00 (F1) | Asia | +21.6 / 15.2 | **−15.7** / 16.4 |
| 0.667 | 09:30/8h (F2) | Asia | +22.4 / 19.2 | +27.8 / 33.3 |
| 0.5 | 00:00 (F1c) | Asia | +32.4 / 22.8 | −23.6 / 24.6 |
| 0.5 | 09:30/8h (F2c) | Asia | +33.6 / 28.8 | +41.7 / 50.0 |
| 0.667 | window | London | −5.3 / 15.7 | +5.0 / 20.0 |

Every expected gain is below 2 SD in each half. Idea 6 says "do not run below 2 SD"; the work order asks
for the run, so it is run, with this ceiling pre-declared: a stage-1 pass that fails stage 2 is reported
as "underpowered lead", never as evidence. Prior: F1 is expected to FAIL (holdout); F2 is expected to pass
stage 1 at best and fail the null.

## Stage 1 (per market, ON vs OFF, engine trades, net R with bar_window friction incl. `slip_frac`)

A market cell passes stage 1 only if ALL hold:
1. net ON ≥ net OFF − 3R in IS and in HO, and strictly better (> OFF) in at least one half;
2. ≥ 4 of 7 years (2020…2026) not worse (ON ≥ OFF − 0.5R that year);
3. gross R per trade of ON > 0.
New York counts only if ON is net-positive in both halves.

## Tail guards for an exit change (P2-X, per the work order; applied to any stage-1 pass)

- concentration: top-5% of trades by rr — tail_gain = Σtop5%(ON) − Σtop5%(OFF) must be ≤ 0.5 × gain
  (gain > 0) — `scripts/p2x_guards.py` definition;
- max drawdown (net R, closed-trade equity) in EACH half ≤ 1.25 × OFF's drawdown in that half;
- no single year supplies > 40% of the gain (yearly gain ON−OFF ≤ 0.4 × total gain for every year), and
  the gain survives removing the single best year (≥ 0);
- kill: if 2026 supplies > 50% of the gain → FAIL;
- slippage stress: 2 ticks on stop exits and 4 ticks on flatten exits (applied to the runner share
  `slip_frac` for runner trades, full position otherwise), ON ≥ OFF in IS and HO;
- reported, not gating: max consecutive losses, worst 3 months, gains by period IS | 2023-H2 | 2024 |
  2025 | 2026 (≥ 80% from 2025-26 → "forward-only" label).

## Stage 2 (only for a stage-1 pass that also passes the tail guards)

An exit change re-times every trade, so the `skip_prob` thinning null does not apply. Null used:
**paired-night stationary bootstrap**. For every trading night (fill date of a trade shifted +8h, so a
20:00-00:00 Asia night is one key) take D_n = net R ON − net R OFF (0 where a run has no trade). Centre D
(subtract its mean), resample with a stationary bootstrap (mean block 5 nights, 5,000 draws, numpy
default_rng seed 0), k = draws whose sum ≥ the observed ΣD; p = (k+1)/(5000+1). Pooled and per half
(each half bootstrapped on its own nights).
Pass: p ≤ .05 pooled AND ≤ .10 in each half, AND the cousin's gain over OFF has the same sign (positive)
as the primary's in both halves (F1c for F1, F2c for F2).
Then (not done here): reserve sign-check, live-sizing question (f = 2/3 needs 3 contracts — 3 NQ or 3 MNQ;
MNQ makes the friction ratio ~10× worse), trader question on the runner.

## Per-trade files (for the family-wise bootstrap)

For every cell: `runs/<cell>.csv` (t27_c1 `--trades-out`: fill_dt, exit_dt, side, market, …, rr,
outcome, exit_kind, setup_dt, net_rr) and the paired-night file `pernight_<cell>.csv`
(night, market, half, net_off, net_on, diff).

## Verdict wording

`T37.F<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition, base S6 cell, window 2020-01-01 →
2026-10-01: numbers. Not tried: … Next: …` A failure means only that this definition, on this base, over
this window, did not pass. Nothing is adopted; no S-version.
