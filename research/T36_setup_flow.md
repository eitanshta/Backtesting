# T36 — Setup flow: the rate of long / short setups and their shadow success rate as a gate (2026-10-03)

Pre-registration written BEFORE the first gated engine run. Code **v0.46.0** (`src/shadow_ledger.py`,
`setup_flow_*` options, default OFF, 225 tests green, OFF cells reproduce S6 exactly under the new stamp).
Base S6 per-market cells (`config/t31_asia.yaml`, `t31_london.yaml`, `t31_ny_c2.yaml`), window 2020-01-01 →
2026-10-01, `same_bar_tp defer`, IS < 2023-06-01 ≤ HO, three market rows (RULE 3), reserve untouched.

## The idea (user, 2026-10-03)
"Maybe a rate of long, short setups, together with the rate of successful long and short setups on a specific
timeframe can serve as an indicator to not go into the trade, and basically raise our win rate."
Trigger observation (same day, v0.45.0, Asia cell, long-only run): the 162 longs S6 had cancelled because a SHORT
setup appeared between the long's setup and its fill traded at WR 44%, −16.1R (IS −2.5 / HO −13.7) vs S6's own
Asia longs at WR 57%. Opposing setup flow around a pending setup carried information, at least in Asia.

## Why this is not the failed P&L-reactive gate
The 2026-07 cooldown / momentum gates read OUR OWN closed trades (one position, ~1 trade per market per night, so
a 6-hour window rarely held enough trades, and the sample was the biased single-slot stream). The embargo failed by
conditioning on the path after the fill. T36 differs on both counts:
1. **Population.** The shadow ledger resolves EVERY qualifying setup of BOTH sides (Asia base: 15,058 qualifying
   setups vs 1,044 trades; raw sweeps: 137,675) by the strategy's own rules without the one-position constraint —
   the features are side-specific ("longs are failing", "a short just paid") and many times denser than our P&L.
2. **Causality.** A shadow outcome exists only from the bar it resolved on (stop or target printed); the ledger is
   advanced before any gate reads it and features are read at the setup candle's close, before that setup is
   added. `tests/test_t36_setup_flow.py` checks prefix invariance (features at bar t from bars[:t+1] == from all
   bars) and that no entry resolves before it fills / fills before it triggers / triggers on its setup bar.
   The gate acts at the INSTALL step (the setup candle), never on the path between trigger and fill.
Honest prior: the measured effect was BETWEEN setup and fill, and S6's replacement rule already exploits it (the
opposing setup replaces the waiting one). A gate that reads flow BEFORE the setup is a generalisation, not the same
thing; the P&L-gate history says the edge's own outcomes are close to memoryless. Expectation: most cells fail.

## The ledger (built, verified)
`setup_flow_source`: `setups` = every sweep that passed every setup gate (the engine's install candidates, before
skip_prob and before this gate); `sweeps` = every sweep candle of either side before any gate. Each entry: setup →
trigger (close through the line) → retest fill AT the line → swing_entry stop (3pt beyond the first swing left of
the entry candle), R ≥ 12 floor (else "rejected") → 1R target / stop, SL before TP, fill-bar TP deferred, 480-bar
cap, flattened at the window close ("flat"), waiting entries "expired" at the session end. Only win/loss feed the
rates. Hand check (2026-01-29 Asia, two entries) matched the raw bars exactly; the post-hoc label join reproduces the
engine's causal features with 0 mismatches on 1,044 / 1,053 / 1,772 trades.

Shadow population, Asia base: setups source 1,744 resolved (925 W / 819 L, shadow WR 53.0%), 10,333 rejected at the
floor, 2,761 expired; sweeps source 19,269 resolved (shadow WR 49.9%). London setups: 1,313 resolved (51.7%).

## Stage 0 — label screen (ranks only; `scripts/t36_flow_labels.py`, `reports/grid_sweep/T36/labels_*.txt`)
6 rules × 4 windows (30/60/120/240) × k ∈ {1,2,3} per source per market = 72 tests per screen, 4 screens for
Asia/London (NY screened separately as a measured row). **Multiplicity: ~14 hits at p ≤ .05 expected by chance;
5 appeared.** The label stage therefore shows NO signal beyond chance; it is used only to rank the two
label-chosen definitions below. Best rows:
- Asia, sweeps, `opp_win` w30 k1: forbidden 234t WR 49.5 −6.8R (IS −0.7 / HO −6.0) vs allowed 810t WR 56.0 +79.0;
  WR gap IS +6.8 / HO +6.4, 5/7 years, year-stratified null p .033 (meets Rule L on labels; w60 p .216, w120 .296).
