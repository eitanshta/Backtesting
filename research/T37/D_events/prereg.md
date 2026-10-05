# T37-D — Pooled event calendar (brainstorm 2026-10-05 idea 8) — PRE-REGISTRATION

Written 2026-10-05 before any backtest run of this test. sha256 of this file is stored in
`prereg_sha256.txt` before the first run. Owner dir: `research/T37/D_events/` (nothing outside it is written).

## Base, window, code
- Base S6 per-market cells: `config/t31_asia.yaml` (ASIA), `config/t31_london.yaml` (LONDON),
  `config/t31_ny_noc2.yaml` (NEWYORK report row; `t31_ny_c2.yaml` also run as a second NY report row).
- Runner `scripts/t27_c1.py --keep-session` (same_bar_tp defer, bar_window friction), code v0.47.0+06ff4b3, no -dirty.
- Window 2020-01-01 → 2026-10-01; IS = fill < 2023-06-01 ≤ HO; years 2020..2026 (7). No bar ≥ 2026-10-02.

## Hypothesis (one line)
Scheduled shocks (US macro releases at 08:30 / FOMC days, mega-cap after-hours earnings, options-expiry week)
push price one way through 1m swing stops, so the S6 reversion trades taken in those windows lose; removing
them (phantom = no P&L, same trade sequence) raises net R. Honest prior: weak — every component alone was
p 0.07-0.48 in the brainstorm screens; pooling is meant to reach power, not to create an effect.

## Calendar (data, all known in advance → live-safe; built by `scripts/build_calendar.py`)
- BLS CPI / NFP / PPI release days (08:30 ET): `research/brainstorm_2026-10-05/work/regime/r2/macro.py` strings
  (BLS archive hrefs) = `bls_release_dates.csv` with types.
- BEA Personal Income & Outlays (PCE) and GDP release days (08:30 ET): bea.gov news archive 2020-2024
  (products 476, 451), FRED release calendar (rid 54, 53) for 2025-2026. `data/bea_titles.csv`.
- FOMC scheduled decision days 2020-2026 (brainstorm list in `work/regime/features.py`), minus the two
  unscheduled 2020 emergency actions (2020-03-03, 2020-03-15), which were not known in advance.
- Mega-cap after-hours earnings: SEC EDGAR 8-K with item 2.02 for AAPL MSFT NVDA AMZN GOOGL META AVGO TSLA,
  acceptance time 16:00-20:00 ET on a weekday; report day D = the ET date. (Mechanical rule; it also catches
  a few TSLA after-hours 2.02 filings that are not quarterly results — kept, as pre-registered.)
- Options expiry: 3rd Friday of each month; opex week = Sunday 18:00 ET before → that Friday 18:00 ET.

## Flag definitions (ext_flags matched on the SETUP-CANDLE time, half-open)
Primary pooled flag F (file `flags/pooled.csv`, all labels):
1. `macro_am`: [D 07:00, D 09:30) both sides, D ∈ CPI ∪ NFP ∪ PPI ∪ PCE ∪ GDP ∪ FOMC (weekdays). Touches London only.
2. `earn_night`: [D 16:00, D+1 02:00) both sides, D = mega-cap after-hours report day. Touches Asia only.
3. `opex_short`: opex week, side short only. Touches every market.
F = 1 ∪ 2 ∪ 3. Each market's cell sees whatever part of F falls in its window.

Arm B flag (Asia only, `flags/armB_1.00.csv`): on earnings nights D, move = close(16:59 bar) − close(15:59 bar)
(NQ halts 17:00-18:00, so this is the 16:00→17:59 move); ATR = mean true range of the 14 clock-hour bars
ending at 16:00 on D. If |move| > 1.00 × ATR, flag the side that FADES the move (move up → short, down → long)
for setups in [D 16:00, D+1 02:00). One value: 1.00.

## Cells
| cell | role | market(s) | engine settings |
|---|---|---|---|
| OFF | base | ASIA, LONDON, NY-noc2, NY-c2 | none (must reproduce S6: Asia 1044t +72.3R, London 1053t +51.4R) |
| A-ph | **primary** | ASIA, LONDON, NY | filter_action=phantom, ext_flags_file=flags/pooled.csv |
| A-sk | primary (skip form) | ASIA, LONDON, NY | filter_action=skip, same file |
| A-ft | cousin of A-ph | ASIA, LONDON, NY | same flag matched on FILL time instead of setup time (macro: fill in [D 07:00, D 09:30); earn: fill in [D 16:00, D+1 02:00); opex shorts: fill in opex week) — computed on the OFF trade list (phantom keeps the sequence, so it is exact) |
| B-ph | primary (Arm B) | ASIA | filter_action=phantom, ext_flags_file=flags/armB_1.00.csv |
| B-0.75 | cousin of B-ph | ASIA | same with 0.75 × ATR (`flags/armB_0.75.csv`) |
Component rows (`macro_am`, `earn_night`, `opex_short` separately) are reported ONLY after the pooled verdict,
as diagnostics (phantom-null --labels), never as new verdicts.

## Power pre-check (protocol idea 6), computed from the OFF trade list before reading any ON number
null SD ≈ 0.98·√(q(1−q)N) (R), q = flagged fraction of the market's N trades. Required detectable gain
= 2 SD above the null mean (−q × base net). The implied flagged-trade R/trade needed is recorded per market and
half, set against the brainstorm priors (macro London −0.083 vs +0.099; opex short veto +6.9 / +5.9; earnings
shorts −0.052). If below 2 SD at the prior effect: labelled UNDERPOWERED and still run ONCE (task order).

## Pass rules (per market; RULE 3)
Stage 1 (each primary cell, vs OFF): (a) net ≥ OFF in IS and HO within 3R tolerance and strictly better in one;
(b) ≥ 4/7 years with ON net ≥ OFF net; (c) gross R/trade of ON > 0. NY counts only if it makes NY net-positive
in both halves.
Stage 2 (only for stage-1 passes): (a) trade-matched phantom null (`sweep_tools.py phantom-null`, strata
market×side×half, net metric, 5000 draws, seed 1): p ≤ .05 pooled and ≤ .10 in IS and HO; for the skip form also
the in-engine `skip_prob` null at q = 1 − installed_ON/installed_OFF, 25 seeds, same p thresholds; (b) cousin
same sign (gain > 0) in both halves; (c) vol24 kill: within OFF-trade vol24 terciles (per market, full-sample
cut points), flagged mean net R − unflagged mean net R must be < 0 in ≥ 2 of 3 terciles, else KILLED (the flag
is a volatility proxy); (d) tail check: gain must survive removing the single best year.
Also reported (not gates): max drawdown per half ON vs OFF, WR, long/short, gain by period IS | 2023-H2 | 2024 |
2025 | 2026 (≥ 80% from 2025-26 → forward-only label).

## Verdict wording
"T37-D / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition, base S6, window 2020-01-01→2026-10-01".
A failure is "this definition, on this base, over this window, did not pass" — never dead/closed.
Nothing is adopted; no S-version; config/current.yaml untouched.

## Outputs
Per cell: t27_c1 JSON, trades csv (with net_rr), phantoms csv; per-trade file `out/pertrade_<cell>.csv` with
fill_dt, side, market, net_off, flag (0/1), net_on (= net_off if unflagged, 0 if phantom-flagged) for the
family-wise bootstrap. RESULTS.md holds every table.
