# T47 — Volume Profile knowledge base

Source: the 30-video "Volume Profile" playlist by the Cam Cap channel
(`playlist.txt`; transcripts in `transcripts/NN_<id>.txt`, ~60k words, downloaded 2026-10-26).
Citations are `[V<n> mm:ss]` = video number in the playlist + timestamp in its transcript.

This file has three jobs:
1. **What the method is** — the creator's concepts and rules, in our words, with sources (§1-§7).
2. **How we measure it** — every concept mapped to `src/volume_profile.py`, the interpretation
   choices, and how robust the numbers are on our 1-minute data (§8).
3. **Where it can plug into S6** — the test ideas live in `TEST_IDEAS.md`.

> **Read this before anything else.** The creator is a discretionary scalper (ES/NQ, mostly the
> Asian overnight session, 1-minute chart), sells a course and a paid community, and carries prop-firm
> affiliate codes in nearly every video. Every performance number in the playlist is self-reported
> (§7). No video shows a systematic backtest. Treat the playlist as a source of **definitions and
> hypotheses**, not as evidence.

---

## 1. The idea in one paragraph (auction market theory)

A volume profile is a histogram of traded volume by price over a chosen time window. The creator's
reading of it is auction market theory [V11 02:34-09:08]: price is an auction that keeps returning to
the price where the most trades happen (fair value), because far from it one side stops trading
(buyers won't pay up, sellers won't sell cheap). When something fundamental changes, the place
where trading concentrates moves (**value migrates**), and the old premium can become the new fair
value. So the profile marks three things by data instead of by drawing: where fair value is, where
"expensive" and "cheap" begin, and the price shelves where a lot of business was done before
(likely to slow price down again) [V10 00:00-01:03, V21 02:35-05:06].

The creator calls it essentially a **mean-reversion** method that works best in ranging markets
[V6 01:31-02:01], with the levels also usable for break-and-retest continuation [V4 04:37].

---

## 2. Building blocks (the vocabulary)

| Term | Meaning in the source | Role in trades | Source |
|---|---|---|---|
| **POC** (point of control) | Price with the most volume = **fair value** | Compass for bias; best **target**; poor entry (choppy) | [V4 02:03, V6 07:05, V12 05:07, V23 03:35] |
| **VAH** (value-area high) | Top of the 70 % value area = **premium / expensive** | Sell zone in balance; support once broken | [V5 01:01, V25 02:33] |
| **VAL** (value-area low) | Bottom of the value area = **discount / cheap** | Buy zone in balance; resistance once broken | [V5 01:01, V13 03:33] |
| **HVN** (high-volume node) | A cluster/"shelf" of heavy volume | "True" support/resistance; put the **stop behind** it ("sandbag"); don't trade **into** one | [V5 04:36-05:37, V10 06:38-07:38] |
| **Hard edge** | Where a node's volume drops off sharply | The exact price to fade | [V12 02:33, V17 02:33-03:33] |
| **LVN** / thin area | Little volume | Price travels fast through it ("low-volume melt") | [V23 02:33, V11 10:39] |
| **Shape** | D = balanced (even distribution), P = volume built at the highs, b = at the lows | D → fade the extremes; P/b → value shifting | [V29 01:01-02:32, V12 02:01] |
| **Premium / discount** | Above / below **POC** (not above/below a range midpoint) | Sell premium, buy discount | [V21 01:33-05:06] |
| **Stacked levels** | Two or more value levels from different profiles at about the same price | Confluence → grade and size | [V3 03:05, V13 02:32, V16 07:10] |

**Premium/discount by volume, not by range** [V21]. The creator's main argument against ICT
premium/discount (the upper/lower half of a range) is that the 50 % line has no data behind it. Under
the volume definition, discount starts just below the POC, and deep discount is below VAL. (Our
T26 tested three *range* definitions of premium/discount and found nothing. The volume definition
was never tested; see TEST_IDEAS VP4.)

---

## 3. The profiles and their time windows (all ET)

