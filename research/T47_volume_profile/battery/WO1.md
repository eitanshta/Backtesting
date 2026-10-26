# WORK ORDER #1 — T47 Wave L: base check, VP features, flags, gates (NO OUTCOMES)

Issued 2026-10-27 by the Fable work manager. Executor: main Claude. Pre-registration: `PREREG.md` (§1-§2 binding).
Working folder: `research/T47_volume_profile/battery/`. Python: `.venv/bin/python` from the repo root. Reserve: never
load bars ≥ 2026-10-02 (assert it, print the last bar). No engine change, no version bump (no code under src/ scripts/
config/ is touched; research scripts live in this folder). T46 Wave 2 runs in parallel — do not touch its worktree.

**Hard rule for this order:** no script may read `net_rr`, `rr`, `outcome`, `exit_*`, `tp`, `stop`, `bars_held` of any
base trade, and nothing may print or aggregate an outcome of a flagged set. Allowed columns of the OFF lists:
`setup_dt, fill_dt, side, market, entry, r`. The only tools allowed to touch net R are `scripts/power_check.py`
(base distribution + flagged COUNTS) and the VP1 planted-effect script (random weight sets only, §5b). Scoring is WO#2.

## Step 0 — base-list check
1. Record HEAD. `git status --porcelain -- src scripts config` must be empty; `git diff --stat 8d45338 HEAD -- src
   scripts config` must list only `scripts/README.md`, `scripts/definition_sample.py`, `scripts/power_check.py`,
   `src/volume_profile.py`. Anything else → stop and report.
2. Spot identity re-run at HEAD: `scripts/t27_c1.py --cell T47_base_asia --config config/t31_asia.yaml --keep-session
   --output <scratch>/base_asia.json --trades-out <scratch>/base_asia.csv` (Asia this time; T46 did London). `diff`
   against `research/T45_range_used/runs/OFF_asia.csv` → byte-identical; stamp clean; 1044 trades, +72.3 (IS +32.8 /
   HO +39.4). Write `base_check.json` {head, stamp, identical, n, last_bar}. If not identical, stop and report.

## Step 1 — bars with volume + Levels
`vp.load_bars([data/NQ_1m_10yr.csv, data/NQ_1m_oos.csv])`, keep `2019-12-01 ≤ index < 2026-10-02` (assert the last
bar; Dec-2019 is look-back input only). `rolls = vp.detect_rolls(bars)` — must equal the 17 rolls in
`../sample_levels.txt` (print them). Build `LV_U = vp.Levels(bars, rolls=rolls)` and `LV_H = vp.Levels(bars,
alloc="hlc3", row_pts=1.0, rolls=rolls)`. Cost note: `prev_*` profiles are cached per window; `dev` is rebuilt per
call over ≤ ~900 bars (vectorised) — ~10,300 setups × 2 allocations should take minutes, not hours; print the timing.
Per-setup rows suffice (PREREG §1.3) — build no per-bar state.

## Step 2 — `features.py`: per-setup levels, features, flags (definitions = PREREG §2)
Read from each OFF list ONLY `setup_dt, fill_dt, side, market, entry, r`. For every base trade at S = setup_dt:

**Line identity (`line_identity.json`):** assert `entry == bars.loc[S].low` (short) / `.high` (long) for every trade;
report mismatches per market (expect 0; if a market has any, print 5 and stop — the "line" assumption is wrong).

**Levels at S** (both allocations; prefix `h_` for hlc3): `dev.{poc,vah,val,high,low,shape30,shape40}`,
`pRTH.{poc,vah,val}`, `pON.{poc,vah,val}`, `pW.{poc,vah,val}`, `vwap, vsd`, the dev HVN list as `peak:lower:upper:strength;…`
(uniform only, plus the hlc3 list), `dev4.shape30`, `n_bars_dev`. Missing profile → empty and the dependent flags 0
(count them).

**Features and flags** (one row per trade; flag columns 0/1; names = flag-file stems lower-cased + `__flag`):

