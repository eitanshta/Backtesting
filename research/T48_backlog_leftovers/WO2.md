# WORK ORDER #2 — score T48.1 (B27): phantom veto of against-20-day-drift trades, London + New York

Issued 2026-10-27 by the Fable work manager after the WO#1 gates (PREREG §7, VERDICTS gate record). Executor: main
Claude. Return RAW numbers only — no verdict, no pass/fail wording. Folder `research/T48_backlog_leftovers/`;
`.venv/bin/python` from the repo root. No engine run, no engine change, no version bump. Nothing from T48.2 / T48.3 is
scored in this order (their flagged outcomes stay unseen).

## Step 1 — primary + cousin + report rows (scorer unchanged)
Run `research/T46_ttrades_playbook/wave1/score.py` (as is; do not edit it) with `--null both` (strat = the judged
null; unstrat reported to show the side-composition effect) and `--save`:
```
.venv/bin/python research/T46_ttrades_playbook/wave1/score.py --market LONDON \
  --trades research/T45_range_used/runs/OFF_london.csv --flags flags/B27_against20_LONDON.csv \
  --cousin flags/B27_against10_LONDON.csv \
  --report against_short=flags/B27_against20_short_LONDON.csv --report against_long=flags/B27_against20_long_LONDON.csv \
  --null both --save results/score_B27_LONDON.json | tee results/score_B27_LONDON.log
```
Same for `--market NEWYORK` (NY-c2 list; the market string must start with `NEWYORK` so the scorer applies the ON > 0
clause) and `--market ASIA` (report row). Paths relative to the T48 folder as written above (or absolute).

## Step 2 — tilt report row (reproduction check of T37.C4P; no null)
`tilt_rescore.py`: for each market, sizes from `features/tilt_sizes_<M>.csv` (1.5 with / 0.5 against / 1.0 neutral,
joined on `setup_dt, side`), `s_norm = s / mean(s over the market's trades, full window)`; report normalised net R
ALL / IS / HO and the gain vs base. Must reproduce T37 to ±0.1R: London +77.5 (IS +32.0 / HO +45.5), NY +13.2 (−6.1 /
+19.3), Asia +62.0 (27.7 / 34.3). A mismatch → report it, do not "fix" anything.

## Step 3 — diagnostics for the two judged markets and Asia (`diag_B27.py`, `results/diag_B27.json`)
On the primary flag per market: G by period IS | 2023-H2 | 2024 | 2025 | 2026 and the share of G from 2025-26; G per
year; the top-5 % flagged trades' (by |net R|) share of G; max drawdown per half of the ON (kept) cumulative net R
vs OFF; flagged vs kept R/t and WR per side; the contribution to G of trades with `|r20| < 0.01`; the flagged share
per year (regime concentration, from counts). For NY also: ON net per half and the long/short split of the kept set.

## Return to Fable (raw)
1. Per market (LONDON, NEWYORK, ASIA): the scorer's printed block — base, primary (ALL/IS/HO: n_flag, flag_net, flag WR,
   G, ON, kept WR, R/t flagged / kept; years; kept gross/t; stage1 / stage2 booleans as the scorer prints them —
   they are inputs, I write the verdict), `p_strat` and `p_unstrat` with the post-hoc reverse p, side blocks;
   cousin block + `cousin_ok`; the two report rows.
2. The tilt reproduction table (3 markets × ALL/IS/HO, T37 reference beside it).
3. The diagnostics table of step 3.
4. File paths; deviations, if any.