| Profile | Window | Valid / used | Source |
|---|---|---|---|
| **Previous week** | Sun 18:00 → Fri 16:59 | The whole next week; the "higher timeframe" levels (orange on his charts) | [V10 01:34-03:35, V26 01:03] |
| **Previous day (RTH)** | 09:30 → 15:59 of the most recent cash session | Until the next 16:00 close; used in Asia, London **and** NY | [V10 03:35-05:05, V24 00:31] |
| **Overnight (Globex)** | 18:00 → 09:29 | The NY session's reference (first taps after the open) | [V4 01:01-02:03, V20 00:31-01:32, V22 01:01] |
| **Developing (overnight trader)** | From 18:00, extending live | **The entry/exit profile** for Asia + London | [V10 05:05-07:38, V15 03:04] |
| **Developing, "CVP" variant** | From 16:00 (keeps post-close volume); he adds an 18:00 one when price leaves that volume | Same | [V26 05:10-06:13] |
| **Developing (NY trader)** | From 09:30 | NY entries | [V10 07:38, V20 02:03] |
| Forex daily | 17:00 → 17:00 | Forex only (15-minute chart) | [V6 05:05-06:35] |

**TradingView settings** [V15 01:32-03:35, V10 01:03]. He uses the built-in *Fixed Range Volume
Profile*, with rows = 1000, value area = 70 % and VAH/VAL/POC shown. Up and down volume are drawn
in one colour, because he reads total volume, not buyers versus sellers. Profiles are drawn on the
1-minute chart for precision, with "extend right" turned on for the developing profile.

**Let volume build first.** He waits at least 30 minutes after a session opens before trading its
developing profile. In Asia he starts after 19:00, and in New York after 10:00
[V19 02:02, V20 02:33]. He treats the Tokyo open at 20:00 ET as the catalyst that often starts the
Asian move [V19 05:40, V8 03:08].

---

## 4. Reading context (deciding the side)

He forms a bias before looking for an entry. All of it is "where is price relative to value, and how
did it react there":

- **The prior POC is the compass.** If price opens or holds above the previous day's (or week's) POC and buyers
  defend it → look for longs; if it fails below → shorts [V13 01:00-02:02, V17 01:31, V25 02:03,
  V26 03:06-04:40].
- **Reaction at the edges.** If price trades through the prior VAH with little resistance, that VAH becomes support;
  if price sinks below VAL "with no sign of buyers", it continues [V24 01:33-02:03, V26 07:44-08:45].
- **Failed auction above value.** Price pokes above a big level (the weekly POC), is rejected quickly with no
  defence, and falls back below it. He leans short and won't buy the stacked support beneath
  [V3 05:39-08:10].
- **Developing value migration.** The developing POC/VA moving down (or up) confirms the bias; "yesterday's fair
  value is today's discount" (a prior POC sitting at the developing VAL) means value has moved up
  → buy there [V12 01:31-02:01, V13 02:32, V20 03:04-03:35, V24 03:04-04:36].
- **Acceptance.** A strong move outside prior value that builds volume there is accepted; don't fade
  it [V19 02:32-03:34].
- **Broken level → retest from the other side**: support becomes resistance and vice versa, for value
  levels and nodes alike [V4 04:37, V13 03:33, V26 09:15, V27 03:34].

---

## 5. Setup catalogue

Every setup combines the same few levels. **Grading** [V14 05:08-06:11, V13 07:07, V20 05:06]:
**C** = 1 confluence (25 % size; "you'll lose more of these"), **B** = 2 (50 %), **A** = 3+ (100 %).
In some videos a single-level trade is acceptable as a small scalp [V8 08:34, V22 02:03].

| # | Setup | Entry | Stop | Target | Source |
|---|---|---|---|---|---|
| A | **Stacked-level fade (A-rank)** | Limit at the first tap of ≥3 overlapping levels (e.g. PD VAL + ON VAH + dev POC shelf) | Behind the stacked levels / the HVN | Opposing value level (e.g. ON POC); 1:1 base | [V3 02:34-04:39, V14 08:14-10:16] |
| B | **First tap of a prior value level** | First touch this session of a prior VAH/VAL (extremes are cleaner than POC) | Fixed "comfortable" stop, or behind the level | 1:1, or rotation to POC | [V4 02:33-04:06, V5 07:08] |
| C | **Break and retest** | A value level breaks; enter its first retest from the other side | Behind the level / node | Next value level or 1:1 | [V4 04:37-06:11, V13 02:32-04:34, V17 01:31-04:03, V26 09:15] |
| D | **Value-area rotation** | Fade VAH (or VAL) of a prior profile | 1:1 | POC (half rotation) or opposite edge (full) | [V6 07:05-09:07, V4 03:03] |
| E | **Balance fade of the developing profile** | D-shaped dev profile: sell dev VAH / buy dev VAL, especially in thin Asian ranges (bigger size, small stop) | Just outside the range (≈1:1) | Opposite edge | [V19 02:32-05:40, V29 01:01-03:02, V8 08:34] |
| F | **POC range fade** | Don't enter at a POC. Fade the dev VAH (or VAL) that forms around it, repeatedly, 1:1, until the first loss | 1:1 | The POC | [V23 03:35-06:36] |
| G | **Node to node** | After a node breaks, enter at its broken edge | Behind that node | The next opposing node's edge | [V29 07:09-08:12, V8 06:12] |
| H | **Value-migration retest** | After a break above prior VAHs, wait until the dev VAH (or dev VAL) shifts up to overlap them, then buy the pullback into the overlap | A few points past the levels / at fair value | Swing high or dev VAH / prior-week VAH | [V22 03:04-06:09, V24 03:04-05:37, V25 03:34-06:07] |
| I | **NY open, overnight profile** | After 10:00: overnight POC that has become the NY dev VAH → short | Behind the HVN (≈5 pt ES) | NY dev VAL | [V20 02:33-05:06] |
| J | **VWAP-band discount** (added later, secondary) | Below the lower VWAP band + profile discount → long | — | VWAP (dynamic fair value) | [V1 05:34-08:39] |

