# Research backlog — every untested idea, one list (built 2026-10-03, before T33)

Sources: `research/T32_sweep3.md` "Not tried yet", `research/T31_sweep2.md` "Not tried yet",
`research/IDEAS.md` open items (CLOSURE "Open, deliberately not pursued", X-campaign "STILL OPEN",
T30 near-misses), `docs/START_HERE.md` §8.3, and leads flagged in T31/T32. Base = S6/B2
(`config/trader_ict_asia_london.yaml`) and its per-market cells. Window 2020-01-01 → 2026-10-01;
the fresh reserve (2026-10-02 →) is never loaded.

**Status keys.** TESTABLE-NOW = bars 2020-01-01 → 2026-10-01 on disk are enough. BLOCKED = needs tick
data, trader answers, forward/reserve data, live trading, or data not on disk. Only TESTABLE-NOW items are
in scope for T33+. **Anti-churn rule:** a lead that came from a COUSIN gets exactly one pre-registered
re-test as a primary; if it fails, no further variants of that family in this program. Ideas added while
working carry their reason, written before their result was seen.

## TESTABLE-NOW

| id | idea | origin | plan | status |
|---|---|---|---|---|
| B01 | **V2b: TP = 1.5 × vol24, London** (cousin 1.25) | T32 V2 cousin (+60.9 vs +51.4, WR 61%) — a COUSIN lead → one re-test | T33 || T33: stage-1 pass, DID NOT PASS P2-X (concentration) |
| B02 | V2b in **Asia** (same test, separate market row) | brief / T32 (Asia 1.5 cousin +72.4 ≈ base) | T33 (same test as B01) || T33: neutral, DID NOT PASS P2-X |
| B03 | **Session-only vol measure for the setup WICK** (London): wick ≤ k × tr120 (mean 1m TR of the last 120 bars, excludes the NY day session from the overnight measure) | T32 not-tried | T34 (k calibrated on IS bars before the run) || T34: London stage-1 pass, DID NOT PASS stage 2 (IS p .269; cousin disagrees) |
| B04 | Session-only vol measure for the **FLOOR**: floor = max(12, k × previous-day range) | T32 not-tried | T34 || T34: DID NOT PASS (all) |
| B05 | Session-only vol measure for the **TARGET** (tr120 / pdr) | T32 not-tried | **conditional on B01**: same family as V2b — if V2b fails, not re-opened in this program (anti-churn) || DROPPED (anti-churn: V2b failed) |
| B06 | V3 vol-wick **scoped to London inside B2** (`setup_wick_windows`) | T32 / brief | T33 plumbing: option built (v0.44.0) + combined-config identity run. NOT a new test: V3-London already failed stage 2 and the combined run is arithmetically Asia-OFF + V3-London (windows do not overlap; flatten at window close). Also builds the scoped N2c config for the forward shadow. || T33: built + identity verified |
| B07 | **NY SMT-1h + 20-day SMA (with)** stacked | T32 lead (SMT-NY IS −5.2 / HO +25.2) + T31 R1a (NY loss-cutter) | T33 || T33: stage-1 pass, DID NOT PASS stage 2 (p .192) |
| B08 | **NY SMT-1h + K1** (IC-CISD, 1R) stacked | T32 not-tried | T33 || T33: DID NOT PASS |
| B09 | **A3 as an OVERLAY** on the normal prev-candle sweep (the forming hour raided a key level; setup closes back inside) | T32 not-tried | T33 || T33: DID NOT PASS (all) |
| B10 | A3 with **London-killzone (02:00-05:00) levels** in the pool | T32 not-tried | deferred into B09's follow-up: run only if B09 passes stage 1 in any market. Reason: A3 replacement had 54-178 trades per market; adding one more level to a pool that already did not pass is underpowered on its own. || DEFERRED (B09 had no stage-1 pass) |
| B11 | **K1 4h → 15m** (htf 4h, setup/CISD/protected swing on 15m) | T31/T32 not-tried | T33 — the **3m trigger is not built**: trigger + retest entry stay on 1m (declared deviation) || T33: DID NOT PASS (all) |
| B12 | K1m5 with the **1m FVG kept** instead of the 5m FVG | T32 not-tried | T34 (needs code: `iccisd_ltf_fvg: 1m`) || T34: DID NOT PASS (London +32.3 standalone, below B2) |
| B13 | **C2 on 2h / 4h in Asia** | T32 not-tried | T33 (4h primary, 2h cousin) || T33: DID NOT PASS |
| B14 | **Long-only Asia** (side gap: base Asia longs +63.6R vs shorts +8.7R) | T31/T32 not-tried "where the side gap is large" | T33 — CAVEAT written now: the side split was seen in the base trades, so stage 1 is largely pre-determined; the new evidence is the engine substitution + the null || T33: DID NOT PASS |
| B15 | **Long-only London on the N2c base** (N2c longs +44.8 vs shorts +18.1; HO shorts +3.9) | T31 not-tried ("London wick") | T33 (secondary; base = the N2c cell) || T33: DID NOT PASS |
| B16 | Long-only on the **Asia no-target hold** (X1) | T31 not-tried ("Asia hold") | T34 — first measure X1's side split on its T31 definition (`--flatten day`); test only if the gap is large (≥ 2:1 in both halves), else deferred with that reason || DEFERRED (X1 side gap 1.7:1 in HO < the pre-set 2:1) |
| B17 | **D4: vol24-tilted sizing** (WR by vol24 quintile was monotone in the legacy data) | IDEAS.md X-campaign "STILL OPEN (c)" | T34 — re-score of the base trade list (sizing does not change which trades are taken, so a re-score is exact); size-neutral (mean size 1) || T34: London stage-1 pass, DID NOT PASS stage 2 (IS p .230); tercile cousin meets stage-2 numbers -> T35 re-test |
| B18 | **max_hold_bars neighbourhood** on B2 (240 / 720 vs 480) | skill: "hidden parameters — probe the neighbourhood" | T34 (exit change → P2-X) || T34: UNJUDGEABLE — vacuous (no trade > 226 bars) |
| B19 | **Asia full block 18:00-02:00** instead of the 20:00-00:00 killzone | new idea, reason written now: T28 measured the same rule set over the whole Asia block at +98.2R (IS +45.9 / HO +52.4) vs the killzone's +72.3 (32.8 / 39.4) — better in both halves on a slightly different run — and the killzone was the trader's choice, never tested against its neighbours as a window | T34 (a loosening: no thinning null; cousin 19:00-01:00) || T34: DID NOT PASS (HO −5.8) |
| B20 | Stacks of passed/held London items (N2c + V2b target) | new idea, reason: two independent London levers (selection and exit) | conditional on B01 passing; otherwise deferred || DROPPED (anti-churn: V2b failed) |
| B22 | **Setup-flow gates on a shadow setup ledger** (user idea 2026-10-03: rate of long/short setups + their shadow success rate) | user | T36 — built `src/shadow_ledger.py` + 4 gates; see `research/T36_setup_flow.md` || T36: DID NOT PASS (2 stage-1 passes, 0 full); not tried: stacks, fill-time cancel, continuous score, > 240 min windows, first-setup-of-night |
| B21 | London 02:00-05:00 only (the trader's own killzone, Q15) | START_HERE §7 Q15, T29 caveat | T34 probe (descriptive; the trader's answer decides, not the backtest) || T34 probe: +8.1R (05:00-09:30 carries London) |
| B23 | **Stop-width cap** `max_r_vol_mult` 2.0 (cousins 1.75 / 2.5), skip and phantom | brainstorm 2026-10-05 idea 1 | T37.A || T37: DID NOT PASS (all markets, arms, k); removed trades net positive; dd halves. Not tried: floor-relative cap max(12, k × vol24), touch-time R, tr120 / pdr, cap as 0.5× size |
| B24 | **Asia short veto on VIX9D/VIX ≥ 1.00** at the prior close (cousins 0.95, VIX/VIX3M ≥ 0.95), phantom and skip | brainstorm idea 2 (R1) | T37.B — `ext_flags_file` + `filter_action phantom` (v0.47.0) || **T37: phantom PASS stage 1 + 2 + RW family (adj .049); research candidate, UNCONFIRMED (400-cell screen, RW .46)** → X12. Skip form fails stage 2. Not tried: shorts-only thinning null, lag-2 robustness, half-size, 2×2 with B25 as a judged cell |
| B25 | **Asia long size tilt** 1.5× on low-GEX (lag 2) OR prior-week-low sweep (cousin ES-20d) | brainstorm idea 3 | T37.C3P re-score || T37: stage 1 pass (7/7 yrs), DID NOT PASS stage 2 (HO p .190). Not tried: other GEX thresholds, 1.25×, London / NY long side as primaries |
| B26 | **London 20-day drift size tilt** 1.5× with / 0.5× against (cousin BOCPD) | brainstorm idea 4 | T37.C4P re-score || T37: stage 1 pass (6/7), DID NOT PASS stage 2 (IS p .257, cousin IS −1.5). Not tried: 10d / 40d, 1.25×, ES London OOS |
| B27 | **NY with-drift tilt or side filter** (20-day drift), London + NY | T37.C4P post-hoc NY row (+18.4 / +33.1, p .010 / .104 / .014, cousin agrees; NY still −6.1 IS) — a POST-HOC lead → exactly one pre-registered test, charged to the family | next sweep (re-score; NY rule: net-positive both halves) || T48.1: London DID NOT PASS (G −6.3 / +7.3, p .047 / .244 / .059, cousin r10 negative); NY stage-1 pass (ON +6.0 / +26.6), DID NOT PASS stage 2 (IS p .103), lead P43 (reserve). Family spent. |
| B28 | **Pooled event calendar** (macro mornings in London, mega-cap earnings nights in Asia, opex-week shorts) + direction-aware earnings fade | brainstorm idea 8 | T37.D — calendar built (`research/T37/D_events/data/calendar_days.csv`) || T37: DID NOT PASS (Asia flagged trades won; London IS −4.3). Not tried: macro flag in the NY window (08:30 releases, 14:00 FOMC), window from 08:30, pre-market reporters, weekly opex |
| B29 | **London opex-week shorts** veto, stand-alone | T37.D post-hoc component (124t −9.1R, −5.0 / −4.1, p .062 / .081 / .195) → one pre-registered test | next sweep (phantom; reserve for confirmation) || T48.2: DID NOT PASS stage 2 (p .0605 / .0815 / .221, cousin HO −0.2); underpowered (MDE 37R); 7 losers = 80 % of G. Family spent; flag file registered for the forward log. |
| B30 | **Asia long veto on yen-surge (≥ 2 % 5-day) / BoJ nights** (cousin 3 %) | brainstorm idea 9 | T37.E || T37: DID NOT PASS, sign reversed (flagged longs +21.1R, +0.27 R/t). Not tried: Asia shorts on those nights, yen weakness, D-day noon rate, BoJ change vs hold |
| B31 | **Asia 1/3 runner** `tp_fraction 0.6667` (cousin 0.5), to 00:00 (F1) and held to 09:30 (F2) | brainstorm idea 5 | T37.F || T37: F1 DID NOT PASS (HO −28.9); F2 stage-1 pass, DID NOT PASS P2-X (tail, dd, 2020-driven). Runner adds R on kept trades, loses more to slot occupancy (196 blocked setups). Not tried: f = 1/3, runner capped 2-3R, R6 conditional cousin |
| B32 | **Non-blocking runner** — the runner leg rides as a second position while new setups are still taken | T37.F lead (occupancy cost HO −14.1R is the whole failure) | needs code: a second concurrent position slot in `sim_engine` + RULE 2 wiring (MINOR version) || BLOCKED on the build decision (X13) |
| B33 | **Floor-relative stop cap** max(12, k × vol24) — separates "wide stop" from "quiet night" | T37.A lead (109/340 Asia, 227/562 London phantoms at 2.0 were nights where k × vol24 < 12) | needs an option (`max_r_vol_floor`) or an emulation; one pre-registered test || T48.3 (fill-time flag form, floor 18 — max(12,…) shown vacuous): Asia / London DID NOT PASS (G ≈ 0); **NY PASS on 2020-26 (G +47.7 / +38.6, ON +23.1 / +24.7, p .0005 / .007 / .016, 7/7 yrs, cousin 24 same sign, engine identity exact) — lead P44, unconfirmed; mostly an absolute 18-pt cap (+76.9 of +86.3); kept set = 12-18-pt stops → ticks needed.** Family spent. |
| B34 | **Composite Asia long tilt** incl. yen-surge / BoJ nights (P28) beside low-GEX / PWL (P24) | T37.E + T37.C3P post hoc — same "post-stress dip-buy" family; charged with both looks | one pre-registered re-score, after B24's confirmation data exists || untested |

