# WORK ORDER #8 — B1 build (`line_mode`), identity, smoke test, definition sample, power floor. NO verdict run.

Issued 2026-10-27 by the Fable work manager; PREREG `wave2/PREREG.md` §1 is binding. Executor: main Claude.
Working folder `research/T46_ttrades_playbook/wave2/`. The ON cells are NOT run in this order (WO#9) — the
definition sample and the power floor are recorded first (skill: the screen does not run until confirmed).

## Step 0 — clean tree
After the Wave-1 commits: `git status --porcelain` empty (tracked), record HEAD. Confirm `STRATEGY_VERSION` 0.47.0.

## Step 1 — build (one MINOR version, default OFF, RULE 2)
1. `src/state_machine.py`: `_protected_swing()` also returns `"ob_open": run[0].o` (None with no run — add the key
   to the no-run dict too). Constructor kwarg `line_mode: str = "setup_extreme"`, assert in
   `("setup_extreme", "ob_open", "cisd_low")` and `line_mode == "setup_extreme" or strategy_mode == "default"`.
   In the default-strategy install block (where `strategy_mode == "iccisd"` already overrides `st["line"]`): set
   `st["line_s6"] = st["line"]`, `st["line_src"] = "s6"`; if `line_mode == "ob_open"` and `st["ob_open"]` is not
   None → `st["line"] = st["ob_open"]`, `line_src = "ob_open"`; if `cisd_low` and `cisd_level` is not None →
   `st["line"] = cisd_level`, `line_src = "cisd_low"`. `st["trigger_at_setup"] = False`.
2. **Trigger at S.** Refactor the SETUP-branch "breakout on CLOSE → stop / R gates / PENDING" code into a helper
   (e.g. `_arm_on_break(st, bar, events)`) called from the SETUP branch exactly as before (bit-identical behaviour
   at the default — the identity run proves it). At install, when `line_src != "s6"` and the setup close is already
   beyond the line in the trade direction (short: `bar.c < st["line"]`; long: `bar.c > st["line"]`), set
   `st["trigger_at_setup"] = True`, `self.state = ("SETUP", st)`, emit the `setup` event, then call the helper with
   `bar = S` so the order rests from S+1 (`breakout_dt = S.dt`). Fill semantics in PENDING unchanged.
3. `src/sim_engine.py` `PaperSimEngine`: pass `line_mode` through to `StateMachine`. Read `st.get("line_mode",
   "setup_extreme")` in `scripts/backtest_sim.py`, `scripts/backtest_hybrid.py` (it constructs the engine at ~l.132)
   and `scripts/paper_sim.py` (`cfg["strategy"].get(...)`). `trades.csv` columns unchanged in every writer.
4. `src/version.py`: `STRATEGY_VERSION = "0.48.0"` + changelog line. Commit (message with the Co-Authored-By
   trailer from the system reminder). Then `pytest tests/test_sim_engine.py` — anchor must be green.

## Step 2 — identity (default = S6, byte-for-byte)
Re-run the four cells at v0.48.0 with no override: `scripts/t27_c1.py --cell W2_OFF_<m> --config config/t31_<m>.yaml
--keep-session --output runs/OFF_<m>.json --trades-out runs/OFF_<m>.csv` for asia, london, ny_c2, ny_noc2. `diff`
each against `research/T45_range_used/runs/OFF_<m>.csv` → identical; stamp `v0.48.0+<hash>` clean; record
`setups_installed` and the gate counts per cell (the OFF `installed` for q).

## Step 3 — smoke test (`ob_open`, one month, London)
`t27_c1.py --config config/t31_london.yaml --keep-session --set line_mode=ob_open --start 2024-03-01 --end 2024-04-01
--output runs/SMOKE_london_2024-03.json --trades-out runs/SMOKE_london_2024-03.csv` plus an events dump (a small
driver on `scripts.backtest_sim.run`, as the Wave-1 C3 identity driver did). Print 20 trades: setup_dt, S.o, S.l,
run_len, line_s6, ob_open, line, line_src, trigger bar dt, trigger_at_setup, first pending bar open (and whether it
opened through the line), fill dt/price, stop, R, outcome. Hand-check 5 against the bars (print the run candles'
o/c) and state the result. Report: how many setups had `trigger_at_setup`, how many fills were `opened_through`,
rejections by reason ON vs OFF for the month. Also run the same month at `cisd_low` and print 5 trades.

## Step 4 — features pass + definition sample (bars only, no outcomes read)
`features_b1.py`: for every base trade of the four OFF lists (setup_dt, fill_dt, side, market only): run_len,
ob_open, line_s6, delta (signed: for a short, ob_open − line_s6 > 0 = line ABOVE S6; long mirrored), bucket ∈
{no_run, line_eq, line_above_S6, line_below_S6}, trigger_at_setup (S.c beyond ob_open), cisd_level. Prefix test:
recompute on arrays truncated after S at 300 setups (100 per market), 0 mismatches. Write `features_b1_<M>.csv`,
`buckets_b1.json` (share per bucket × market × half; trigger_at_setup share; share of run_len 1 / 2 / 3+).
Cross-check 50 random setups against the smoke-run events (ob_open/line equal). Then
`scripts/definition_sample.py --features features_b1_LONDON.csv --value-col delta --flag-col <bucket != no_run>
--n 10 --seed 1 --out definition_sample_b1.csv`; pre-fill `note` with S.o, S.l, run candles' (o, c) list, OB_open,
cisd_level; review on the user's behalf — the question is "is the drawn OB the one the videos would draw (the
up-close candles that made the high; first candle's open)?" — mark `matches_idea`, write `definition_review_b1.md`
("checked by the main session on the user's behalf, <date>", k/20, any "n" with the reason — a "no" on a flagged
row is a definition bug → fix → new sample).

## Step 5 — power floor
`scripts/power_check.py --trades research/T45_range_used/runs/OFF_<m>.csv --flag-frac <f_m> --reps 300 --draws 2000
--seed 1 --save power_b1_<M>.json` with f_m = share of base setups in `line_above_S6 ∪ line_below_S6` per market.

## Return (raw; nothing from an ON cell except the one-month smoke run)
1. HEAD before/after, version commit hash, anchor test result, RULE 2 wiring diff summary (the three drivers).
2. Identity: four diffs (identical y/n), stamp, installed counts per cell.
3. Smoke: the 20-trade table, the 5 hand-checks, trigger_at_setup / opened_through counts, rejections ON vs OFF,
   the 5 `cisd_low` trades.
4. Features: bucket shares per market × half, trigger_at_setup share, prefix-test result, cross-check result.
5. Definition review tally (k/20, "n"s, changes).
6. Power floor per market × ALL/IS/HO (MDE G / gap / WR pts, shift-0 rate, full-rule MDE).
7. Paths. No verdict; no full-window ON run.