---

## 6. Trade management (his rules)

- **No confirmation.** Enter at the level on the first tap with a limit order. Waiting for a reaction "pays" for
  certainty with worse price and R:R [V14 01:30-05:08, V4 03:35, V26 08:14].
- **Stops**: behind an HVN or behind the stacked levels. Where there is no node, a fixed comfortable
  distance [V5 05:07-06:08, V5 08:11, V13 04:03]. Example sizes: ES 5 pt [V17 00:30, V20 04:36], NQ
  12 pt [V12 04:36], 30-60 ticks [V8 02:35, V8 08:34].
- **Targets**: 1:1 is the default "base hit" [V5 06:08, V30 02:32]. The first target is the developing POC
  ("never fight through point of control") or the opposing value level [V12 05:07, V3 04:08]. Bigger
  targets only on A-rank trades [V3 04:08]. **Skip** a fade whose distance to POC is too small to pay
  (≈6 pt on NQ in Asia) [V11 11:09].
- **Runners**: on A-rank trades, half off at 1:1, stop to breakeven, runner to the next value level or
  VWAP [V1 06:34-08:39, V12 05:37, V18 06:05].
- **Scaling**: build the position inside the zone; add to winners at the next level, never to losers
  [V13 04:03, V18 10:41-11:42, V28 01:33].
- **Exit early** when the reason dies (price reclaims the developing POC against the trade) [V13 05:36].
- **Risk**: about 10 % of the prop drawdown per day [V9 06:37, V18 05:05]. Stop after one win or after
  two losses [V26 11:16], and lock the account at the daily loss or after a good win [V30 04:38].

**When he skips a fade:**
- An HVN is building just under the level being faded (support under a short). Expect a breakout
  instead [V17 04:33-07:07].
- The trade would run into a node [V10 06:38-07:38].
- Price has re-accepted above the developing POC [V17 06:37].
- The trend move outside value carried strong volume [V19 02:32].
- The trade would enter right at a POC [V6 07:05, V23 03:35].

---

## 7. Claimed performance and how to read it

| Claim | Where |
|---|---|
| ~70 % win rate over 2 years, ~1:1 R:R | [V7 06:04, V9 09:10] |
| 65-70 % normal; 84 % in one week with **average win/loss 0.6** (scale out of winners, full stop on losers) | [V28 02:34-04:36] |
| 70 % WR, profit factor 2.37, 1:1, average hold 18 min (longer in Asia) on one month of a 50k account | [V30 02:01-03:36] |
| "Setups every session, within 10 minutes" | [V5 00:00, V16 08:41, V17 07:37] |

Caveats, in order of weight:
1. **Self-reported, short windows, discretionary.** Single weeks and months are shown, plus an
   unaudited "2 years". He applies discretion to every entry, and the size, the scaling and which
   trade to take all depend on his read.
2. **Incentives.** Course sales, a paid community and prop-firm affiliate codes appear in almost
   every video.
3. **The stated win rate depends on the exits.** He takes partials early and lets losers run to the
   full stop. A 70 % win rate with an average win/loss of 0.6 has the same expectancy as about 45 %
   at 1:1. Only net R per trade is comparable.
4. **Small stops** (5 pt ES, 5-12 pt NQ). Our method rule says same-bar target credit on 1-minute bars
   is unreliable below a ~10-15 pt R and manufactures fake edge there
   (memory: same-bar-credit-is-a-function-of-R). His standalone scalps cannot be judged on our bars
   without tick data; overlays on S6 (R ≥ 12 pt) can.
