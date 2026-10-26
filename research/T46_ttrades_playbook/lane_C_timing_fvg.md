# T46 — Lane C: timing & gaps (Silver Bullet, killzones, FVG) — testable playbook

_Written 2026-10-26 from the three lane-C transcripts (auto-captions). Design only: no code, no config, no run.
Base = S6 (`config/current.yaml` = `config/trader_ict_asia_london.yaml`) and its per-market cells
`config/t31_{asia,london,ny_c2,ny_noc2}.yaml`; window 2020-01-01 → 2026-10-01, `same_bar_tp: defer`,
IS < 2023-06-01 ≤ HO, three market rows (RULE 3/4); bars from 2026-10-02 are never loaded. Every cell below
follows `.claude/skills/optimize-research/SKILL.md` (definition check → power statement → stage 1 → stage 2 →
reserve). Other lanes: A = bias / liquidity / Power-of-3, B = entry models (CISD, order blocks, breakers, A+
checklist). Cross-lane dependencies are marked **[→A]** / **[→B]**._

Sources (file: `research/T46_ttrades_playbook/transcripts/`):
- **V04** `04_o0v4KQxZbpU.txt` — "ICT Silver Bullet Strategy – No Daily Bias | With Backtest!" (896K views)
- **V06** `06_MPeeE55rNOw.txt` — "ICT Killzones & Indicator Settings"
- **V09** `09_ZVUDpCyvxfQ.txt` — "Understanding Fair Value Gaps (FVG)"

Clock convention used throughout: **ET wall-clock as the bars carry it** (`data/*.csv` timestamps are
America/New_York, `src/data_feed.py`; `src/sessions.py` cuts on the bar clock with no DST maths). "10:00-11:00"
means 1m bars labelled `10:00 ≤ t < 11:00`. The 18:00-anchored 1h candles (`htf_c2_tf_min: 60`) coincide with
clock hours, so "the previous hour's candle" = bars `[H−60, H)` for the clock hour `H` of the setup candle.
**Executor check before anything else:** confirm the 1m label is the bar's OPEN minute (the trading day's first
bar is labelled 18:00). If it were the close minute every window below shifts by one bar.

---

## 1. Extracted concepts (per video)

### V04 — Silver Bullet, AM session, NQ (the presenter's own rules)

