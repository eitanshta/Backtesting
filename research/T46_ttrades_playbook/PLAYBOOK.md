# T46 — TTrades playbook (top-10 videos → testable entries)

Written 2026-10-26. Source: the 10 most-viewed videos on youtube.com/@TTrades_edu (auto-caption transcripts in
`transcripts/`), split across three Fable research leads. Design only — nothing here has been run.
Full definitions, quotes, cousins, pass rules and traps live in the lane files; this file is the merged index and
run order.

| lane | videos | file |
|---|---|---|
| A — bias / liquidity | 01 Daily Bias (1.68M), 08 Power of 3 / AMD, 03 Buyside & Sellside Liquidity | `lane_A_bias_liquidity.md` |
| B — entry models | 02 A+ Entry Checklist (1.18M), 07 CISD / OB formation, 05 + 10 Order Blocks | `lane_B_entry_models.md` |
| C — timing / gaps | 04 Silver Bullet + presenter's backtest (896K), 06 Killzones, 09 Fair Value Gaps | `lane_C_timing_fvg.md` |

Base for every entry: S6 per-market cells (`config/t31_{asia,london,ny_c2}.yaml`), 2020-01-01 → 2026-10-01,
IS < 2023-06-01 ≤ HO, `same_bar_tp: defer`, 12-pt floor ON, three market rows (RULE 3/4), reserve ≥ 2026-10-02
untouched. Judged per `.claude/skills/optimize-research/SKILL.md`: definition sample → power statement → stage 1 →
stage 2 (trade-matched phantom null for filters; mechanism split + R-floor-14 bound + thinning null for line/entry
changes, lane B §3) → reserve. A pass is a forward-test candidate, never an adoption.

## 1. All entries

| ID | idea (plain language) | type | novelty | prior |
|---|---|---|---|---|
| **A1** | Daily bias from the previous day's close (close beyond 2-day-ago H/L = continuation; sweep-and-close-back = reversal) → phantom counter-bias trades next day | phantom flag | NEW as a rule | low-mod London, likely reversed Asia |
| **A2** | Which of PDH / PDL has been taken today, rejected vs accepted → phantom against the draw | phantom flag | variant of T31.K2 / T32-33.A3 | low |
| **A3** | Power of 3 / AMD: clock accumulation range per market; phantom both sides inside it, phantom against the distribution after the out-and-back | phantom flag | NEW | highest in lane A (agrees with P29) |
| **A4** | Sell above / buy below the day's open (London re-open of T27.D3; Asia anchored at 18:00) | phantom flag | re-open | sign screen (~50 % flagged) |
| **A5** | Weekly bias from previous week H/L with daily-close confirmation | phantom flag | variant of T37.C3W | sign screen |
| **A6** | Bias-conditioned target at the PD level instead of 1R | engine, exit | conditional on A1/A2 | lowest |
| **B1** | Line = OPEN of the first candle of the up-close run (the order block), trigger + retest there; cousin = CISD lowest low (answers Q12) | engine, line | NEW variant (open never run) | ~15 % |
| **B2** | A one-tick sweep is not a raid: phantom when setup sweep depth < 2 ticks (cousin < 1 pt) | phantom flag | NEW | ~10 % |
| **B3** | Entry at the OB mean threshold + cancel on a close beyond it | engine, entry | conditional on B1 | 5-10 % |
| **B4** | OB quality: phantom when the up-close run has no candle with body ≥ 50 % of range (or no run) | phantom flag | variant (body gate moved to the OB) | ~10 % |
| **B5** | The whole A+ checklist as one model (raid ≥ 2 ticks → MSS → OTE → OB-open entry → stop beyond raid, 1R) | engine, model | NEW package | ~5 %, conditional |
| **C1** | Silver Bullet: NY fills only 10:00-11:00 ET; stage 0 = free slice of the NY-C2 trade list; PM 14-15 cell; London 03-04 report row | slice → engine | NEW variant | ~10 % |
| **C1w** | Whole Silver Bullet (far-side-of-09:00-candle target, raid-extreme stop, BE at 3R) | engine, model | conditional on C1 stage 0 | ~5 % |
| **C2** | Inverted FVG (a broken gap flips role) as an extra gating zone | engine, setup | NEW | ~15 % |
| **C3** | Phantom when an earlier candle already closed beyond the gating gap's CE (the video's invalidation rule) | phantom flag | NEW variant | ~10 %, reverse sign plausible |
| **C4** | London: setup must be the hour's FIRST sweep of the previous hour's extreme (C2-strict) | phantom flag | variant of C2 | P29-family |
| **C5** | Volume-imbalance zone (≥ 2 pt) as a second gating zone | engine, setup | NEW, after C2 | low |
| **C6** | `flatten: day` on S6 at 1R (window gates entries only) | engine, exit | never run on S6 2020-26 | low |