| entry | value columns | flag columns (file stems) |
|---|---|---|
| VP2 | `vp2_first_node` (nearest node on the path, its strength), `vp2_n_nodes_path` | `VP2` (primary), `VP2_h` (hlc3), `VP2_f` (fixed 4-16 pt), `VP2_a` (+ prior VAH/VAL), `VP2_n05` (strength ≥ .5 or prior POC — the fallback wording), `VP2_rep_devonly`, `VP2_rep_x0` (exclusion start 0), `VP3` (edge within 0.5R below/above), `VP3_c` (0.25R) |
| VP7 | `vp7_shape30, vp7_shape40, vp7_pos` (POC position in the dev range), `vp7_shape_dev4` | `VP7` (both, shape30 ≠ D), `VP7_c` (40 %), `VP7_d` (directional: short in P, long in b), `VP7_rep_dev4` |
| VP8 | `vp8_n_above, vp8_n_below` (of the last 120 bars vs pRTH VAH/VAL, closes shifted into S's contract), `vp8_on_above, vp8_on_below` (vs pON) | `VP8` (60/120), `VP8_c` (30/120), `VP8_o` (pON VA, 60/120), `VP8_rep_devpoc_out` (dev POC beyond the pRTH VA on the trade's side) |
| VP9 | `vp9_line_vs_prth, vp9_line_vs_dev, vp9_line_vs_pw` (+1 above / −1 below / 0) | `VP9` (long below both / short above both), `VP9_w` (pW POC + dev POC), `VP9_h` (hlc3), `VP9_rep_prth_only` |
| VP4 | `vp4_d_dev` (= line − dev POC, signed), `vp4_d_prth`, `vp4_va_width` | `VP4` (short below / long above dev POC), `VP4_p` (pRTH POC), `VP4_h` (hlc3), `VP4_rep_vp5` (phantom unless the line is within 0.1R of the dev VAH/VAL on the fade side) |
| VP6 | `vp6_z` (= (line − vwap)/vsd, signed) | `VP6` (short when z < +1 / long when z > −1), `VP6_c` (0.5 sd), `VP6_rep_side` (short below VWAP / long above) |
| VP1 | `vp1_n2` (confluence count, tol 2), `vp1_n4`, `vp1_n2_prior` (prior profiles only), `vp1_levels` (names) | no flag file (weights); write `vp1_w2`, `vp1_w4` = 0.5/1.0/1.5 map (un-normalised) |
| VP12 | `vp12_level` (nearest prior VAH/VAL within 2 pt, name), `vp12_first_tap` (0/1) | `VP12_keep` (within 2 pt AND first tap), `VP12_any` (within 2 pt) — keep sets, used as slices |
| VP14 | `vp14_level`, `vp14_first_tap` (since 09:30) | `VP14_keep`, `VP14_any` (NY lists only; setups ≥ 10:00) |

Rules that must be exact:
- **Side**: VP2/VP3/VP7 rows are `both`-style per setup but written with the trade's own side (one row per flagged
  setup, `[S, S+1min)`); VP4/VP6/VP8/VP9 are side-specific by definition (write the flagged side). `VP7_d` short in P,
  long in b.
- **Path (VP2)**: short `line − R < p < line − 0.25·R` (strict); long mirror. Node set = dev HVN **peaks** ∪ {pRTH.poc,
  pON.poc}; cousin (a) adds pRTH/pON/pW VAH and VAL; `VP2_f`: `line − 16 < p < line − 4`. **VP3**: short flagged when a
  dev HVN **upper edge** ∈ `[line − 0.5·R, line)`; long: lower edge ∈ `(line, line + 0.5·R]`.
- **VP8** window = the last 120 loaded bars ending at S inclusive (index-based); shift closes by `cum[k] − cum[j]`
  into S's contract (`LV_U.cum`).
- **VP9/VP4** use the **line**, strict inequalities, equality → 0.
- **VP6**: `z = (line − vwap)/vsd`; flag short if z < 1, long if z > −1 (cousin 0.5).
- **VP1**: `vp.confluence(lv, line, tol)` over the 4 profiles × 3 levels, counted with multiplicity (12 max).
- **VP12/VP14 touch**: an earlier bar of the Globex day (VP14: since 09:30) with `low − 2 ≤ level ≤ high + 2`.
- Every feature uses bars ≤ S only (and `r`, declared). Run-length encoding is not needed (per-setup rows).

Write `counts.json`: per flag stem × market × half × side: n base, k flagged, share; the VP1 n-histogram (n = 0/1/2/3+
per market × half) and the share of trades with n ≥ 2; VP12/VP14 keep-set counts per half; the number of setups with a
missing profile per kind; the dev-profile bar count distribution at S (p10/p50) per market.

## Step 3 — checks (all before any outcome)
1. **Flag/feature agreement** (`agreement.json`): for every trade and every flag file, `ExtFlags.match(side,
   setup_dt)` == the features column; 0 mismatches (adapt `wave1/check_agree.py`).
2. **Leak / prefix test** (`leak_test.json`): 100 random base setups per market (300) + 100 random bars (2020-01-03 →
   end, random side): rebuild `Levels` on `bars[: S]` inclusive with `rolls[rolls.index ≤ S]` (both allocations) and
   recompute every level and flag; 0 mismatches, max |diff| 0. Also assert for every point that
   `vp.window(kind, S, idx)[1] ≤ S + 1 min` for every kind returned.
3. **Independent re-derivation** for the 20 trades of each definition sample (§4): a brute-force loop histogram
   (per-bar uniform tick spread, Python loops, no `vp` call) → POC, VAH, VAL of dev and pRTH, and VWAP/sd; must equal
   the `Levels` values to the tick (report max |diff|). This is the by-code definition check's independent leg.

