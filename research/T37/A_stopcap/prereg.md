# T37.A — Stop-width cap (`max_r_vol_mult`) on S6 — PRE-REGISTRATION

Written 2026-10-05 before any run of this test. sha256 of this file is stored in
`prereg_sha256.txt` next to it before the first engine run. Owner directory: `research/T37/A_stopcap/`
(nothing outside it is written; no tracked file is edited; nothing is adopted).

## Source
Brainstorm 2026-10-05 (`research/brainstorm_2026-10-05/REPORT.md`) idea 1 / sweep step T1. Re-score
evidence there: vs matched random removal Asia IS +10.7 / HO +7.1, London IS +9.6 / HO +11.8, pooled
+39.3R (p 0.039), 6/7 years; removes ~42% of trades; NON-MONOTONE in the cap (1.5x +10.0, 2.0x +39.3,
2.5x +22.2, 3.0x +8.5); value 2.0 inherited from S1, untuned on S6; found in Round 2, not
family-adjusted.

## Hypothesis (one line)
A swing stop that is wide relative to recent 1m volatility (R > k x vol24 at arm time) marks setups
with ~zero edge; not taking them raises net R per market in both halves.

## Base, window, code
- Base S6 per-market cells: Asia `config/t31_asia.yaml`, London `config/t31_london.yaml`,
  New York `config/t31_ny_c2.yaml` (the NY cell used in T36; S6 does not trade NY; it is a measured row).
- `scripts/t27_c1.py --keep-session` (same_bar_tp defer, NQ costs / bar_window friction),
  window 2020-01-01 -> 2026-10-01 (last bar < 2026-10-02; the reserve assert must print).
  IS < 2023-06-01 <= HO. Years 2020..2026 (7).
- Code: v0.47.0+06ff4b3; every run's stamp must have no `-dirty`.

## Rule changed (exactly one config key per cell)
`strategy.max_r_vol_mult = k` (default 0 = off). At the breakout/arm step the provisional swing_entry R
(points) is compared with k x vol24, where vol24 = mean 1m true range over the last 1440 bars
(engine `PaperSimEngine.vol24`, needs >= 200 samples; vol24 <= 0 -> allowed). Causal: everything is
known at the close of the breakout bar. Applied in the default arm path and in `_r_gates`.
`strategy.filter_action` selects the arm:
- **skip** (deployable, existing behaviour): the setup is rejected (`above_vol_cap`), the slot is free,
  a later setup may fill (substitution).
- **phantom**: the setup runs its full lifecycle as a phantom (holds the slot, books nothing). The
  booked sequence = base minus the flagged trades; gain = -(net R of the phantoms).

## Cells (ONE value per primary; cousins fixed now)
| role | k | arms | markets |
|---|---|---|---|
| primary | **2.0** | skip, phantom (each judged on its own) | Asia, London, New York |
| cousin  | 1.75 | skip, phantom | Asia, London, New York |
| cousin  | 2.5  | skip, phantom | Asia, London, New York |
| base    | 0 (OFF) | — | Asia, London, New York |

The two arms of the primary are two primary cells (k fixed at 2.0 in both). The cousins are not
alternatives to be picked if they win: they exist only to check sign agreement. A different k is a new
numbered test.

## Measured for every cell
Per market (Asia / London / New York) x (pooled, IS, HO): trades, WR, net R, gross R/t, max drawdown;
per-year net R 2020..2026; long/short; share of trades removed (skip: 1 - n_ON/n_OFF; phantom:
n_phantom / n_OFF); friction share: friction (gross - net) carried by the removed/phantom trades as a
share of base friction, and gain split into gross-R part and friction part; gains by period
IS | 2023-H2 | 2024 | 2025 | 2026 (protocol item 4: if >= 80% of a gain is from 2025-26 -> forward-only).
Per-trade files for every cell (fill_dt, side, market, net R off/on or phantom flag) for the synthesis'
family-wise bootstrap.

## Stage 1 (per market, per arm; the project P2 rule)
ON passes in a market only if ALL hold:
1. net >= OFF in IS and in HO (3R tolerance) and strictly better in at least one;
2. >= 4/7 years not worse (0.5R tolerance per year);
3. gross R/trade of ON > 0.
New York counts only if ON makes NY net-positive in both halves.
(`scripts/sweep_tools.py judge` implements exactly this.)

## Stage 2 (only for stage-1 passes; per market, per arm)
- **skip arm:**
  (a) installed-ratio in-engine null: OFF cell with `skip_prob = q_inst`, `skip_seed 1..25`,
  q_inst = 1 - installed_ON / installed_OFF. NOTE known before running: the vol cap rejects at the
  ARM step, after install, so installed_ON ~ installed_OFF and q_inst may be ~0 (degenerate null). It is
  run and reported if q_inst >= 0.02; otherwise recorded as degenerate.
  (b) trade-matched in-engine null (DECISIVE): `skip_prob = q_tm` with q_tm chosen so the null's trade
  count matches the ON cell's (within 10%), calibrated on seeds 101-103 only (never the test seeds),
  then `skip_seed 1..25`. p = (k+1)/(n+1), k = seeds with net >= ON (pooled, IS, HO separately).
- **phantom arm:** `sweep_tools.py phantom-null --trades OFF.csv --flagged <phantoms csv>`,
  strata market x side x half, metric net, 5000 draws, seed 1.
- **Pass:** p <= .05 pooled AND p <= .10 in IS AND p <= .10 in HO, AND both cousins (1.75 and 2.5, same
  arm, same market) have the same sign of (ON - OFF) net as the primary in IS and in HO.
  The brainstorm's "kill if cousins disagree in sign in either half" is this cousin clause.
- Then (outside this test): family-wise adjustment by the synthesis over every T37 cell, reserve
  sign-check. Nothing is adopted here.

## Power pre-check (protocol idea 6 item 1)
Null SD of the gain ~= 0.98 * sqrt(q(1-q)N). With q = 0.42 (brainstorm removal share):
Asia N 1044 -> 15.6R; London N 1053 -> 15.7R; New York N ~1772 -> 20.4R (per half ~ /sqrt(2) less N,
SD ~11R). The brainstorm's matched-removal gains (Asia +17.8R, London +21.4R pooled) are 1.1-1.4 SD
-> BELOW the protocol's 2-SD bar in every market. Per the protocol this test is under-powered: a
stage-2 pass at p <= .05 needs a true effect larger than the re-score suggests, and a failure says
little about an effect of the re-score's size. The test is run anyway because it is the work order
(T1 of the sweep, config-only, cheap); this pre-check is part of the verdict wording.

## Honest prior
Low-to-moderate. Non-monotone in the re-score, k inherited from S1, 42% removal; substitution in the
skip arm is expected to eat part of the re-score gain; the phantom arm equals the re-score up to the
provisional-R vs final-R difference.

## Verdict wording
`T37.A / MARKET / ARM: PASS | DID NOT PASS — definition max_r_vol_mult=k, base S6 cell, window
2020-01-01..2026-10-01: <numbers>. Not tried: ... Next: ...` Never "dead/closed".