5. He also uses tools we can't measure: Bookmap passive-bid absorption and cumulative delta
   [V12 03:04-04:36], time and sales and the DOM [V26 08:45, V30 00:00]. He says these are extras,
   not entry rules [V9 08:09, V12 06:08].

---

## 8. Measuring it — `src/volume_profile.py`

```python
from src import volume_profile as vp
bars = vp.load_bars(["data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv"])
lv = vp.Levels(bars)                       # detects contract rolls, caches completed profiles
L = lv.at(ts)                              # every level known at bar ts's close (causal)
L["prev_rth"].vah, L["dev"].poc, L["prev_week"].val, L["dev"].shape(), L["dev"].hvns()
L["vwap"]["vwap"], L["vwap"]["dn1"]        # session VWAP from 18:00 and its 1/2-sd bands
vp.confluence(L, price, tol=2.0)           # names of value levels within 2 pt -> A/B/C grade
```

| Concept | Function | Interpretation choice (alternatives not taken) |
|---|---|---|
| Profile | `histogram` / `build_profile` | Each 1m bar's volume is spread **evenly over its low-high ticks** (alt: all at close, all at hlc3; tick data would be exact). Rows = 1 tick (alt: `row_pts`). |
| POC | `value_area` | Max-volume row; ties go to the one nearest the middle of the range (TradingView's tie rule is unknown). |
| VAH / VAL | `value_area` | 70 % area, grown **one row at a time** toward the larger neighbour, both sides on ties (alt: CBOT two-row rule, `va_method="cbot"`). |
| HVN + hard edges | `Profile.hvns` | Peaks of the Gaussian-smoothed profile (σ = 2 pt) with prominence ≥ 15 % of the POC; the edge is where volume drops below 50 % of the node's peak. All three are **our** parameters; he reads nodes by eye. |
| LVN | `Profile.lvns` | Troughs with the same prominence. |
| Shape D / P / b | `Profile.shape` | POC in the middle 30 % of the range = D; above = P; below = b. Ours; he judges by eye. |
| Windows | `window(kind, ts)` | §3 table; `dev` is from 18:00, `dev4` from 16:00, `dev_rth` from 09:30. The 17:00-18:00 halt belongs to the next Globex day. Holidays: a cash session needs ≥ 60 bars. |
| VWAP bands | `vwap_bands` | Typical price (hlc3), volume-weighted standard deviation, anchored at 18:00. |
| Confluence / grade | `confluence` | Count of prior-week / prior-RTH / prior-overnight / developing VAH-POC-VAL within `tol` points (the tolerance is ours). |
| Rolls | `detect_rolls`, `roll_offsets` | See below. |

**Measured on 2020-01 → 2026-10-01** (`sample_levels.py` → `sample_levels.txt`, no outcomes read):
- **The stitched NQ series is not back-adjusted.** The vendor rolls in the evening (19:00/20:00) of
  roll week, with jumps of 81-318 pts since late 2022 (17 detected). Before mid-2022 the carry was
  near zero and the jumps are too small to see, which also makes them harmless. A weekly profile that
  spans a roll would mix two contracts. `Levels` shifts older bars into the contract trading at `ts`.
  The 2020-03-16 09:30 COVID halt reopen is excluded by only looking outside the cash session.
- **Allocation sensitivity** (uniform vs close-only / hlc3, 1-pt rows): developing VAH/VAL median
  2 pt (90th pct 25 pt); developing POC median 3 pt (90th 51). Prior-RTH VAH/VAL median 6 pt (90th
  ≈ 55-60); prior-RTH **POC median 13-14 pt, 90th ≈ 120-130 pt**. The POC is the fragile level: on a
  two-humped day it flips between nodes of almost equal volume. **Any rule keyed to an exact POC
  price needs an approximation cousin (hlc3 allocation) or should use the POC's node instead.**
  The close-only allocation is a crude worst case, and the truth is probably nearer to uniform. Only
  tick data would settle it.
- **VA method** (TradingView vs CBOT growth): median 0.25 pt, 90th pct 0.5 pt, so it doesn't matter.
- Speed: every prior-RTH plus developing profile for ~1,750 days takes ~3 s, so per-trade features
  are cheap.

**What we cannot measure** (no tick or order-book data on disk; buying is deferred by the user,
2026-10-05): absorption, cumulative delta / aggressor imbalance, footprint, DOM. These are BLOCKED
(BACKLOG X02).