- London, setups, `same_flow` w60 k1: forbidden 316t WR 49.8 −9.2R (IS +4.4 / HO −13.6) vs allowed 737t WR 55.2
  +60.7; WR gap IS +1.7 / HO +8.3, 5/7, p .047 — the net effect is holdout-only. k2 (94t, p .010) is HO-only too.
- The user's own wording (`opp_flow`, an opposite setup in the last hour): Asia p .33, London p .62 on labels.
- `same_loss` (same side failing) with the setups source has too few resolved entries per hour (~1 per night in
  Asia) to fire (2-3% of trades); it needs the sweeps source.

## Pre-registered engine tests (stage 1), 4 definitions × Asia + London = 8 primary cells; NY measured
One free parameter each (the window or k), fixed now; the cousin is named now. Gate at the install step.

| id | definition (gate / source / window / k) | hypothesis | chosen by | cousin |
|---|---|---|---|---|
| **D1** | `opp_flow` / setups / 60 min / k=1: skip a setup when a qualifying setup of the OTHER side set up in the last hour | the user's measured effect, read before the setup: two-sided sweeping = expansion, not reversion | prior (the user's idea) | window 30 |
| **D2** | `same_loss` / sweeps / 60 min / k=2: skip when ≥ 2 same-side raw-sweep shadows LOST in the last hour and none won | trend-day signature: this side's sweeps keep failing | prior (the user's "rate of successful setups") | window 120 |
| **D3** | `opp_win` / sweeps / 30 min / k=1: skip when an opposite-side raw-sweep shadow WON in the last 30 min and none lost | the other side has the tape right now | label rank (Asia p .033) | window 60 |
| **D4** | `same_flow` / setups / 60 min / k=1: skip when a same-side qualifying setup already set up in the last hour | repeated same-side setups = the level keeps getting swept = trend | label rank (London p .047) | k=2 |

Pass rule, per market (the skill's P2): (1) net ≥ OFF in IS and HO (±3R) and strictly better in one; (2) ≥ 4/7
years not worse; (3) gross R/t > 0. **WR and net R are both reported; a cell that raises WR but lowers net R is
NOT an improvement and is written up as such.** New York counts only if net-positive in both halves. Stage 2 for
any stage-1 pass: 25-seed in-engine `skip_prob` null at q = 1 − installed_ON / installed_OFF (trade-matched q as the
decisive null when the trade counts diverge > 10%), p ≤ .05 pooled and ≤ .10 per half; cousin agrees in sign in
both halves. Anti-churn: 8 primary cells; a cousin lead gets one pre-registered re-test; then the family stops for
this program. Chance expectation ≈ 0.5 false stage-1 pass over 8 cells.

Not tried (listed now): stacks of two gates; fill-time (cancel-while-waiting) versions; the trade's own-side shadow
WR as a continuous score with sizing; session-scoped counts ("first setup of the night" — a time-of-day idea, not a
flow idea; the 3-month smoke suggested it and the full window did not); raw-sweep flow for D1/D4; flatten-day
shadows; windows above 240 min.

---

# Results
(filled after the runs)

## Stage-2 addenda, pre-registered before running (written after the first stage-2 nulls, 2026-10-03)
Installed-ratio nulls: D3_asia p .192 / IS .115 / HO .577 (null trades 979.6 vs the cell's 890, gap 10.1%);
D2_london p .269 / .231 / .423 (gap 3.9%); D4c_london p .038 / IS .308 / HO .038 (gap −3.4%).
1. **D3_asia trade-matched null** (the gap is on the 10% line): `skip_prob 0.24`, 25 seeds, same cell, decisive if it
   disagrees with the installed-ratio null. No change to the pass rule.
2. **T36.D4r — the cousin lead's one re-test** (anti-churn: D4c = `same_flow` setups 60 min k=2 in London beat
   base +69.1 vs +51.4, pooled null p .038 but IS p .308 and the k=1 neighbour fails stage 1). Re-test on the
   nearest DIFFERENT trade stream that matters, as T35 did: the **N2c London cell** (`t31_london` +
   `setup_wick_max_pts 3.0`, +62.9 = IS +29.3 / HO +33.7). Same definition, no new parameter. Pass = the stage-1
   rule vs the N2c OFF cell AND the 25-seed installed-ratio null at p ≤ .05 pooled and ≤ .10 per half. Honest
   note: N2c's trades are a subset of London's, so this is not independent data; a pass means "the flow gate
   survives on the candidate base", nothing more. If it fails, the setup-flow family stops for this program.
