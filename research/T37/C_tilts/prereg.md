# T37.C_tilts — pre-registration (written 2026-10-05, BEFORE any run)

Owner: T37 parallel sweep, lane C_tilts (brainstorm 2026-10-05 ideas 3 and 4 / sweep-order T3 and T4).
Isolation: every file of this test lives in `research/T37/C_tilts/`. No tracked file is edited; no engine
code is written. The only engine runs are the three OFF base runs (sizing does not change the trade
sequence, so every tilt is an EXACT re-score of the OFF trade list).

## 1. Hypotheses (one line each)

- **C3 (idea 3):** Asia LONG setups taken after a sell-off (low SPX dealer gamma read at a live-safe lag,
  OR the setup swept the prior-week low) earn more R/trade than other Asia longs, so sizing them 1.5x
  raises size-normalised Asia R in both halves.
- **C4 (idea 4):** London setups taken WITH the NQ 20-day drift earn more R/trade than those against it,
  so sizing 1.5x with / 0.5x against raises size-normalised London R in both halves.

## 2. Base, window, code

- Base = S6 per-market cells, run once each with all options OFF:
  `config/t31_asia.yaml` (C3 primary), `config/t31_london.yaml` (C4 primary),
  `config/t31_ny_c2.yaml` (NY reference row, S6 rules + 1h C2, as in T36 / T37.B).
- Runner: `scripts/t27_c1.py --keep-session --trades-out` (same_bar_tp defer, NQ costs, bar_window friction).
  Per-trade net R = the `net_rr` column of the trades-out csv.
- Window 2020-01-01 -> 2026-10-01 (RULE 4). IS < 2023-06-01 <= HO (by fill time). Years 2020..2026 (7).
- Fresh reserve: no bar dated 2026-10-02 or later is loaded; no external value dated 2026-10-02 or later
  is used (the DIX/GEX file has a 2026-10-02 row — it is dropped).
- Indicator warm-up: NQ/ES bars from 2019-12-01 are used ONLY to warm up the 20-day features (the
  brainstorm convention); no trade before 2020-01-01 exists or is scored.
- Code: v0.47.0+06ff4b3 (must carry no `-dirty`).
- Expected OFF (identity): Asia 1044t +72.3R (IS +32.8 / HO +39.4); London 1053t +51.4R (IS +25.9 / HO +25.5).

## 3. Definitions (all causal; computed by `scripts/features.py` in this directory)

Session date `sd` of a trade = calendar date of (setup_dt + 6h) (a night starting 18:00 ET belongs to
the next calendar date). Flags are evaluated on the SETUP-candle time (same convention as the engine's
ext-flag gate), never on the fill or exit.

