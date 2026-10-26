# T46 Waves 1-2 — validation audit (WO#14 Part B, wave3 PREREG §3)

Run 2026-10-27 by an independent auditor session. Script `wave3/audit_waves12.py` (imports only `src/ext_flags.py`
and the raw-CSV loader `scripts/bar_window.load_window`; **nothing from `wave1/` or `wave2/`**; scorer, null and the
four feature recomputations written from the PREREG text). Full numbers: `wave3/audit_waves12.json`.
`wave1/flags/` was present (96 files) — **not regenerated**, no wave1 code was run.
One engine run (check 5), outputs in `wave3/audit_runs/`. Nothing outside `wave3/` was edited; nothing committed.

## Summary

| # | check | what was compared | n | mismatches / exceptions | result |
|---|---|---|---|---|---|
| 1 | Reserve never loaded | every run JSON (`last_bar`) + engine log ("last bar loaded") under wave1/, wave2/, research/results/T46/ (Wave-3 archive excluded); max datetime of every CSV | 101 run JSONs, 56 engine logs, 192 CSVs | **20 logs without the assertion line** (all `wave2/c2/runs2/*.log`, see below); 0 last_bar ≥ 2026-10-02 | PASS on dates; 20 logging exceptions |
| 2 | Stamps | code_version of every run JSON; `git diff dbf0872 7845e55 -- src scripts config`; `git show` of cc3a91c / b2c66f3 / 270e3c9 vs PREREG build specs | 101 stamps, 3 commits | 7 `-dirty` (the known Wave-1 engine confirmations); diff EMPTY; 0 files outside spec | PASS (dirt content unverifiable) |
| 3 | Scorer independence | from-scratch re-score of B2-London, A2-NY, C4-London + fresh side-stratified null seed 7 | 3 cells × (n_flag, G ×3, 7 years, years_ok, kept gross/t, p ×3) | 0 real mismatches; 1 rounding tie (A2-NY ALL G 54.68 vs 54.67, exact sum −54.6750); max \|Δp\| .017 | PASS |
| 4 | Causality from raw bars | 20 random FLAGGED London setups (5 each A3 package, A1, C3, C4; seed 7) recomputed from raw CSV bars ≤ S (+20 unflagged as a supplement) | 20 (+20) | 0 (+0) | PASS |
| 5 | Identity chain | cmp Wave-2 OFF lists vs T45; A2-NY engine confirmation re-run at HEAD | 12 lists + 1 run | 0 | PASS |
| 6 | Power sanity | every recorded shift-0 detection rate vs 2-9 % | 37 | 0 (range .020-.080; c4 NY .020 sits on the lower bound) | PASS |
| 7 | Arithmetic | ON = base + G, G = −flagged net (36 results files, primary + cousin, ALL/IS/HO); primaries recomputed from flags; 8 engine confirmations; C1-s0; B1 buckets + C2 occupancy re-added and recomputed from run CSVs | 36 files, 8 engine, 1 slice, 24 B1 rows, 16 C2 rows | 0; 2 rounding ties (≤ 0.01R) | PASS |

## Check 1 — reserve
- All 101 run JSONs: `last_bar = 2026-10-01 19:47:00` (one distinct value). All 36 engine logs that print the line say
  `last bar loaded: 2026-10-01 19:47:00`. Max datetime across 192 CSVs (trades, phantoms, flags, features, samples):
  2026-10-01 16:00. The raw data files on disk end at 2026-10-01 19:47 (`NQ_1m_oos.csv`), i.e. no reserve bar exists on disk now.
- **Exception (as found):** the 20 C2 run logs `wave2/c2/runs2/{OFF,ON,ONLY,MINAGE,ANY}_{asia,london,ny_c2,ny_noc2}.log`
  (driver `wave2/c2/run_c2.py`) contain only the summary line — no "last bar loaded" line. The driver asserts
  `bars[-1].dt < 2026-10-02` silently and writes `last_bar` to the JSON (all 2026-10-01 19:47). Dates verified, the
  printed assertion line required by §3.1 is absent.
- 45 run JSONs have no sibling log: 44 are archive copies under `research/results/T46/wave2/` (their originals and logs
  are under `wave2/`), and `wave1/base_check.json` (see "not verifiable").