## BLOCKED

| id | idea | blocked by |
|---|---|---|
| X01 | Trailing stop (R10d) — adverse vs lagged disagree on bars | tick data (the three purchased months are lost; re-buy ~$17) |
| X02 | Order flow at the sweep (aggressor imbalance) | tick data purchase (decade scale; hundreds of $) |
| X03 | SMT vs YM / RTY | data not on disk (only 12-month YM/RTY files; 2020+ needed) |
| X04 | Every DID-NOT-PASS re-run on the base the forward sample confirms | forward data |
| X05 | Reserve sign-check of S6c / N2c / any T33+ candidate | reserve needs ≥ 6 months (from 2026-10-02) |
| X06 | Asia no-target hold (X1) and K1-NY no-target as deployable rules | forward sample (held leads; tail bets) |
| X07 | Re-tests of T31 primaries on the same base (N1 trigger body, R5 re-touch cancel, N2/N2b, N3 SMT 1m, T30 near-misses) | already tested on THIS base — a re-run is identical; re-open on a new base (forward) |
| X08 | Trader definitions Q10/Q16 (where their 1h/4h candles start, which session levels), Q12 (CISD level: lowest low vs first open), Q13 (stop 1-2 ticks), Q17 (hold overnight), Q18 (wick in points or share, 1m or hourly) | trader answers (variants already measured where buildable: K4a, K1, N2/N2c, A3) |
| X09 | ES + NQ static blend | out of scope (NQ only) and falsified on honest labels |
| X10 | paper_bot rewiring (Q19) / live forward test | user consent + live trading |
| X11 | Small-stop configs judged on ticks | tick data |
| X12 | **Confirmation of T37.B (Asia short veto on VIX9D/VIX ≥ 1.00)** on unseen data | the reserve (≥ 40 flagged Asia shorts from 2026-10-02, ≈ 1.5 yrs) or a user-granted RULE 4 exception for one confirm-only look at 2016-19 Asia shorts |
| X13 | Second concurrent position slot (non-blocking runner, B32) | build decision (MINOR version; `sim_engine`, `backtest_sim`, `paper_sim`) |
| X14 | Order-flow grab-vs-breakout at HTF sweeps (brainstorm idea 10) and the runner's intrabar ordering (T37.F) | Databento purchase (NQ trades/tbbo 2020-26, ~$50-400; also restores the lost tick months) |
| X15 | Live VIX flag path: CBOE 16:15 ET close read before 18:00 ET into `ext_flags_file` (paper_sim reads it once at start-up); FRED republishes next day | forward-test start (user) |

