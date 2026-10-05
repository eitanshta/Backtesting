# T37.E — Yen carry / BoJ Asia long veto (brainstorm 2026-10-05 idea 9) — PRE-REGISTRATION

Written 2026-10-05 before any backtest run. sha256 of this file is stored in `prereg_sha256.txt`
before the first run. Nothing here is changed after that; anything added later goes in RESULTS.md
as an addendum marked as such.

## Base, window, code
- Base S6, per-market cells `config/t31_asia.yaml` (rule cell), `config/t31_london.yaml`,
  `config/t31_ny_noc2.yaml` (NY reference row). `same_bar_tp: defer` (t27_c1 default), `--keep-session`.
- Window 2020-01-01 → 2026-10-01 (t27_c1 default end 2026-10-02, reserve assert). IS < 2023-06-01 ≤ HO.
- Code v0.47.0+06ff4b3, no `-dirty`. No code edits. Options used: `ext_flags_file`, `ext_flags_labels`,
  `filter_action` (skip | phantom), `skip_prob`/`skip_seed` (null).

## Hypothesis (one line)
Asia-session (20:00-00:00 ET) LONG sweep-reversions do worse on nights in a yen-appreciation /
carry-unwind tape or on Bank of Japan decision nights, because Tokyo de-risking flow makes sweeps of
lows continue instead of revert. Removing those longs raises Asia net R.

## Definitions (causal, fixed)
Night D = the ET session that opens at calendar day D 18:00. Flag interval = `[D 18:00, D+1 18:00)` ET,
side = long, matched on the setup-candle time (engine `ext_flag` gate). Only the Asia cell is run with
the flag, so it acts only on Asia (20:00-00:00) longs.

1. **yen_dn2_5d** (driver A): USDJPY = FRED DEXJPUS (noon NY buying rate, JPY per USD).
   Let t = the last DEXJPUS observation dated <= D-1 (prior day, live-safe: the D-1 noon rate is
   observable >= 30h before the D 20:00 window; FRED itself publishes H.10 weekly, so live must read
   the same noon/close quote from a real-time source — logged as a live note, not a backtest issue).
   r5 = DEXJPUS[t] / DEXJPUS[t-5 observations] - 1. Flag night D when **r5 <= -0.02** (yen up >= 2%).
2. **boj_night** (driver B): BoJ Monetary Policy Meeting decision dates (Tokyo date of the policy
   statement, boj.or.jp schedule/minutes list, including the 2020-03-16 and 2020-05-22 unscheduled
   meetings). The statement is released around 11:30-13:00 JST = ~21:30-00:00 ET of the previous
   calendar day, i.e. inside the Asia window of night D = Tokyo date - 1 day. Flag that night D.
   Known in advance (schedule published a year ahead) → live-safe.
3. **PRIMARY flag** = yen_dn2_5d OR boj_night (labels `yen_dn2_5d,boj_night`).
4. **COUSIN** (named in advance, the only other value) = yen_dn3_5d OR boj_night (r5 <= -0.03).
5. No threshold search. No other value of the 5-day window, the threshold or the night offset is run.
   Driver-only rows (yen_dn2_5d alone, boj_night alone) are REPORT ROWS (diagnostic, no verdict),
   computed off the base trade list with the phantom-null tool (no engine run).

## Cells
| cell | role | config | engine options |
|---|---|---|---|
| OFF-asia / OFF-london / OFF-ny | base | t31_asia / t31_london / t31_ny_noc2 | none |
| P-phantom | primary | t31_asia | filter_action=phantom, labels yen_dn2_5d,boj_night |
| P-skip | primary | t31_asia | filter_action=skip, same labels |
| C3-phantom | cousin | t31_asia | phantom, labels yen_dn3_5d,boj_night |
| C3-skip | cousin | t31_asia | skip, same |
| report rows | report-row | base trades | phantom-null on yen_dn2_5d alone, boj_night alone; same primary flag applied to London and NY longs (diagnostic: is any effect Asia-specific?) |

London and New York under the rule as defined (Asia-only) are unchanged = OFF; their rows are reported.

## Power pre-check (protocol idea 6, item 1)
For the flag removing fraction q of the N Asia trades (all Asia trades; the null stratifies by side),
null SD of the gain ≈ 0.98·sqrt(q(1-q)N) R. Computed from the flag coverage on the OFF trade list
(counts only, before reading any flagged R). Report the minimum detectable per-trade effect at 2 SD:
mean R of flagged trades must be <= (base mean) − 2·SD/n_flagged. Per the brainstorm the run goes
ahead even if under-powered (full pool, per-year signs), and an under-powered result is labelled so.

## Pass rules
**Stage 1 (each primary cell, Asia):** all of
1. Asia net ON >= OFF − 3R in IS AND in HO, and strictly better (> OFF) in at least one half;
2. >= 4/7 calendar years (2020..2026) not worse ("not worse" = year net ON >= year net OFF);
3. gross R/trade of ON > 0.
London and NY rows must be unchanged (they are by construction; verified).
Phantom: ON = booked net R (base sequence minus flagged trades). Skip: ON = engine run net R.

**Stage 2 (only for a stage-1 pass):**
- Phantom arm: trade-matched phantom null (`sweep_tools.py phantom-null`, 5000 draws, seed 1,
  strata market,side,half): p <= .05 pooled AND p <= .10 in each half.
- Skip arm: in-engine `skip_prob` null on the OFF Asia cell, 25 seeds, q = 1 − installed_ON/installed_OFF;
  if the null's mean trade count differs from P-skip's by > 10%, also a trade-matched q (decisive).
  p = (k+1)/(n+1), k = seeds with net >= cell net; p <= .05 pooled and <= .10 each half.
- Cousin (C3, same arm) gain over OFF has the same sign as the primary in BOTH halves.
- Kill-check (brainstorm): effect must not vanish within vol24 terciles (flagged-minus-unflagged long
  mean R reported per vol24 tercile; "vanishes" = sign flips in >= 2 of 3 terciles).
- Protocol item 4 (period split) reported: gain by IS | 2023-H2 | 2024 | 2025 | 2026; >= 80% from
  2025-26 → "forward-only".
Everything that passes is at most "stage-2 pass, forward-reserve candidate". Nothing is adopted.

## Measured and reported
Per cell × market (Asia/London/NY) × IS/HO/per year: trades, WR, net R, max drawdown (IS, HO, all);
long/short split; flagged counts; per-trade file (fill_dt, side, market, net_off, net_on/flag).

## Honest prior
Low-to-moderate. Mechanism is plausible (2024-08-05) but the 5-8% coverage of ~520 Asia longs gives
~25-45 flagged trades: only a large effect (~−0.3 R/trade or worse) is detectable. Expected: under-powered.
A fail is "this definition, on S6, over 2020-01 → 2026-10-01, did not pass".