## 2. Run order (merged across lanes)

**Wave 1 — flag-file screens, no engine code** (one shared bar scan → `ext_flags` CSVs → phantom identity
G = −Σ net R of flagged trades on the T45 base lists `research/T45_range_used/runs/OFF_*.csv`; one engine
confirmation per entry):

1. **B2** sweep depth — cheapest, exact quoted rule, feeds B5's raid definition.
2. **C3** CE-invalidated gap — most on-mechanism (S6's one real selector is the gap).
3. **A3** AMD session state — highest-prior lane-A idea.
4. **A1 + A2** daily bias / PD draw — same scan.
5. **C1 stage 0** Silver Bullet slice — minutes; decides whether C1/C1w get built.
6. **B4** OB body quality — shares B2's features file.
7. **A5, A4** — sign-screen rows (underpowered as rules; reported, not judged hard).

**Wave 2 — engine builds (MINOR version each, default OFF, wired in backtest + paper per RULE 2):**
8. **B1** `line_mode: ob_open | cisd_low`.
9. **C2** inverted-FVG zone (share the zone list with any future breaker block — same object).
10. **C4** (screen, but run after A3 so the P29 family is pre-registered once).

**Wave 3 — conditional only:** B3 (if B1 passes stage 1), B5 (if B1 or B2 shows a stage-1 pass), C1 engine /
C1-PM (if stage 0 is not negative in both halves), C1w (if stage 0 is positive), A6 (if A1/A2 pass stage 1),
C6, C5 (after C2 verdict).

## 3. Cross-lane coordination (do these once, not three times)

- **P29 London "big-move" family:** A3 (distribution after manipulation), C4's reverse sign, T44, T45 all land on
  the same London trades. Pre-register one P29 re-test that names all of them; count it once in the family.
- **Zone objects:** C2 inverted FVG and lane B's breaker block are the same "failed zone flips" idea — one tracker.
- **Packages (pre-register only after components pass):** B1 × setup inside an unbroken 1h FVG (B ← C);
  C1w with lane B's winning entry leg; A3 × A1 agreement ("there has to be some sort of narrative").

## 4. Multiple testing

~38 primary verdict cells (A 15, B 15 with B3/B5 conditional, C 8) → expect ~2 false stage-1 passes by chance.
Defences: stage 2 null + cousin per entry, Bonferroni within each entry, lane family correction reported beside
per-cell p, anti-churn (a cousin that beats base gets one re-test as a primary, then the family is done).

## 5. Blocked (needs tick / order-flow data — no purchases, user 2026-10-05)

Presenter-style Silver Bullet / OB / MT entries with R < 12 pt (same-bar credit); fill-or-miss at OB/MT; order
flow at the raid; stop-hunt evidence. Not proposed (already tested or undefined): SD projections, 2R / partials /
BE, "aggressive displacement" thresholds, fractal / equal-high pools, 20d trend tie-breaker, premium/discount alone,
stop on the manipulation high (T31.K4).

## 6. Trader questions raised

Q12 (CISD level: lowest low vs first open — B1 answers numerically), Q20 (does the sweep candle itself count as
the CISD?), Q21 (does a doji break the up-close run?), Q22 (how far past a level is a real sweep — 2 ticks, 1 pt,
a close?), Q23 (OB series: first candle's open vs lowest body; when to switch to the mean threshold?).
