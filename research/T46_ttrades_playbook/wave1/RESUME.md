# T46 — RESUME POINT (updated 2026-10-27 overnight: PROGRAM CLOSED — Waves 1-3 done, audited)

## Where we stopped
- **CLOSED 2026-10-27:** Waves 1-3 = 33 cells, 0 PASS; independent audit 7/7 (`wave3/AUDIT.md`). Only open items need the
  user: the two reserve-only looks in `wave3/PREREG.md` §2 (NY C2 `only` package; London T44 keep-only) or return to the
  S6 forward test (manager's recommendation).
### Earlier state (kept for history)
- **Wave 1 is complete (2026-10-27):** 24/24 cells scored, 0 PASS, 1 stage-1 pass (A2 / NY-c2, failed stage 2 in
  HO). Verdicts + closing summary in `VERDICTS.md`. All cells underpowered (full-rule MDE 35-62R).
- **Waiting on the user** for: (1) commit of the T46 folder, (2) doc updates (START_HERE §0, IDEAS.md, POSITIVES.md:
  A2-NY lead, Asia A4 reverse sign, six-wording London reverse), (3) go / no-go on Wave 2 (B1 OB-open line first —
  engine build + MINOR version; then C2 inverted FVG, C4).
- If Wave 2 is a go: continue the Fable manager (SendMessage) or spawn a new one per below; it writes the Wave-2
  PREREG section and WORK ORDER #8.

## Roles (user's chosen workflow)
- **Fable manager** (subagent, model fable) writes PREREG / verdicts / work orders in this folder; **main Claude
  executes** and returns RAW numbers via SendMessage; the user gets a short plain report per test.
- If the old manager agent can no longer be reached, spawn a NEW Fable manager (general-purpose, model fable) and
  tell it to read: `.claude/skills/optimize-research/SKILL.md`, `PREREG.md` (incl. §7 gate record + rulings),
  `VERDICTS.md`, `WO1-7.md`, this file — and continue as manager (Wave 1 done; next = Wave-2 PREREG + WO#8).

## How to execute a scoring order (tools built here)
- Scorer: `score.py --market M --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/<ENTRY>_<M>.csv
  --cousin ... --report name=path ... --save results/results_<ENTRY>_<M>.json` (stratified null default).
  Markets: ASIA/asia, LONDON/london, NEWYORK/ny_c2, NEWYORK_noc2/ny_noc2.
- Cross-check: `scripts/sweep_tools.py phantom-null --trades ... --flags ... --strata market,side,half --draws 2000 --seed 1`.
- Engine confirmation: `scripts/t27_c1.py --cell T46_<e>_<m> --config config/t31_<m>.yaml --keep-session
  --set filter_action=phantom --set ext_flags_file=<flag file> --output runs/... --trades-out runs/..._trades.csv
  --phantoms-out runs/..._phantoms.csv` (~6-8 min), then `engine_confirm.py <base> <flags> <trades> <phantoms> <out>`.
- Features per trade: `features_<M>.csv` (flag columns `<stem>__flag`, b2_flag, b4_flag, c3_flag…); bar cache in
  the session scratchpad is disposable (`features.py` rebuilds it in ~30 s).

## Caveats to carry
- Every Wave-1 cell is **underpowered** by the 27R yardstick (full-rule MDE 35-62R) → non-passes read "uninformative below MDE".
- Stamp `v0.47.0+7845e55-dirty`: another session commits dashboard work and has `research/BACKLOG_RESEARCH.md`
  modified (not ours). Engine code diff vs dbf0872 is empty; recorded in each engine_confirm json.
- Nothing from T46 is committed yet (user has not asked). Untracked: `research/T46_ttrades_playbook/`.
