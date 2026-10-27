# WORK ORDER #1 — T48: base check, features, flag files, definition samples, power (NO OUTCOMES)

Issued 2026-10-27 by the Fable work manager. Executor: main Claude. Pre-registration: `PREREG.md` (§0-§3 binding).
Working folder: `research/T48_backlog_leftovers/` (make `features/ flags/ defsample/ power/ results/`). Python:
`.venv/bin/python` from the repo root. Reserve: never load bars ≥ 2026-10-02 (assert it, print the last bar). No engine
change, no version bump (nothing under `src/ scripts/ config/` is touched; research scripts live in this folder).

**Hard rule for this order:** no script may read `net_rr, rr, outcome, exit_kind, tp, stop, bars_held` of any base
trade, and nothing may print or aggregate an outcome of a flagged set. Allowed columns of the OFF lists: `setup_dt,
fill_dt, exit_dt, side, market, entry, r, vol24`. Of `research/T37/C_tilts/pertrade/C4P*.csv` read ONLY `setup_dt,
side, size_raw`; of `research/T37/A_stopcap/runs/PH_k200_*_ph.csv` ONLY `fill_dt, side, setup_dt`. The only tool
allowed to touch net R is `scripts/power_check.py` (base distribution + flagged COUNTS). Scoring is WO#2+.

## Step 0 — base-list check (`results/base_check.json`)
1. Record HEAD (expect e6de1bf or later, v0.53.0). `git status --porcelain -- src scripts config` must be empty.
2. Identity re-run at HEAD on the NY-c2 cell (the T48.1 verdict row; T46 spot-checked London, T47 Asia):
   `scripts/t27_c1.py --cell T48_base_ny_c2 --config config/t31_ny_c2.yaml --keep-session --output <scratch>/base_ny_c2.json
   --trades-out <scratch>/base_ny_c2.csv`; `diff` against `research/T45_range_used/runs/OFF_ny_c2.csv` → byte-identical;
   stamp clean (no `-dirty`); 1,772 trades; last bar < 2026-10-02 printed. Not identical → stop and report.
3. Same-trades check of the T37 origin lists vs the T45 lists, on `(fill_dt, side, setup_dt, r)` only:
   `research/T37/C_tilts/runs/OFF_{asia,london,ny}.csv`, `research/T37/A_stopcap/runs/OFF_{asia,london,ny}.csv` vs
   `research/T45_range_used/runs/OFF_{asia,london,ny_c2}.csv` → row-for-row equal (count of differing rows = 0).

