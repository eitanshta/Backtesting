# T37.A — Stop-width cap (`max_r_vol_mult`) on S6 — RESULTS

Pre-registration: `prereg.md`, sha256 `e0ca7d67a42472290d672a8edda346c102163c861e384468d7eca7026b269bf1`
(computed before the first run, `prereg_sha256.txt`). Code `v0.47.0+06ff4b3` on every run (no `-dirty`);
window 2020-01-01 → 2026-10-01 (last bar loaded 2026-10-01 19:47; reserve untouched); `t27_c1 --keep-session`,
same_bar_tp defer. Cells: Asia `t31_asia`, London `t31_london`, New York `t31_ny_c2`.

## Verdict (per the pre-registered rule)

**Nothing passed stage 1 in any market.** That holds for both arms (skip and phantom) and all three
cap values (1.75, 2.0 and 2.5). Stage 2 was pre-registered only for stage-1 passes, so the in-engine
skip_prob nulls were not run. The installed-ratio null would have been degenerate anyway: q_inst = 0.000
in every cell, because the cap rejects at the arm step, after the setup is installed. The phantom
trade-matched null costs no engine run, so it was run on every phantom cell as a diagnostic.

- T37.A / ASIA / skip and phantom: DID NOT PASS. At max_r_vol_mult=2.0 on the S6 Asia cell, 2020-01..2026-10:
  skip 734t, +66.7R (IS +27.9 / HO +38.7) and phantom 704t, +66.3R (IS +29.0 / HO +37.3), against OFF 1044t,
  +72.3R (IS +32.8 / HO +39.4). IS is beyond the 3R tolerance in the skip arm (-4.9), and in the phantom
  arm IS (-3.8) is beyond tolerance with HO (-2.1) inside it. Only 3/7 years are not worse. The 340
  trades the cap removes carry +5.9R net, so they are not zero-edge losers.
- T37.A / LONDON / skip and phantom: DID NOT PASS. At 2.0: skip 505t, +44.2R (IS +18.2 / HO +26.1) and
  phantom 491t, +42.5R (IS +20.3 / HO +22.2), against OFF +51.4R (IS +25.9 / HO +25.5). IS is -7.7 / -5.6;
  4/7 years. The removed trades (53% of all) carry +9.0R net.
- T37.A / NEW YORK: DID NOT PASS. The NY rule needs net-positive in both halves. Best at 2.0 phantom:
  IS +7.4 / HO -2.1, against OFF -24.6 / -13.8. The cap removes 77% of NY trades (-43.7R).
- Cousins: in Asia, both cousins are worse than 2.0 (1.75 at -26R, 2.5 at -14R), so the response is
  non-monotone with 2.0 the least bad, as in the brainstorm re-score. In London the response is
  monotone in k (-32.5, -9.0, +3.7R): the looser the cap, the closer to the base. London k=2.5 skip
  is +0.5 IS / +4.1 HO but only 3/7 years, so it fails criterion 2. It is a cousin, not the primary.
- Power pre-check (protocol idea 6): the null SD of about 15.6R per market was above the brainstorm's
  expected effect (1.1-1.4 SD), so the test was under-powered before it started. Even so, the
  observed effect has the wrong sign in absolute terms.

The removed trades have below-average edge but not negative edge. Against matched random removal, the
phantom-null gain is 2.0 Asia -5.9R vs null mean -26.7R (p 0.076) and 2.0 London -9.0R vs -28.3R
(p 0.117). That "better than random removal" signal is the brainstorm's re-score finding, and it does
reappear here at a weaker level. It does not turn into a gain over the base, which is what stage 1
requires and what deploying the rule would deliver. Substitution in the skip arm is small: 30 Asia
substitutes at +0.3R and 14 London at +1.8R.

Plain language: capping the stop at 2x recent volatility throws away about a third of Asia trades and
half of London's. Those trades were still slightly profitable, so total R goes down a little in both
markets. On this base and over this window it did not pass.

