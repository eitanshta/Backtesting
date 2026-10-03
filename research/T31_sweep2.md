# T31 — Sweep 2: the IC-CISD sheet and every re-opened idea, per market (2026-10-02 / 03)

Manager: Fable subagent (orders + validation); executor: main session. Linked from
`research/T27_ict_test_cases.md`. Window 2020-01-01 → 2026-10-01 (RULE 4), bars, `same_bar_tp: defer`,
IS < 2023-06-01 ≤ HO; three markets always (RULE 3). **Fresh reserve: every bar from 2026-10-02 on is
untouched** (the cell runner asserts it); each candidate gets ONE sign-check on it at adoption.

## Base B2 and the per-market cells

`config/trader_ict_asia_london.yaml` = the trader's rules + `min_r_pts 12` + `fvg_side_mode any`;
ASIA 20:00-00:00 ET without C2, LONDON 02:00-09:30 with the 1h C2 filter; NY not traded.
**2,097t, WR 54.1%, +123.7R (IS +58.7 / HO +65.0), maxDD 14.7R; years +11.1 +26.1 +26.8 -4.5 +17.2 +17.1 +29.9.**
Per-market cells (`config/t31_{asia,london,ny_noc2,ny_c2}.yaml`) reproduce it exactly:
ASIA 1,044t +72.3 · LONDON 1,053t +51.4 · NY no-C2 6,450t -261.0 · NY C2 1,772t -38.4.

## Rules (pre-registered)

- **P2** (filters / entries, per market, ON vs OFF): ① net ≥ OFF in IS and HO ±3R, strictly better in one;
  ② ≥ 4/7 years not worse; ③ filters beat the in-engine `skip_prob` null, 25 seeds, p ≤ .05 pooled and ≤ .10
  per half; ④ gross R/t > 0; ⑤ a named cousin agrees in sign in both halves; ⑥ reserve sign-check at adoption.
- **P2-X** (the no-target hold): P2 ①② + ③ concentration (top 5% of trades ≤ 50% of the gain; ≥ base without the
  best year) + ④ drawdown (IS and HO ≤ 2× base) + ⑤ cousins (3R, 5R) monotone between base and no-target
  + ⑥ slippage stress (4 ticks on flattens, 2 on stops) + ⑦ judged on ENGINE numbers (amended: a re-score cannot
  see slot occupancy) + ⑧ reserve + the trader's view.
- **Verdict wording:** `DID NOT PASS` = this definition, on this base, in this market, over this window. Never
  "closed". Every verdict lists what was not tried.
- **Null rate:** q = 1 − installed_ON/installed_OFF (adopted). Caveat found in T31: for some gates this
  over-trades the null (N2c: 814-869 trades vs 593); a trade-count-matched q is then required.

## Verdicts