| element | transcript phrase | mechanical reading (most faithful) | alternate reading |
|---|---|---|---|
| Window | "focusing on the 10 to 11 a.m. time window… the only time I will take entries is if it appears between 10 and 11 a.m." | The **fill** must occur on a bar labelled 10:00-10:59. Unfilled orders die at 11:00 ("we cancel our order cuz it's outside the 11:00 a.m. window", "would have never filled us before 11:00 a.m. anyways"). | The setup/sweep must also be inside 10-11 (he never trades a sweep that happened "already on the 10 a.m. candle" unless a fresh LTF sweep follows — "lower time frame sweep or we're going to get another one"). |
| Range | "use the previous hours high and low… in this case that's the 9:00 a.m. hourly candle… once 10:00 a.m. hits I'll… mark off the low and the high" | Range = high/low of the **completed clock-hour candle 09:00-09:59**, fixed at 10:00. | None — explicit. (ICT's general version is "the previous hour", so a 14:00-15:00 PM window would use the 13:00 candle.) |
| Sweep | "I am looking for price to take one side of this range"; "I don't really consider that a sweep just equal highs" | A 1m bar with `high > H9` (strictly above; a touch is not a sweep). Shallow sweeps are disliked but not excluded ("very shallow sweep which not a huge fan"). | Require the sweep bar to also close back below `H9` (our `reject_high`). The presenter sometimes takes a sweep that closed above and reversed on later bars. |
| Direction | "it takes the 9 A.M high and then I look for a entry to Target the 900 a.m. low" | Side = opposite to the swept side; **no daily bias** (title). If the high was already swept before 10:00, he looks for the low instead ("we've already taken that previous high so I want to see if we're going to reach for this low"). | — |
| Confirmation | "no displacement down yet…"; "I want to see a more aggressive displacement down"; "close below this low that made the new high" | **[→B]** A CISD-style close below the low of the candle that made the sweep high, with an "aggressive" (large-body) candle. Vague: "aggressive" never quantified. | B3-style body share ≥ 0.6 (already tested on the trigger, failed). |
| Entry | "take a short entry we'll use the midnight and the consequent encroachment there"; "enter short on this breaker"; "we can take the fair value Gap" | **[→B]** Resting limit at the CE (50 %) of the FVG left by the displacement leg, or at a breaker / order block. He is indifferent among them ("we could take this order block… or we can take the fair value Gap"). | Our retest limit at the setup low (S6) — a shallower entry on the same leg. |
| Stop | "I stop on this high" (every example) | Stop at the **sweep extreme** (the high of the raid), no buffer stated. | Our `swing_entry` + 3 pt (nearest confirmed 1m swing left of the entry — often the same price). |
| Target | "where am I targeting the other side of this previous hours candle" | TP = **L9** (the 9:00 candle's low) for a short. Examples quote 2.5 R, 2.85 R, 3 R, 3.56 R, 7.18 R, ~7.5 R — "average RR of about five". Trades with the range almost reached are skipped ("once it already reaches almost to that low not really looking to enter"). | 1R (ours). |
| Management | "once this hits 3r I will move my stop to break even" | Breakeven stop at +3R unrealised. Positions are held **past 11:00** and even overnight ("it took to the next day to hit price Target"). Avg trade 1 h 29 min. | Flatten at the window end (our `flatten: window`). |
| Skips | "price never swept the low or the high of this range so this would be a session where I would not be looking to take a trade" | No sweep by 11:00 → no trade (about half of his sessions). | — |

**The presenter's backtest, stated precisely (V04, last third):** FX Replay, "cfd nas 100", $100k, 1 % risk per
trade, "all of July up to the current date of this Friday" — the day names and dates in the narration ("Tuesday
the first", "the 24th… 27th", "the 16th… 17th… last day") fit **2023-07-03 → 2023-08-18** (Aug 1 2023 was a
Tuesday). **45 days, 15 trades, average RR ≈ 5, average trade 1 h 29 min; July +23.5 %, August (to the 18th)
+16.93 %, total +44.4 %**; "Wednesday was our best day". My count of the narrated outcomes: **10 wins / 5 losses**
(some "wins" are "hit 3R → stop to breakeven → there we go"; whether they reached the full target or were
stopped at BE is not always said). He states the caveat himself: "I only tested this over 45 days and 15 trades".
That window sits inside our holdout half — a descriptive replay row is included in C1.

How ours would differ from his (every line is a declared deviation of C1): 1R target instead of the far side of
the 9:00 candle (≈ 3-7 R); stop at the nearest 1m swing + 3 pt instead of the raid high; entry at the setup low
retest instead of the displacement-FVG CE / breaker / order block; no breakeven move; no discretionary
"aggressive displacement" filter; NQ futures costs ($2.86 RT + 1 tick slip) vs an untaxed CFD replay; 6.75
years vs 45 days.

### V06 — Killzones (times "in New York time")

| element | transcript phrase | mechanical reading | note |
|---|---|---|---|
| Time base | "all the time shown here are in New York time… I just double check that… it is showing up as New York time" | ET wall-clock = our bar clock. No DST arithmetic. | Tokyo/London drift ±1 h vs ET at the DST boundaries (sessions.py note); ICT windows are ET-fixed anyway. |
| Forex killzones | "Asia… from 20 to 0, London is from 2 to 5… New York am session begins at 7:00 lasts until 10… London close is from 10 to 12" | Asia 20:00-00:00, London 02:00-05:00, NY AM 07:00-10:00, London close 10:00-12:00. | Reference only (NQ is an index). |
| **Index killzones** | "for the indices the New York am kill zone is from 8:30 to 11 and then the PM session is from 1330 to 1600" | **Asia 20:00-00:00, London 02:00-05:00, NY AM 08:30-11:00, NY PM 13:30-16:00.** "a large portion of the daily range is created from this New York am session." | S6 Asia = 20:00-00:00 exactly; S6 London 02:00-09:30 is the London killzone **plus** the 05:00-09:30 block that carries its profit (B21 probe: 02:00-05:00 alone +8.1R of +51.4). |
| Killzone pivots | "session highs and lows… this is going to draw out my session highs and lows" | Session H/L as liquidity levels. | **[→A]** T27.A1 tested session-H/L sweeps (London lead, 324t WR 57.8 % +39.4R, too thin). |
| Silver Bullet | "essentially it is narrowing down these kill zones to a 1hour window… looking for opportunities for price to draw to a liquidity pool"; the indicator example marks **10 and 11** | One-hour sub-windows of the killzones; only **10:00-11:00** is shown. | The London (03:00-04:00) and PM (14:00-15:00) Silver Bullets are ICT canon, **not in these transcripts** — report rows only. |
| Example model | "we swept Asia low and then displaced back into the range and we have a fair value Gap… reach for Asia High"; "project our London manipulation… 2 to 2.5 standard deviations"; "OTE" | **[→A]** Power-of-3 / session-range projections. | Out of lane. |
| Opening prices | "midnight open… 8:30 open" horizontal lines | Reference levels. | T27.D3 midnight-open side: failed (sign flips between halves). |

### V09 — Fair value gaps

| element | transcript phrase | mechanical reading | engine today |
|---|---|---|---|
| FVG | "a three Candlestick pattern where the first candle low does not overlap with the third candle's high or where the first candle high does not overlap with the third candles low" | Down-gap (SIBI) = `[c3.high, c1.low]` when `c3.high < c1.low`; up-gap (BISI) = `[c1.high, c3.low]` when `c3.low > c1.high`. Wick-to-wick, any size. | Identical (`_fvg_advance`). |
| Three levels | "the start of the fair value gap… the consequent encroachment or the 50 of the fair value Gap… where price completely fills" | Near edge, **CE = (lo+hi)/2**, far edge. | `fvg_eaten` measures depth from the near edge; CE = eaten 0.5. |
| Respect | "reach up into this fair value Gap close out and continue lower… as long as it's respecting the consequent encroachment I'm pretty flexible" | Reach in, **close back out**, or at worst close ≤ CE. | Setup gate is `close_in` (close anywhere inside) — T19: the "close out" / wick-test reading **loses** (−152.7R vs +17.8R tick-exact). |
| **Invalidation** | "when we start to close over the consequent encroachment or outside of the fair value gap price is not respecting that and a lot of times price will not reverse back down… this is when I will invalidate a fair value Gap" | **Primary: a CLOSE beyond CE invalidates the gap.** Alternate (lenient): a close through the far edge. | Engine uses the **lenient** rule (`broken` only on a close through the far edge). The strict rule is **untested** as a prior-candle state → **C3**. |
| Inversion | "when a fair value Gap fails or Price closes through it this fair value Gap can then be used as support or resistance… this doesn't need to occur back to back… can occur later on after a period of consolidation" | A broken down-gap becomes support (longs); a broken up-gap becomes resistance (shorts). No time limit stated ("later on"). | Broken gaps are **discarded** — inverted gaps never gate a setup → **C2**. |
| Volume imbalance / gap | "a volume imbalance is a gap between the closing and opening price of two candles… a gap has a complete absence of trading between two candles while a volume imbalance had trading or overlap between the high and the low… we get a nice reaction from that area" | VI = `[c1.close, c2.open]` with wick overlap; gap = no overlap at all. Both are reaction zones. | Not tracked → **C5** (low priority). |
| Premium/discount | "I would like to have it reach a little bit lower to reach a discount of the range" | **[→A]**; T26: premium/discount dead on 3 range definitions. | — |

Vague parts flagged: "aggressive displacement" (V04, never quantified); "respecting the CE… pretty flexible"
(V09 — the respect rule is soft, the invalidation rule is the hard one); Silver Bullet windows other than 10-11
(V06 implies three, shows one); whether the sweep bar must close back inside the range (V04 shows both).

---

## 2. What is already tested (grep of IDEAS.md, T27, T31-T37, BACKLOG_RESEARCH, POSITIVES, START_HERE)

| concept from the videos | status | where |
|---|---|---|
| FVG gate, setup close inside the gap | **adopted (S6)** — the one real selector | T3, T19, S6 |
| "tests but does not break" (wick in, close not through) | tested, loses | T19 `fvg_mode: test` |
| gap side: directional vs either | tested; `any` better on S6 | T21, T28, T31.R8 |
| gap attempts (prior wicks into the gap) | tested, fails | T7, T31.R7a |
| setup close depth into the gap (eaten ≤ x, i.e. the setup's OWN CE respect) | tested, below base | T3 sub-gate, T31.R7b |
| gap size ≥ pts; wick past far edge | tested, "no clean pattern" / negative | T3 |
| gap formed by a BOS; displacement magnitude | tested, fail (67 % coverage; no help) | T27.D1, D2 |
| 5m FVG as the POI; 1m gap kept inside K1-5m | tested, fail | T27.D4, B12 |
| setup wick reached CE; gap intact until the fill | labels, cannot select / not worse | T26 |
| entry at the gating gap's near edge; at the trigger candle's 50 % | tested, fewer fills, less money | T31.K3a/K3b; K5 cancel vacuous |
| killzones Asia 20-00 / London 02-05 as windows | Asia adopted; London 02-05 alone +8.1R | T24, T29, B21 |
| Asia full block 18-02 / 19-01 | tested, HO −5.8 | B19 (T34.AW) |
| NY windows 09:30-10:30 and 12:00-13:00 (IC-CISD sheet) | tested, fail | T27.W1 |
| NY 09:30-11:00 window | tested, −35.7 | T31 "NYW" |
| NY C2 cell 09:30-16:00; NY no-C2 | −38.4 / −261.0 | T29/T31 base cells |
| early vs late in the hour; skip late triggers; C2 phase :15/:30/:45; trade the C3 hour | tested, fail / probe | T27.C3, T31.R11, K7, T27.C2 |
| previous-hour / previous-day far side as the target | re-score, "in fact no target" | T31.K6/K6c |
| hold positions through the window end (`flatten: day`) | rejected on 2026 only (7 months, old configs) | T25 — **not re-run on S6 2020-26** → C6 |
| hourly opposing run / day range used (TTrades "Candle 2") | 0 passes; reversed in London | T44/T45, P29 |
| midnight-open side | fail | T27.D3 |
| session H/L sweeps (killzone pivots) | lead, too thin | T27.A1 **[→A]** |
| **inverted FVG as a zone** | **not tested** | → C2 |
| **CE-close invalidation by a PRIOR candle** | **not tested** (R7b was the setup's own depth) | → C3 |
| **the setup candle as the hour's FIRST sweep of the previous hour's extreme** | **not tested** (C2 allows any earlier bar of the hour to have swept) | → C4 |
| **Silver Bullet 10:00-11:00 exactly, pending-cancel at 11:00, position held** | **not tested** (W1 = 09:30-10:30; NYW = 09:30-11:00) | → C1 |
| **volume-imbalance zone** | not tested | → C5 |

---

## 3. Playbook entries

Shared mechanics for every cell: base trade lists come from `scripts/t27_c1.py --config <cell> --keep-session
--trades-out <csv>` on a clean stamp (reproduce S6 first: Asia 1,044t +72.3R, London 1,053t +51.4R, NY-C2 1,772t
−38.4R, NY no-C2 6,450t −261.0R). Phantom cells use `--set filter_action=phantom --set ext_flags_file=<csv>`
(flags matched on the **setup-candle label**, half-open intervals, `src/ext_flags.py`); the cell gain is
`G = −Σ net R of the flagged trades` (T37 phantom identity), the null is `scripts/sweep_tools.py phantom-null`
(trade-matched, 2,000-5,000 draws), the power statement is `scripts/power_check.py`, the definition sample is
`scripts/definition_sample.py` (≈10 flagged + 10 unflagged, no outcomes, user confirms on the dashboard). Stage-1
rule: G_IS ≥ −3, G_HO ≥ −3, max > 0; ≥ 4/7 years with G_year ≥ −0.5; kept gross R/t > 0; NY additionally
net-positive in both halves. Stage 2: trade-matched null p ≤ .05 pooled and ≤ .10 per half; cousin agrees in
sign in both halves. Family: Bonferroni over the lane's primary cells (listed in §4). The 12-pt floor stays ON
in every cell (no tick data: small-R configs cannot be judged on bars — same-bar credit method law).

### C1 — Silver Bullet AM window (10:00-11:00 ET) as the New York cell

- **Source.** V04: "the only time I will take entries is if it appears between 10 and 11 a.m."; range = "the
  9:00 a.m. hourly candle"; "wait for a stop raid to occur below this low or above this high"; "targeting the
  other side of this previous hours candle". V06: the Silver Bullet "is narrowing down these kill zones to a
  1hour window".
- **Hypothesis.** S6's London rule set (sweep + gap + 1h C2 + retest + swing stop + 1R) run only inside
  10:00-11:00 ET is the Silver Bullet model minus its exit: the 1h C2 filter **is** "the forming 10:00 hour has
  swept the 9:00 candle's high/low and the setup closed back inside". If the hour carries the edge ICT claims,
  this one-hour cell is the first NY window positive in both halves.
- **Role.** Time filter (entry window) — tested in that role.
- **Exact definition (causal).**
  - Cell config: copy of `config/t31_ny_c2.yaml` with `session.windows: [["10:00","11:00"]]`,
    `htf_c2_windows: [["10:00","11:00"]]`, `htf_c2_filter: true`, `start_et: "09:30"`, `end_et: "16:00"`,
    `flatten: "day"`. Everything else S6 (floor 12, `fvg_side_mode any`, `close_in`, `swing_entry` +3 pt, 1R,
    `max_hold_bars 480` — never binds inside RTH).
  - A setup candle = a `reject_high`/`reject_low` 1m bar labelled 10:00-10:59 that passes the gap gate and
    whose clock hour (10:00) has `max(high of bars 10:00..setup) > high of bars 09:00-09:59` with
    `setup.close < that high` (short; long mirrors) — the engine's C2 on the clock hour.
  - Trigger/entry as S6; the resting limit must FILL on a bar labelled ≤ 10:59. At 11:00 the state machine
    resets (out-of-session: pending setups and unfilled orders are cleared — matches "cancel our order…
    outside the 11:00 window"). A filled position is **held** to stop / 1R / 16:00 (flatten day).
  - **Executor smoke test (mandatory):** print 20 trades; confirm no fill after 10:59, no forced exit at 11:00,
    unresolved positions flattened at 16:00 (not 17:00, not 09:30), and that the 09:30-10:00 bars are read
    (C2 needs the 09:00 candle) but produce no setups.
- **Stage 0 (free, run first).** From the existing NY-C2 base list (1,772t): the subset with
  `10:00 ≤ setup_dt < 11:00` and `fill_dt < 11:00`. Report n, WR, gross/net R, IS/HO, per year, long/short.
  Differences from the engine cell: substitution (a 09:30-10:00 position can block a 10:xx setup in the base;
  the SB cell will have slightly MORE trades) and nothing else. If the subset is net-negative in **both** halves
  the engine cell cannot pass: stop there, verdict DID NOT PASS with the subset numbers and the MDE.
- **Stage 1 (engine).** The cell above. Pass = NY rule (net > 0 in IS and HO), gross R/t > 0, ≥ 4/7 years ≥ −0.5R.
- **Stage 2.** No thinning null (a window is not a gate on a positive base). Null = random subsets of the NY-C2
  base list with the SB cell's trade count per half (5,000 draws): p = share with net ≥ the cell's; need p ≤ .05
  pooled, ≤ .10 per half. **Cousin:** the same cell with `flatten: "window"` (position cut at 11:00 — the
  strict reading) must have the same sign in both halves. **Neighbour (report row):** 10:30-11:30 (a shifted hour;
  a point peak at 10:00 is a warning, not a pass).
- **Second cell (same family): C1-PM 14:00-15:00** with the 13:00 candle as the range (ICT canon, not in the
  transcripts): identical config with `[["14:00","15:00"]]`, flatten day (to 16:00). **Report row:** London
  Silver Bullet 03:00-04:00 = the subset of the London base list with setup 03:00-03:59 (no engine run; the
  London profit is known to sit at 05:00-09:30, B21).
- **Descriptive row (not a verdict):** the cell on **2023-07-03 → 2023-08-18** — the presenter's own window —
  so the user sees our 1R/retest version of his 15 trades side by side (his: 10 W / 5 L, ≈ +44 R at 1 %).
- **Family.** 2 primary cells (AM, PM): 2 × p_pooled ≤ .10.
- **Power.** ~1/6.5 of the NY day → ≈ 250-300 trades over 6.75 y (≈ 40/yr). SD of net R ≈ 1 → SE ≈ 0.06 R/t:
  the cell can only see a gross edge ≥ ~0.15 R/t (≈ 7 WR pts) — **underpowered for a small effect; a screen for
  the large effect the video claims.** Run `power_check.py --trades NYC2_base.csv --flag-frac 0.15` for the
  formal numbers before stage 0 is read.
- **Expected sign & mechanism.** Negative (prior ≈ 10 %): NY-C2 is −38.4R over the day, NYW 09:30-11:00 was
  −35.7, W1 09:30-10:30 failed, and the 05:00-09:30 pre-open is the worst bucket of the overnight. For it to
  pass, the 10:00 hour would have to be a different animal from 09:30-10:00 (plausible: the opening half-hour
  is the one ICT avoids; the 09:00 candle is the "range" the open just built). The presenter's +44 % rests on
  ~5R targets, which our 1R exit cannot reproduce — hence C1w below.
- **Novelty.** NEW VARIANT: the exact hour (10:00-11:00), with the pending-cancel-at-11:00 + hold rule, on the C2
  cell, has not been run; W1 and NYW used different windows and cut positions at the window end.
- **Traps.** Same-bar: a fill and a stop in the same 1m bar follow the existing `defer` convention; the floor
  keeps R ≥ 12 pt. Lookahead: the 09:00 candle is complete at 10:00 (fine); C2 uses the forming hour INCLUDING
  the setup bar (as S6). Window-end: with flatten day, make sure no NY position is carried past 16:00 into the
  next day's 09:30 (the engine's day envelope must be 09:30→16:00, not 16:00→09:30 as in `t31_ny_c2.yaml`).
- **C1w — whole-model cousin (build only on a C1 stage-0 subset with gross R/t > 0 in at least one half).**
  Same window; **target = the far side of the 9:00 candle** (short: L9; skip the setup if `(entry − L9) < 1R`
  — "once it already reaches almost to that low not really looking to enter"); **stop = the hour's raid
  extreme + 3 pt** (the high of the bar that swept H9 — a new `stop_mode: hour_extreme`); **breakeven at +3R**
  if a breakeven option exists, else omitted (declared deviation). Needs engine options `tp_mode: prev_hour_far`
  and `stop_mode: hour_extreme` (MINOR version, RULE 2 wiring in backtest_sim / backtest_hybrid / paper_sim).
  Judged as an exit change: P2-X (top-5 % concentration ≤ 50 % of the gain, dd ≤ 2× base per half, cousins
  TP 3R / 5R monotone, slippage stress 4/2 ticks) on **engine** trades; the `defer` bound (stop-and-TP same
  bar = loss) is the only honest bound on bars. Prior ≈ 5 % (T31.K6 prev-hour target → "in fact no target";
  E1a 2R / E1b structural target failed). It is listed because it is the model as taught; it is not the first
  thing to build.

### C2 — Inverted fair value gap (IFVG) as a gating zone

- **Source.** V09: "when a fair value Gap fails or Price closes through it this fair value Gap can then be used
  as support or resistance… if it does return to this old SIBI use it as support… this doesn't need to occur
  back to back… can occur later on after a period of consolidation".
- **Hypothesis.** The FVG close-in gate is S6's only real selector, but it discards a gap the moment price closes
  through it. ICT says a broken gap flips role: a broken bullish gap (below price) becomes resistance when price
  rallies back into it. A sweep candle that closes inside such an inverted gap is a second, ICT-faithful setup
  population that S6 currently never installs.
- **Role.** Selection (a new setup source, OR-ed with the existing gate). Tested in that role, in the engine
  (adding trades changes slot occupancy — labels cannot judge it).
- **Exact definition (causal; new engine option, default OFF).**
  - Gap tracking as today (`_fvg_advance`): `fvg_down` (zone `[c3.h, c1.l]`, kind down) and `fvg_up` (zone
    `[c1.h, c3.l]`, kind up); broken when a later bar CLOSES through the far edge (down: `close > hi`;
    up: `close < lo`).
  - **New state, one slot per kind:** when `fvg_up` is broken at bar `b` (first close `< lo`), copy it to
    `inv_res = {lo, hi, inv_dt=b.dt, kind="up"}` — resistance for **shorts**. When `fvg_down` is broken (first
    close `> hi`), copy to `inv_sup` — support for **longs**. A newer broken gap of the same kind overwrites
    the slot.
  - **Inverted zone dies** when (a) a later bar closes back through it on its original side (`inv_res`: close
    `> hi`; `inv_sup`: close `< lo`) — "re-inverted"; or (b) `bar.dt − inv_dt > fvg_inversion_max_age_min`
    (**240**, the one free parameter).
  - **Gate:** at the setup candle (judged against state that PREDATES it, then the state is advanced — the
    existing `_fvg_features` → `_fvg_update` order): short `ifvg_in = inv_res alive and inv_res.lo ≤ setup.close
    ≤ inv_res.hi`; long mirrors with `inv_sup`. **Directional by construction** (a broken up-gap gates shorts
    only) — the inversion concept has a side; the `any` wording is the alternate not taken (cousin c).
  - `fvg_inversion: "off" | "or" | "only"`. `or` (primary): the setup installs if `fvg_in OR ifvg_in`.
    `only` (cousin a): `ifvg_in` alone. Record on every setup/trade: `ifvg_in`, `ifvg_lo/hi`, `ifvg_size`,
    `ifvg_age_min`, `gate_source ∈ {fvg, ifvg, both}`.
  - Line / trigger / entry / stop / floor / 1R unchanged. `setup_filtered` gets a `why="no_gap"` count split by
    source so `installed_ON / installed_OFF` is known.
- **Markets.** Asia (`t31_asia.yaml`) and London (`t31_london.yaml`, C2 on) as verdict cells; NY-C2 as a report row.
- **Definition check.** `definition_sample.py` on a features file with one row per installed setup
  (`setup_dt, side, market, gate_source, ifvg_lo, ifvg_hi, ifvg_age_min`): 10 `ifvg`-only setups + 10 `fvg`
  setups; the user checks on the dashboard that the "ifvg" ones sit inside a gap that was closed through
  earlier and that price is now coming back into it from the other side.
- **Stage 1 (engine, ON `or` vs OFF).** Standard rule per market; additionally the **added trades**
  (`gate_source = ifvg`) must have net R > 0 and gross R/t > 0 in BOTH halves on their own (a loosening that
  only adds coin-flips fails here even if the pooled cell squeaks by).
- **Stage 2.** A loosening has no thinning null; the decisive null is the **added-trade bootstrap**: draw the
  same number of trades per half from the OFF list (5,000 draws) and require the added set's net R to beat the
  draw at p ≤ .05 pooled, ≤ .10 per half (i.e. the new trades are at least as good as S6's own). Cousins:
  (a) `only` mode has net > 0 in both halves; (b) `fvg_inversion_max_age_min 120` agrees in sign; (c) `any`-side
  wording agrees in sign. Then reserve sign-check.
- **Power.** Unknown coverage; expect 5-15 % extra setups. Before the ON run, count the `ifvg_in` setups per
  market × half from a features pass (no outcomes) and run `power_check.py --flag-frac` with that share on the
  OFF list to state the MDE of the added-set test.
- **Expected sign & mechanism.** Positive-or-flat prior ≈ 15 %: the mechanism (a failed gap flips role) is the
  same "price returns to an inefficiency and the sweep is the rejection" logic that makes `close_in` work, and
  S6 already found that the gap's ORIGINAL direction does not matter (`any` beat `directional`), which weakly
  suggests the zone's history is secondary to the fact that the sweep closed inside an imbalance. Against: every
  loosening of the base (T6 OR gate, gap off, wick-test) admitted losers.
- **Novelty.** NEW. No prior test uses a broken gap as a zone; T26 "gap intact until the fill" is about breaks
  AFTER the setup, not before.
- **Traps.** Lookahead: the inversion state must be advanced after the current bar's features are judged
  (same ordering bug class as the old single-slot gap). The breaking candle itself cannot be the setup (it
  closes outside the zone). Identity: with `fvg_inversion: off` the run must reproduce S6 to the trade.
  Build = MINOR version bump, RULE 2 wiring, anchor green.

### C3 — Phantom when the gating gap was already CE-invalidated by an earlier candle

- **Source.** V09: "when we start to close over the consequent encroachment or outside of the fair value gap
  price is not respecting that and a lot of times price will not reverse back down… this is when I will
  invalidate a fair value Gap."
- **Hypothesis.** S6 keeps a gap alive until a close through its far edge (lenient). ICT's primary rule
  invalidates it on a close beyond CE. A setup whose gap had already been closed-beyond-CE by an earlier candle
  is trading a zone ICT would have deleted; making those setups PHANTOM should raise net R.
- **Role.** Entry filter (veto) — tested in that role, phantom form (T37 rule: phantom beats skip).
- **Exact definition (causal; a bars-only feature, then an ext-flags phantom run).**
  - For a base trade with recorded `fvg_lo, fvg_hi, fvg_kind, fvg_age_min`: gap formation bar = candle 3 of the
    gap, `t3 = setup_dt − fvg_age_min` minutes. `CE = (fvg_lo + fvg_hi) / 2`.
  - Over bars with `t3 < t < setup_dt` (strictly after candle 3, strictly before the setup candle):
    `n_ce` = number of bars whose CLOSE is beyond CE **in the gap's own kind**: down-gap → `close > CE`
    (and necessarily `≤ hi`, else the gap would be broken and not gating); up-gap → `close < CE`.
    `n_in` = number of bars whose close lies inside `[lo, hi]` at all.
  - **Flag (primary): `n_ce ≥ 1`.** Side-symmetric (the rule is about the gap, not the trade's side). The setup
    candle's OWN depth (`fvg_eaten`, R7b) is NOT part of the flag.
  - Leak/prefix test as T44: recompute on arrays truncated after the setup candle; 0 mismatches required.
  - Engine confirmation: a flag file of every (1m bar, side) in the market window where, for the gap that would
    gate that bar, `n_ce ≥ 1` — built from bars alone — run with `filter_action phantom`; flagged count and net
    within 0.1R of the re-score.
- **Markets.** Asia, London (verdict cells); NY-C2 and NY no-C2 report rows.
- **Cousins.** (a) `n_ce ≥ 2` (the invalidation must be repeated); (b) neighbour wording `n_in ≥ 1` (the setup
  is not the first close inside the gap — "first presentation" in ICT terms).
- **Pass rule.** Stage 1 + stage 2 as the shared rule (trade-matched phantom null); cousin (a) agrees in sign
  both halves; family Bonferroni with the lane's other phantom cell (C4): 2 × p ≤ .10. The **reverse sign**
  (flagged trades better) is a report row only, charged to this look.
- **Definition check.** `definition_sample.py --value-col n_ce --threshold 1`; the user confirms on the dashboard
  that flagged setups show a close past the gap's midpoint before the sweep candle.
- **Power.** T19 noted that a `reject_high` candle can close inside a gap above only after price already rallied
  into it, so prior closes inside the gap are common; prior closes beyond CE plausibly 30-50 % of trades. At
  that share `power_check.py` will give a full-rule MDE near T44's (≈ 0.24 R/t ≈ 12 WR pts in London) — state it,
  and label the test underpowered for a small effect.
- **Expected sign & mechanism.** ICT: flagged worse (the zone has been "disrespected"). Prior ≈ 10 %: the
  nearest tests (R7b depth of the setup's own close; T7 attempts; T26 intact-until-fill) found nothing, and T44/T45
  found London's best trades are the ones with the biggest prior adverse excursion — a prior close deep into the
  gap may be the same "big move" signal, i.e. the reverse sign is as likely as the ICT sign.
- **Novelty.** NEW VARIANT: prior-candle CE violation has not been computed; R7b was the setup candle's own depth,
  T7 counted wicks (not closes), T26 looked after the setup.
- **Traps.** None on same-bar (a phantom changes no fill). Lookahead: only bars before the setup candle; the gap
  dict's `broken_dt` must not be consulted (it can be after the setup).

### C4 — London: the setup candle is the hour's FIRST sweep of the previous hour's extreme (C2-strict)

- **Source.** V04: "sit back and wait for a stop raid to occur below this low or above this high… then I look for
  an entry"; "I like to see a lower time frame sweep… not just this" (a stale hour-level sweep is not enough —
  he wants the raid to be fresh or repeated on the LTF). V06: killzone pivots = the levels that get raided.
- **Hypothesis.** S6's London C2 accepts any setup inside an hour that has ALREADY swept the previous hour's
  extreme at any earlier bar. The Silver Bullet reading is that the trade is the reversal off THE raid: the setup
  candle itself should be the bar that takes the level. Setups in an hour that was swept minutes ago and is now
  grinding further (stale) are trend hours, not raids.
- **Role.** Entry filter (phantom the stale-sweep setups).
- **Exact definition (causal).** For a London base trade with setup label `t` in clock hour `H`:
  `prevH = max high of bars [H−60, H)` (short; min low for longs); `pre = max high of bars [H, t)` (the hour's
  bars BEFORE the setup candle; empty → `pre = −∞`). C2 guarantees `max(pre, setup.high) > prevH` and
  `setup.close < prevH`. **Flag "stale" = `pre > prevH`** (the hour had already exceeded the previous hour's
  high before the setup candle). Fresh = not stale (the setup candle is the first bar of the hour above `prevH`).
  Phantom the stale setups. Long mirrors.
- **Markets.** London = verdict cell (C2 lives there). Asia row: the same feature with C2 OFF means "the setup
  candle itself sweeps the previous hour's extreme" vs "it does not" — a C2 variant on Asia, where C2 cuts
  +72 → +16 (T28/T29): report row only. NY-C2 report row.
- **Cousin.** Stale only if the first bar above `prevH` is **more than 5 bars** before the setup (a raid within
  the last 5 minutes still counts as fresh — the "lower time frame sweep" wording).
- **Pass rule.** Shared stage 1 + 2; cousin agrees; family with C3 (2 × p ≤ .10). Reverse sign = report row.
- **Caveat written now (P29 overlap).** T44 (large opposing hourly run) and T45 (day range used) both found the
  flagged London trades are the BEST ones. A stale-sweep short means the hour ran well above the previous
  hour's high and then pulled back — that is a large opposing run. So the ICT direction of C4 likely points the
  wrong way, and its reverse is a near-cousin of P29. **If the reverse sign appears it is charged to the P29
  family (which already has its one pre-registered re-test allocated), not booked as a new lead.** C4 is still
  worth its (near-zero) cost because it is the one C2 wording that comes straight from the Silver Bullet rule and
  it tells the trader whether "the raid candle" or "the raided hour" is what carries London.
- **Power.** Flag share unknown (guess 40-60 % of London setups are stale). `power_check.py --flags` before
  reading; underpowered label applies as in C3.
- **Expected sign.** ICT: fresh better; our evidence (P29): stale better. Prior for the ICT direction ≈ 10 %.
- **Novelty.** NEW VARIANT of C2 (T27.C1/T29): `htf_c2_filter` tests the forming hour including earlier bars; the
  strict "setup is the sweep bar" wording has not been run. T27.A1's `key_sweep` used that exact "prev bar below,
  setup above, close below" shape but on PDH/session levels and explicitly excluded the previous hour's high.
- **Traps.** Hour boundary = clock hour (K7: the C2 edge is specific to :00). The first bar of an hour has an
  empty `pre` — fresh by definition; count those separately (descriptive).

### C5 — Volume-imbalance zone as a second gating zone (low priority)

- **Source.** V09: "a volume imbalance is a gap between the closing and opening price of two candles… price did
  trade through these areas so it is a volume imbalance and not a gap… when price returns we get a nice reaction
  from that area".
- **Hypothesis.** The same reversion-into-an-inefficiency logic as the FVG gate on a 2-candle imbalance.
- **Role.** Selection (OR-ed source), engine.
- **Exact definition.** VI formed by consecutive bars `c1, c2` when `c2.open > c1.close` (up-VI, zone
  `[c1.close, c2.open]`, below price after the move → support, gates longs) or `c2.open < c1.close` (down-VI,
  zone `[c2.open, c1.close]` → gates shorts), with wick overlap `c2.low ≤ c1.high` (else it is a gap in the
  video's sense; treat identically — one zone type, flag `vi_kind`). **Minimum zone size = 2.0 pt** (the one
  free parameter; the T3 FVG-size sub-gate's value — on 1m NQ 1-2-tick close/open differences are everywhere and
  a 0.25-pt zone cannot hold a close). Tracked like gaps: one slot per kind, broken on a close through the far
  edge, replaced by a newer VI of the same kind. Gate `vi_in`: setup close inside the alive VI of the trade's side
  (directional). `zone_source: "fvg" | "fvg_or_vi" | "vi"`.
- **Markets, rule, null.** As C2 (added-trade bootstrap; `vi` alone as cousin a; size 3.0 as cousin b).
- **Expected sign.** Flat prior ≈ 5 %: VI zones are tiny on 1m, coverage will be small, and the 12-pt floor plus
  a sub-3-pt zone makes the setup geometry odd. Listed because the video names it a reaction zone; build only
  after C2 has a verdict (same code path — the gap tracker generalised to a zone list).
- **Novelty.** NEW (never tracked).
- **Traps.** The zone is defined by closes/opens, so a bar that opens inside it and closes inside it "gates
  itself" — judge the setup against VIs that predate it (same ordering as gaps).

### C6 — Window end: cancel the pending order, keep the position (`flatten: day` on S6, 1R)

- **Source.** V04: unfilled orders are cancelled at 11:00 ("outside the 11:00 a.m. window"), filled trades run
  ("it took to the next day to hit price Target"; avg trade 1 h 29 min). V06: killzones are where moves START.
- **Hypothesis.** S6 flattens a live position at the window close (Asia 00:00, London 09:30). The ICT reading is
  that the window gates ENTRIES only; a position opened inside the killzone is allowed to resolve. On a 1R
  target the difference is the 5-7 % of trades cut at the boundary (T24).
- **Role.** Exit / time-stop change → judged by P2-X on engine trades.
- **Exact definition.** `config/current.yaml` with `session.flatten: "day"` (T25 option: entries confined to the
  windows, a live position runs through the dead hours with stop and target active; its forced exit moves to the
  trading-day end `end_et 09:30`); `max_hold_bars 480` unchanged (declare it — an Asia trade opened 23:50 can now
  run to 07:50 at most). Run as the combined S6 (both windows) and as the two cells: Asia (`t31_asia.yaml`,
  flatten day → positions may run 00:00-09:30), London (`t31_london.yaml`, flatten day → 09:30 is already the day
  end, so London changes only if `end_et` is moved; **London row = flatten at 16:00** with `end_et 16:00`, which
  is the "hold into NY" reading — report it, verdict on Asia).
- **Pass rule.** P2-X: net ≥ base in IS and HO (±3R) and better in one; top-5 % of trades ≤ 50 % of the gain;
  dd ≤ 2× base per half; slippage stress (4 ticks on flattens, 2 on stops); the cut-trade subset (the only trades
  that change) must be net-better in both halves. Cousin: `max_hold_bars 240` under flatten day, same sign.
- **Expected sign.** Flat-to-negative, prior ≈ 10 %: T25 (2026 only, 7 months, pre-S6 configs) found holding
  worse in 2 of 3 windows and "the block worst to enter is worst to sit through"; T31.X1 under flatten day was a
  tail bet only without a target. It is here because it has never been measured on S6 over 2020-26, costs one
  flag, and is the literal V04 window rule.
- **Novelty.** NEW VARIANT (T25 on 2026 only; not on S6, not 2020-26).
- **Traps.** Exit change → no thinning null; engine not re-score. Gap-through stops over the 00:00-02:00 dead
  hours (T31 found 1 of 704 — immaterial, re-count). The Asia cell's "day" envelope is `16:00 → 09:30`; verify no
  position is held into London's window and that a held Asia position blocks London setups in the combined run
  (slot occupancy — the combined run, not the cells, is the verdict).

---

## 4. Priority order (with reasoning)

| rank | entry | why here | cost |
|---|---|---|---|
| 1 | **C3** CE-invalidated gap phantom | Comes from the FVG video's one hard rule; S6's selector IS the gap, so a gap-state refinement is the most on-mechanism idea in the lane; no engine code (features from bars + ext-flags phantom); the T44 pipeline is reusable as is. | screen: hours |
| 2 | **C1 stage 0** Silver Bullet 10-11 slice | Free (a subset of an existing trade list) and it answers the 896K-view question with a number; decides whether the engine cell and C1w are worth building. | minutes |
| 3 | **C2** inverted FVG zone | The only genuinely NEW zone definition; extends the one rule that works; adds trades rather than removing them (the base has had ~800 veto cells and one unconfirmed pass — the loosening side is less explored). Needs a MINOR build. | build + 6 runs |
| 4 | **C4** C2-strict (fresh vs stale sweep) | Free (bars + phantom), the Silver-Bullet wording of C2; but its ICT direction conflicts with P29, so the information is mostly "which wording carries London", not a new edge. | screen: hours |
| 5 | **C1 stage 1 / C1-PM** engine cells | Only if stage 0 is not negative in both halves; NY has no accepted rule and every NY cell to date lost. | 4 runs |
| 6 | **C6** flatten day on S6 | One flag, P2-X; low prior (T25). | 4 runs |
| 7 | **C5** volume-imbalance zone | Weakest definition, tiny zones on 1m; shares C2's code path — build after C2 has a verdict. | build + runs |
| — | **C1w** whole Silver Bullet model (far-side target, raid-extreme stop, BE at 3R) | Conditional on C1 stage 0 showing a positive coin; two engine options; P2-X on a far target; prior ≈ 5 %. | build + runs |

Family accounting for the lane: primary cells with verdicts = C3-Asia, C3-London, C4-London, C2-Asia,
C2-London, C1-AM, C1-PM, C6-Asia (8 cells; C5 and C1w conditional). Expect ~0.5 false stage-1 pass; the
Bonferroni pairs are stated per entry (C3+C4; C1-AM+C1-PM; C2's two markets).

---

## 5. Blocked / not testable on disk

| item | why blocked | what would unblock |
|---|---|---|
| The presenter's actual entry (CE of the displacement FVG / breaker / order block with the stop at the raid high) — R is often < 12 pt on 1m NQ | small-R configs are inflated by same-bar TP credit on bars (13-20 % at 2-5 pt); no tick data; the three bought months are lost | tick purchase (X01/X11/X14 — deferred by the user 2026-10-05); on bars, only the `defer` bound with the 12-pt floor (C1 as written) |
| Order-flow at the Silver Bullet raid (was the sweep absorbed or initiated) | tick/aggressor data | Databento purchase (X02/X14) |
| Replicating the presenter's FX Replay run exactly (CFD NAS100, 2023-07-03 → 08-18, discretionary OB/breaker/FVG choice, BE at 3R) | no CFD series; the entry choice is discretionary per trade | not replicable; C1's descriptive row on the same dates is the honest substitute |
| "Aggressive displacement" as the presenter judges it | never quantified; the computable proxies (trigger body share B3, gap-origin displacement D2) already failed as labels | trader definition **[→B]** |
| London Silver Bullet 03:00-04:00 and PM 14:00-15:00 as taught | not in these transcripts (ICT canon) | report rows only (C1); a verdict would need a source definition |
| Breakeven at +3R | meaningless at a 1R target; only inside C1w | C1w build (conditional) |
| Where the trader's own 1h candles start (BACKLOG Q10/Q16) | the Silver Bullet uses clock hours, as our C2 does — consistent, but the trader's answer could move C4's boundary | trader answer |
| Killzone pivots (session H/L) as the swept level; London-manipulation std-dev projections; OTE | lane A (T27.A1 lead; T26 premium/discount dead) | **[→A]** |
| Breaker / order-block entry after the raid; CISD close below the raid candle | lane B | **[→B]** |

---

## 6. Cross-lane notes

- C1's confirmation step ("close below the low that made the new high", then enter at the displacement FVG's CE
  or the breaker) is lane B's entry model; C1 deliberately keeps S6's retest-at-the-line so the window is tested
  alone. If lane B produces a passing entry variant, C1w should take it as the entry leg (one whole-model package,
  pre-registered once).
- C2 (inverted gap) and lane B's breaker block are the same idea at different scales (a failed zone flipping
  role); if both are built, they should share the zone list in the state machine, not two trackers.
- C4's reverse sign belongs to the P29 family (T44/T45) — lane A's Power-of-3 "manipulation leg" tests may land
  on the same London trades; coordinate so the P29 re-test is pre-registered once, not three times.