- **GEX percentile (lag 2, live-safe).** SqueezeMetrics `DIX.csv` (`research/brainstorm_2026-10-05/work/regime/ext/`),
  rows dated <= 2026-10-01. `pct_D` = fraction of the previous 251 daily gex values strictly below gex_D
  (window 252, min_periods 120). Night `sd` uses the pct of the latest trading date D with
  D + 1 business day + 1 calendar day <= sd (the brainstorm's lag-2 convention). SqueezeMetrics publishes
  D's value ~05:30 ET on the next business day, so this is the latest value that is public before the
  night's 16:00 ET start: paper_sim can read it at 18:00 ET. **GEX flag = pct < 0.20.**
- **Prior-week-low sweep (PWL).** NQ 1m bars (`NQ_1m_10yr.csv` stitched with `NQ_1m_oos.csv`). Trading
  weeks = bars grouped by the W-FRI period of (dt + 6h). The prior week = the last such week whose end is
  before the trade's night start (sd - 6h, i.e. 18:00 ET of the evening before sd). **PWL flag (longs) =
  low of the setup candle < that prior week's low** (the ict `features.py` definition).
- **ES 20-day return, bottom tercile (cousin of C3).** ES 1m bars (`data/ES_1m_2020_2026-10.csv`).
  Daily RTH close = close of the last bar in 09:30-15:59 of session date d. Daily log return close-to-close,
  each clipped to +-6% (brainstorm convention, roll-jump guard). es_ret20_d = sum of the last 20 returns.
  Bottom tercile = **trailing percentile of es_ret20_d among its previous values (window 252 sessions,
  min_periods 60) < 1/3** — causal, replacing the brainstorm's full-sample qcut. Night sd uses the latest
  d < sd. Before the percentile exists (first ~80 sessions of 2020) the flag is False.
- **NQ 20-day drift r20 (C4).** Daily NQ close = close of the 15:59 bar. r20_D = log(close_D) -
  log(close 20 trading days earlier). A trade with session date sd uses the latest D < sd (the close
  before the night's 18:00 start). With = (long and r20 > 0) or (short and r20 < 0); against = the
  opposite; r20 == 0 or missing -> neutral (size 1.0).
- **BOCPD drift-onset (cousin of C4).** Adams & MacKay (2007) Bayesian online change-point detection on
  the daily NQ 15:59-close log returns (warm-up from 2019-12-01), constant hazard H = 1/20, Normal
  observations with unknown mean and variance (Normal-Inverse-Gamma prior mu0 = 0, kappa0 = 1, alpha0 = 1,
  beta0 = 1e-4, i.e. ~1% daily sd), run length truncated at 400. After the close of day D:
  P(run >= 3) = posterior mass on run lengths >= 3; drift = sum_r P(r) * posterior mean of mu given run r.
  The tilt is active only when P(run >= 3) > 0.7; then with/against = sign(drift) vs side as for r20;
  otherwise neutral (1.0). Trade at sd uses day D = latest trading day < sd.

## 4. Cells (ONE value per primary; sizes fixed now)

| cell | role | market tilted | rule |
|---|---|---|---|
| **C3P** | primary | Asia longs | size 1.5 if (GEX flag OR PWL flag) else 1.0; Asia shorts 1.0 |
| **C3C** | cousin  | Asia longs | size 1.5 if (ES-20d bottom tercile OR PWL flag) else 1.0; shorts 1.0 |
| C3G | report row | Asia longs | GEX flag only |
| C3W | report row | Asia longs | PWL flag only |
| C3E | report row | Asia longs | ES-20d bottom tercile only |
| C3P_lon / C3P_ny | report rows | London / NY longs | the C3P rule on that market's longs |
| C3P_R1 | report row (2x2 with idea 2) | Asia | C3P plus Asia shorts with VIX9D/VIX >= 1.00 at size 0 (label vix9d_vix_ge_1.00 of research/T37/flags/vix_flags.csv, matched on setup time) |
| **C4P** | primary | London, both sides | size 1.5 with r20, 0.5 against, 1.0 neutral |
| **C4C** | cousin  | London, both sides | size 1.5 with BOCPD drift, 0.5 against, 1.0 inactive/neutral |
| C4P_asia / C4P_ny | report rows | Asia / NY | the C4P rule on that market |

Markets not tilted by a cell keep size 1.0 and are reported unchanged (three rows always).

## 5. What is measured

For each cell and each market row: n, WR (base outcome, unchanged by sizing), net R base / raw-ON /
**normalised-ON**, IS and HO, per year 2020..2026, max drawdown per half, gains by period
(IS | 2023-H2 | 2024 | 2025 | 2026), top-5% concentration of the gain.

- **Raw R** = sum(s * net_rr) at the stated sizes, the other side / other markets fixed at 1.0.
- **Normalised R (decision metric)** = sum(s_norm * net_rr) with s_norm = s / mean(s over the tilted pool,
  full window) — the tilted pool is Asia longs for C3x and all trades of the tilted market for C4x.
  This is the equal-average-risk version: it can only gain by putting size on better-than-pool trades.

## 6. Pass rules

**Stage 1 (per tilted market, normalised R; only the cell's own market is judged):**
1. ON - OFF >= -3R in IS and in HO, and > 0 in at least one;
2. >= 4/7 years with ON - OFF >= 0;
3. gross R/trade of ON (s_norm * rr) > 0.
New York rows are report rows only (NY has no accepted rule).

**Stage 2 (only for stage-1 passes):**
- Weekly-block size shuffle, 3,000 draws, seed 0: within each half, the pool's calendar weeks (week of sd)
  are permuted and trade j of week w takes the size of trade (j mod n) of week pi(w); each draw is
  re-normalised to mean 1 over the pool. p = (k+1)/(D+1), k = draws with gain >= observed.
- Circular shift, 3,000 draws, seed 1: within each half the pool's size vector is rolled by a uniform
  random offset in [1, n-1], re-normalised.
- Pooled null gain = IS draw + HO draw of the same index.
- PASS needs, for BOTH nulls: p <= .05 pooled and p <= .10 in each half; AND the cousin's normalised gain
  > 0 in both halves.
- Diagnostics (reported, not pass criteria here): >= 80% of the gain from 2025-26 -> "forward-only";
  top-5% trades > 50% of gain; DD per half vs base.
- A stage-2 pass would still need family-wise adjustment (synthesis), the fresh-reserve sign check and a
  forward shadow log before anything is adopted. Nothing is adopted by this lane.

## 7. Power pre-check (protocol idea 6), from the brainstorm's numbers only

Null SD of a normalised tilt gain ~ sigma_R * sqrt(N * var(s_norm)), sigma_R ~ 1R.
- C3P: Asia longs N ~ 520; flag share q ~ 0.34 (GEX alone at lag 2; PWL adds some) -> var(s_norm) ~ 0.041,
  null SD ~ 4.6R pooled, ~3.7R in HO. Expected gain from the brainstorm lag-2 R/t (flag 0.225 vs rest 0.069;
  HO 0.135 vs 0.090) ~ +7.8R pooled (1.7 SD) and ~ +0.4R in HO (0.1 SD). **Below the 2-SD bar: underpowered,
  expected to fail the holdout.**
- C4P: London N ~ 1053, var(s_norm) ~ 0.25 -> null SD ~ 16R pooled; brainstorm gain +26.1R (1.6 SD).
  **Below 2 SD: underpowered.**
Per the work order both are run anyway; a non-pass is then weak evidence either way and is reported as
"did not pass on this base, underpowered", never as closure.

## 8. Honest prior

C3: IS-led at the live-safe lag; brainstorm expects HO failure. C4: positive in every period in the
brainstorm but adjusted p 0.21; expected to miss stage 2 for power. Prior probability of a full pass:
low for both (< 15%).