## Ledger (filled as sweeps run)

| sweep | primary cells | stage-1 passes | full passes |
|---|---|---|---|
| T33 | 16 | 3 (V2b-A, V2b-L, SMTS-NY) | 0 |
| T34 | 12 (+1 vacuous, not counted) | 2 (WT-L, D4-L) | 0 |
| T35 | 1 (D4 tercile re-test on N2c) | 1 | 0 |
| T36 | 8 (setup-flow gates on the shadow ledger, D1-D4 × Asia/London; + NY rows, cousins, 1 re-test) | 2 (D3-A, D2-L) + 1 cousin (D4c-L) | 0 |
| T37 | 19 (brainstorm ideas 1-5, 8, 9 in six lanes; + 25 cousins, 33 report rows) | 6 (B-ph, B-sk, C3P, C4P, D-ArmB, F2) | **1 (B phantom — unconfirmed; RW adj .049 over T37, but .46 over the 400-cell screen it came from)** |
| T48 | 6 (B27 L+NY, B29 L, B33 A+L+NY; + 6 cousins, 13 report rows) | 3 (B27-NY, B33-NY, B29-L) | **1 (B33-NY — unconfirmed; bars-only, reserve + ticks)** |
| **total** | **62** | **17** | **2 (both unconfirmed)** |

