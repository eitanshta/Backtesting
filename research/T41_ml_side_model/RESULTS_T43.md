# T43: phantom on a recent HMM state change or a recent volatile state (2026-10-13)

**Verdict: 0 full passes out of 54 cells (18 rules × 3 markets).**
- Asia and London: 0 stage-1 passes.
- New York: 6 stage-1 passes (switch rules). The best family p is .135, so none is a full pass.
- Pre-registration: `prereg_t43.md`, committed before the run.
- HMM: the T42 5m model, fitted on IS candles only and then frozen. The forward-only filter ran to
  2026-10-01, and the reserve was not loaded.

## In plain words
- **Asia and London: the flagged trades are *better* than the rest, not worse.** "The regime just
  changed" or "it was volatile in the last 15–60 minutes" marks trades that won 51–61 %. Skipping
  them lowered R in all 36 cells, in both halves.
  - Part of that is automatic: these two markets are profitable, so skipping *any* large group of
    their trades costs R.
  - The fairer test is R per trade, flagged vs not:
    - **Asia:** the flagged trades earned more per trade in both halves in the rules checked. For
      example, a volatile 5m state in the last 15 min (K=3): +0.22 vs +0.08 R/trade in IS, and
      +0.17 vs +0.03 in HO.
    - **London:** mixed.
  - That is the opposite of the idea: in Asia, reversion setups after a burst of activity do
    *better* (a stretched market snaps back).
- **New York: "the regime changed in the last 15–60 min" picks worse trades in both halves** (for
  6 of the 9 switch cells).
  - Best: switch60 K=3, +19.1 / +19.0 R. Flagged trades won 48.4 % / 48.7 %.
  - Random flags of the same size reach this often: family p .135, so it is not a pass.
  - NY is not traded anyway. Its R stays negative even with the gate.

## Numbers
Full table: `t43.log`; data: `results_t43.json`. A selection:

| market | rule | flagged | IS: flagged n / ΔR / WR | HO: flagged n / ΔR / WR | family p |
|---|---|---|---|---|---|
| Asia | vol15 K3 | 28 % | 85 / −18.8 / 61.3 % | 210 / −35.0 / 58.6 % | 1.00 |
| Asia | switch30 K4 | 68 % | 239 / −38.8 / 58.0 % | 474 / −44.5 / 54.9 % | 1.00 |
| London | vol30 K3 | 52 % | 247 / −6.9 / 51.5 % | 303 / −3.5 / 50.9 % | .34 |
| London | switch15 K4 | 55 % | 235 / −27.1 / 56.5 % | 346 / −37.3 / 55.5 % | 1.00 |
| NY | switch60 K3 | 66 % | 562 / +19.1 / 48.4 % | 609 / +19.0 / 48.7 % | .135 |
| NY | switch15 K4 | 39 % | 319 / +16.6 / 47.6 % | 379 / +43.9 / 44.3 % | .22 |

**R per trade, flagged vs calm (post-hoc reading, not a test):**

| market | rule | IS: flagged / calm | HO: flagged / calm |
|---|---|---|---|
| Asia | vol15 K3 | +.221 / +.075 | +.167 / +.032 |
| Asia | vol30 K4 | +.123 / +.105 | +.170 / +.033 |
| Asia | switch30 K4 | +.162 / +.003 | +.094 / +.027 |
| London | vol15 K3 | +.059 / +.084 | +.011 / +.090 |
| London | switch30 K4 | +.086 / +.035 | +.069 / +.020 |

**HMM switching rate:**

| K | state switches per day | time in the volatile state |
|---|---|---|
| 2 | 31 | 37 % |
| 3 | 38 | 29 % |
| 4 | 49 | 19 % |

At these rates a 60-minute window catches a switch on most trades.

## What this adds
- The user's "don't trade right after a regime change" did not pass on this base.
- In Asia the sign is reversed: trading right *after* activity is where Asia earns most.
- The reversed reading was chosen after seeing the data. Turning it into a rule ("size Asia up
  after a volatile 5m state") would need its own pre-registered test (T44), with a sizing null.
- It also overlaps T34.D4's vol-tilted sizing (P10, P11, P14), which did not pass in Asia.

## Looks
54 gate cells (not part of the ML 60-config budget).

## The mirror rule: trade ONLY when flagged (phantom the calm trades). User question, 2026-10-13
This is computed from the same 54 cells as R_all − R_flagged. It is not a new run, and no null was
run.

**Asia and London: the mirror rule also loses.**
- Calm trades are profitable in both halves in 35 of 36 cells.
- Phantoming them lowers R in 69 of 72 cell-halves.
- The best case is London switch60 K4: +9.8 IS / −1.1 HO on 42 phantomed trades per half.

**New York: the only market where calm trades lose in both halves.**
- That happens in 5 cells: vol15 and vol30 for K2 and K3, plus vol60 K3.
- Example: vol15 K2 phantoms only 46 / 68 trades and gains +9.4 / +9.3 R.
- Calm is rare there: the volatile state covers 88–98 % of NY trades in those cells.
- No null was run, and the reading is post-hoc. NY stays at −2.8 IS / +7.6 HO.