## Step 4 — definition samples (executor reviews on the user's behalf, BY CODE)
For VP2, VP7, VP8, VP9, VP4, VP6, VP1 (flag = `vp1_n2 ≥ 1` for the sample), use the London features file (Asia too if
London has < 10 flagged): `scripts/definition_sample.py --features features_<M>.csv --value-col <value> --flag-col
<flag> --n 10 --seed 1 --out defsample/definition_sample_<ENTRY>.csv`. Pre-fill `note` with the levels a reviewer needs
(VP2: line, R, path [a,b], nodes on the path with strength; VP7: dev range, POC, pos, shape; VP8: VAH/VAL, n_above /
n_below; VP9: line vs pRTH POC / dev POC; VP4: line − dev POC; VP6: vwap, sd, z; VP1: the level names within 2 pt).
Mark `matches_idea` y/n by reading the rule against the printed levels and the step-3.3 re-derivation. Record per
entry in `definition_review.md`: k/20 matched, every "n" on a FLAGGED row with the reason (= a definition bug → fix →
regenerate, say so), anything genuinely ambiguous (goes to the user), and the line **"checked by the main session on
the user's behalf, by code, <date>; the TradingView visual check (TEST_IDEAS step 1) was NOT done"**.
Also print, for 3 flagged VP2 trades, the ±30 bars around S with the node prices, so a human can later eyeball them.

## Step 5 — power statements
a. For every primary phantom cell (VP2, VP7, VP8, VP9, VP4, VP6) × {asia, london, ny_c2}, and for VP2_n05 (the
   fallback wording) and VP7_d: `scripts/power_check.py --trades research/T45_range_used/runs/OFF_<m>.csv --flags
   flags/<STEM>_<M>.csv --reps 300 --draws 2000 --seed 1 --save power/power_<STEM>_<M>.json` (stdout → `power/*.log`).
b. **VP1 planted effect** (`tilt_power.py`, no real weight scored): for each market, 200 reps: assign the real
   n-distribution (the multiset of `vp1_n2` values) to trades at RANDOM, build the 0.5/1.0/1.5 weights, plant +δ R/t on
   the trades with n ≥ 1 (δ ∈ {0, .10, .20, .30}) in a copy of the base list, and run the PREREG §2.7 tilt rule
   (gain both halves, years, dd ≤ 1.5×, p via 1,000 year×side shuffles — use 300 shuffles inside the power loop and
   say so). Report the detection rate per δ and the δ at which it reaches 80 % (bisect if time allows); δ = 0 must
   fire ≈ 5 %. Save `power/tilt_power.json`.
c. VP12 / VP14: `power_check --flag-frac <keep share>` on the relevant list (a slice sees only its analytic MDE).

## Step 6 — overlaps (outcome-free; join on `setup_dt + side` for flag sets, `fill_dt + side` for the T44/T45 files)
Write `overlap.json` with n1, n2, intersection, Jaccard, expected-if-independent for:
- VP4-Asia vs A4-Asia (`research/T46_ttrades_playbook/wave1/flags/A4_ASIA.csv`, matched per trade via ExtFlags on the
  Asia list) — **the §2.5 ruling input**; also VP6-Asia vs A4-Asia, VP9-Asia vs A4-Asia;
- VP4 vs VP9 per market (expect near-disjoint by construction — report);
- VP2 vs VP3 per market; VP2 vs VP2_f; VP7 vs VP8 per market;
- VP7-London and VP8-London vs the T44 rel-q67 and T45 ru20 London sets (§3.1).
Do not touch the `net_rr` column of the phantom files.

## Return to Fable (raw, no verdicts, no outcomes)
1. Step 0: HEAD, stamp, identical yes/no, last bar; roll list equal to sample_levels.txt yes/no; timing of step 1-2.
2. `line_identity.json` (mismatches per market) and `counts.json` as a table: stem × market → k IS / HO (side split),
   share; VP1 n-histogram and the n ≥ 2 share per market; VP12/VP14 keep counts; missing-profile counts.
3. Agreement, leak test, independent re-derivation: points checked, mismatches, max |diff|.
4. Definition review tally per entry (k/20, flagged "n"s and what changed, ambiguities), with the by-code line.
5. Power per primary cell (and VP2_n05, VP7_d), per market × ALL/IS/HO: n, k, noise SD(G), analytic MDE G / gap R/t /
   WR pts, shift-0 rate, full-rule MDE (gap, G), label under PREREG §1.6 (27R yardstick; ≥ 50 % → sign row);
   `tilt_power` detection table; VP12/VP14 `--flag-frac` MDE.
6. Overlap table.
7. Paths of every file written; anything that deviated from this order and why.
