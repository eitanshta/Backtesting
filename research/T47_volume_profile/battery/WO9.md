# WORK ORDER #9 — E.1 (VP10 node target): build v0.50.0, identities, mechanics, record run, gates — NO ON NUMBERS

Issued 2026-10-27 by the Fable work manager. Executor: main Claude. Pre-registration: `PREREG_E.md` §E.0-E.1
(binding). Working folder `research/T47_volume_profile/battery/` (results in `results/E1/`, runs in `runs/E1/`).
**This order builds the option and fills the gates. The `node` runs themselves are WO#10** — do not run or read a
`vp_tp_mode: node` cell's net R in this order except the band-[1,1] identity run (whose net must equal OFF).

## Step 1 — build (RULE 1/2; MINOR version 0.50.0)
1. `src/state_machine.py`: options `vp_tp_mode` ("off" | "record" | "node", default "off"), `vp_tp_min_r` (0.7),
   `vp_tp_max_r` (2.0), `vp_tp_cands` ("all" | "poc" | "prior", default "all"). Implement `_vp_target(line, r, side,
   bars)` per PREREG_E §E.1: dev profile from the completed `recent` bars with dt ≥ the current Globex day's 18:00
   (`volume_profile.globex_day_start`), `build_profile` on a DataFrame (dt index, high/low/close/volume from `.v`),
   candidates = dev POC ∪ near edges of `hvns()` beyond the line in the trade direction (`poc`: POC only; `prior`: the
   prior-RTH 09:30-15:59 slice's VAH/POC/VAL from `recent`, None if the slice is incomplete); `node`: nearest candidate
   with `min_r·r ≤ d ≤ max_r·r` → tp, else the `_tp` default; `record`: tp = default. Hook it in `entry_stop` AND
   `_entry_plan` (every stop_mode path) right after r is known. Record `vp_tp_src`, `vp_tp_px`, `vp_tp_r`,
   `vp_cand_r`, `vp_n_cand` on the setup dict so they flow to the trade row (add to `_open`'s key list in
   `src/sim_engine.py` and to the trades.csv columns in BOTH writers — RULE 2 "identical columns"). No bars in the
   Globex day yet (a fill right after 18:00) → no candidates → default target, `vp_tp_src = none`.
2. Wire `vp_tp_mode / vp_tp_min_r / vp_tp_max_r / vp_tp_cands` in `scripts/backtest_sim.py`, `scripts/backtest_hybrid.py`
   (forward; the tick engine's TP check uses `p["tp"]`), `scripts/paper_sim.py` (read from `cfg["strategy"]`). In
   paper_sim, state (print at start-up) how many historical bars prime `recent` and whether they reach the previous
   18:00 — if not, add the priming or document it as a deployment prerequisite in the option's docstring (do not
   change live behaviour beyond the option).
3. `tests/`: (i) OFF identity — the anchor test green; (ii) `record` reproduces a short synthetic run's trades exactly
   and adds the columns; (iii) `node` picks the nearest in-band candidate, falls back outside the band, honours the
   side (a candidate on the stop side is never a target), and `min_r = max_r = 1.0` reproduces the 1R target when a
   candidate sits exactly at 1R; (iv) `poc` / `prior` candidate sets. Bump `STRATEGY_VERSION` to 0.50.0 with the
   changelog line; commit (Co-Authored-By trailer).

## Step 2 — identities at v0.50.0 (clean stamp)
`scripts/t27_c1.py` on `config/t31_asia.yaml`, `t31_london.yaml`, `t31_ny_c2.yaml`, `t31_ny_noc2.yaml`:
(a) OFF → trades byte-identical to `research/T45_range_used/runs/OFF_<m>.csv` (cmp; the new columns excluded) — if
the writer gained columns, compare on the old columns and record it; (b) `--set vp_tp_mode=record` → identical
trades + the five new columns filled (Asia/London/NY-c2/noc2 → `runs/E1/REC_<m>.csv`); (c) `--set vp_tp_mode=node
--set vp_tp_min_r=1.0 --set vp_tp_max_r=1.0` on Asia → identical to OFF (a target exactly at 1R is the 1R target;
report how many fills had a candidate exactly at 1R — expected ≈ 0, which makes this an identity by fallback).
Record stamps, n, net in `results/E1/identity.json`.

## Step 3 — mechanics (no ON net R)
1. Print 20 `record` fills (10 whose nearest candidate is in-band = would be node targets, 10 out of band) with: fill
   dt, side, line, stop, R, dev POC, the HVN list (peak, edges, strength), the candidates in the trade direction, the
   would-be target and `vp_tp_r`; re-derive the dev profile of each with the brute-force exact-Fraction histogram from
   Wave-L WO#1 (bars 18:00 → the bar before the entry candle) → POC / VA / HVN peaks to the tick (max |diff|).
   This is also the **definition sample** (`defsample/definition_sample_VP10.csv`, no outcome columns; `matches_idea`
   by code on the user's behalf; the line "TradingView visual check not done").
2. Firing counts per market × half from the `record` runs: `vp_tp_src` would-be node vs 1R vs none, `vp_tp_r`
   histogram (0.7-0.8 / 0.8-1.0 / 1.0-1.5 / 1.5-2.0), `vp_cand_r` histogram incl. < 0.5R and > 2R, `vp_n_cand`;
   share of would-be node targets < 12 pt from the line; counts on roll evenings (the 17 roll dates of
   `../sample_levels.txt`, 18:00-23:59).
3. In-engine vs Wave-L `Levels` agreement on every base fill: the engine's dev POC (at the fill, unadjusted) vs
   `Levels(bars, rolls).profile("dev", fill_dt − 1 min).poc` → |diff| distribution; the candidate set equality
   share; roll-evening fills listed separately. Save `results/E1/engine_vs_levels.json`.

## Step 4 — re-scorer, identity replay, null machinery (E.1.6; outcomes of the BASE list only)
`rescore_vp10.py`: on `OFF_<m>.csv` + bars: (i) identity replay — stop + 1R (same_bar_tp defer, hold cap 480, window
flatten per the cell's windows, fill at the line on the fill bar) reproduces every recorded `outcome`, `exit_kind`,
`rr`, `exit_dt`: **0 mismatches required** (print the first 5 otherwise and stop); (ii) a `--target-col` mode that
re-scores each trade at a per-trade target price (from `REC_<m>.csv`'s `vp_tp_px` when `vp_tp_src` would be node, else
1R) — build it, run the identity (all 1R) again through this path, but **do NOT print the node re-score's net yet**;
(iii) the random-target null: the chosen-distance multiset reassigned within (market × half × side) strata, 1,000
draws, seed 1, each trade re-scored at its assigned distance — run it and report ONLY the null's mean and SD per
market × ALL/IS/HO (the power statement), not the real node re-score. Save `results/E1/null_power.json`.

## Step 5 — E.1.5 skip-row flag files (no outcomes)
From `REC_<m>.csv`: flags `flags/E1/VP10skip_<M>.csv` (`vp_cand_r < 0.5`, per-setup rows `[S, S+1min)`, the trade's
side) and `VP10skip6_<M>.csv` (nearest candidate < 6 pt); counts per market × half; `power_check --flags` on each
(300 reps, 2,000 draws, seed 1) → `power/E1/`.

## Return (raw)
Build summary (files touched, tests added, version/commit hash); paper_sim priming depth statement; identities (a)-(c)
with stamps and n/net; the 20-fill mechanics print + re-derivation max |diff| + definition tally (k/20, by code);
firing-count tables; engine-vs-Levels agreement (incl. roll evenings); identity replay result (0 mismatches?); the
null's mean/SD per market × half and the implied MDE G (2.49 × SD) vs 27R; skip-row counts + power; paths.
**No `node` net R, no node re-score net, no verdict.**
