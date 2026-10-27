# WORK ORDER #4 — (A) T48.3-NY confirmation rows, (B) score T48.2 (B29)

Issued 2026-10-27 by the Fable work manager after the T48.3 verdicts (VERDICTS.md). Executor: main Claude. Return RAW
numbers only. Folder `research/T48_backlog_leftovers/`; `.venv/bin/python` from the repo root. **No engine change, no
new option, no version bump** — the engine confirmation uses the existing `filter_action: phantom` + `ext_flags_file`
path (v0.47.0) with the already-written flag file. Rulings on the main session's questions: the `max_r_vol_floor`
build is NOT ordered (NY is not traded; the flag-file form is exact and the engine can run it as is; the option is a
separate numbered test only if a live NY deployment is ever on the table); the arm-vs-fill timing needs no separate
check (cap12 fill-time vs T37.A arm-time Jaccard .93-.96 — the cap floor, not the timing, is what changed; the
arm-only NY set +42.5R is recorded).

## Part A — T48.3 / NEW YORK confirmation (post-hoc report rows, labelled so; the verdict is already written)

A1. **Engine phantom identity (mechanics check, no code).**
`scripts/t27_c1.py --cell T48_cap18_ny_c2 --config config/t31_ny_c2.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T48_backlog_leftovers/flags/B33_cap18_NEWYORK.csv --output results/engine_cap18_ny.json
--trades-out results/engine_cap18_ny.csv --phantoms-out results/engine_cap18_ny_phantoms.csv` (adjust the `--set`
syntax to what `t27_c1` accepts; print the stamp — must be clean, v0.53.0 — and the reserve assertion). Expect: booked
902t +47.9R (IS +23.1 / HO +24.7), phantoms 870t −86.3R; booked ∪ phantoms = the base list trade by trade (join on
`fill_dt, side`; 0 missing, 0 extra); phantom column = `ext_flag:…`. Report any difference.

A2. **Absolute-cap confound row** (`flags/B33_abs18_NEWYORK.csv`: R > 18 regardless of vol24; also `B33_abs24`): score
with `score.py --market NEWYORK --flags flags/B33_abs18_NEWYORK.csv --cousin flags/B33_abs24_NEWYORK.csv --null both
--save results/score_B33_abs_NEWYORK.json`. Also the **vol-only inside the floor** row: R > 2·vol24 AND 18 < R (= cap18
itself) vs R > 18 AND R ≤ 2·vol24 (`B33_abs18_notvol_NEWYORK.csv`: wide in points but NOT wide for the vol) — its G and
p tell whether the vol-relative clause removes losers the absolute cap would keep. Counts per half for each file.

A3. **Width-bucket table by half** for NY (counts, net, R/t, WR): R in 12-18 / 18-21 / 21-24 / 24-30 / 30+ × {all,
flagged by cap18, flagged by abs18}, IS and HO separately — the "18-24 pt" concentration at finer resolution.

A4. For the ledger: the per-year flagged share (cap18, NY) and the share of NY-c2 trades in the 18-24 bucket per year.

## Part B — score T48.2 (B29): London opex-week shorts

B1. `score.py --market LONDON --trades research/T45_range_used/runs/OFF_london.csv --flags flags/B29_opex_short_LONDON.csv
--cousin flags/B29_opex_short_nonq_LONDON.csv --report quarterly=flags/B29_opex_short_q_LONDON.csv
--report opex_long=flags/B29_opex_long_LONDON.csv --null both --save results/score_B29_LONDON.json`.
Report rows for Asia and NY-c2 with the same calendar files (`--market ASIA` / `--market NEWYORK`, primary flag only,
`--null strat`, save).

B2. Diagnostics (`diag_B29.py`, `results/diag_B29.json`), London primary: G by period and share from 2025-26; G per
year; top-5 % share; dd per half ON vs OFF; flagged vs kept R/t and WR; G by day-of-week of the setup (Mon..Fri) and
by `days_to_opex` (4..0) — shape inside the week; the T37.D component numbers beside it (124t −9.1R, IS −5.0 / HO −4.1,
p .062 / .081 / .195) — must reproduce.

## Return to Fable (raw)
1. A1: stamp, reserve line, booked n / net per half, phantom n / net, join result.
2. A2: scorer blocks for abs18 (primary), abs24 (cousin), abs18_notvol (report), with counts; A3 bucket table; A4 shares.
3. B1: scorer blocks (London primary, cousin, two report rows; Asia and NY report rows); B2 tables.
4. File paths; deviations.