## Step 1 — T48.1 (B27) drift features and flags (`features_drift.py`)
Bars: `data/NQ_1m_10yr.csv` stitched with `data/NQ_1m_oos.csv`, keep `2019-12-01 ≤ dt < 2026-10-02` (Dec-2019 is
warm-up only). Daily close = the 15:59 bar's close per trading date (a date with no 15:59 bar → that date has no close;
report how many). `r20_D = ln(c_D) − ln(c_{D−20})`, `r10_D` likewise (20 / 10 trading days, not calendar days). For each
base trade (all three lists): `sd = date(setup_dt + 6h)`, `D` = latest close date < sd; `against20 = (long and r20 < 0)
or (short and r20 > 0)`; neutral when r20 is 0 or missing (count them). Same for `against10`.
Write `features/features_drift_{ASIA,LONDON,NEWYORK}.csv` with `setup_dt, fill_dt, side, market, sd, D, close_D,
close_D20, close_D10, r20, r10, against20, against10, with20` (with20 = the opposite non-neutral state).
Flags (one row `[S, S+1min)` per flagged trade, side = the trade's side, label = stem): `flags/B27_against20_<M>.csv`
(primary), `flags/B27_against10_<M>.csv` (cousin), `flags/B27_against20_short_<M>.csv`, `flags/B27_against20_long_<M>.csv`
(report rows). Also write `features/tilt_sizes_<M>.csv` (`setup_dt, side, size_raw` = 1.5 with / 0.5 against / 1.0
neutral) for the WO#2 tilt report row.
**T37 cross-check:** join `research/T37/C_tilts/pertrade/C4P.csv` (London), `C4P_ny.csv`, `C4P_asia.csv` on
`(setup_dt, side)` reading only `size_raw`; `against20 ⇔ size_raw == 0.5` must agree on 100 % of trades per market.
Any mismatch → print 5, stop, report (T37's r20 is the reference definition).
Counts (`results/counts.json`): per market × half × side: n, k against20, k against10, neutral; the per-year flagged
share (regime concentration); count of trades with `|r20| < 0.01`.

## Step 2 — T48.2 (B29) opex flags (`features_opex.py`)
For every month 2020-01 → 2026-09: opex Friday = the 3rd Friday; window `[Sun 18:00 before, Fri 18:00)`, the last
window's end clipped to 2026-10-02 00:00. Write `flags/B29_opex_short_LONDON.csv` (side short, label `opex_short`,
one row per week — the file is calendar-shaped, not per-trade) and assert it is row-identical to the `opex_short` rows
of `research/T37/D_events/flags/pooled.csv` (81 rows; print any difference and stop). Cousin
`flags/B29_opex_short_nonq_LONDON.csv` = the same weeks minus Mar/Jun/Sep/Dec. Report files: `B29_opex_short_q_LONDON.csv`
(quarterly only), `B29_opex_long_LONDON.csv` (side long, all weeks). The same calendar files apply to Asia and NY-c2
(report rows) — the scorer matches per list, no per-market copies needed.
Per-trade features `features/features_opex_<M>.csv` (`setup_dt, fill_dt, side, market, opex_friday, week_start,
week_end, days_to_opex, in_opex_week, opex_short, quarterly`) for all three lists. Counts into `results/counts.json`:
per market × half × side: n, k in_opex_week, k opex_short, k quarterly shorts.

## Step 3 — T48.3 (B33) cap features and flags (`features_cap.py`)
From each OFF list: `cap18 = max(18, 2.0 × vol24)`, `cap24 = max(24, 2.0 × vol24)`, `cap12 = max(12, 2.0 × vol24)`,
`ratio = r / vol24`; `flag18 = r > cap18` (primary), `flag24` (cousin), `flag12` (report), `diff_12_18 = flag12 and not
flag18` (report). vol24 == 0 → no flag (count; expected 0). Write `features/features_cap_<M>.csv` and flags
`flags/B33_cap18_<M>.csv`, `B33_cap24_<M>.csv`, `B33_cap12_<M>.csv`, `B33_diff1218_<M>.csv` (per-trade rows, trade's side).
Expected counts (manager's outcome-free read): cap18 Asia 170 (49/121), London 297 (132/165), NY 870 (410/460); cap24
Asia 94 (16/78), London 157 (55/102), NY 560 (244/316); cap12 Asia 317, London 538, NY 1,321. Report any difference.
**Overlap with T37.A (outcome-free):** join `flag12` and `flag18` sets with `research/T37/A_stopcap/runs/PH_k200_<m>_ph.csv`
on `(fill_dt, side)` (read only `fill_dt, side`): n1, n2, intersection, Jaccard per market → `results/overlap.json`.
Also the ratio histogram (r/vol24 in 0.5 steps, counts only) per market × half.

## Step 4 — flag/feature agreement (`results/agreement.json`)
For every trade of every list and every flag file written above: `ExtFlags.match(side, setup_dt)` (via
`src.ext_flags.load_ext_flags`) equals the features column; 0 mismatches (adapt `research/T46_ttrades_playbook/wave1/check_agree.py`).
For the B29 calendar files also assert that no London setup sits exactly on a window boundary (count of setups with
`setup_dt == week_start` or `== week_end`).

## Step 5 — definition samples (executor reviews on the user's behalf, BY CODE)
`scripts/definition_sample.py --n 10 --seed 1`:
- B27: `--features features/features_drift_NEWYORK.csv --flag-col against20 --value-col r20 --out defsample/definition_sample_B27_NY.csv`
  and the London file. Pre-fill `note` with `side, D, close_D, close_D20`. By-code check: an independent plain loop
  (no pandas merge_asof; iterate the raw CSV rows, collect the 15:59 closes, walk back 20 closes) for the 20 rows;
  assert D < sd, the D 15:59 bar's time < setup_dt, and the sign.
- B29: `--features features/features_opex_LONDON.csv --flag-col opex_short --value-col days_to_opex --out
  defsample/definition_sample_B29_LONDON.csv`. By-code check: recompute the 3rd Friday and the window with plain
  `datetime` arithmetic (not `build_calendar.py`) for the 20 rows.
- B33: `--features features/features_cap_LONDON.csv --flag-col flag18 --value-col r --out defsample/definition_sample_B33_LONDON.csv`
  (and Asia). Pre-fill `note` with `vol24, cap18, ratio`. By-code check: for the 20 rows recompute vol24 at the fill
  bar from the raw bars (TR = max(h−l, |h−prev_c|, |l−prev_c|), mean of the last 1,440 TRs ending at the fill bar AND
  the variant ending at the bar before it); report which variant matches the csv `vol24` to ±0.01 for all 20 (that is
  documentation of the engine's window); confirm `flag18`.
Record in `definition_review.md` per entry: k/20 matched, every "n" on a FLAGGED row with the reason (= a definition
bug → fix → regenerate, say so), anything genuinely ambiguous (goes to the user), and the line **"checked by the main
session on the user's behalf, by code, <date>; the TradingView visual check was NOT done"**.

## Step 6 — power statements (`power/`)
`scripts/power_check.py --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/<STEM>_<M>.csv --reps 300
--draws 2000 --seed 1 --save power/<STEM>_<M>.json` (stdout → `power/<STEM>_<M>.log`) for:
- B27: `B27_against20` × {london, ny_c2} (judged) and asia (report); `B27_against10` × {london, ny_c2};
- B29: `B29_opex_short` × london (judged), asia, ny_c2 (report); `B29_opex_short_nonq` × london;
- B33: `B33_cap18` × {asia, london, ny_c2}; `B33_cap24` × {asia, london, ny_c2}.
Report per cell × ALL/IS/HO: n, k, noise SD(G), analytic MDE G / gap R/t / WR pts, shift-0 rate, full-rule MDE (gap,
G) and the PREREG §1.5 label (27R yardstick; 27-54R underpowered; > 54R or not reached → sign row).

## Step 7 — overlaps (outcome-free; `results/overlap.json`)
- B27 against20 NY vs T46 A2-NY (`research/T46_ttrades_playbook/wave1/flags/A2_NEWYORK.csv`, matched per trade via
  ExtFlags on the NY-c2 list): n1, n2, intersection, Jaccard, expected-if-independent (family bookkeeping for the NY leads).
- B27 against20 London vs B29 opex_short London; B33 cap18 vs B27 against20 per market (independence of the three tests).

## Return to Fable (raw, no verdicts, no outcomes)
1. Step 0: HEAD, stamp, identical yes/no, last bar; T37-vs-T45 same-trades result per list.
2. Counts table: stem × market → k IS / HO (side split), share; B27 neutral counts, per-year flagged share, |r20| < 0.01
   count; B29 boundary count; B33 expected-vs-found counts, ratio histogram.
3. T37 cross-checks: B27 size_raw agreement (per market, %), B29 pooled.csv row identity, B33 Jaccard vs PH_k200.
4. Agreement: files checked, mismatches.
5. Definition review tally per entry (k/20, flagged "n"s and what changed, ambiguities, the by-code line; B33: which
   vol24 window variant matched).
6. Power table per cell × ALL/IS/HO with the label.
7. Overlap table.
8. Paths of every file written; anything that deviated from this order and why.