Chance expectation: ~1 false stage-1 pass per 15-20 cells (≈ 1.5-2 here). **Status: every TESTABLE-NOW item is tested
or deferred with its reason (B10, B16: pre-set conditions not met; B05, B20: dropped under anti-churn). Program stopped
after T35 (3 of the 6 allowed sweeps).** Remaining work is BLOCKED (table above) — chiefly the forward sample.
Not built (would be new ideas): K1F as an ADDITIONAL setup source beside B2 London (needs a second state-machine
track), a real 3m trigger for K1 4h→15m.

## T47 — volume profile (added 2026-10-26, untested)

Candidates VP1-VP15 from the Cam Cap volume-profile playlist, with definitions, roles and priors:
`research/T47_volume_profile/TEST_IDEAS.md`. Tool: `src/volume_profile.py`. TESTABLE-NOW: VP1-VP14
(1m bars; POC-keyed rules need the hlc3 approximation cousin). BLOCKED: VP15 (absorption / delta — tick data).
**Wave L DONE 2026-10-27** (VP1-VP9, VP12, VP14 as overlays: 0 passes). **Wave E DONE 2026-10-27** (VP10 node target,
VP13 balance fade, VP11 node stop, first-tap level entry, in the engine: 11 cells, 0 passes; leads P39-P42; verdicts in
`battery/VERDICTS.md`). **Wave F DONE 2026-10-27** (reclaim exit, H, C, F stop-after-loss: 0 passes). **Wave G DONE
2026-10-27** (reclaim stop-tightening, stacked-level A: 0 passes; moving-POC target, prior-week levels, 16:00 anchor,
stop-after-first-win skipped with reasons). **T47: L + E + F + G, 0 PASS; on-disk list exhausted.** Remaining need the
user's go: X13 second slot (runner-to-node), reserve checks of the four Wave-E leads (P39-P42), VP15 (tick data);
TradingView visual check of the definitions. **Live-path item:** paper_sim
volume-profile options need bar priming back to 18:00 and a reconnect-gap check before any deployment.
