# T46 lane A — Daily bias, Power of 3 / AMD, liquidity (directional and context filters)

Written 2026-10-26 from the TTrades auto-caption transcripts in `transcripts/` (01 Daily Bias, 08 Power of 3,
03 Liquidity). Nothing here has been run. Base = S6 per-market cells (`config/t31_asia.yaml` 20:00-00:00,
`config/t31_london.yaml` 02:00-09:30 with 1h C2, `config/t31_ny_c2.yaml` measured only). Window 2020-01-01 →
2026-10-01, IS fill < 2023-06-01 ≤ HO, bars ≥ 2026-10-02 never loaded. Every entry is a **phantom-type
side/context filter** screenable from the base trade lists (`research/T45_range_used/runs/OFF_{asia,london,
newyork_c2}.csv`: `setup_dt, fill_dt, side, market, net_rr …`) plus an ext-flag CSV built from 1m bars alone,
exactly as T38 / T44 / T45 did — no engine code until a cell passes.

Lane boundaries: entry models (CISD, order blocks, A+ checklist) are lane B; killzones / Silver Bullet / FVG
timing are lane C. Cross-lane dependencies are marked `[→B]` / `[→C]`.

---

## 0. Shared conventions (fixed for every entry)

- **Bars.** NQ 1m, labelled by OPEN time, naive ET (`data/NQ_1m_10yr.csv` stitched with `NQ_1m_oos.csv`;
  `bar_window.load_window`). A bar labelled `t` is complete when the engine evaluates a setup at `t`.
- **Trading day (TD).** 18:00 ET → 17:00 ET next day; bar `dt` belongs to TD `date(dt + 6h)` (Sunday 18:00
  opens Monday's TD; Friday's TD ends Friday 17:00). The same convention as T27 §2, T37.C and T45. **Daily
  close** = close of the last bar of the TD (label ≤ 16:59). **PDH / PDL / PDC** = high / low / close of the
  previous *completed* TD; **PD2H / PD2L** = the TD before that. Holiday-shortened TDs count as TDs.
  *Alternate reading (not primary):* the RTH day 09:30-16:00 — most retail charts of NQ show the CME
  18:00-anchored daily candle, so 18:00 is the faithful one.
- **Trading week.** Sunday 18:00 → Friday 17:00 (bars grouped by the W-FRI period of `dt + 6h`, as T37.C3).
  **PWH / PWL** = high / low of the previous completed week.
- **Decision time = the setup candle, inclusive.** A state is computed from bars with label ≤ `setup_dt`
  (the setup bar has closed; this is the T45 convention and what `ext_flags_file` matches on). Where the
  setup bar itself is the raid, that is the "reversal inside the manipulation" entry and must count.
- **Flag file.** `start_et,end_et,side,label`, half-open intervals, `side ∈ {long, short, both}`, matched on
  the setup-candle label (`src/ext_flags.py`). A bar-by-bar state becomes runs of consecutive bars with the
  same flagged side: interval `[t_first, t_last + 1 min)`.
- **Scoring (phantom identity, T37/T38/T45).** The trade sequence equals the base, so gain
  **G = −Σ net R of the flagged trades**; ON = base + G. Report per market × ALL / IS / HO × side, per year,
  flagged n, flagged net R and WR, kept WR.
- **Pass rule (every entry unless stated).** Stage 1: G_IS ≥ −3 and G_HO ≥ −3 and max(G_IS, G_HO) > 0; ≥ 4/7
  years with G_year ≥ −0.5; gross R/trade of the kept trades > 0; flagged n ≥ 20 in each half. New York: ON
  net-positive in both halves. Stage 2: trade-matched phantom null, 2,000 draws (seed 1), random flag sets
  with the same flagged count per **(market × half × side)** drawn from that stratum of the base trades
  (side-stratified, so an Asia-short veto is judged against random Asia shorts — Asia shorts are only +8.7R
  of +72.3R, any short veto "gains" by construction); p = (k+1)/(n+1); need p_ALL ≤ .05, p_IS ≤ .10,
  p_HO ≤ .10. Cousin G > 0 in both halves. PASS = all three; a PASS with p_ALL > .0167 (three markets) is
  "weak". A pass is a forward-test / reserve candidate, never adopted from the test.
