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

# Results (v0.46.0+cc590ff / +351287c, 2026-10-03; archive `research/results/T36/`)

Each cell: trades / WR / net R (IS / HO) / max drawdown. OFF = the S6 per-market cell under v0.46.0 (identical to S6).
Stage-1 judge: `scripts/sweep_tools.py judge`. Null p = pooled / IS / HO over 25 seeds.

## ASIA (OFF 1044t / 54.6% / +72.3 = +32.8 / +39.4, dd 22.7)
| cell | definition | trades / WR / net (IS / HO) / dd | stage 1 | stage 2 |
|---|---|---|---|---|
| D1 | opp_flow setups 60m k1 | 657 / 52.9 / **+25.1** (−0.1 / +25.1) / 20.1 | no (1/7 yrs) | – |
| D1c | … 30m | 862 / 52.9 / +34.1 (+6.8 / +27.3) / 20.9 | no | – |
| D2 | same_loss sweeps 60m k2 | 973 / 53.8 / +52.6 (+28.5 / +24.1) / 22.3 | no | – |
| D2c | … 120m | 997 / 53.7 / +54.0 (+25.9 / +28.1) / 24.8 | no | – |
| **D3** | opp_win sweeps 30m k1 | 890 / **55.5** / **+77.4** (+38.8 / +38.5) / **29.2** | **PASS** (IS +6.0, HO −0.9, 4/7) | installed-ratio null (q .102, 980t) p .192 / .115 / .577; **trade-matched null (q .24, 889t) p .038 / .038 / .269 → DID NOT PASS (HO)**; cousin D3c worse than base in both halves |
| D3c | … 60m | 927 / 54.7 / +67.4 (+30.9 / +36.6) / 20.5 | no (c1) | – |
| D4 | same_flow setups 60m k1 | 726 / 54.2 / +40.9 (+22.7 / +18.2) / 22.1 | no | – |
| D4c | … k2 | 932 / 53.9 / +47.1 (+33.3 / +13.8) / 30.9 | no | – |

**T36.D3 / ASIA: DID NOT PASS** — definition "skip when an opposite-side raw-sweep shadow won in the last 30 min and
none lost", base S6-Asia, window 2020-01 → 2026-10: WR 55.5 vs 54.6 and +5.1R, but the whole gain is in-sample (+6.0),
the holdout is −0.9, the drawdown is WORSE (29.2 vs 22.7; HO 20.3 vs 15.2), the trade-matched null is not beaten in
the holdout (p .269), and the 60-minute cousin is below base in both halves (point peak). Longs in HO got worse
(+23.4 vs +35.5), shorts better (+15.2 vs +4.0). A WR rise that does not survive the holdout or the null.
Every other Asia definition is below base in at least one half; D1 (the user's own wording) costs two thirds of
Asia's profit in the engine (replacement already uses the opposing-setup information; reading it before the setup
removes good trades).

## LONDON (OFF 1053t / 53.6% / +51.4 = +25.9 / +25.5, dd 22.8)
| cell | definition | trades / WR / net (IS / HO) / dd | stage 1 | stage 2 |
|---|---|---|---|---|
| D1 | opp_flow setups 60m k1 | 959 / 53.5 / +42.6 (+27.2 / +15.4) / 22.9 | no | – |
| D1c | … 30m | 1029 / 53.4 / +45.4 (+28.0 / +17.4) / 26.4 | no | – |
| **D2** | same_loss sweeps 60m k2 | 890 / 54.2 / **+54.6** (+29.8 / +24.8) / 17.2 | **PASS** (IS +3.9, HO −0.7, 6/7) | null (q .155, 925t) **p .269 / .231 / .423 → DID NOT PASS**; cousin D2c +52.5 (+23.8 / +28.7): opposite half pattern |
| D2c | … 120m | 940 / 53.8 / +52.5 (+23.8 / +28.7) / 22.1 | pass (as a cousin) | – |
| D3 | opp_win sweeps 30m k1 | 835 / 53.3 / +34.8 (+23.1 / +11.6) / 16.9 | no | – |
| D3c | … 60m | 868 / 53.0 / +30.8 (+16.1 / +14.7) / 16.9 | no | – |
| D4 | same_flow setups 60m k1 | 880 / 53.8 / +45.6 (+21.9 / +23.7) / 14.1 | no | – |
| **D4c** | … k2 (cousin) | 1002 / **54.6** / **+69.1** (+28.6 / **+40.6**) / 20.7 | pass (as a cousin; 6/7) | null (q .100, 968t) p .038 / **IS .308** / .038 → not clean in-sample; the k1 neighbour fails stage 1 (point peak) |
| **D4r** | D4c on the **N2c** base (the one re-test) | 579 / 57.0 / +65.8 (+31.4 / +34.4) / 12.8 vs N2c 593 / 56.8 / +62.9 (+29.3 / +33.7) | pass (IS +2.1, HO +0.7, 5/7; 14 trades removed) | null (q .077, 558t) **p .038 / .154 / .192 → DID NOT PASS** |