**What was not tried:** a cap judged on the final R at the touch rather than the provisional R at the
breakout; a cap scaled to the floor, i.e. max(12, k x vol24), so the cap does not also act as a hidden
vol gate (when k x vol24 < 12, every setup fails both the 12-pt floor and the cap; that covers 109/340
of the Asia and 227/562 of the London phantoms at 2.0); a different vol measure (tr120, pdr); a cap
used as a size reducer (0.5x) instead of a skip; a cap on NY scoped together with other NY rules.
**Next:** the floor-relative cap above is the definition that separates "wide stop" from "low-vol
night". It needs no code (`max_r_vol_mult` only, with the floor moved accordingly), but it is a new
numbered test with its own pre-registration. The drawdown reduction at 2.0 (below) is worth recording
for a risk-budget view, not as an edge.

## Positives (honest strength)
- Asia k=2.0 roughly halves max drawdown: 22.7R → 10.8R (skip) / 11.7R (phantom); HO dd 15.2 → 10.8.
  Gross R/trade rises from +0.086 to +0.107 / +0.111, and WR from 54.6 to 55.7 / 55.9. 2023, the bad
  Asia year, goes from -10.9 to -2.1. The cost is -5.6R / -5.9R total.
- London k=2.0 lowers drawdown from 22.8 to 15.7, raises gross/t from +0.065 to +0.105, and turns 2023
  from +6.4 into -1.2. The cost is -7.2R / -9.0R.
- Friction is a real lever. At 2.0 the friction saved is +4.7 to +5.3R in Asia and +8.2 to +8.4R in
  London, about 31% and 50% of base friction, yet the gross R removed is larger.
- NY: the cap cuts the NY loss from -38.4R to between -4.1 and +5.3R at k=2.0. Phantom-null IS p at
  1.75 is 0.024, but HO is weak (p 0.74), and NY has no accepted rule.

## Mechanics checks
- OFF reproduces S6: Asia 1044t, 54.6%, +72.3R (IS 32.8 / HO 39.4); London 1053t, 53.6%, +51.4R (25.9 / 25.5).
  NY c2 1772t, -38.4R (T36: the same).
- `smoke.py` / `smoke_out.txt`, Jan-Mar 2024 Asia at k=2.0: the option fires (4 `above_vol_cap` rejections
  in skip; 3 vol_cap phantoms in phantom mode). R > 2 x vol24, with vol24 recomputed independently from the
  raw bars at the breakout bar, holds on 3/3. booked + phantoms == OFF trade-for-trade.
- Full window: in every phantom cell, booked + phantoms == OFF (asserted in `analyze.py`, keyed on fill_dt and side).
- Only 3 Asia trades in Q1 2024 is not a bug. The 12-pt floor admits few setups on low-vol nights
  (Asia 2023 has 25 trades).
- The brainstorm said "removes 42%"; in-engine it is 33% in Asia, 53% in London and 77% in NY at 2.0.
  The brainstorm re-score used fill-time values on the pooled set; the engine judges the provisional R
  at the breakout bar.

## Tables

### ASIA

| cell | n | WR | net | IS | HO | dd | dd IS | dd HO | g/t | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | yrs ok | S1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF (S6 cell) | 1044 | 54.6 | +72.3 | +32.8 | +39.4 | 22.7 | 9.4 | 15.2 | +0.086 | +11.3 | +7.9 | +18.7 | -10.9 | +4.9 | +5.2 | +35.1 | — | — |
| SK_k175_asia | 605 | 55.0 | +46.9 | +17.3 | +29.6 | 16.4 | 6.4 | 16.4 | +0.095 | +13.0 | +4.6 | +1.7 | -2.1 | +3.7 | -4.7 | +30.6 | 2/7 | no |
| PH_k175_asia | 575 | 55.2 | +46.2 | +18.4 | +27.8 | 16.3 | 5.7 | 16.3 | +0.098 | +13.0 | +4.6 | +2.8 | -2.1 | +3.8 | -2.3 | +26.4 | 2/7 | no |
| SK_k200_asia | 734 | 55.7 | +66.7 | +27.9 | +38.7 | 10.8 | 6.7 | 10.8 | +0.107 | +10.6 | +8.5 | +11.0 | -2.1 | +4.0 | +6.5 | +28.3 | 3/7 | no |
| PH_k200_asia | 704 | 55.9 | +66.3 | +29.0 | +37.3 | 11.7 | 6.7 | 11.7 | +0.111 | +10.6 | +8.5 | +12.0 | -2.1 | +4.0 | +7.9 | +25.5 | 3/7 | no |
| SK_k250_asia | 885 | 54.5 | +58.3 | +32.6 | +25.7 | 23.5 | 7.7 | 17.6 | +0.083 | +15.2 | +5.6 | +16.5 | -7.9 | -0.1 | -4.6 | +33.6 | 2/7 | no |
| PH_k250_asia | 867 | 54.5 | +57.9 | +33.6 | +24.3 | 21.4 | 7.7 | 15.5 | +0.083 | +14.2 | +5.6 | +18.5 | -7.9 | -0.0 | -3.2 | +30.7 | 3/7 | no |