## Check 2 — stamps
| stamp | run JSONs | clean | version.py at that commit |
|---|---|---|---|
| v0.47.0+7845e55-dirty | 7 (Wave-1 engine confirmations) | no | 0.47.0 ✓ |
| v0.48.0+cc3a91c | 49 (B1 runs + archive, C4 engine) | yes | 0.48.0 ✓ |
| v0.49.0+b2c66f3 | 4 (C2 `off` identity) | yes | 0.49.0 ✓ |
| v0.49.1+270e3c9 | 40 (C2 runs + archive) | yes | 0.49.1 ✓ |
| (base_check.json) | 1 | `stamp v0.47.0+dbf0872` | — |

- `git diff dbf0872 7845e55 -- src scripts config` = **EMPTY** (re-verified now; the all-path diff is 3 `dashboard/setup_review/` files).
- cc3a91c, b2c66f3, 270e3c9 each touched exactly `src/state_machine.py, src/sim_engine.py, src/version.py,
  scripts/backtest_sim.py, scripts/paper_sim.py, scripts/backtest_hybrid.py` — the files the PREREG build specs name;
  0 outside. `git diff 270e3c9 HEAD -- src scripts config` = `config/t46_c6_london_hold.yaml` only (Wave-3 Part A).
- Recorded dirt: 6 engine_confirm JSONs carry `tracked_dirty: "M research/BACKLOG_RESEARCH.md"`; B2's records it in its stamp text.

## Check 3 — scorer independence (recorded vs audit; G = −Σ net of flagged)
| cell | n_flag ALL/IS/HO | G ALL / IS / HO | per-year G 2020…2026 (years_ok) | kept gross/t | match |
|---|---|---|---|---|---|
| B2-London | 115 / 53 / 62 | −14.74 / +4.24 / −18.98 | 3.90, 1.59, −0.87, −1.33, −6.49, −5.69, −5.84 (2) | .0550 | exact |
| A2-NY (c2) | 770 / 376 / 394 | **+54.68** (rec +54.67) / +40.12 / +14.55 | 8.63, 5.08, 16.65, 0.87, 12.20, 18.57, −7.34 (6) | .0297 | exact except ALL G: rounding tie, exact decimal sum −54.6750 (recorder's float sum rounds to .67, pandas' to .68) |
| C4-London | 981 / 429 / 552 | −56.24 / −20.96 / −35.28 | 3.08, −16.28, −9.23, −8.15, −12.37, −14.30, 1.01 (2) | −.0501 | exact |

Fresh null (side-stratified: half × side strata, trade-matched counts, 2,000 draws, **seed 7**, p = (k+1)/(D+1)):

| cell | p recorded (seed 1) ALL / IS / HO | p audit (seed 7) | **Δp** | within ±.02 | supplement: 20,000 draws seed 7 |
|---|---|---|---|---|---|
| B2-London | .8336 / .1264 / .9900 | .8191 / .1294 / .9885 | −.0145 / +.0030 / −.0015 | yes | .8237 / .1369 / .9886 |
| A2-NY | .0300 / .0225 / .2794 | .0295 / .0205 / .2954 | −.0005 / −.0020 / +.0160 | yes | .0338 / .0216 / .2863 |
| C4-London | .8371 / .2414 / .9620 | .8516 / .2584 / .9615 | +.0145 / +.0170 / −.0005 | yes | .8481 / .2472 / .9649 |