**T36.D2 / LONDON: DID NOT PASS** — +3.2R (all in-sample), drawdown 17.2 vs 22.8, random thinning at the same rate
does as well one time in four. **T36.D4c / LONDON: DID NOT PASS** — the k=2 cousin ("a third same-side qualifying
setup inside the hour") is +17.7R over base and lowers the drawdown, but 15 of those 18 R are in the holdout, the
in-sample half is not separable from random thinning (p .308), the k=1 neighbour is below base, and on the N2c base
the gate removes only 14 trades (+2.9R, null p .154 / .192). The family stops for this program (anti-churn).

## NEW YORK (OFF 1772t / 49.7% / −38.4 = −24.6 / −13.8) — measured rows
D1 1655 / 50.1 / −23.9 (−9.6 / −14.4); D2 1566 / 50.0 / −25.8 (−27.8 / **+2.1**); D3 1395 / 49.5 / −36.4 (−29.0 /
−7.3); D4 1529 / 49.6 / −34.9 (−18.1 / −16.8). No definition makes NY positive in both halves. D2 (same-side raw
sweeps failing) is the first NY cell with a positive holdout under a flow gate, −27.8 in-sample.

## Program count
8 primary cells (D1-D4 × Asia/London) + 4 NY measured rows + 8 cousins + 1 re-test. **2 primary stage-1 passes
(D3-Asia, D2-London) vs ~0.5 expected by chance; 1 cousin stage-1 pass (D4c-London); 0 full passes.** The labels
(288 tests, 5 hits at p ≤ .05, ~14 expected) said the same thing before the engine did.

## Plain words
We built the thing the idea needs — a ledger that follows every setup of both sides to its own stop or target, so
"how many longs / shorts set up lately and how many of them worked" can be read honestly at each setup candle.
On this base it does not predict the next trade well enough to beat taking fewer trades at random: the best Asia
version raises the win rate from 54.6% to 55.5% and adds +5R, but only in 2020-23, with a bigger drawdown; the best
London version adds +18R but almost all of it in 2023-26, and on the London candidate base it removes 14 trades.
The user's trigger observation stands — opposing setups between the setup and the fill DO mark bad trades — and S6
already uses it (the newer setup replaces the waiting one); reading the flow BEFORE the setup is a different question
and the answer on this base is no.

## Not tried / next
- Stacks (D2 + D4), fill-time cancel variants (the gate re-evaluated while the order rests), continuous scores
  (shadow WR as a size tilt), windows > 240 min, session-scoped "first setup of the night" (a time-of-day idea).
- Raw-sweep flow for D1/D4 and qualifying-setup flow for D2/D3 (the sources were fixed per definition).
- The shadow ledger itself is reusable: it gives, for every bar, a resolved population ~15× the trade stream — a
  base-rate monitor for the forward test (does the shadow WR per side move before the real WR does?).
- Forward shadow: log `flow_*` on every paper_sim setup (already recorded when `setup_flow_source` is on, gate off)
  and re-test D3-Asia / D4c-London on the forward sample only, with the rule fixed now.
