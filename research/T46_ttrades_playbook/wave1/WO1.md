# WORK ORDER #1 — T46 Wave 1: base check, shared bar scan, flags, gates (NO OUTCOMES)

Issued 2026-10-26 by the Fable work manager. Executor: main Claude. Pre-registration: `PREREG.md` (read §1-§2
first; definitions there are binding). Working folder: `research/T46_ttrades_playbook/wave1/`. Python:
`.venv/bin/python` from the repo root. Reserve: never load bars ≥ 2026-10-02 (assert it, print the last bar).

**Hard rule for this order:** no script may read `net_rr`, `rr`, `outcome`, `exit_*` of any base trade, and nothing
may print or aggregate an outcome of a flagged set. The only tool allowed to touch net R is
`scripts/power_check.py` (it uses the base distribution and flagged COUNTS). Scoring is WO#2.

## Step 0 — base-list check (no version bump needed: no code change)
1. `git status --porcelain -- src scripts config` must be empty and `git diff --stat 8d45338 HEAD -- src scripts
   config` must list only `scripts/power_check.py` and `scripts/definition_sample.py`. Record HEAD hash.
2. Spot identity re-run at HEAD: `scripts/t27_c1.py --cell T46w1_base_london --config config/t31_london.yaml
   --keep-session --output <scratch>/base_london.json --trades-out <scratch>/base_london.csv`. `diff` against
   `research/T45_range_used/runs/OFF_london.csv` → must be byte-identical; print the stamp (must be clean, no
   `-dirty`), trade count 1053, net +51.4 (IS +25.9 / HO +25.5). If identical, cite T45's four OFF lists as the
   Wave-1 base (copy nothing). If NOT identical, stop and report.
3. Write `base_check.json` {head, stamp, identical: true/false, n, last_bar}.

