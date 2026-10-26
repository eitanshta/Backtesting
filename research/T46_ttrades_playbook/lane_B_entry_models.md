# T46 — Lane B: entry models (A+ checklist, CISD, order blocks) — testable playbook

_Written 2026-10-26 by the lane-B Fable agent. Design only: no code, config or data was touched. Base = S6
(`config/current.yaml` = `config/trader_ict_asia_london.yaml`, per-market cells `config/t31_{asia,london,ny_c2,ny_noc2}.yaml`).
Yardstick = RULE 4 (bars 2020-01-01 → 2026-10-01, IS < 2023-06-01 ≤ HO, `same_bar_tp: defer`, reserve from
2026-10-02 untouched), RULE 3 (Asia / London / New York rows always), the `optimize-research` skill (definition check,
power statement, role, stage 1 → stage 2, phantom beats skip). Sources: transcripts 02, 07, 05, 10 in `transcripts/`
(auto-captions — "Clos" = close, "ordered block" = order block, "rated" = raided, "fifth instructor" = shift in structure)._

Other lanes: A = bias / liquidity / Power-of-3 (the "box setup", AMD, premium-discount dealing ranges, draw on
liquidity); C = timing (Silver Bullet, killzones, FVG). Cross-lane dependencies are flagged where they arise; nothing
in those lanes is re-defined here.

---

## 0. How the videos' vocabulary maps onto S6 (read first)

| ICT / TTrades term (these four videos) | S6 object today | engine field / option | status |
|---|---|---|---|
| "stop raid" / "sweep of a high" / "manipulation" | the 1m setup candle: high > previous candle's high, close back below (`sweep_mode: reject_high`) | `sweep_of()`, `st["setup_wick"]` | **S6 sweeps the previous 1m candle's high**; the videos sweep a swing / pool (lane A; T27.A1/A2 measured) |
| "up close candle or series of up close candles" that made the high | the up-close run ending at the setup candle or the candle before it | `_protected_swing()` → `cisd_run_len`, `cisd_level` (= **lowest low** of the run, the cheat-sheet reading) | the run exists in code; the **opening price** of its first candle (the videos' level) is NOT computed |
| "order block" (bearish) | that run (= the OB candles) | — | OB open / body / mean threshold not in the engine |
| "change in state of delivery" (CISD) | a close below the OB open | S6's trigger is a close below the **setup candle's low** (`line`); `strategy_mode: iccisd` uses the lowest-low level | different level → entries B1 / B3 |
| "manipulation high" / "protected swing" / "stop on the high" | highest high over run ∪ setup candle | `prot_swing`, `stop_mode: protected_swing` (+`swing_stop_ticks`) | built (T27.B4 / T31.K4) — did not pass with the retest entry |
| "stop on the other end of the order block" | body extreme of the protected candle | `stop_mode: protected_body` (T31.K4b) | tested, did not pass (floor-confounded) |
| "retest the order block" | the resting limit at the line (`entry_mode: break_retest`) | `line` | the level differs (B1) |
| "mean threshold" (50 % of body high → body low of the OB) | — | — | not built (B3) |
| "market structure shift / displacement" (A+ item 2) | S6's trigger (close through one candle's extreme) is a ONE-candle break, not a structure break | — | tested as deeper confirmation (T27.B1 label, B3, embargo); whole-model only in B5 |
| "discount / OTE of the displacement range" (A+ item 3) | — | — | T26: premium/discount dead on 3 range definitions (as a feature); re-enters only inside B5's package |
| "PD array: FVG / OB / breaker / OTE" (A+ item 4) | S6's gate: the setup candle CLOSES inside a 1m FVG (`fvg_mode: close_in`, either side) | `fvg_*` | FVG = lane C; OB = this lane; breaker not proposed (§5) |
| "important level / higher-time-frame PD array" (OB validity, video 10) | London only: the forming 1h candle swept the previous hour (`htf_c2_*`) | — | hourly FVG / previous OB as the "important level" = lane C / A (cross-lane, §6) |
| "stop raid before the displacement, else not interested" (video 02) | guaranteed by S6's order setup → trigger | — | nothing to test |
| "a tick below the low — I do not count that" (video 02) | S6 counts any excess, even one tick | — | **untested → B2** |
| "I prefer a minimum of 2R", partials, −2 to −2.5 SD projections | 1R fixed; 2R (T27.E1a, T31.R10a), structural targets (E1b), partial + runner (T37.F) did not pass | `tp_r_mult`, `tp_fraction` | exits — not re-proposed here (§5) |

**Shared definitions for every entry below (fixed now).** Bars are 1-minute NQ in ET; bar *i* is complete at its
close and a decision "at bar *i*" reads only bars ≤ *i*. **S** = the S6 setup candle (index *s*), **prev** = S−1.
Short case throughout; long mirrors (down-close run, lows for highs, max for min). Everything S6 already does
(gap gate, sessions, London C2, 12-pt floor, swing stop, 1R, replace, 8 h hold cap) is unchanged unless an entry
says otherwise.