- **Before any outcome:** (1) definition sample — `scripts/definition_sample.py` ~10 flagged + ~10 unflagged,
  no outcome columns, confirmed on the dashboard; (2) power — `scripts/power_check.py --flags <csv>` per
  market; calibration: T44/T45 London (~1/3 flagged) full-rule MDE ≈ 0.24 R/t ≈ 12 WR pts ≈ +54R on a +51R
  market. A cell whose MDE exceeds the largest effect seen on this base (T37.B, +27R Asia) is labelled
  "underpowered — a non-pass is uninformative" up front; (3) engine confirmation of one pre-named cell
  (`t27_c1.py --set ext_flags_file=… --set filter_action=phantom`: booked trades = base, phantoms = the
  re-score's flagged set to 0.1R).
- **Honest base facts that shape priors.** Asia longs +63.6R vs shorts +8.7R; London ~+45/+18 on N2c. The index
  tripled over the window — any long-tilted filter is confounded (T33 note) and the side-stratified null is the
  defence. T41 (ML side model, AUC .508 vs null) already included continuous prior-day features
  (`prior_pos_s`, `prior_close_dist_d`, `prior_rth_ret_d`) and found nothing; T40: after a stop the side is a coin
  flip. S6's best Asia trades are the "stretched" ones (T38 below-SMA longs, T43 volatile-state trades); London's
  best are the big-move ones (T44/T45, P29). Every entry below states which way that cuts.

---

## 1. Extracted concepts

### 1.1 Video 01 — "ICT Daily Bias" (g3oDYq4P9ZE)

Concrete rules taught (daily candles; the speaker credits "mmxm trader" for the next-day model):

| # | rule as taught | evidence (transcript) | mechanical reading (primary) | alternate |
|---|---|---|---|---|
| D1 | The draw on liquidity is the previous day's high or low; price "either takes previous day high, previous day low or both" unless it consolidates | "the easiest way to frame a draw on liquidity or have daily bias is using previous day high and low" | PDH / PDL from the 18:00-anchored TD | RTH 09:30-16:00 day |
| D2 | **Closure outside → continuation.** A daily close above PDH → bullish, next draw = the new PDH; close below PDL → bearish | "we closed above it so I would like to see price move higher"; "reach below previous day low and close so now I want to see do we reach below previous day low again" | state +1 if PDC > PD2H; −1 if PDC < PD2L | require the close beyond by ≥ 1 tick of range (no) |
| D3 | **Sweep without closure → reversal ("failure to displace").** Take PDH but close back inside → bearish, draw = PDL; take PDL, close back inside → bullish | "we take our previous high but we can't close over it we fall back in so now I'd want to see if previous day low gets taken … my bias would be short"; "when price fails to displace below a low my next day I can expect price to move higher" | state −1 if PDH_day > PD2H and PDC ≤ PD2H; +1 if PDL_day < PD2L and PDC ≥ PD2L | judge on the body (open/close) instead of the wick |
| D4 | Both sides taken, closed inside → undecided; inside day → no bias ("mark out the high and low and see which gets taken") | "here I'm a little undecided"; "from here I don't really have a lot of bias" | state 0 | fall back on the 20-day drift (= T37.C4, not re-tested) |
| D5 | The bias persists day to day "until a draw on liquidity is met" | "continue to reach for previous day high until a drawn liquidity is met" | the state is re-evaluated at every daily close (D2-D4) — persistence is implicit | carry the prior state through an inside day |
| D6 | Next-day model = expected candle shape: bullish bias → open-low-high-close (OLHC); bearish → open-high-low-close (OHLC) | "I would anticipate a open low high close candle or a bullish candle" | the intraday counterpart: manipulation on the side opposite the bias, then distribution with it (see 1.2) | — |
| D7 | Weekly: previous week's high / low frame a reversal or a draw the same way | "using previous week's high and low I can not only frame a reversal but can also use it as a draw" | same D2/D3 logic on the week (PWH/PWL, PW2H/PW2L) with daily closes | intraday bar-level version |
| D8 | Swing points (old highs/lows) are draws and reversal frames too; "look left" when PD levels are exhausted | "we have a bunch of lows resting under here or swing points" | out of lane as a sweep reference (T27 A1/A2, L1, T8 covered it); used only as the pool in A2's cousin | — |
| D9 | Intraday execution: with a bias, drop to 1h, mark **midnight open**, look for a stop hunt into an FVG in London or NY, enter the FVG with the stop on the sweep high, target 2R or the draw | "I'm going to go ahead and mark out midnight opening price … we get a stop hunt right into a fair value gap … look to enter the fair value gap my stop on that high and then I can either look for 2R or looking towards that previous day low" | entries `[→B]`, timing `[→C]`; the midnight-open anchor is A4; the draw-as-target is A6 | — |

Vague / discretionary: "can't displace" is never quantified (we read it as close back inside the level);
"consolidate" is never defined; the trend ("we are trending upwards") is eyeballed and is the stated reason
to prefer one side when both are untaken — we do NOT add a trend measure (T31 R1, T37 C4, T38 covered 20-day
measures); the choice between PDH/PDL and a swing point as the draw is discretionary — PD levels are primary.

### 1.2 Video 08 — "ICT Power of 3 — AMD" (TCFvsZeYvV8)

| # | rule as taught | evidence | mechanical reading (primary) | alternate |
|---|---|---|---|---|
| P1 | Prerequisite: an HTF narrative / draw; otherwise "you are just trading patterns" | "there has to be some sort of narrative or you are just trading patterns" | the AMD state (A3) can be stacked with the daily bias (A1) as a package cousin | — |
| P2 | A day's candle is open-high-low-close (bearish) or open-low-high-close (bullish); the goal is the distribution leg | "the goal is to catch the expansion move or the bulk of the intraday range" | the daily open is the reference: the manipulation forms the wick on one side of the open, the body forms on the other | — |
| P3 | **Accumulation** = a range / consolidation that builds stops above its high and below its low | "accumulation is a range or a consolidation … creates buy stops above old highs and sell stops below old lows" | a fixed clock range: Asia 20:00-00:00 ET for London's AMD; the 16:00-20:00 post-close range for Asia's; London 02:00-09:30 for NY's (fractal: "I can use it on the lower time frames as well as the higher time frames"); the two daily examples both say "accumulation of the Asia range, London manipulation, distribution into New York" | the full overnight 18:00-02:00 range |
| P4 | **Manipulation** = a false breakout outside the range followed by an aggressive move back in | "a false breakout outside of this range"; "aggressive move down which is out of the range sweeping this low and then aggressively back into the range" | a bar trades beyond the range extreme (wick) and a later (or the same) bar CLOSES back inside | require the close back inside within N bars (we do not fix N — "aggressive" is unquantified) |
| P5 | **No re-entry = continuation**: "if we fail to displace back into the range we're likely to go lower" | quoted | after an excursion with the latest close still outside → direction = the breakout direction | treat as no state |
| P6 | **Distribution** = the expansion in the opposite direction of the manipulation, to the other side of the range and beyond (projected 2-2.5 / 4-4.5 SD of the manipulation leg) | "anticipate distribution higher … to these failure swings"; "project the manipulation … 2 to 2.5 and then our 4 to 4.5" | direction state: trade only WITH the distribution; targets are out of scope (see §4) | — |
| P7 | Two entry routes: a reversal inside the manipulation, or a continuation inside the distribution; both are WITH the distribution direction | "the first would be within the manipulation … looking for reversal patterns … or … a continuation entry in this distribution" | phantom any S6 setup AGAINST the distribution direction; inside accumulation (no excursion yet) phantom both sides | allow the inside-range setups (piece cousin) |
| P8 | **Nested AMD**: when the distribution breaks an old high and then displaces back into the range, a new AMD starts in the other direction, "going with the higher time frame trend" | "when we displace back into this range we enter a new accumulation manipulation distribution" | the state is re-evaluated at EVERY excursion: the most recent side crossed + whether the latest close is inside or outside decides the direction | only the first excursion of the session counts |
| P9 | If you cannot find the consolidation, find the aggressive out-and-back move first and work backwards | "focus on where there is aggressive price action out and back into a range" | supports a fixed clock range rather than a detected consolidation | a detected range (e.g. the last N-bar box) — not proposed, too many free parameters |
| P10 | The daily open (midnight) separates manipulation (wick) from distribution (body): "this manipulation above midnight open will form the wick of the daily candle" | quoted | side filter on the open: sell above / buy below the day's open (A4) | — |

Vague: "aggressive" (never a number — T27 D2/B3 tested displacement magnitude as a gate, failed); the
range is drawn by eye in the LTF examples (we use clock ranges, the video's own daily-scale description);
the "box setup" / "inversion" entries are lane B.

### 1.3 Video 03 — "Liquidity: Buyside & Sellside" (U8xH2dEgH5A)

| # | rule as taught | evidence | status vs prior tests |
|---|---|---|---|
| L1 | Swing high = a high with a lower high on each side (3-bar fractal); swing low mirror; stops rest beyond them = buy-side / sell-side liquidity | "we have a low right here with a higher low to the left and a higher low to the right" | ALREADY TESTED as a sweep reference and a filter: T8 (5m/15m pivot sweep), L1 (`liq_filter`, 5m k=2, decays at 15m, inverts at 60m), T27 A1, T31 R3; the 1m fractal carries zero information vs null (swing-sweep probe) |
| L2 | Once a swing is taken it is no longer liquidity; the next untaken swing becomes the pool | "price takes out this high so now I'm not worried about buy side liquidity here and it now moves to over here" | the "consumed vs untaken" bookkeeping is the new element — it is what A2 / A5 use with PD / PW levels |
| L3 | Old (single, standing-out) highs/lows and relatively equal highs/lows | "two different swing points that are relatively equal or very close together" | A2 equal highs: ALREADY TESTED (T27.A2, tolerance 1.0 pt, "carry no information") |
| L4 | Levels always on the chart: PWH/PWL, PDH/PDL, **session highs/lows (Asia, London)**, used as a draw or to frame a reversal | "the last levels of liquidity I always have marked out on my chart are session highs and lows" | as a sweep reference: T27.A1 label (session H/L sweeps London +39R, 324t, lead; PDH/PDL 40t), T32.A3 (`sweep_ref session_level`, did not pass), T33.A3o (overlay, did not pass), T31.K2 (`pdh_sweep_filter`, did not pass). As a target: T27.E1 / T31.K6 (did not pass; 1R wins). **As a direction state (which side has been consumed): NEW** |
| L5 | Narrative example: Asia low taken, Asia high + London high + midnight untaken above → expect the move up to take them; after all session levels are taken, PDH/PDL are next | "we have Asia session high London session high … all have not been reached so as we go into New York open we get a move up" | the "draw-side" logic of A2 / A3; the hierarchy session levels → PD levels is the pool order |

---

## 2. Playbook entries

### A1 — Daily bias state from the previous day's closure (next-day model) → phantom counter-bias trades

- **Source.** Video 01, D2-D5: "we take our previous high but we can't close over it we fall back in … my bias
  would be short"; "we closed above it so I would like to see price move higher".
- **Hypothesis.** S6 trades taken AGAINST the daily bias set at the last daily close are worse than the rest;
  phantoming them (slot held, no order) raises the market's net R.
- **Definition (causal).** At the close of TD P (17:00 ET), with P2 the TD before it:
  `bias = +1 if PDC > PD2H; −1 if PDC < PD2L; else −1 if H_P > PD2H and L_P ≥ PD2L (swept the high, closed back
  inside); +1 if L_P < PD2L and H_P ≤ PD2H; 0 otherwise (inside day, or both sides swept and closed inside)`.
  The bias applies to every setup of the next TD D: flag interval `[date(P)+1 18:00, date(D) 17:00)` i.e. the
  whole of D (Asia 20:00-00:00 and London 02:00-09:30 of D share one bias; NY of D too). Flag `side = short`
  when bias = +1, `side = long` when bias = −1, no row when 0. Levels from 1m bars (not `daily.json`) so the
  TD boundary is under control; `dashboard/data/daily.json` (18:00-anchored, `o h l c` per day) may be used to
  cross-check 20 days.
- **Plug-in.** Phantom side filter via `ext_flags_file` + `filter_action phantom`; no engine change.
- **Markets.** Asia and London primary (both inside TD D, the bias is ≤ 16 h old); NY measured. Expected
  flagged share ≈ 20-30 % per market (roughly half the TDs carry a non-zero bias; half of those trades are
  counter-bias).
- **Primary / cousin.** Primary = the 4-state rule above. **Cousin = "failure to displace" states only**
  (sweep-and-close-back-inside, D3; closure-outside days → 0) — the part the video presents as the reversal
  frame. Report row (not judged): closure-only states (D2).
- **Pass / kill.** §0 rule. Kill if either half's G < −3 or the cousin disagrees in sign in either half.
- **Expected sign and mechanism.** With-bias trades are "with the draw", counter-bias trades fade the day's
  expected expansion. Honest prior **low-moderate for London, low (possibly reversed) for Asia**: T37.C4P (20-day
  drift tilt) was positive HO-only in London and the London with-drift idea is P22/P23; T38 found Asia longs
  BELOW the 20-day SMA are S6's best — a bearish-bias long veto will likely hurt Asia. T41's continuous prior-day
  features carried no signal; this is a discrete closure rule, not a distance.
- **Novelty.** **NEW** as a rule. Related: T31 R1a/b (20d SMA with/against, did not pass), T37 C4P (drift tilt,
  did not pass stage 2), T38 (SMA distance phantom, 0/162), T41 A7/A11 (continuous, inside an ML model, K1).
  None used the daily sweep-and-close state.
- **Lookahead traps.** PDC must come from the last bar labelled ≤ 16:59 of P (there are no 17:00-17:59 bars; do
  not use the 18:00 open of D). A TD with no bars (holiday) is skipped — P is the last TD WITH bars. The first
  TDs of 2020 need Dec-2019 bars as input only (as T45 did; no trade before 2020-01-01). Never read the setup
  day's own high/low. Weekend: Monday's P is Friday.
- **Role tested.** Selection (side) — the source's own role. Sizing form (1.5× with / 0.5× against, T37.C
  re-score protocol) is a named follow-up only if the phantom form passes stage 1 in a market.

### A2 — Intraday draw-on-liquidity state (which previous-day level has been consumed today) → phantom trades against the draw

- **Source.** Video 01 chart walk-through and video 03 L2/L5: "we take previous day low don't close outside
  the range so now I would want to see a move higher or a reach for previous day high"; "price takes out this
  high so now I'm not worried about buy side liquidity here".
- **Hypothesis.** Once today's price action has taken one PD level and rejected it, the other PD level is the
  draw; S6 trades against the draw are worse than the rest.
- **Definition (causal, at the setup bar inclusive).** Over the bars of the current TD with label ≤ `setup_dt`:
  `TH = max(high) > PDH`, `TL = min(low) < PDL`, `c = setup close`.
  `draw = 0 if TH == TL (neither or both taken);`
  `TL only: +1 if c > PDL (sweep rejected → draw above = PDH), −1 if c ≤ PDL (accepted below → next PDL);`
  `TH only: −1 if c < PDH, +1 if c ≥ PDH.`
  Flag `short` when draw = +1, `long` when draw = −1. The state is recomputed every bar; the flag file is the
  run-length encoding of it over all bars 18:00 → 16:59 of each TD (the engine only trades its windows).
- **Plug-in.** Phantom side filter, no engine change (the engine's `_day` tracker already holds PDH/PDL and the
  running TD high/low if an in-engine option is wanted later).
- **Markets.** Asia, London primary; NY measured (by NY most TDs have taken a level — the NY row is where
  "both taken → 0" matters). Expected flagged share: Asia 10-20 % (few PD levels are taken by 00:00), London
  20-35 %.
- **Primary / cousin.** Primary = PD levels. **Cousin = PW levels** (PWH/PWL, the "take" measured over the current
  week's bars up to the setup, same acceptance/rejection split). Report row: "both taken → the LAST side taken
  decides" instead of 0.
- **Pass / kill.** §0 rule.
- **Expected sign.** The rejection branch says "the reversal at the level is in progress — do not fade it"; the
  acceptance branch says "the level broke — do not fade the break". Prior **low** in Asia (few flags, and K2's
  version did not pass), **low-moderate in London** (T27.A1 label: session/PD-level sweeps were the only trades
  with a positive gross edge in London; A2 keeps those and removes their opposite-side neighbours).
- **Novelty.** **NEW VARIANT.** T31.K2 `pdh_sweep_filter` REQUIRED a PDH sweep for every short (removed the
  shorts on the ~80 % of days without one; did not pass). T32.A3 / T33.A3o re-anchored the setup on the level
  (did not pass). A2 vetoes only the opposite side after a sweep and adds the acceptance branch; the trade
  sets differ. T37.C3W used "setup swept PWL" as a long size-tilt report row (+1.6 IS / +4.5 HO, 7/7 years,
  null .073/.405/.056) — weak support for the PW cousin's long side.
- **Lookahead traps.** TH/TL include the setup bar (inclusive — the setup may be the raid); do not use the
  setup bar's high/low when computing the state for EARLIER bars. The TD starts at 18:00: for a 20:30 setup only
  18:00-20:30 bars count. PDH/PDL from the previous completed TD only (never the running day). Week boundary
  for the cousin: Sunday 18:00.

### A3 — Power of 3 / AMD session state (whole model): phantom inside accumulation, phantom against the distribution

- **Source.** Video 08, P3-P8: "accumulation of the Asia range, London manipulation and then distribution
  into the New York open"; "if we fail to displace back into the range we're likely to go lower"; "when we
  displace back into this range we enter a new accumulation manipulation distribution".
- **Hypothesis.** Each market's session is an AMD of the range that precedes it. S6 setups taken while price
  has not yet left that range (accumulation) and setups against the distribution direction are worse than
  the rest; phantoming them raises the market's net R. Pre-registered as ONE package (skill: "pieces or the
  whole model") with the piece cousin below.
- **Accumulation range R per market cell** (high/low of the bars in the clock window, all complete before
  the market's trading window opens):

  | market cell | R (primary) | R (cousin C1) | state evaluated over bars from |
  |---|---|---|---|
  | Asia (20:00-00:00) | 16:00-19:59 (the post-close range) | previous NY session 09:30-15:59 | 20:00 |
  | London (02:00-09:30) | 20:00-23:59 (the Asia killzone) | 18:00-01:59 (full overnight) | 00:00 (dead hours count as price action; S6 trades from 02:00) |
  | New York (measured) | 02:00-09:29 (London) | 18:00-09:29 (full overnight) | 09:30 |

- **State (causal, setup bar inclusive).** Over bars from the state start to `setup_dt`:
  find the most recent bar that traded outside R (`high > R.hi` → side "hi", `low < R.lo` → side "lo"; a bar
  doing both takes the larger excursion in points; ties → the later of the two events is undefined → treat as
  "lo" if close < mid-range else "hi"). If no such bar: **state ACC → flag `both`**. Else with `c` = setup
  close:
  `side lo: c > R.lo → dir +1 (manipulation down, distribute up) ; c ≤ R.lo → dir −1 (accepted below)`
  `side hi: c < R.hi → dir −1 ; c ≥ R.hi → dir +1`
  Flag `short` when dir +1, `long` when dir −1. Nested AMD (P8) is automatic: a later excursion on the other
  side re-evaluates the state. Run-length encode into the flag file for the market's window only.
- **Plug-in.** Phantom, no engine change. (If promoted: a `session_amd` option reusing `_sess`'s running
  ranges — the 20:00-00:00 and 02:00-09:30 ranges already exist in `state_machine._sess`; 16:00-20:00 is new.)
- **Markets.** London primary (the video's own daily example is exactly Asia range → London manipulation); Asia
  second (fractal claim, P9); NY measured. Expected flagged share London 35-55 % (ACC dominates early London —
  **run power first; this may be underpowered at ≥ 50 % flagged, in which case the piece cousin C2 becomes the
  judged cell and ACC a report row**), Asia 20-35 %.
- **Primary / cousins.** Primary = package (ACC phantom + directional phantom) on R-primary.
  **C1** = the package on the alternative range. **C2 (piece)** = directional phantom only (ACC setups allowed).
  Report rows: ACC-only phantom; the long/short split; dir by "first excursion only" (P8 off).
- **Pass / kill.** §0 rule on the primary; C1 and C2 must both have G > 0 in both halves for a PASS (a package
  that passes only with the ACC piece is reported as "the ACC piece", not the model).
- **Expected sign and mechanism.** London's hour-anchored C2 gate is S6's one real London selector and T44/T45
  showed London's BEST trades come after large moves (P29): ACC setups (no move out of the Asia range yet) are
  the small-move ones — the ACC piece is mechanism-consistent with P29 and is the part with the highest
  prior (**moderate**). The directional piece fades fewer reversals-of-the-reversal; prior **low-moderate**
  (T36's opposite-side flow gate cost Asia; T40 says the side after a stop is a coin flip). Asia: the 16:00-20:00
  range is narrow, most setups will be in a directional state; prior **low**, sign uncertain (Asia's contrarian
  pattern, T38/T43).
- **Novelty.** **NEW.** T32.A3 / T33.A3o used session levels as the SETUP reference (raid required, no direction
  state, no accumulation veto); T34.B19 moved the Asia window; T36 flow gates used shadow-trade outcomes, not
  the range. The "sell above / buy below the open" reading of P10 is A4. No test has phantomed inside-range
  setups or used a session-range direction state.
- **Lookahead traps.** R must be complete before the state start (bars labelled < the window end); the
  excursion test uses highs/lows of completed bars; `c` is the setup bar's close. Do not let a 00:00-02:00
  excursion be "seen" by a 23:xx Asia setup (different market cells use different R and start times). London's
  state must NOT use Asia-cell outcomes. The engine's one-position constraint means a flagged setup while a
  position is open is irrelevant — the phantom identity handles it. The 02:00 London start is NOT the state
  start (00:00 is).
- **`[→C]`** the killzone lane may want the same state restricted to 02:00-05:00; that is a cousin for lane C,
  not this entry.

### A4 — Daily-candle open as the premium/discount line (OHLC / OLHC): sell above the open, buy below it

- **Source.** Video 08 P2/P10: "this manipulation above midnight open will form the wick of the daily candle
  and then we get our distribution creating the body"; video 01 D9: "mark out midnight opening price".
- **Hypothesis.** A short setup whose close is above the day's open is selling the manipulation (the wick);
  a short below the open chases the body. Phantom shorts below the open and longs above it.
- **Definition.** Per market the anchor open O: Asia cell = the 18:00 ET TD open (the daily candle's open on
  the CME chart); London cell = the 00:00 ET bar open ("midnight open", ICT's true-day open); NY = 09:30 open
  (measured; cousin 08:30). Flag `short` when `setup close < O`, `long` when `setup close > O`; equality → no
  flag. Bar-by-bar, run-length encoded.
- **Plug-in.** Phantom, no engine change.
- **Markets.** Asia, London; NY measured. Expected flagged share ≈ 50 % (sign of a coin) — **run power first;
  likely underpowered as a full rule, run as a sign screen**.
- **Primary / cousin.** Primary = the per-market anchors above. Cousin = the SESSION open (Asia 20:00, London
  02:00) as the line.
- **Pass / kill.** §0 rule; because ~half the trades are flagged, also require the flagged-vs-kept gap ≥ the
  power check's MDE or report "uninformative".
- **Expected sign.** Low. Mechanism is weak for a 1R reversion: S6 shorts above the open are sweeps in a
  premium — plausible; but T27.D3 (midnight-open side, label, old base) flipped sign between halves.
- **Novelty.** **RE-OPEN of T27.D3 on S6** for London (same wording); **NEW VARIANT** for Asia (18:00 anchor —
  D3 used the previous midnight, 20 h stale for Asia). Cheapest entry in the lane; included because it is ICT's
  most-stated daily rule and the Asia anchor was never right.
- **Lookahead traps.** O is the OPEN of the bar labelled 00:00 / 18:00 (known at that bar's start); on days
  with no 00:00 bar (holiday halts) use the first bar ≥ 00:00 of that TD. Never the daily close.

### A5 — Weekly bias state (previous week's high/low, daily-close confirmation) → phantom counter-bias trades

- **Source.** Video 01 D7: "Monday we swept previous week's low and formed a nice bullish reversal candle
  this leads me to believe that we're heading for previous week's high"; "Monday we reach into previous
  week's high and close below that makes me think I want to see the previous day low".
- **Hypothesis.** Within a week, after a daily close confirms a sweep-and-rejection (or a closure outside) of
  PWH/PWL, trades against the implied weekly draw are worse than the rest.
- **Definition (causal, updated at each daily close).** For TD D in week W with previous week levels PWH/PWL:
  over the completed TDs of W before D: `WH = max high`, `WL = min low`, `C = close of the last completed TD`.
  `wbias = 0 if (WH > PWH) == (WL < PWL)` (neither or both taken); `WL < PWL only: +1 if C > PWL, −1 if C ≤ PWL`;
  `WH > PWH only: −1 if C < PWH, +1 if C ≥ PWH`. Monday's TD (no completed TD in W yet) → 0. Flag the whole TD
  D: `short` when +1, `long` when −1.
- **Plug-in.** Phantom, no engine change.
- **Markets.** Asia, London; NY measured. Expected flagged share 10-20 % (Monday never flags; Tue-Fri only when
  exactly one PW level is taken).
- **Primary / cousin.** Primary = daily-close confirmation (above). Cousin = the bar-level version (A2's rule
  on PW levels, the setup bar inclusive, Monday included). Note A2's cousin and A5's cousin are the same cell —
  run it once, cite it in both.
- **Pass / kill.** §0 rule; flagged n ≥ 20 per half may fail in Asia → report as underpowered rather than
  widen the definition.
- **Expected sign.** Low-moderate on the long side only: T37.C3W (Asia longs that swept the PWL, 7/7 years
  positive as a size tilt, weak null) is the +1 branch's "with-bias" side. The short side has no prior support.
- **Novelty.** **NEW VARIANT** (T37.C3W = PWL sweep as a long tilt, report row; never a side state, never
  PWH, never with the daily-close confirmation).
- **Lookahead traps.** W's completed TDs only (D's own bars excluded); PWH/PWL from the previous COMPLETE week
  (Sunday 18:00 → Friday 17:00); a holiday Monday makes Tuesday the first TD (still 0 until one TD completes).

### A6 — Bias-conditioned draw target (package: A1 bias + target at the PD level) — engine, conditional

- **Source.** Video 01 D9: "I can either look for 2R or looking towards that previous day low we talked
  about"; the draw is the natural destination of a with-bias trade.
- **Hypothesis.** For trades WITH the A1 bias, replacing the 1R target by the draw (PDL for shorts / PDH for
  longs) when it lies between 1R and 3R from the entry earns more than 1R; counter-bias trades keep 1R.
- **Definition.** Known at fill time: `room = |entry − draw level|` in R; `tp = draw level` if
  `1.0 ≤ room ≤ 3.0` and A1 bias agrees with the trade side, else `tp = 1R`. Stop, hold cap, flatten unchanged.
  Engine option (`tp_mode: bias_draw`, default OFF, RULE 2 wiring in both drivers) because exits change slot
  occupancy; a bar-path re-score with the adverse convention (T27 §2) is the diagnostic only.
- **Plug-in.** Exit change → judged by **P2-X** (concentration, drawdown ≤ 2× base per half, cousins monotone,
  slippage stress, engine trades). Cousins: room band 1.0-2.0 (tighter) and 1.0-4.0.
- **Markets.** London, Asia; NY measured.
- **Expected sign.** Low. 1R has beaten every target on this base (T31 R10, K6, T32 V2, T33 V2b P2-X); K6c's
  "previous-day target" became "no target" in Asia; T27.E1b room ≥ 2R failed. The only new element is the bias
  conditioning. **Gate: build only if A1 or A2 passes stage 1 in that market** (anti-churn; otherwise the
  conditioning has no support).
- **Novelty.** NEW VARIANT of T27.E1 / T31.K6 (unconditional pool targets).
- **Lookahead traps.** The draw level must be the PD level standing at fill time (never the day's running
  extreme); if the draw is taken before the fill the trade reverts to 1R; same-bar TP stays `defer`.

---

## 3. Priority order

| rank | entry | why |
|---|---|---|
| 1 | **A3 AMD session state (London first, Asia second)** | highest novelty (no session-range direction state or in-range veto has been tested), mechanism agrees with the strongest post-hoc London lead (P29: big-move setups are the best; ACC setups are the no-move ones) and with S6's only real London selector being hour-anchored (session-anchored is its natural sibling); pure flag file, one afternoon. Risk: flagged share > 50 % in London → judge C2 (directional piece) and report ACC. |
| 2 | **A1 daily bias state** | the most-viewed ICT rule, never tested as a discrete closure rule; cheap; London prior low-moderate (with-drift family P22/P23), Asia likely reversed — the per-side split is the finding either way. Run A1 and A2 in the same pass (same bar scan). |
| 3 | **A2 intraday PD draw state** | cheap, same scan as A1; new variant of K2 with the acceptance branch and the opposite-side veto; keeps the London level-sweep trades (A1-label lead) and removes their mirror. Prior low in Asia (few flags). |
| 4 | **A5 weekly bias** | cheap; weak positive support for the long branch (C3W 7/7 years); likely underpowered in Asia — a sign screen. |
| 5 | **A4 open-anchored premium/discount** | re-open of D3 on S6 + the corrected Asia anchor; ~50 % flagged so underpowered as a rule — a sign screen that costs an hour. |
| 6 | **A6 bias + draw target** | engine work and P2-X; conditional on A1/A2; lowest prior (1R has beaten every target on this base). |

Counting: 5 primary flag cells per market × 3 markets = 15 judged cells + cousins; expect ~1 false stage-1 pass.
Family correction over the lane (max-T with a circular shift of the daily/state series, as T38 did) is
reported beside the per-cell p.

Suggested package cousin (one row, not a new numbered test): A3 directional state AND A1 bias agree →
phantom only when both say "against" (the video's P1: "there has to be some sort of narrative").

---

## 4. Blocked / not testable / not proposed

| item | why |
|---|---|
| "Aggressive" displacement back into the range (P4) as a magnitude condition | unquantified in the video; displacement magnitude as a gate was tested (T27 D2, B3 — did not pass); adding a threshold is a free parameter with no source value |
| Standard-deviation projections of the manipulation leg (2-2.5 / 4-4.5 SD) as distribution targets (P6) | the leg's low is identified on a 30-second chart in the video; on 1m bars it is ambiguous, and the targets sit 2-4.5 legs away — an exit far beyond 1R on a base where every wider target failed (T31 R10, V2b). Testable later in the engine under P2-X, not proposed in this round |
| Stop hunts as resting-order evidence, "smart money pairing orders" (L1 psychology), order-flow confirmation of a manipulation | needs tick / order-flow data — no purchases (user 2026-10-05) |
| Swing-point (fractal) pools as the draw (D8) | covered: T8, L1, T27 A1/A2, T31 R3; the 1m fractal carries zero information vs null |
| Equal highs / lows pools (L3) | T27.A2, "carry no information" |
| Session highs/lows as the SETUP reference or target | T32.A3, T33.A3o, T27.E1, T31.K6 — did not pass on S6; only the direction-state form (A2/A3) is new |
| Trend as the tie-breaker when both PD levels are untaken (D4 "we are trending upwards") | 20-day measures tested three ways (T31 R1, T37 C4, T38); not re-opened in this lane |
| DXY / forex examples, the "new day opening gap" (NDOG) and "consequent encroachment" | NDOG is a gap between 17:00 close and 18:00 open — NQ has a 60-min halt with a measurable gap, but the video uses it only as a PD array for entries (`[→B]`); no bias rule stated |
| The FVG / order-block / inversion / "box setup" entries inside the manipulation (P7, D9) | lane B `[→B]`; timing of the manipulation inside London 02:00-05:00 is lane C `[→C]` |
| Detected consolidations (the LTF "green box") instead of clock ranges | a range detector has ≥ 2 free parameters (length, tightness) and the video itself says to use the out-and-back move to find it (P9) — the clock range is the faithful, parameter-free reading |

---

## 5. Executor checklist (per entry)

1. Build the flag CSV from bars only (`research/T46_ttrades_playbook/laneA/<id>/flags_<MARKET>.csv`) with a
   leak test: recompute the state on a prefix of bars at 300 random setups + 100 random bars, 0 mismatches.
2. `scripts/definition_sample.py` → ~20-row sample, user confirms on the dashboard; a "no" on a flagged row is a
   definition bug (fix, new sample).
3. `scripts/power_check.py --trades research/T45_range_used/runs/OFF_<m>.csv --flags <csv>` per market; copy
   the MDE and positive control into PREREG.md; label underpowered cells before scoring.
4. Score G per §0; stage 1 → side-stratified trade-matched null → cousin; engine confirmation of one pre-named
   cell per entry; archive JSONs to `research/results/T46/`.
5. Verdict wording per the skill: `T46.A<n> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6,
   window 2020-01 → 2026-10: <numbers>. MDE: … Not tried: … Next: …`, definition status (guessed from the
   video — no trader answer; touches BACKLOG Q10/Q16 for the session ranges) and the role tested.