| cell | removed share | removed net R | substitutes (net) | friction share of removed | dNet = dGross + friction part | gain IS / 2023H2 / 2024 / 2025 / 2026 | phantom-null p pooled / IS / HO |
|---|---|---|---|---|---|---|---|
| SK_k175_asia | 45% (469) | +26.1 | 30 (+0.7) | 42% | -25.4 = -31.9 + +6.5 | -15.5 / +5.7 / -1.2 / -9.9 / -4.5 | — |
| PH_k175_asia | 45% (469) | +26.1 | 0 (+0.0) | 42% | -26.1 = -33.2 + +7.1 | -14.4 / +5.7 / -1.2 / -7.5 / -8.7 | 0.271 / 0.333 / 0.330 (null mean gain -35.6) |
| SK_k200_asia | 33% (340) | +5.9 | 30 (+0.3) | 31% | -5.6 = -10.3 + +4.7 | -4.9 / +5.7 / -1.0 / +1.3 / -6.8 | — |
| PH_k200_asia | 33% (340) | +5.9 | 0 (+0.0) | 31% | -5.9 = -11.2 + +5.3 | -3.8 / +5.7 / -0.9 / +2.7 / -9.6 | 0.076 / 0.120 / 0.186 (null mean gain -26.7) |
| SK_k250_asia | 17% (177) | +14.4 | 18 (+0.4) | 15% | -14.0 = -16.2 + +2.2 | -0.2 / +2.5 / -5.0 / -9.8 / -1.5 | — |
| PH_k250_asia | 17% (177) | +14.4 | 0 (+0.0) | 15% | -14.4 = -16.9 + +2.6 | +0.8 / +2.5 / -5.0 / -8.4 / -4.4 | 0.503 / 0.127 / 0.834 (null mean gain -14.3) |

### LONDON

| cell | n | WR | net | IS | HO | dd | dd IS | dd HO | g/t | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | yrs ok | S1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF (S6 cell) | 1053 | 53.6 | +51.4 | +25.9 | +25.5 | 22.8 | 22.8 | 14.9 | +0.065 | -0.2 | +18.2 | +8.1 | +6.4 | +12.2 | +12.0 | -5.2 | — | — |
| SK_k175_london | 404 | 54.0 | +23.8 | +10.0 | +13.8 | 12.6 | 12.6 | 9.8 | +0.076 | +7.8 | -2.4 | +4.6 | -1.1 | +4.5 | +8.6 | +1.8 | 2/7 | no |
| PH_k175_london | 389 | 53.5 | +19.0 | +10.0 | +8.9 | 12.6 | 12.6 | 11.9 | +0.066 | +7.8 | -1.3 | +3.6 | -1.1 | +4.5 | +6.6 | -1.2 | 2/7 | no |
| SK_k200_london | 505 | 55.4 | +44.2 | +18.2 | +26.1 | 15.7 | 15.7 | 12.6 | +0.105 | +5.5 | +2.6 | +11.2 | -1.2 | +8.3 | +16.3 | +1.5 | 4/7 | no |
| PH_k200_london | 491 | 55.4 | +42.5 | +20.3 | +22.2 | 15.7 | 15.7 | 12.6 | +0.103 | +7.6 | +2.6 | +11.2 | -1.2 | +8.3 | +14.4 | -0.4 | 4/7 | no |
| SK_k250_london | 697 | 55.1 | +56.0 | +26.4 | +29.6 | 23.8 | 23.8 | 11.8 | +0.097 | +2.0 | +16.1 | +5.5 | +0.6 | +10.8 | +12.8 | +8.2 | 3/7 | no |
| PH_k250_london | 686 | 55.1 | +55.2 | +29.4 | +25.7 | 23.8 | 23.8 | 11.8 | +0.097 | +4.1 | +16.1 | +6.6 | +0.6 | +10.8 | +10.8 | +6.3 | 2/7 | no |