## Check 4 — causality spot check from raw bars (state recomputed from `load_window` CSV bars ≤ S; flag file via ExtFlags)
Flagged sample (all 20 recomputed as flagged on the trade's side — **0 mismatches**):

| entry | setup (side) | recomputed state |
|---|---|---|
| A3 pkg | 2024-10-04 04:50 (S) | R 19948.25-20069.5, no excursion → ACC |
| A3 pkg | 2025-02-11 04:38 (S) | last excursion lo, S.c 21751.0 > R.lo 21750.25 → dir +1 |
| A3 pkg | 2025-05-16 07:44 (S) | last excursion hi, S.c 21466.0 ≥ R.hi 21436.25 → dir +1 |
| A3 pkg | 2026-06-09 03:29 (S) | last excursion hi, S.c 29612.75 ≥ R.hi 29593.0 → dir +1 |
| A3 pkg | 2026-07-20 03:12 (S) | no excursion → ACC |
| A1 | 2020-12-18 09:16 (S) | PDC 12753.0 > PD2H 12704.75 → bias +1 |
| A1 | 2022-06-14 05:35 (L) | PDC 11331.0 < PD2L 11823.0 → bias −1 |
| A1 | 2022-09-07 02:49 (L) | PDC 12020.25 < PD2L 12054.0 → −1 (P2 = Labor-Day partial TD) |
| A1 | 2024-01-05 04:29 (L) | PDC 16450.75 < PD2L 16522.0 → −1 |
| A1 | 2026-02-13 03:37 (L) | PDC 24822.0 < PD2L 25058.25 → −1 |
| C3 | 2022-09-02 02:16 (L) | up-gap 12258.5-12260.75 (t3 02:13), n_ce 1, fvg_in ✓ |
| C3 | 2023-11-14 08:46 (L) | down-gap 15794.25-15795.0 (t3 08:44), n_ce 1, fvg_in ✓ |
| C3 | 2025-01-07 07:15 (L) | up-gap 21738.0-21744.25 (t3 07:11), n_ce 1, fvg_in ✓ |
| C3 | 2025-04-29 08:10 (L) | up-gap 19494.75-19507.5 (t3 08:06), n_ce 2, fvg_in ✓ |
| C3 | 2026-09-02 03:31 (S) | down-gap 29091.5-29098.25 (t3 03:26), n_ce 1, fvg_in ✓ |
| C4 | 2023-06-22 07:23 (L) | prev-hour low 14976.0, hour low before S 14970.0 → stale |
| C4 | 2025-02-25 05:54 (L) | 21301.75 vs 21296.0 → stale |
| C4 | 2026-02-04 07:43 (S) | prev-hour high 25483.5, hour high before S 25490.5 → stale |
| C4 | 2026-02-20 08:45 (S) | 24849.5 vs 24864.0 → stale |
| C4 | 2026-06-24 07:58 (S) | 29851.0 vs 29865.0 → stale |

Supplement: 20 unflagged London setups (5 per entry, same seed) all recomputed as NOT flagged (0 mismatches). The C3
replica scans every bar from 2020-01-01 to S (prefix only) and found a live gap with S.c inside it for all 10 C3 rows.

## Check 5 — identity chain
- `cmp`: `wave2/runs/OFF_{asia,london,ny_c2,ny_noc2}.csv` (v0.48.0+cc3a91c) and `wave2/c2/runs/OFF_*.csv`
  (v0.49.0+b2c66f3) are **byte-identical** to `research/T45_range_used/runs/OFF_*.csv` (8/8). The v0.49.1 OFF lists
  (`wave2/c2/runs2/OFF_*.csv`, written by `run_c2.py` with a 16th `gate_source` column) are identical on the 15 T45
  columns, row for row (4/4; not byte-identical only because of the extra column).
- **A2-NY re-run at HEAD** (`v0.49.1+f6b745b`, clean; HEAD moved from 270e3c9 by two config-only commits adding
  `config/t46_c6_london_hold.yaml`, not read by this run; all new options at default OFF):
  `.venv/bin/python scripts/t27_c1.py --cell T46_audit_a2_ny_c2 --config config/t31_ny_c2.yaml --keep-session --set filter_action=phantom --set ext_flags_file=research/T46_ttrades_playbook/wave1/flags/A2_NEWYORK.csv --output …/wave3/audit_runs/AUDIT_a2_ny_c2.json --trades-out …_trades.csv --phantoms-out …_phantoms.csv`

| | recorded (v0.47.0+7845e55-dirty) | re-run at HEAD |
|---|---|---|
| last bar | 2026-10-01 19:47 | 2026-10-01 19:47 (log line present) |
| booked | 1002t +16.26 (IS +15.5 / HO +0.7) | 1002t +16.26 (IS +15.54 / HO +0.72) |
| phantoms | 770t −54.67 | 770t −54.67 (exact decimal −54.6750) |
| installed / gate filters | 4062 / fvg 250,543, htf_c2 16,356 | identical |
| trades CSV, phantoms CSV | — | **byte-identical** to `wave1/runs/ENGINE_a2_ny_c2_{trades,phantoms}.csv` |
| booked rows = base minus flagged (all 15 columns) | TRUE | TRUE |

## Check 6 — power sanity (shift-0 = `positive_control` shift 0, `det_null_all`, 300 reps)
37 rates (wave1 28 incl. A3-c2 and C1-s0; B1 3; C2 3; C4 3), all within 2-9 %: min .020 (C4 NY), max .080
(B2 London, C2 London). Others: A1 .037/.047/.033, A2 .050/.050/.030, A3 .043/.073/.037, A3-c2 .053/.037/.050,
A4 .037/.037/.050, A5 .050/.050/.050, B2 .047/.080/.043, B4 .063/.047/.040, C1-s0 .063, C3 .047/.063/.033,
C2 .067/.080/.073, C4 .040/.037/.020, B1 .040/.043/.053 (Asia/London/NY).

## Check 7 — arithmetic
- 36 results files (B2, C3, A3, A1, A2, B4, A5, A4, C4 × Asia / London / NY-c2 / NY-noc2), primary and cousin, ALL /
  IS / HO: ON = base + G and G = −flagged net hold everywhere (tol 0.01); n_flag IS + HO = ALL; G IS + HO = ALL;
  Σ per-year G = ALL G; base equals the file base — **0 issues**. Primary recomputed from OFF list + flag file:
  0 discrepancies except 2 rounding-level ones: A2-NY ALL G 54.68 vs 54.67 (exact tie −54.6750) and B4-NY IS ON
  −25.03 vs −25.02 (recorded ON = round(base) + round(G); audit = round(base − flagged)).
- 8 engine confirmations (B2 Asia; C3 / A3-C2 / A1 / A2 / B4 / C4 London; A2 NY): booked n/net and phantom n/net
  recomputed from the engine CSVs equal the re-score ON / flagged set, and booked rows equal base minus flagged
  row-for-row — 8/8 (e.g. B2 Asia 920t +68.73 / 124t +3.52; C4 London 72t −4.81 / 981t +56.24).
- C1-s0 slice recomputed from OFF_ny_c2: 249t −18.42 (IS 121t −0.72 / HO 128t −17.71; long 121 / short 128) = recorded.
- B1 (`results_b1.json`, 4 markets × ON/CL × price/depth): Σ bucket gains = ON − OFF within 0.02 (rounding of
  bucket gains, e.g. Asia ON −50.20 vs −50.18); Σ on_n / off_n exact; per bucket shared + only = n and gain =
  on − off. Recomputed from the run CSVs by (setup_dt, side): shared / only-ON / only-OFF counts and ON/OFF nets equal
  the JSON exactly (e.g. Asia ON 668 / 510 / 376, −50.19; London ON 746 / 400 / 307, −44.98).
- C2 (`results_c2.json`, 4 markets × ON/ONLY/MINAGE/ANY = 16): recomputed from `runs2` CSVs — shared, shared-row
  mismatches (0 everywhere), lost n/net per half, added-ifvg n/net per half, new non-ifvg, ON−OFF = parts: all equal
  the recorded values (e.g. Asia ON shared 929, lost 115t −2.28, added 306t −0.24, new 7t +1.85, ON−OFF +3.89 = parts;
  London ON lost 61t +8.10, added 279t −7.38, −13.50; NY ONLY added 659t +24.60, +62.23). In ONLY mode the recorded
  "added" excludes ifvg trades whose key also exists in OFF (Asia 42, London 32, NY 76, noc2 250) — consistent
  with the shared/lost accounting, noted as the definition used.

## Not verifiable (and why)
1. **What the `-dirty` diff of the 7 Wave-1 engine runs contained.** Only the recorded text ("M research/BACKLOG_RESEARCH.md")
   exists; the working-tree state at run time is gone. Mitigation found: the engine diff dbf0872→7845e55 is empty,
   all 7 engine CSVs satisfy booked = base − flagged row-for-row, and the A2-NY run reproduces byte-for-byte at a clean HEAD.
2. **Wave-1 HEAD identity run (dbf0872)** — only the summary `wave1/base_check.json` exists (stamp, identical: true,
   last_bar); no run JSON, log or CSV was archived, so its stamp and assertion line cannot be re-read. The later
   identity runs (v0.48.0, v0.49.0, v0.49.1) are byte-/column-identical to T45, which covers the same claim.
3. **Reserve assertion line for the 20 `c2/runs2` runs** — not printed by `run_c2.py`; the code asserts and the JSONs
   record last_bar 2026-10-01 19:47, but the printed line §3.1 asks for does not exist.
4. Scope limits (not failures): the null was re-run only for the 3 cells §3.3 names; the leak/prefix tests of Waves 1-2
   were not re-run in full (check 4 is a 20+20 spot check); the definition samples (20/20 "on the user's behalf") were not re-judged.

Observation (no claim affected): `results_b1.json` records `no_run`/`line_eq` identity mismatches for the B1 *cousin*
(`cisd_low`): Asia 8, London 8, NY-c2 15, NY-noc2 44 (VERDICTS claims 0 only for `ob_open`, which is 0 in all four
markets; the cousin's mismatches are not discussed in VERDICTS). Wave-2 PREREG §4 says "commit cc3a91c (HEAD
before a6eb598)"; git order is a6eb598 → cc3a91c (a6eb598 only added the un-imported `src/volume_profile.py`).