| test | market | result (net R; IS / HO) | verdict | plain words |
|---|---|---|---|---|
| R1a 20-day SMA, with | A / L / NY | +0.5 / +24.1 / -79.3 | DID NOT PASS | Costs money where we profit; big NY loss-cutter. |
| R1b 20-day SMA, against | A / L / NY | +46.1 / +18.0 / -246.7 | DID NOT PASS | Helps nowhere. |
| R2 swing count ≥ 2 in 30 min | all | +12.6 / +8.7 / -168.3 | DID NOT PASS | Removes the good trades. |
| R3 5m liquidity sweep | all | +14.8 / +7.4 / -84.8 | DID NOT PASS | Hurts A/L; NY loss-cutter. |
| R4 same-side replace | L | +56.3 (null p .308) | DID NOT PASS (stage 2) | What random thinning of 4% gives. |
| R5 cancel on next-candle re-touch | L | +50.1 (IS -10.3 / HO +9.0), 429t, dd 9.0 | DID NOT PASS — efficiency lead | Same money on 41% of trades. |
| R5b embargo wait | A / L | -7.3 / -20.5 | DID NOT PASS | The instant re-touch IS the trade. |
| R6 / R6b loss-rate cooldown | A / L | no effect / -6.2, -0.9 | DID NOT PASS | Old setting never fires; new one does nothing. |
| R7a / R7b gap attempts / eaten | all | below base | DID NOT PASS | — |
| R8 directional gap | A / L | +17.0 / +50.8 | DID NOT PASS | Asia wants either-side gaps. |
| R9 wick gate `longer` | A / L | +17.7 / +3.0 | DID NOT PASS | Cuts ~¾ of the profit. |
| R10a-c 2R / close-beyond-swing / 3-bar exits | all | below base | DID NOT PASS | 1R still wins. |
| R10d trailing stop | all | adverse vs lagged disagree in sign | UNJUDGEABLE on bars | Needs tick data. |
| R11 skip late triggers | all | below base | DID NOT PASS | — |
| N1 trigger body ≥ .6 | A | +65.1 (623t, dd 17.7) | DID NOT PASS — efficiency lead | Same money, fewer trades. |
| N2 / N2b wick ratio ≤ .5 / .4 | L | +62.5 / +72.4; null HO p .154 | DID NOT PASS (stage 2) — held | One idea with N2c. |
| **N2c setup wick ≤ 3.0 pt** | **L** | **+62.9 (IS +29.3 / HO +33.7), 593t, WR 56.8, dd 12.8; trade-matched null 0/25 in ALL / IS / HO (p .038 each); cousin 3.5pt +63.8 agrees** | **PASSED stage 2 — adopt-candidate (London, drawdown path) → forward sample** | Short-wick setups are the better half of London. |
| N3 SMT vs ES in-engine | L | +21.8 | DID NOT PASS | Removes 60% of trades and profit. |
| K2 PDH/PDL sweep, 4h cousin | all | below base | DID NOT PASS | — |
| K3a/K3b gap-edge / trigger-mid entry, K5 cancel | all | below base | DID NOT PASS | Better prices, fewer fills, less money. |
| K4a/K4b tight / body stops | A / L | below base (floor-confounded) | DID NOT PASS | K4a2 (floor 6/8 both arms): tight stop better than ours at a low floor, still below B2. |
| K6 / K6c prev-hour / prev-day target | A / L | K6c A +89.4 = in fact "no target" | DID NOT PASS as a target | Exposed X1. |
| K7 C2 phase probe | L | :00 +51.4, :15 +32.9, :30 -17.1, :45 -80.4; 2h -14.8 | probe — supportive, caution | The edge is the clock-hour candle. |
| K1 full IC-CISD sequence (`strategy_mode iccisd`) | A / L / NY | -7.2 / -32.4 / -18.6 | DID NOT PASS | The model as written loses on 1m NQ. |
| X1 no-target hold (engine) | A | +143.6 (IS +85.4 / HO +58.2), dd 65.5, top-5% share > 1, streak 29; cap 240 +113, 360 +154, 720 +58 (HO -7.5); 3R +74.2, 5R +104.3 | DID NOT PASS (③ ④ ⑤) — held lead | A tail bet inside a 6-8h hold window; forward only. |
| X1 no-target hold | L / NY | +70.5 (IS worse) / -30.6 | DID NOT PASS | — |
| K1-NY + no target (engine) | NY | +69.2 (IS +50.9 / HO +18.3), dd 103, 2020-21 carry it, short only | DID NOT PASS — lead | First NY cell positive in both halves. |
| NY stacks: C2 + 20d SMA / liq / attempts; NYW 09:30-11:00 | NY | +26.1 (null p .077, HO +1.2) / -10.8 / -6.1; -35.7 | DID NOT PASS | — |

## Discovered on the way

- **`max_hold_bars` = 480 (an 8-hour time-stop) is a live strategy parameter** every result to date silently
  included; it is now read from config (default 480) and documented in CONFIG.md.
- K5 as specified cannot fire with a resting limit at the line (a close back through the line touches it first).
- Re-scores keep the same trades; when the exit changes, the engine takes fewer trades (slot occupancy) — engine
  numbers are the judged ones.
- Gap-through stops on 8-hour Asia holds: 1 of 704 stop exits (≈ 0R) — not a realism issue on 1m bars.

## Multiple-testing accounting

Five stage-1 passes across ~250 cells against B2 where ~3 false ones were expected; one (N2c) survived a
trade-matched null in all three splits plus a cousin. Family-wise, a single survivor out of five at these bars
is roughly what one real small effect plus chance produces — hence "adopt-candidate, forward-tested", not "edge".

## Held leads (for the forward sample, not more backtests)

1. LONDON small setup wick (N2c 3pt; same idea as the 0.4 ratio — 70% the same trades).
2. ASIA no-target hold (X1), forward-only, with the hold cap declared.
3. NY: K1 + no target.
4. Efficiency: ASIA trigger body ≥ .6; LONDON next-candle re-touch cancel.

## Not tried yet (next-sweep candidates)

K1 on 5m structure (1h → 5m → 1m) and 4h → 15m → 3m · session / PD levels as the setup reference (A3) ·
volatility-relative floor, target and wick · long-only variants where the side gap is large (Asia hold, London
wick) · 15m/30m C2 phase probes · SMT on the hourly candle · trailing stop on tick data · every DID-NOT-PASS
above re-run on whatever base the forward sample confirms.

## Recommendations (user consent needed; nothing started)

- `paper_sim.py` on B2 as the live forward test (scripts/paper_bot.py is stale — see BACKLOG).
- The N2c London variant as a shadow config in the same forward test. **Scope:** `setup_wick_max_pts` is a
  global key and hurts Asia (-45.6R), so the shadow needs either a `setup_wick_windows` scope (same pattern as
  `htf_c2_windows`, RULE 2 wiring) or a London-only config run alongside — not built yet; first item of the
  forward-test setup, with the user's consent.
- Buy ONE tick month only for a specific question: first the trailing stop (R10d).

Artifacts: `reports/grid_sweep/T31_*` (git-ignored; key JSONs archived in `research/results/T27/`).