| cell | removed share | removed net R | substitutes (net) | friction share of removed | dNet = dGross + friction part | gain IS / 2023H2 / 2024 / 2025 / 2026 | phantom-null p pooled / IS / HO |
|---|---|---|---|---|---|---|---|
| SK_k175_london | 63% (664) | +32.5 | 15 (+4.8) | 60% | -27.7 = -37.4 + +9.8 | -15.9 / -7.5 / -7.8 / -3.4 / +7.0 | — |
| PH_k175_london | 63% (664) | +32.5 | 0 (+0.0) | 60% | -32.5 = -42.4 + +10.0 | -15.9 / -7.5 / -7.8 / -5.3 / +4.0 | 0.480 / 0.409 / 0.541 (null mean gain -33.5) |
| SK_k200_london | 53% (562) | +9.0 | 14 (+1.8) | 50% | -7.2 = -15.4 + +8.2 | -7.8 / -6.6 / -3.9 / +4.3 / +6.8 | — |
| PH_k200_london | 53% (562) | +9.0 | 0 (+0.0) | 50% | -9.0 = -17.4 + +8.4 | -5.7 / -6.6 / -3.9 / +2.4 / +4.8 | 0.117 / 0.177 / 0.212 (null mean gain -28.3) |
| SK_k250_london | 35% (367) | -3.7 | 11 (+0.8) | 32% | +4.5 = -0.6 + +5.1 | +0.4 / -8.7 / -1.4 / +0.8 / +13.4 | — |
| PH_k250_london | 35% (367) | -3.7 | 0 (+0.0) | 32% | +3.7 = -1.6 + +5.3 | +3.5 / -8.7 / -1.4 / -1.1 / +11.5 | 0.073 / 0.092 / 0.208 (null mean gain -18.5) |

### NEWYORK

| cell | n | WR | net | IS | HO | dd | dd IS | dd HO | g/t | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | yrs ok | S1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OFF (S6 cell) | 1772 | 49.7 | -38.4 | -24.6 | -13.8 | 66.6 | 50.7 | 39.1 | -0.008 | +10.3 | -1.8 | -26.4 | +0.8 | +3.8 | -8.7 | -16.4 | — | — |
| SK_k175_ny | 290 | 51.2 | +1.9 | +16.1 | -14.3 | 21.1 | 6.2 | 21.1 | +0.024 | +10.5 | -0.3 | +8.1 | -2.2 | -2.5 | +2.1 | -13.8 | 5/7 | no |
| PH_k175_ny | 274 | 52.0 | +6.2 | +16.2 | -10.0 | 17.9 | 6.2 | 17.9 | +0.040 | +9.5 | +0.7 | +8.1 | -2.2 | -0.4 | +1.1 | -10.6 | 4/7 | no |
| SK_k200_ny | 429 | 50.4 | -4.1 | +6.4 | -10.5 | 23.2 | 11.5 | 19.7 | +0.007 | +12.1 | -5.5 | +1.9 | -4.3 | -3.9 | +5.8 | -10.2 | 4/7 | no |
| PH_k200_ny | 408 | 51.5 | +5.3 | +7.4 | -2.1 | 18.5 | 11.5 | 14.4 | +0.030 | +11.1 | -4.5 | +3.0 | -3.2 | -2.9 | +5.8 | -4.0 | 4/7 | no |
| SK_k250_ny | 740 | 49.5 | -18.9 | -13.5 | -5.4 | 31.5 | 23.5 | 22.1 | -0.009 | +6.3 | -8.0 | -6.4 | -5.9 | +0.1 | +6.6 | -11.7 | 3/7 | no |
| PH_k250_ny | 714 | 50.2 | -8.4 | -11.4 | +3.0 | 28.5 | 20.5 | 15.9 | +0.005 | +5.3 | -7.0 | -4.3 | -6.9 | +3.2 | +6.7 | -5.4 | 3/7 | no |

