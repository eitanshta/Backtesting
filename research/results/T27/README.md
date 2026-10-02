# T27 result artifacts (copied from the git-ignored reports/grid_sweep/, 2026-10-02)

The JSON/TXT outputs behind `research/IDEAS.md` T26-T27 and `research/T27_ict_test_cases.md` §8,
kept in git so the evidence survives. Each file carries its code-version stamp. Per-trade CSVs
(14 MB) were not copied; every run is reproducible from its stamp + config (tag `t27-c1-research`).

Key files:
- `T27_o3_C.json` — **C1 = 1h C2 gate + 12pt floor** (1,104t, +55.2R), with by-month and market x year.
- `T27_C1_{A,B,C,D}.json` — base / floor only / C1 / C2 only.
- `T27_C1_N1..N5.json`, `T27_o3_N6..N25.json`, `T27_o3_Q1..Q5.json` — random-skip nulls.
- `T27_o3_B1*.json` (wick-gate agreement), `T27_o3_G2_*.json` (Asia killzone), `T27_o3_S10/S14.json` (floor stability).
- `T27_L_*.json` — Stage-L labels; `T27_E_rescore.json` — exits; `T27_W1_*.json` — RTH windows; `T27_o4_*` — B4.
- `T27_o3_tick.txt` — the failed tick-month run (tick files lost; see BACKLOG).