## Step 1 — shared bar arrays
Load bars **2019-12-01 → 2026-10-02 (exclusive)** via `scripts.bar_window.load_window(…, SOURCES)` (Dec-2019 is
look-back input only for PD/PW levels; the first base trade is ≥ 2020-01-01). Cache as npz in the scratchpad
(T44's `load_arrays` pattern: minute index + O/H/L/C). Confirm the 1m label is the bar's OPEN minute (first bar of a
TD is labelled 18:00). Derive per bar: TD = date(dt + 6h); week = W-FRI period of (dt + 6h); clock hour.

## Step 2 — `features.py`: causal states and per-setup features (definitions = PREREG §2)
Produce, for every entry and cousin, (a) a per-bar state over the whole stream and (b) a per-base-trade feature row
at S (bars ≤ S only). Read from the OFF lists ONLY `setup_dt, fill_dt, side, market`.

Per-bar states → flag files `flags/<ENTRY>[_<cousin>]_<MARKET>.csv` (`start_et,end_et,side,label`, half-open,
label = the cell name). Per-setup features → `features_<MARKET>.csv` with columns:
`setup_dt, fill_dt, market, side,` then per entry the value and the 0/1 flag(s):

| entry | value columns (per trade) | flag columns |
|---|---|---|
| B2 | `depth_ticks` | `b2_flag` (≤1), `b2_cousin` (≤3) |
| C3 | `fvg_lo, fvg_hi, fvg_kind, fvg_t3, n_ce, n_in` | `c3_flag` (n_ce≥1), `c3_cousin` (n_ce≥2), `c3_rep_nin` (n_in≥1) |
| A3 | `a3_R_lo, a3_R_hi, a3_last_exc_side, a3_last_exc_dt, a3_state` (ACC / +1 / −1) | `a3_flag` (package), `a3_c1` (alt range package), `a3_c2` (directional only), `a3_rep_acc` (ACC only), `a3_rep_first` (first excursion only) |
| A1 | `a1_bias` (+1/−1/0), `a1_PDC, a1_PD2H, a1_PD2L, a1_HP, a1_LP` | `a1_flag`, `a1_cousin` (failure-to-displace states only), `a1_rep_closure` (closure-only states) |
| A2 | `a2_draw`, `a2_PDH, a2_PDL, a2_TH, a2_TL` | `a2_flag`, `a2_cousin_pw` (= A5 cousin: same rule on PWH/PWL over the current week's bars) , `a2_rep_last` (both taken → last side decides) |
| B4 | `b4_run_len, b4_body_max, b4_body_first` | `b4_flag` (no run OR body_max<0.5), `b4_cousin` (0.6), `b4_rep_norun`, `b4_rep_first` (first candle <0.5) |
| A5 | `a5_wbias`, `a5_PWH, a5_PWL, a5_WH, a5_WL, a5_C` | `a5_flag` (cousin = `a2_cousin_pw`) |
| A4 | `a4_O`, `a4_diff` (= S.c − O) | `a4_flag`, `a4_cousin` (session-open anchor) |

Rules that must be exact (they are where bugs live):
- **Flag side**: a `short` flag matches short trades only, `long` long only, `both` both. A1/A2/A3/A5/A4 are
  side-specific (PREREG says which bias/draw/dir flags which side); B2/B4 flags are per setup bar for the trade's
  side; C3 is `both`.
- **A3 state is evaluated from the market's state start (Asia 20:00, London 00:00, NY 09:30) over bars ≤ S; R is
  the market's own window; emit flags only inside the market's flag window** (Asia [20:00,00:00), London
  [00:00,09:30), NY [09:30,16:00)). A London setup must never see an Asia-cell R, and no 23:xx Asia setup may see
  a 00:00-02:00 excursion.
- **C3 replica**: iterate every bar from the FIRST loaded bar of 2020-01-01 (the engine's first bar; t27_c1 loads
  from `--start 2020-01-01`) — the engine updates gaps on every bar in and out of session and never resets them.
  Judge bar b against the slots standing before b; then break (down: `c > hi`; up: `c < lo`); then detect with
  `c1 = bar[i-2]`, `c3 = bar[i]` (`c3.h < c1.l` → down slot replaced; `c3.l > c1.h` → up slot replaced). `any`
  mode: gating gap = the slot with the later dt; None or broken → no gap. `n_ce`/`n_in` count bars strictly between
  candle 3 and S. The Dec-2019 bars are NOT fed to the replica (the engine never saw them).
- **B4 run** = the engine's `_protected_swing` rule verbatim (`src/state_machine.py` ~l.1426): doji ends the run.
- **B2 depth** for the trade's own side; `round(x / 0.25)`.
- **A1/A5**: PDC = close of the last bar labelled ≤ 16:59 of TD P; skip TDs with no bars; week = W-FRI of dt+6h.
- Run-length encode per-bar states into intervals `[t_first, t_last + 1min)`; per-setup flags → `[S, S+1min)`.

Also write `counts.json`: per entry/cousin × market × half × side: n base, n flagged, share. Plus coverage rows:
B4 no-run share; A3 ACC share and share per state; A1 share of TDs with bias ≠ 0; C1-s0 slice counts.

## Step 3 — checks (all before any outcome)
1. **Flag/feature agreement**: for every trade and every cell, `ExtFlags.match(side, setup_dt)` on the flag file
   == the features CSV flag column. 0 mismatches. (`src.ext_flags.load_ext_flags`.)
2. **Leak / prefix test** (`leak_test.json`): per entry, at 100 random base setups per market (300) + 100 random
   bars, recompute the state/feature on arrays truncated right after that bar; 0 mismatches, max |diff| 0.
3. **C3 replica identity** (`c3_replica_identity.json`): write a small read-only driver that calls
   `scripts.backtest_sim.run` exactly as `t27_c1.py` does for each of the Asia, London, NY-c2 cells and collects,
   from each booked trade's `armed` event (the `st` dict), `fvg_lo, fvg_hi, fvg_kind, fvg_age_min` (keyed on
   `setup_dt, side`). Compare with the replica at S: lo/hi/kind equal and `fvg_in` True for 100 % of base trades
   (report n checked and mismatches per market). The driver reads no outcomes. If any mismatch: stop, report the
   first 5 with their bars — do not "fix" by widening the definition.
4. **A3 sanity**: print 5 London TDs with R, each excursion bar and the resulting state timeline (no outcomes).

## Step 4 — definition samples (executor reviews on the user's behalf)
For each primary cell (B2, C3, A3-London package, A1, A2, B4, A5, A4 — use the London features file; B2 and C3 use
Asia too if London has < 10 flagged): `scripts/definition_sample.py --features features_<M>.csv --value-col <value>
--flag-col <flag> --n 10 --seed 1 --out definition_sample_<ENTRY>.csv`. Then **pre-fill `note`** from the features
file with the levels a reviewer needs (e.g. A3: `R=[lo,hi] last_exc=hi@23:12 close=… state=+1`; C3: `gap=[lo,hi]
kind t3=… n_ce=…`; A1: `PDC/PD2H/PD2L/HP/LP`), open each on the trade-review dashboard (or print the ±15 bars
around S), and mark `matches_idea` y/n: does the drawn object match what the video describes? Record per entry:
k/20 matched, every "n" on a FLAGGED row with the reason (= a definition bug → fix → regenerate the sample and say
so), and anything genuinely ambiguous (that goes to the user). Write the tally in `definition_review.md` with the
line "checked by the main session on the user's behalf, <date>".

## Step 5 — power statements
For every primary cell and for A3-C2 (London, Asia, NY) run
`scripts/power_check.py --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/<cell>_<M>.csv
--reps 300 --draws 2000 --seed 1 --save power_<ENTRY>_<M>.json` (m ∈ asia, london, ny_c2). For C1-s0:
`--trades OFF_ny_c2.csv --flag-frac <measured share>`. Keep stdout (`power.log`).

## Step 6 — P29 overlap (outcome-free)
From the London features file: the A3 ACC-flagged setup set vs the T44 London rel-q67 flagged set
(`research/T44_htf_wick/runs/ENGINE_london_rel_q67_phantoms.csv`, join on fill_dt+side) and the T45 ru20 London
flagged set (`research/T45_range_used/runs/PH_london_phantoms.csv`): sizes, intersection, Jaccard; same for the
C3-flagged set. Write `p29_overlap.json`. Do not touch the `net_rr` column of those phantom files.

## Return to Fable (raw, no verdicts, no outcomes)
1. Step 0: HEAD, stamp, identical yes/no, last bar.
2. `counts.json` as a table: entry/cousin × market → n flagged IS / HO (and side split), share.
3. Leak test, flag/feature agreement, C3 replica identity: points checked, mismatches.
4. Definition review tally per entry (k/20, flagged "n"s and what was changed, ambiguities for the user).
5. Power per primary cell (and A3-C2, C1-s0), per market × ALL/IS/HO: n, k, noise SD(G), analytic MDE G / gap R/t /
   WR pts, shift-0 detection rate, full-rule MDE (gap, G) — and the label per cell under PREREG §1.5 (27R yardstick).
6. P29 overlap table.
7. Paths of every file written; anything that deviated from this order and why.