- **Up-close run U** (= the engine's `_protected_swing()` rule, reused verbatim): if S.c > S.o the run ends at S;
  else if (S−1).c > (S−1).o it ends at S−1; else there is **no run**. Extend left while c > o. A doji (c == o)
  ends the run. *Alternatives not taken:* doji continues the run; a run allowed to end at S−2 ("the candles that
  made the high" when S−1 is a small red candle); a 2m/5m run.
- **OB** = U. **OB_open** = open of U's first (oldest) candle. For consecutive up-closes each open ≈ the prior
  close, so OB_open is also the run's lowest body — the video-10 "lowest body down-close candle" (long mirror)
  and the video-07 "opening price of the first candle" coincide except across gaps.
- **OB_body_hi** = max over U of max(o, c); **OB_body_lo** = min over U of min(o, c);
  **MT** (mean threshold) = (OB_body_hi + OB_body_lo) / 2, rounded to the tick.
- **prot_swing** = highest high over U ∪ {S} (no run → S.h). Already in the engine.
- **Line_S6** = S.l (short) / S.h (long). **depth** = S.h − prev.h (short) / prev.l − S.l (long), in ticks (0.25 pt).
- **Decision time** for every setup-time feature = the close of S (`setup_dt`), the moment the engine installs the
  setup and the key the engine's `ext_flags_file` matches on — so every phantom screen can be confirmed in-engine
  exactly (T44 pattern).

---

## 1. Extracted concepts, per video

### 1.1 Video 02 — "A+ ICT Entry Checklist" (0xygpCMwxbQ, 1.1 M views)

**The checklist, in the order taught** ("we'll go through them in order"):
1. **Stop raid** — "a low was put in before it was raided or broken". Quantifier: "we did go a tick below this low
   but I do not count that personally" → a one-tick excess is NOT a raid. "I prefer to have a stop raid prior to
   the displacement … without a lower time frame liquidity raid prior to a move I am not interested in it."
2. **Market structure shift / displacement** — "a previous high was broken and aggressively moved over"; judged
   candle by candle: "have we shifted structure yet? no. with this next candle we have shifted structure."
3. **Return to discount / premium** ("a little bit flexibility") — "I'm not looking to long above this 0.5"; the OTE
   "narrows down my discount range" (the 0.62-0.79 retracement of the displacement leg; the video never states the
   fib numbers — standard ICT OTE assumed, flagged as an interpretation).
4. **A PD array in that zone** — "generally I prefer to have a fair value gap or an order block but I will also use
   an OTE … as well as a breaker block"; the OB is "this down close candle right here"; the breaker is "these up
   close candles here before the raid on liquidity". Choice among them is explicitly discretionary: "comes down to
   risk to reward and what catches my eye … find a balance between risk to reward, what catches my eye and just
   getting into the trade."
5. **Risk** — "my stop on this low" (the raid low), "first partial here", target = the opposing liquidity, optional
   break-even. (Exit side — not proposed in this lane; see §5.)

**Mechanical reading (most faithful):** raid of a swing low (depth > 1 tick) → a later candle closes above the
nearest prior swing high (MSS) → wait for a retrace to ≤ 0.5 of [raid low, MSS high], preferably 0.62-0.79 → rest a
limit at the OB open (the down-close candle(s) that swept the low) if it sits in that zone, else at the FVG / OTE →
stop beyond the raid low. **Alternate reading:** item 2 is satisfied by any displacement candle (large body closing
above the setup candle's high — i.e. S6's own trigger with a body gate, T31.N1 territory) rather than a swing break.
**Vague:** which swing is "structure" (1m pivot? 5m?), how aggressive is "aggressively", which of FVG/OB/OTE wins
when several are present, the OTE numbers.

### 1.2 Video 07 — "Change In State Of Delivery [CISD] — Orderblock Formation" (CHIK5oBRKiw, 673 k)

- **Definition:** "this up close candle here gets closed below … that is when the change in state of delivery occurs
  when the **opening price** of this up closed candle or series of up closed candles gets closed below". With a
  series: "I use the **opening price of the first candle**". A close ABOVE the OB open is not enough: "price is failing
  to close below this level" → no CISD yet.
- **A new sweep resets the series:** "then now we get a new sweep of a high so now where would I look … close below
  these series of up close candles here" — the run is the candles that made the NEWEST high (S6's replace logic does
  this: a newer qualifying setup replaces the waiting one).
- **The level doubles as the entry:** "looking to retest the order block with my stop on the high" — entry at the OB
  (its open), stop on the manipulation high (= prot_swing). Later: "price trades and closes below this candle here
  which is now validating it as an order block".
- **The setup candle itself can be the CISD:** box example — "price already closed below the opening price of that,
  validating it as an order block, so then I can look for an entry here" → no later confirming candle is needed when
  the sweep candle closes through the OB open.
- **Preference, not rule:** "I generally prefer a lower time frame sweep with my entry models"; "I'm only going to be
  looking for entries within a premium of this dealing range" (lane A, T26 measured location dead).
- **Targets:** "minimum of 2R", "−2 to −2.5 standard deviations" of the manipulation leg, London lows, equal lows
  (exit side; §5).
- **Mechanical reading (faithful):** level = open of the first candle of the up-close series ending at / just before
  the sweep candle; CISD = any 1m close below it, including the sweep candle's own close; entry = limit at that
  level; stop = manipulation high. **Alternate:** level = the lowest low of the series (the user's IC-CISD cheat
  sheet, BACKLOG Q12) — already built as `cisd_level`. **Vague:** doji inside the series; does the series have to END
  at the sweep candle; the 2m/5m chart used in the examples vs our 1m.

### 1.3 Video 05 — "Orderblocks Simplified" (Y8DkNYhq0X0, 795 k)

- **Validity:** "the first thing we look for in a bearish order block example is a sweep of a high, the next thing we
  look for is a break of structure down — this is when our order block is valid"; the OB = "the up close or series of
  up close candles which took or swept this liquidity before the move down".
- **Which price of the OB:** "my favorite is the opening price of this candle or series of candles, however you can
  also use the wick or the mean threshold".
- **High- vs low-probability OB:** "high probability order blocks … with large candle bodies and small wicks, I prefer
  to use the opening price"; small-body OBs → "the wick to the open", used "only … in a downtrend or uptrend and that
  is the only up close or down close candle on the range".
- **Which candle in a cluster:** "why not this little candle right here — I want the big full-bodied candle on the
  move down that swept below"; a series counts because "if you move up a time frame that becomes a single candle".
- **Mean threshold:** "from body high to body low, 0.5 fib of that area … my stop size reduces from 3.5 points to
  1.75 points" (entry closer to the invalidation).
- **Vague:** "large body / small wicks" has no number (B4 fixes 0.5 of range, cousin 0.6); "break of structure" is
  drawn, not defined.

### 1.4 Video 10 — "Order Blocks Simplified" (DMUiDBnTYc8, 563 k) — the longer OB video

- **Full definition:** "we reach into an **important level**, we create a high or buy side liquidity, we sweep that
  high, and then displace and close below the opening price of the single or series of up close candles into this
  important level … then when price retraces back into the order block it is used as resistance".
- **Sweep preferred, level mandatory:** "order blocks don't necessarily need a sweep … but I do prefer that and so I
  always wait for a sweep. The most important part … is waiting for an important level. If we get this pattern at a
  random spot in a chart it doesn't mean anything." Worked example: 5m OB without an hourly level → stopped out; with
  an hourly FVG → 2R hit. (Cross-lane: the hourly FVG / previous OB is lane C / A.)
- **Mean threshold = respect / invalidation:** "I don't want to see any closes below the mean threshold"; used as the
  entry "when we have a larger series of candles in which the opening price does not make sense for an entry".
- **Continuation OBs** ("buy side of the curve"): a down-close candle INTO a previous OB, an FVG, or a sweep of a
  low, that then gets closed over — a second entry after the smart-money reversal.
- **Stops:** "on a swing high or low or the other end of the order block … I personally prefer to have my stop on the
  swing low and adjust my entry to get closer to my invalidation point rather than adjust my invalidation to get
  closer to my entry" → with a wide OB, enter at MT, keep the swing stop.
- **Vague:** what makes a level "important" (hourly FVG, previous OB, a swept swing — listed, not ranked); the chart
  timeframe (5m with hourly levels; we run 1m).

---

## 2. What was already tested (grep of IDEAS / T27 / T31-T37 / POSITIVES / BACKLOG_RESEARCH / memory)

| prior test | what it was | verdict | bearing on this lane |
|---|---|---|---|
| T27.B1 (label, B0) | CISD at the trigger, **lowest-low** reading, run ≥ 2 | FAIL (keeps losers) | the OPEN reading was T27 §2's original definition, replaced by amendment 1 *before any run* — never measured |
| T27.B2 | CISD-level entry (engine) | cancelled (B1 failed) | B1 here is its first-open sibling |
| T27.B3 / T31.N1 | expansion / body ≥ 0.6 on the TRIGGER candle | FAIL / efficiency lead (Asia) | B4 gates the OB candles BEFORE the sweep, not the trigger |
| T27.B4 | Track A market entry on the trigger close + protected-swing stop | FAIL; "the retest does real work" | keep the retest entry in every entry below |
| T31.K1 (`strategy_mode iccisd`), T32 K1m5, T33 K1H4, T34 K1F | the full IC-CISD sequence (HTF reversal + T-spot + lowest-low CISD line + protected-swing stop) | DID NOT PASS, all markets | the package included an HTF gate and the lowest-low line; neither the bare OB-open line on S6 nor the A+ package was run |
| T31.K3a / K3b / K5 | deeper limit entries (gap edge, trigger mid) + cancel on close-back | below base: "better prices, fewer fills, less money" | B3 is a new member of this family (OB-body anchored) — prior low |
| T31.K4a / K4b | tight (1-2 tick) / body (`protected_body`) stops with the retest entry | DID NOT PASS (floor-confounded) | "stop on the other end of the OB" = ALREADY TESTED; B1 keeps `swing_entry` |
| T16-T18, T21 | setup-candle definitions, entry AT the rejection candle, pre-entry bracket | all failed; tick replay killed the one survivor | the same-bar trap for any small-R entry (§ traps) |
| T26, T27.D3 | premium/discount, midnight-open side | dead as features | OTE / discount only inside B5's package |
| T27.A1 / A2, T31.R9 (`setup_wick_rule: longer`) | sweep of PDH / session H-L / equal highs; wick longer than the prior swing's | A1 lead (London, thin), rest FAIL | "sweep of a pool" is lane A; `setup_wick_rule: beyond` (price above the prior swing high) appears never run — noted in §5 |
| T27.E4, E1a/E1b, T31.R10a-d, T37.F | close-beyond-swing exit, 2R, structural targets, trailing, partial + runner | did not pass / unjudgeable | the videos' 2R / projections / partials are not re-proposed |
| T31.R5 / R5b | next-candle re-touch cancel / embargo | efficiency lead / fail — "the instant re-touch IS the trade" | conditioning on the pre-fill path loses; B3's cancel is at a level, not a delay |
| T44 / T45 | hourly opposing run, day-range used (phantom) | 0 passes; reversed in London | sweep **depth** of the 1m candle (B2) is a different object from the hourly run |
| IDEAS.md H1 (2026-06), T41 | "sweep depth" listed as a feature idea / ML input | never a pre-registered gate | B2 is the first direct test |

---

## 3. Playbook entries

Common to every entry: three market rows (`t31_asia`, `t31_london`, `t31_ny_c2`; `t31_ny_noc2` as a report row);
IS / HO / per-year; `same_bar_tp: defer`; clean version stamp (RULE 1); option default OFF, wired in
`backtest_sim.py`, `backtest_hybrid.py` AND `paper_sim.py` (RULE 2); anchor test green; 20 printed trades for any
new line / entry mode before a number is quoted. Verdict wording per the skill ("did not pass on this base …", with
the MDE and the not-tried list). Working folder: `research/T46_ttrades_playbook/laneB/` with `PREREG.md`,
`features.py` (per-trade setup-time features, no outcomes), `definition_sample.csv`, `power_*.json`, `RESULTS.md`.

**Stage-2 rule for a line / entry-price change (B1, B3, B5) — the skip null is for filters, so:**
(i) the cousin agrees in sign in both halves; (ii) **mechanism split**: ON and OFF share every setup where the new
level equals Line_S6 or no run exists, so the gain must sit in the "level differs" bucket (report net per bucket; a
gain in the identical bucket is a bug); (iii) tail guard P2-X ①: top 5 % of trades ≤ 50 % of the gain and the gain
survives removing the best year; (iv) max drawdown per half ≤ 2 × base; (v) **R-floor bound**: both arms re-run at
`min_r_pts: 14` — the sign must hold (same-bar TP optimism grows as R shrinks; no tick data, so this is the bound);
(vi) if ON installs ≥ 10 % fewer trades than OFF, a 25-seed `skip_prob` null on the OFF cell at
q = 1 − installed_ON / installed_OFF, p ≤ .05 pooled and ≤ .10 per half, so the gain is not "trading less".
PASS = stage 1 ∧ (i)-(vi) ∧ Bonferroni over the entry's primary cells (3 markets × p_pooled ≤ .10 where a p exists).

**Stage-2 rule for a phantom filter (B2, B4)** = T44's: trade-matched phantom null (`scripts/sweep_tools.py
phantom-null`, 2,000 draws per half, p ≤ .05 pooled, ≤ .10 per half) ∧ cousin G > 0 in both halves ∧ Bonferroni over
the primary cells ∧ engine confirmation of the pre-named cell via `filter_action: phantom` + `ext_flags_file`
(flagged count equal, net within 0.1 R).

---

### B1 — The order-block open as the line: CISD trigger + retest entry at the OB open

- **Source.** Video 07: "when the **opening price** of this up closed candle or series of up closed candles gets closed
  below … that is when the change in state of delivery occurs"; "when there is more than one up closed candle … I use
  the opening price of the first candle"; "looking to retest the order block". Video 05: "my favorite is the opening
  price of this candle or series of candles". Video 10: "displace and close below the opening price of the single or
  series of up close candles".
- **Plain-language hypothesis.** S6 confirms the reversal and buys the retest at the sweep candle's LOW — one
  candle's wick, an arbitrary point. The videos use the price where the last up-move STARTED (the OB open): a close
  through it ends the upward delivery, and the retest to it is the order block being traded. Using that level as the
  line should pick better triggers and better retest prices.
- **Role.** Entry model (trigger level + entry price), tested in that role.
- **Exact definition (short; long mirrors).** At the close of S compute U and OB_open (§0). **line = OB_open if U
  exists, else Line_S6** (the setup trades exactly as S6 — the primary isolates the level). **Trigger:** the setup is
  armed when a 1m bar closes below the line — **including S itself** (if S.c < OB_open the CISD has already happened;
  video 07's "price already closed below the opening price of that"); otherwise the first later bar with c < line.
  **Entry:** a resting limit AT the line from the bar after the trigger bar, filled by the existing `break_retest`
  touch rule. **Stop:** `swing_entry` + 12 ticks, unchanged (one change at a time; the videos' "stop on the
  manipulation high" is a report row, below). **TP** 1R from the line; `min_r_pts 12` applied at the fill as today;
  replace logic, gap gate, C2, sessions unchanged. *Interpretation choices and the alternatives not taken:* run rule
  as in `_protected_swing()` (alt: allow the run to end at S−2; doji continues); the sweep candle may be the CISD
  (alt: require a later bar); fallback to Line_S6 with no run (alt: do not install — T27.B2's wording; it confounds
  occupancy); level = first open (alt: lowest low = the cousin; alt: the OB's wick-to-open for small bodies, video
  05 — not taken, no number given).
- **Geometry to know before reading results.** If U ends at S (S is green), OB_open = S.o ≥ S.l → the line is at or
  ABOVE Line_S6: an earlier trigger, a higher (better) short entry, a **smaller R** (fewer trades clear the 12-pt
  floor). If U ends at S−1 the line can be on either side of S.l. Buckets to report (counts, net, WR, median R, ON vs
  OFF): `no_run` (identical by construction), `line_eq`, `line_above_S6`, `line_below_S6`, and `trigger_at_S`.
- **Plug into S6 / build.** New option `line_mode: "setup_extreme" | "ob_open" | "cisd_low"` (default
  `setup_extreme`; `cisd_low` reuses `cisd_level`). In the install block where `strategy_mode == "iccisd"` already
  overrides `st["line"]`, add the `line_mode` override for the default strategy; `_protected_swing()` returns one
  more field, `ob_open` (= `run[0].o`), `None` with no run. The "trigger may be S itself" rule: after install, if
  `st["line"]` is beyond S's close in the trade direction, go straight to the armed state with `breakout_dt = S.dt`
  (the resting limit then lives from S+1). `setup_filtered` gains no new reason (fallback, not a gate). Smoke test: 20
  printed trades with S.o, S.l, run length, line, trigger bar, fill, stop; identity run at the default reproduces S6
  bit-for-bit; verify `trigger_at_S` fires on a known month.
- **Markets.** Asia, London, NY-c2 (verdict cells); NY-noc2 report.
- **Primary / cousin.** Primary `line_mode: ob_open`. Cousin `line_mode: cisd_low` (the cheat-sheet reading, BACKLOG
  Q12's other answer; never run standalone in-engine — K1 wrapped it in the HTF sequence). Report rows (not cells):
  ob_open + `stop_mode: protected_swing` (the videos' stop; K4 says expect worse), ob_open with "later bar only"
  trigger.
- **Pre-registered pass / kill.** Stage 1 per market (net ≥ OFF in IS and HO ± 3 R, strictly better in one; ≥ 4/7
  years not worse; gross R/t > 0; NY must be net-positive in both halves). Stage 2 = the line-change rule above.
  Before any outcome: `features.py` writes per base trade run_len, ob_open, line_S6, delta = ob_open − line_S6,
  trigger_at_S; `definition_sample.py --value-col delta --threshold 0 --n 10` → the user checks ~20 setups on the
  trade-review dashboard (is the drawn OB the one the videos would draw?); `power_check.py --trades <base> --flag-frac
  f` with f = the measured run-exists share per market × half (a floor: an entry change re-times trades, so the real
  MDE is larger); record the MDE and the positive control in PREREG.md.
- **Expected sign and mechanism.** Honest prior ~15 %. Every DEEPER confirmation tested (lowest-low CISD label,
  trigger-body, embargo) kept losers; the OB open is usually a SHALLOWER level — the untested direction — and it is
  the single most repeated mechanical rule in the four videos. Mechanism prediction: the gain, if any, sits in
  `line_above_S6` with a higher WR at a smaller R; a gain in `line_below_S6` would be the deeper-confirmation story
  again and should be read with T27.B1 in mind. Cost side: smaller R raises friction-in-R (0.029 at 12 pt →
  0.043 at 8 pt) and floor rejections — expect fewer trades per market.
- **Novelty.** NEW VARIANT of T27.B1/B2 (level = first open instead of lowest low; engine, not label; S6 base; the
  sweep candle may itself be the CISD). Not covered by T31.K1 (which also required an HTF reversal and T-spot).
- **Traps.** Lookahead: U, OB_open and the trigger-at-S flag use bars ≤ S only; the fill uses later bars only
  (prefix test as in T44: recompute on arrays truncated after S, 0 mismatches). Same-bar: smaller R → more fill-bar
  TP ambiguity; `defer` + the floor-14 re-run bound it; report the share of ON trades with R < 17 pt vs OFF. If a
  resting limit at a level ABOVE S.l is placed while the market is already above it (possible when the trigger is S
  itself and S+1 opens above OB_open), the order is marketable — treat it as a fill at the next open (the engine's
  `sweep_mid` already handles the marketable case; reuse that branch) and count those fills in a separate bucket.

### B2 — A one-tick sweep is not a raid: minimum sweep depth (phantom)

- **Source.** Video 02: "if you notice we did go a tick below this low but I do not count that personally".
- **Plain-language hypothesis.** A sweep that exceeds the previous candle's high by a single tick is noise, not a
  stop raid; S6 trades it anyway. Vetoing those setups (slot held, no order — the phantom form) should raise net R.
- **Role.** Entry filter (veto) → phantom (T37 rule: skip lets opposite-side substitutes in).
- **Exact definition.** depth = S.h − prev.h (short) / prev.l − S.l (long), measured at S's close in ticks.
  **Phantom when depth ≤ 1 tick (0.25 pt).** No other change. Cousin: phantom when depth ≤ 3 ticks (i.e. require
  ≥ 1.0 pt). *Alternatives not taken:* depth relative to vol24 or to the setup candle's range (the quote is absolute);
  depth against a swing / pool rather than the previous candle (lane A).
- **Plug into S6.** No engine change: screen from the base trade lists (phantom identity: G = −Σ net R of the flagged
  trades), then confirm the pre-named cell (Asia, depth ≤ 1 tick) in-engine with a flag file of every (1m bar, side)
  in the market window built from bars alone, `filter_action: phantom` + `ext_flags_file`. Report depth deciles
  (R/t, WR) descriptively — not a cell.
- **Markets.** Asia, London, NY-c2 verdict cells (3 primary); NY-noc2 report.
- **Pass / kill.** Stage 1: G_IS ≥ −3, G_HO ≥ −3, max > 0; ≥ 4/7 years G_year ≥ −0.5; gross R/t of the kept trades
  > 0; NY net-positive in both halves. Stage 2 = the phantom rule (§3 head). Before outcomes: `features.py` writes
  depth_ticks; definition sample at threshold 1 tick (`--below`); `power_check.py --flagged <depth≤1 list>`. **If the
  flagged share is < 5 % in a market, label that cell "underpowered — a non-pass is uninformative" up front** and
  still report the sign.
- **Expected sign and mechanism.** Prior ~10 %. Setup-candle geometry has not moved the odds (T16: WR 47.8-51.4 in
  every definition), but this is the cheapest test in the lane, an exact quoted rule, and the one setup feature never
  gated. Mechanism: one-tick excursions are often data-feed ties rather than stop runs, so their "rejection" carries
  no information → WR ≈ 50 % on the flagged set.
- **Novelty.** NEW as a gate on S6 (depth appears only as a feature idea in IDEAS.md H1 and as a possible T41 model
  input; never a pre-registered veto).
- **Traps.** None of lookahead (two completed bars). Tie handling: depth is an exact multiple of 0.25; "≤ 1 tick"
  includes exactly 1. The London C2 gate's hourly sweep depth is a different object (T44 measured the hourly run).

### B3 — Mean-threshold entry with the OB-open trigger (conditional on B1)

- **Source.** Video 05: "mean threshold … from body high to body low, 0.5 fib of that area … my stop size reduces from
  3.5 points to 1.75 points". Video 10: "when I have a larger order block … where it doesn't make sense to enter off
  the opening price that is when I will look to enter off the mean threshold"; "I don't want to see any closes below
  the mean threshold"; "adjust my entry to get closer to my invalidation point rather than adjust my invalidation to
  get closer to my entry".
- **Plain-language hypothesis.** Once the OB is validated (close through its open), price that returns INTO the block
  should stall at its body midpoint; entering there instead of at the open gives the same stop with a smaller R
  (larger R-multiple per point), at the cost of missed fills.
- **Role.** Entry price (selection + R reshaping) with a level-based cancel.
- **Exact definition (short).** Trigger as B1 (close below OB_open, S itself allowed). **Entry limit at MT** (§0;
  MT > OB_open for a short) from the bar after the trigger. **Cancel** the pending order if, before the fill, a bar
  CLOSES above MT (the video's "no closes beyond the mean threshold" = the OB is not being respected) — this is K5's
  `cancel_on_close_back` evaluated at MT, meaningful here because the limit sits away from the trigger level
  (K5 was vacuous with the limit AT the line). No run → trade as S6 (identical bucket). Stop `swing_entry` + 12 ticks;
  R = stop − MT; TP 1R from MT; floor 12 at the fill. Cousin: MT entry **without** the cancel. *Alternatives not
  taken:* MT of the single OB candle rather than the series; "wick to open" for small-body OBs; entry at MT only when
  OB_body_hi − OB_body_lo ≥ k pts ("larger order block" — no number given; a report split by OB body height is
  included descriptively).
- **Plug into S6.** `entry_mode: "ob_mean"` as a sibling of `fvg_edge` / `trigger_mid` in the K3 branch
  (`st["trigger_line"] = line; st["line"] = MT`), with `cancel_on_close_back` reused for the cancel; needs
  `_protected_swing()` to also return `ob_body_hi`, `ob_body_lo`. Smoke: 20 trades with OB_open, MT, trigger bar,
  fill / cancel reason; identity run reproduces S6.
- **Markets.** Asia, London, NY-c2 (verdict); NY-noc2 report.
- **Pass / kill.** Stage 1 as B1; stage 2 = the line-change rule (the floor-14 bound is essential here — R shrinks by
  construction). Run order: **only after B1**; if B1 has no stage-1 pass in any market, run B3 once as a report row
  (for the record) with no verdict cell.
- **Expected sign and mechanism.** Prior ~5-10 %. The deeper-limit family (sweep_mid, fvg_edge, trigger_mid) gave
  "better prices, fewer fills, less money"; the T21/embargo lesson is that conditioning on the pre-fill path drops
  good instant retests. The only new element is the OB-body anchor. Mechanism if it works: WR on filled trades rises
  enough to pay for the fills missed; the unfilled set must be reported (what those setups did at the OB open).
- **Novelty.** NEW VARIANT of T31.K3a/K3b/K5 (level = OB body midpoint; cancel at a structural level).
- **Traps.** Same-bar / fill ambiguity is the dominant risk: a limit inside a 1m bar's range with the TP 1R away at a
  small R — `defer`, the floor-14 arm, and "pre_entry_ambiguous: fill" bound (T21 note) are mandatory; **tick
  confirmation is unavailable, so a pass is "bar-bounded"**. Marketable-limit case as in B1.

### B4 — OB quality gate: the up-close run must contain a full-bodied candle (phantom)

- **Source.** Video 05: "high probability order blocks … with large candle bodies and small wicks"; "I want the big
  full-bodied candle on the move down that swept below"; "why not this little candle". Video 10: "the lowest body
  down close candle".
- **Plain-language hypothesis.** When the move into the sweep was made by wicky, small-bodied candles there is no
  real order block; S6 should not trade those sweeps.
- **Role.** Entry filter (veto) → phantom.
- **Exact definition.** At S's close: if U does not exist → flagged; else body_max = max over U of
  |c − o| / (h − l) (a candle with h == l counts 0); **flagged when body_max < 0.5**. Cousin: 0.6. Report rows: "no
  run" alone; the body ratio of U's first candle instead of the max. *Alternatives not taken:* body in points or
  vs vol24 (the videos speak of shape, not size); wick-to-body of the setup candle itself (that is N2c / T34.WT —
  already a family).
- **Plug into S6.** No engine change (phantom screen from bars + base trade list; engine confirmation of the
  pre-named cell London 0.5 via `ext_flags_file`).
- **Markets.** Asia, London, NY-c2 verdict cells; NY-noc2 report.
- **Pass / kill.** As B2 (phantom rule), definition sample at body_max 0.5, power check with the flagged list.
- **Expected sign and mechanism.** Prior ~10 %. Overlaps the London small-wick family in spirit (clean candles) but
  on the candles BEFORE the sweep, which no test has looked at; T27.D2 (displacement behind the gap) and B3 (trigger
  body) were flat. Mechanism if real: full-bodied runs into a high are the "distribution" leg the OB model needs;
  wicky runs are chop.
- **Novelty.** NEW VARIANT (body gate moved from the trigger candle — T27.B3 / T31.N1 — to the OB run).
- **Traps.** None of lookahead. Watch coverage: if "no run" is 30-40 % of setups the gate is mostly a no-run veto —
  report the two components separately (that is why "no run alone" is a report row).

### B5 — The A+ checklist as ONE package (whole-model hypothesis)

- **Source.** Video 02, the full sequence: "look for a stop raid, a shift in structure, a return to equilibrium or
  OTE, some sort of PD array that catches my eye, and then manage my risk". Video 07's combined model: "a
  manipulation, then a change in state of delivery, and then … order blocks and fair value gaps to deliver price".
- **Plain-language hypothesis.** The pieces (raid, structure shift, discount retrace, OB entry, stop beyond the raid)
  only work together: a raid without a structure shift is a trend continuation, a structure shift without a retrace
  gives no entry, and the OB is only an OB inside that retrace. Tested as one rule set with one verdict (the skill's
  "whole model" clause — the source never claims the pieces work alone).
- **Exact definition (long after a raid of a low; short mirrors).**
  1. **Raid** = the S6 setup candle S (long side: low < prev.l, close back above; gap gate; session; C2 in London) with
     depth ≥ 2 ticks (B2's rule, the video's own quantifier).
  2. **MSS** = the first bar m > s whose close > H_struct, where H_struct = the nearest confirmed 1m pivot high
     (high strictly above both neighbours, confirmed at the right neighbour's close) standing before S with level
     > S.h, searched back ≤ 240 bars; none → no trade (`setup_filtered why="no_structure"`). Must occur within 60
     bars of S (one parameter, fixed; the video says "aggressively" — a time bound is the mechanical stand-in), else
     the setup lapses.
  3. **Displacement range** = [lo, hi] with lo = min low over [S .. m] (the raid low) and hi = max high over [S .. m].
     **Discount** = price ≤ hi − 0.5 (hi − lo); **OTE** = hi − f (hi − lo) for f ∈ [0.62, 0.79].
  4. **Entry level** = OB_open (long: the first open of the down-close run into the raid, §0) if it lies in the discount
     half; otherwise the 0.62 level (the shallowest OTE price). A resting limit at that level from bar m+1; stop =
     lo − 3 pt (the video's "stop on this low"); TP 1R; `min_r_pts 12` at the fill; cancel if a bar closes below lo
     before the fill (range invalidated); S6's replace logic (a newer qualifying raid replaces the pending one).
  *Interpretation choices / alternatives not taken:* 1m pivot as "structure" (alt: 5m pivot — T32 K1m5 territory);
  60-bar MSS window (alt: none); OB-else-OTE priority (alt: FVG inside the zone — lane C; alt: always 0.705);
  stop beyond the raid low (alt: `swing_entry`); 1R (the source partials and targets liquidity — exits closed on this
  base, declared deviation).
- **Plug into S6.** A new state-machine track, roughly the size of `strategy_mode: iccisd`: `strategy_mode:
  "aplus"` with the MSS scan (mirror of `nearest_prior_swing` for highs — exists for the stop scan), the range,
  the entry-level rule and the cancel. RULE 2 wiring in all three drivers; default OFF; anchor green. Smoke: 20
  trades printed with S, H_struct, m, lo/hi, entry level (OB or OTE), stop, fill, cancel reason.
- **Markets.** Asia, London, NY-c2 (verdict); NY-noc2 report. Standalone vs S6 (ON = aplus, OFF = S6 in the same
  cell), like K1.
- **Primary / cousins (≤ 3, on the weakest wordings).** Primary as defined. Cousin 1: entry always at the 0.705 OTE
  level (no OB priority). Cousin 2: MSS = close above S.h instead of H_struct (collapses item 2 into S6's trigger —
  shows whether the structure break is doing anything). Cousin 3: stop `swing_entry` instead of the raid low.
- **Pass / kill.** Stage 1 vs S6 per market; stage 2 = the line-change rule (cousins in sign both halves, tail guard,
  dd, floor-14 bound) plus a `skip_prob` null on S6 at the trade-count ratio if aplus takes ≥ 10 % fewer trades.
  `power_check.py --flag-frac` with f = 1 − n_aplus / n_S6 (floor only). The package's flag count is small by
  construction (every setup needs an MSS within 60 bars and a retrace) — compute the count from bars first and label
  the cell underpowered if < ~300 trades per market over 2020-26.
- **Expected sign and mechanism.** Prior ~5 %. T31.K1 — the nearest package already tried (HTF reversal + T-spot +
  CISD line + protected-swing stop) — lost in all three markets, and every "deeper confirmation" (MSS is one) kept
  losers. Mechanism if real: the retrace requirement throws away the instant V-reversals (which S6 captures) and
  keeps only measured pullbacks after displacement — a different trade population, so S6's results say little about
  it either way.
- **Novelty.** NEW as a package (K1 was a different package — HTF-anchored, no discount/OTE, lowest-low line);
  the pieces individually are ALREADY TESTED or covered by B1/B2.
- **Traps.** Entry limits far from the trigger → fill ambiguity and small R in the OTE case (floor-14 bound, defer);
  the cancel-on-close-below-lo is a pre-fill path condition (T21's mechanism) — report the cancelled set's
  hypothetical outcome at the entry level; no lookahead if H_struct, lo, hi are computed from bars ≤ m and the entry
  level is fixed at m's close.

---

## 4. Priority order (and why)

1. **B2 — sweep depth ≥ 2 ticks (phantom).** Zero engine code, exact quoted rule, screened in an afternoon from the
   base trade lists, confirmed in-engine with a flag file. Low prior, but the cheapest number in the lane and it
   feeds B5's raid definition. Run first; its power statement tells us immediately whether a one-tick sweep is even
   common enough to matter.
2. **B1 — OB-open line.** The lane's main idea: the one rule all four videos repeat, in the direction (shallower
   level) the program has not tried, with a clean mechanism split built into the design and a cousin that settles
   BACKLOG Q12 numerically (first open vs lowest low). One MINOR version (`line_mode`), reuses `_protected_swing()`.
3. **B4 — OB body-quality phantom.** No engine code; one screen; its "no run" component is also a free descriptive
   for B1 (how often is there no OB at all?). Run in the same screening pass as B2 to share the features file.
4. **B3 — mean-threshold entry + cancel.** Conditional on a B1 stage-1 pass (it inherits B1's trigger); otherwise a
   single report row. Lowest-prior engine build in the lane (the deeper-limit family has failed three times).
5. **B5 — the A+ package.** Largest build, smallest trade count, prior ~5 %, and K1's record. Pre-registered here so
   the "but did you test the whole model?" question has a definition ready; build only if B1 or B2 shows a stage-1
   pass in any market, or if the user asks for the A+ model explicitly.

Battery count for multiple-testing: 5 entries × 3 verdict markets = 15 primary cells (B3 and B5 conditional), so
expect ~1 false stage-1 pass; stage 2 and the Bonferroni per entry are the defence. Anti-churn: a cousin that
beats base gets one pre-registered re-test as a primary, then no more variants of that family in this program.

## 5. Blocked / not testable / deliberately not proposed

| item | why |
|---|---|
| **Fill-or-miss at the OB open / MT on 1m bars (B1, B3, B5)** | a limit inside a bar's range cannot be verified on bars; the floor-14 arm + `defer` + `pre_entry_ambiguous: fill` give a bound only. Tick data: lost months, no purchases (user 2026-10-05) → any pass is "bar-bounded", confirmation BLOCKED |
| **OB "respect": exit when a post-fill bar closes beyond MT** (video 10) | an exit idea; T27.E4 (close beyond the protected swing) saved as many losers as it killed winners, and MT is tighter → more exits. Not proposed; if anyone wants it: engine, P2-X, on B3's MT field |
| **2R minimum, −2 / −2.5 SD projections of the manipulation leg, partials, break-even** (videos 02, 07) | exits — 2R (T27.E1a, T31.R10a), structural targets (E1b), partial + runner (T37.F, occupancy) did not pass; a projection target = 2-2.5 × the leg beyond its origin is a structural-target cousin of E1b. Not in this lane; a second position slot (BACKLOG X13) is a build decision |
| **"Important level" for OB validity** (hourly FVG, previous OB) — video 10's "most important part" | lane C (hourly FVG) / lane A (dealing range). Cross-lane package candidate: B1 × "setup inside an unbroken 1h FVG" — pre-register only if lane C defines the 1h FVG and B1 has a stage-1 pass |
| **Breaker block** (the up-close candles BEFORE the raid, video 02) | definable (short: the last down-close run before the up-close run U; entry at its open after the MSS) but the video gives no selection rule between breaker / OB / FVG ("what catches my eye"); not proposed until B1 reports — it would be a B1 cousin on `line_mode: breaker_open` |
| **"Box setup" / AMD confirmation with an OB** (video 07 end) | Power-of-3 = lane A. The OB-formation confirmation inside the box is B1's trigger applied to lane A's box retest — a cross-lane package, defined there |
| **Wick-to-open entries for small-body OBs** (video 05) | only "in a trend with a single candle on the range" — trend gates are a closed axis on this base (R1a/R1b), and the rule has no number. Not proposed |
| **Premium / discount / OTE on their own** (A+ item 3) | T26: dead on 3 range definitions as a feature; only inside B5 |
| **Stop on the manipulation high / other end of the OB** | ALREADY TESTED: T31.K4a/K4b (`protected_swing` / `protected_body` with the retest entry); kept as a B1 report row only |
| **`setup_wick_rule: beyond`** (setup high above the nearest prior confirmed swing high = "sweep of a swing") | built (v0.3x), appears never run (only `longer` = T31.R9 is in the ledgers). Lane A's object (which pool is swept); flagged here so it is not forgotten — one `test_idea.py` run per market, no build |
| **5m / 2m order blocks** (the videos' charts) | T32 K1m5 / T34 K1F covered 5m structure for the CISD line (did not pass); a 5m OB open on S6's 1m setup is a B1 cousin at best — not counted |
| **Order flow at the OB (aggressor imbalance on the retest)** | tick / order-flow data — BLOCKED (BACKLOG X02 / X14) |

## 6. Cross-lane dependencies

- **Lane A (liquidity):** which high is "swept" — B1-B5 keep S6's previous-candle sweep; if lane A promotes a pool
  sweep (session H/L, T27.A1 lead), B1 should be re-run on that setup stream (a new base → re-test, per the skill).
  B5's raid definition and the "box + OB formation" confirmation are shared objects.
- **Lane C (FVG / timing):** the OB's "important level" (hourly FVG) and "FVG nested in the OB" (video 02's chosen
  entry: "a fair value gap nested within this order block") — a B1 × 1h-FVG package needs lane C's FVG definition.
  Killzone restrictions do not change this lane's definitions.

## 7. Trader questions this lane touches (BACKLOG)

- **Q12** (CISD level: lowest low vs first open; does the run include the sweep candle) — B1's primary vs cousin
  answers it numerically; the "run may end at S" choice is a guess until answered.
- **Q13** (stop 1-2 ticks beyond the protected swing vs 3 pt) — B1 keeps 3 pt / `swing_entry`; the videos' stop is a
  report row.
- **New, to add:** Q20 — does the sweep candle itself count as the CISD when it closes below the OB open, or must a
  later candle close below? Q21 — does a doji break the up-close series? Q22 — "a tick below doesn't count": what
  excess does count — 2 ticks, 1 point, or a close beyond? Q23 — when the OB is a series, do you trade the first
  candle's open or the lowest body, and when do you switch to the mean threshold (how "large" is large)?