| cell | removed share | removed net R | substitutes (net) | friction share of removed | dNet = dGross + friction part | gain IS / 2023H2 / 2024 / 2025 / 2026 | phantom-null p pooled / IS / HO |
|---|---|---|---|---|---|---|---|
| SK_k175_ny | 84% (1498) | -44.6 | 16 (-4.3) | 81% | +40.3 = +20.7 + +19.6 | +40.7 / -7.5 / -6.3 / +10.8 / +2.6 | — |
| PH_k175_ny | 84% (1498) | -44.6 | 0 (+0.0) | 81% | +44.6 = +24.7 + +19.9 | +40.8 / -7.5 / -4.2 / +9.8 / +5.8 | 0.218 / 0.024 / 0.739 (null mean gain +32.6) |
| SK_k200_ny | 77% (1364) | -43.7 | 21 (-9.4) | 72% | +34.3 = +17.1 + +17.2 | +31.0 / -9.6 / -7.8 / +14.5 / +6.2 | — |
| PH_k200_ny | 77% (1364) | -43.7 | 0 (+0.0) | 72% | +43.7 = +26.1 + +17.6 | +32.0 / -8.6 / -6.7 / +14.5 / +12.4 | 0.210 / 0.152 / 0.453 (null mean gain +29.8) |
| SK_k250_ny | 60% (1058) | -30.0 | 26 (-10.5) | 52% | +19.5 = +7.3 + +12.2 | +11.1 / -7.9 / -3.8 / +15.4 / +4.8 | — |
| PH_k250_ny | 60% (1058) | -30.0 | 0 (+0.0) | 52% | +30.0 = +17.3 + +12.8 | +13.2 / -8.9 / -0.7 / +15.4 / +11.0 | 0.369 / 0.564 / 0.274 (null mean gain +23.3) |

### Cap x 12-pt floor interaction (phantoms with k*vol24 < 12 at fill, i.e. no R could pass both)

- PH_k175_asia: 168/469 phantoms had k*vol24 < 12 (net -0.4); rest net +26.4
- PH_k200_asia: 109/340 phantoms had k*vol24 < 12 (net -0.9); rest net +6.8
- PH_k250_asia: 32/177 phantoms had k*vol24 < 12 (net -2.3); rest net +16.7
- PH_k175_london: 325/664 phantoms had k*vol24 < 12 (net +4.9); rest net +27.5
- PH_k200_london: 227/562 phantoms had k*vol24 < 12 (net -0.3); rest net +9.3
- PH_k250_london: 83/367 phantoms had k*vol24 < 12 (net +15.7); rest net -19.5
- PH_k175_ny: 781/1498 phantoms had k*vol24 < 12 (net +11.2); rest net -55.7
- PH_k200_ny: 523/1364 phantoms had k*vol24 < 12 (net -1.3); rest net -42.4
- PH_k250_ny: 240/1058 phantoms had k*vol24 < 12 (net -7.1); rest net -22.9

## Files
- `runs/*.json|csv`: t27_c1 outputs per cell (trades-out has setup_dt and net_rr); `runs/PH_*_ph.csv`: phantoms.
- `per_trade/<cell>.csv`: union of OFF and ON per trade, with fill_dt, side, market, half, net_off, net_on,
  gross_off, gross_on and flag (removed | phantom | substitute), for the family-wise bootstrap.
- `nulls/pnull_PH_*.json` and `nulls/phantom_null_out.txt`: phantom trade-matched null, 5000 draws, seed 1,
  strata market x side x half.
- `stage1_summary.json`, `stage1_table.txt`, `tables.md`, `analyze.py`, `tables.py`, `smoke.py`, `jobs_stage1.txt`.
