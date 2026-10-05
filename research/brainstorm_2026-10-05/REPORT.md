# S6 losing-months brainstorm — Director's closing report (2026-10-05)

**Strategy:** S6 (`config/trader_ict_asia_london.yaml`), NQ overnight sweep-reversion, 1R target.
**Yardstick:** 2020-01-01 → 2026-10-01, 1m bars, pessimistic fills, net of costs. 2,097 trades, **+123.7R**.
**Participants:** regime (external data & macro), ict (price action & order flow), quant (adaptation, sizing, validation). Director moderated and contributed no ideas.
**Status:** ideation only. Nothing adopted; `src/`, `config/`, `scripts/`, `docs/` untouched; no bar from 2026-10-02 onward was loaded. All numbers are post-hoc re-scores on the S6 trade list unless marked "in-engine". Scripts: `research/brainstorm_2026-10-05/work/<role>/`.

**How to read the numbers:** "R" is one unit of risk (entry-to-stop distance). With a 1R target a win is ~+1R and a loss ~-1R, so the result is almost entirely win rate. "IS" = in-sample half (before 2023-06-01), "HO" = holdout (after). A "null" is what happens if you remove or resize the same number of trades at random; "p" is the chance random does as well (p = 0.05 → 1 in 20 random versions beat the idea). "Trade-matched" = the random comparison removes exactly as many trades. "Family-adjusted" = corrected for how many ideas were tried.

---

## 1. What separates winning from losing months

### Agreed facts

| Fact | Numbers | Source |
|---|---|---|
| The split is a win-rate story | 81 months: 46 win / 35 loss. WR 65% vs 39%. Monthly net R vs WR correlation +0.87. | Director |
| Not a timing pathology | Losing months lose evenly by weekday (-0.12 to -0.18 R/trade every session-day) and fill hour (-0.07 to -0.23 every bucket); no bucket keeps its sign across halves. | ict |
| Friction / same-bar credit do not distort the split | Median stop 15.5-16.25 pts in every cell. Friction 0.018 R/trade losing vs 0.015 winning (34R total, 27% of net). S6 gives **no** same-bar TP credit (all 35 same-bar fills are losses). The -110R losing-month sum is not understated. | ict |
| Most of the losing-month loss is ordering chance | Shuffling S6's own trade order (month counts fixed): losing months median **-94.7R** vs real **-110R**. ~86% is what a 54%-WR / 1R process produces by sequence; ~15R is "excess". **Qualifier:** this bound limits only *timing/sequence* rules (pause, drawdown sizing, calendar gating). It does **not** cap a filter that finds lower-expected-R trades using information unrelated to order. | quant |
| Month labels are the wrong resolution | No month-start external feature predicts the month (\|Spearman\| < 0.17). The -0.35 month autocorrelation drops to -0.07 at mid-month alignment, -0.15/-0.20 in 25/40-trade blocks. Everything with a pulse is a **night-level, side-specific, market-specific** label. | regime, quant |
| Shorts carry the loss; the long edge is a dip-buying edge | Shorts +32R / 1,043 trades; longs +92R / 1,054. Asia longs on nights that are neither post-stress (low gamma) nor a prior-week-low sweep: ~+5.5R on 294 trades. | regime, ict |
| Worst months are mostly chop / stop-hunt, not trend-run | 77 losing shorts in the ten worst months: 40% came back to our target after stopping us out; 29% ran 3R against us. P(2R past stop before target) = 0.38 vs 0.50 random. Trend-run shape is real only in >5% up-months, mildly. | ict |
| Serial structure is contrarian but not exploitable | Next same-night short after a loss +0.136R (vs -0.016 after a win); real max DD 14.7R vs shuffled median 25.2R (p 0.004). Every rule built on it is holdout-only (IS gain ≈ 0). | quant, ict |
| "Helps only the holdout" is a 2025-26 effect | Gains by period (IS \| 2023-H2 \| 2024 \| 2025 \| 2026): trailing-30 sizing 5.6 \| -2.9 \| 3.2 \| 10.3 \| 12.8; drawdown sizing 0.1 \| 0.9 \| 1.4 \| 4.3 \| 4.6. 2025-26 holds 1,018 of 2,097 trades. ≥ 80% of gain from 2025-26 → forward-test-only. | quant |
| 2023 is noise, not a hole to gate | 107 trades, -0.042 R/trade, 1.1 SE below the mean. R/trade does not fall at low activity (IS terciles 0.067 / 0.050 / 0.153). Inverse-vol / activity sizing: p 0.41-0.86. | quant |
| Stage-1 screening passes randomness 20-30% of the time | Random thinning passes stage 1 3.5-29%; a random 1.5×/0.5× tilt 28-30%. Last program's 8/37 stage-1 passes is indistinguishable from all-null. A 20% London filter needs ~+21R pooled (+11R/half) to be detectable. | quant |

### Shapes addressable vs noise

**Addressable (identified per-trade subsets with lower expected R):**
- **Asia shorts on nights where VIX9D/VIX ≥ 1.0.** 176 of 524 Asia shorts, **-27.0R**; the other 348 earn +35.7R. WR 39.8% vs 51.7%. Negative in 5 of 7 years. Mechanism: lower odds of a clean reversion in a stress-resolving tape, **not** catching trend-run losers (19 of 22 continuation losers in the worst months are on unflagged nights).
- **Trades whose stop is wider than 2× vol24.** 42% of trades; top stop/vol tercile in London earns ~0 R/trade in both halves. Removing them vs matched random removal: Asia IS +10.7 / HO +7.1, London IS +9.6 / HO +11.8, pooled +39.3R (p 0.039), 6 of 7 years. Found in Round 2; not yet family-adjusted.
- **Asia long under-allocation in post-stress states.** Low-gamma Asia longs +0.30 R/trade partial net of ES trend and vol — but IS-led and gone at the lag the live bot can read (Conflict 3).

**Noise (do not chase):** single months (2020-03 is 16% of total profit), calendar-month cells (n = 7), day of week, fill hour, 2023 as a year, the thin spread of -0.1 to -3R months.

**Unexplained:** the calm-grind up-months (2020-08, 2025-07, 2026-05). No external daily series flags them; their continuation losers are on unflagged nights; no 1m-OHLCV feature separates grab from breakout. Only remaining candidate: true aggressor order flow (tick data).

### Still disputed

1. **Does R1 survive multiple testing?** Regime: Romano-Wolf p 0.028 pooled in the 11-idea family but **0.46** in the ~400-cell screen it came from; IS p 0.45-1.0. Quant: pooled adjusted 0.067, IS adjusted 0.66, 5 of 7 years, +18.7R without 2025. Agreed: pooled passes the session bar, IS does not survive adjustment, and it does not survive its own search. Ruling in Conflict 1.
2. **Why do low-gamma nights help Asia longs?** Baltussen et al. predict negative gamma = trend (should hurt both sides). Regime: no extra overnight drift on low-GEX nights. Ict: ES-20d-down carries the *opposite* sign once GEX is in. Mechanism unresolved; recorded.
3. **Is the holdout-only shape a market-structure break?** Regime: 0DTE share 17% (2020) → ~50% (2024). Quant: the shape tracks 2025-26 trade count/price level, not the 2023-24 plateau. Ruling: quant's period split is the evidence; regime's era diagnostic kept as a report row only.
4. **Macro release mornings inside London.** Regime: fills 07:00-09:30 on CPI/NFP days -0.083 vs +0.099 R/trade (p 0.07, losses in 2024-26, side flips). Ict: 08:30-09:30 bucket positive in both halves. Ruling: too weak alone; pooled into idea 8.

---

## 2. Ranked idea list

Two lists: **loss-shrinking** (fewer/smaller losing trades; must beat a trade-matched null) and **winner-amplifying** (adds R; makes winning *and* losing months bigger). Ranked on mechanism plausibility, data cost, in-engine testability, distinctness from failed families.

### A. Run next — cheap, data on disk

**1. Stop-width cap: skip trades whose stop > 2× vol24 (`max_r_vol_mult = 2.0`)** — loss-shrinking — quant (Q7)
- **Why:** a swing stop wide relative to recent 1m volatility means the setup swept far outside normal noise; those trades have ~0 edge in both halves. Raises R/trade — the route not capped by the ~15R ordering bound.
- **Evidence:** vs matched removal Asia IS +10.7 / HO +7.1, London IS +9.6 / HO +11.8, pooled +39.3R p 0.039, 6/7 years. London R/trade by stop/vol tercile IS 0.058 / 0.122 / -0.009, HO 0.078 / 0.055 / -0.005. **Caveats:** removes 42% of trades; non-monotone in the cap (1.5× +10.0, 2.0× +39.3, 2.5× +22.2, 3.0× +8.5); 2.0 inherited from S1, untuned on S6; found in Round 2, not family-adjusted; removed at S2 together with the absolute gate and never tested alone on S6.
- **New data:** none. Option exists and is wired in both drivers (config-only).
- **Test:** in-engine S6, `max_r_vol_mult = 2.0`; cousins 1.75, 2.5. Asia/London/NY; IS vs HO. Nulls: installed-ratio `skip_prob` + trade-matched. Pass: both markets non-negative both halves, 5/7 years, adjusted p ≤ 0.10, substitution must not erase the gain. Kill if cousins disagree in sign in either half. Report friction share of removed trades.
- **Overfit risk:** medium. **Effort:** small.

**2. Asia short veto on front-end VIX inversion (VIX9D/VIX ≥ 1.00 at the prior 16:15 ET close)** — loss-shrinking — regime (R1/F1), supported by quant and ict
- **Why:** 9-day implied vol ≥ 30-day means near-term fear is priced and the tape tends to resolve upward over days; a sweep of a high in quiet Asia hours does not revert cleanly. Asia longs on the same nights earn +0.22 R/trade; London shows the reverse sign → Asia shorts only.
- **Evidence (ours):** 176 flagged Asia shorts -27.0R vs 348 unflagged +35.7R; WR 39.8% vs 51.7%; joint-regression partial -0.270 IS / -0.275 HO net of GEX, prior-week-high, ES-20d, vol24; by year 2020 +2.0, 2021 -3.2, 2022 -3.3, 2023 -5.7, 2024 +1.2, 2025 -10.5, 2026 -7.3. Vs trade-matched removal: pooled +29.9R (adjusted p 0.067 / 0.028), IS +9.7R (90% CI [+1.5, +17.4]), HO +20.2R; +18.7R without 2025. Beats both mandatory short cousins (raw 67.0 / 83.7 vs base 58.7 / 64.9; "all shorts 0.5×" 48.8 / 58.9; "no Asia shorts" 54.0 / 61.0). Holds within VIX terciles. **Against:** 400-cell max-t p 0.46; IS does not survive adjustment.
- **Evidence (web):** Johnson JFQA 2017 https://www.travislakejohnson.com/pdfs/Johnson%20VIXTS%202017%20(JFQA).pdf ; Macrosynergy https://macrosynergy.com/research/vix-term-structure-as-a-trading-signal/ ; CXO https://www.cxoadvisory.com/volatility-effects/vix-term-structure-slope-and-variance-asset-future-returns/
- **New data:** free, on disk (CBOE VIX9D https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX9D_History.csv , FRED VIXCLS); 16:15 ET close → live-safe. **Build:** generic external-flag engine option (date → flag, side, window), both drivers (RULE 2), default OFF.
- **Test:** (1) in-engine 2020-26, three rows, substitution: mechanics check, must reproduce ≥ +15R Asia with London unchanged; cousins fixed now: 0.95, and VIX/VIX3M ≥ 0.95. (2) Confirmation on unseen data: (a) one confirm-only look at 2016-19 Asia shorts (needs a user exception to RULE 4, stop-in-points caveat), or (b) fresh reserve from 2026-10-02, verdict = sign of summed R after ≥ 40 flagged Asia shorts (~27/yr) vs trade-matched null. (3) 2×2 with idea 3. Kill if in-engine Asia gain < +10R, IS < +5R after substitution, or 2016-19 flagged shorts not negative.
- **Overfit risk:** medium. **Effort:** medium.

**3. Post-selloff Asia long tilt, one composite (free GEX at live-safe 2-day lag; ES-20d bottom tercile as $0 cousin; prior-week-low sweep as ict cousin)** — winner-amplifying by side allocation — regime (R2-B) + ict (P2 long side), merged
- **Why:** the Asia long edge lives in post-stress tape where sweeps of lows revert hard; lean Asia size toward longs there.
- **Evidence (ours):** joint regression, weekly-block bootstrap: low-GEX partial +0.302 pooled (t 2.24), **IS +0.664 (t 3.66), HO +0.159 (t 0.91)**; prior-week-low partial +0.09 (SE 0.11). GEX survives ES-20d (ES-down tercile +0.181 vs +0.030). Adjusted p 0.011 pooled, 0.0195 IS. **But** at the live-safe 2-day lag: IS +0.326 vs +0.012, HO +0.135 vs +0.090 — HO edge gone; by period -1.0 / -0.6 / +1.7 (2023-H2 / 2024 / 2025) then +14.2 in 2026. No extra overnight drift on low-GEX nights.
- **Evidence (web):** Baltussen et al. JFE 2021 https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3760365 (predicts the opposite sign); SqueezeMetrics guide https://squeezemetrics.com/monitor/static/guide.pdf ; Cboe 0DTE https://www.cboe.com/insights/posts/spx-0-dte-options-jumped-to-record-56-share-in-feb/
- **New data:** free SqueezeMetrics DIX/GEX (on disk; publishes ~05:30 ET next day → 2-day lag only). Paid (SpotGamma $299/mo, SqueezeMetrics $720/mo) **dropped**.
- **Test:** exact sizing re-score: Asia longs 1.5× when GEX pct (lag 2) < 0.20 OR setup swept the prior-week low; mean size normalised, **raw R also reported**. Cousin ES-20d bottom tercile. Three rows. Null: weekly-block flag shuffle, 3,000 draws. Pass: adjusted p ≤ 0.10 in **both** halves, 5/7 years, beats ES-20d cousin, same sign in 2/3 vol24 terciles. Kill if HO < +3R (expected) or ≤ 0 over 2023-06 → 2025.
- **Overfit risk:** high. **Effort:** small.

**4. London size tilt with the 20-day drift (1.5× with / 0.5× against)** — winner-amplifying via weights — quant (Q4 revised)
- **Why:** London setups with the multi-week drift carry more edge; Asia shows the opposite sign → London only. Positive in every period, so not a 2025-26 artefact.
- **Evidence:** London R/trade with vs against: IS 0.085 vs 0.020, HO 0.184 vs -0.061. By period +6.1 \| +3.3 \| +6.4 \| +9.8 \| +0.5. Pooled +26.1R, single p 0.047, **adjusted p 0.21** (underpowered, not refuted). Web: Moskowitz, Ooi & Pedersen https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf
- **Resembles:** the 20-day SMA side filters (likely-noise). Differences: sizes rather than filters, London only, registered against the holdout-only family.
- **Test:** exact re-score; cousin BOCPD drift-onset posterior (hazard 1/20, P(run ≥ 3) > 0.7). London primary. Nulls: size shuffle (3,000) + circular shift. Pass: Q1 protocol. Expected: fails at current power → forward shadow log. Kill if IS p > 0.2.
- **Overfit risk:** medium. **Effort:** small.

**5. Fixed fractional Asia runner: 2/3 out at 1R, 1/3 held to stop / 09:30 / 8h, no breakeven (`tp_fraction`)** — winner-amplifying — quant (Q3), absorbing regime R6
- **Why:** the Asia no-target hold is a held lead (double profit, 4× drawdown). No switching signal predicts when holding wins (\|corr\| ≤ 0.02 with own history; vol/efficiency switches fail random allocation; VXN/VIX p 0.49 IS). Minimum-regret answer is a fixed mix. **Honest framing:** bigger winning and losing months; turns some flat years positive; does not shrink losing months.
- **Evidence:** Asia re-score — 1R: IS 32.8 / HO 39.4, DD 22.7, worst month -6. Full hold: 84.0 / 141.3, DD 61.6, worst -35.2. **1/3 runner: 49.7 / 73.1, DD 25.8, worst -14.3.** London hold worse IS → Asia only. C2/C5 failed because breakeven turns winners into scratches; here the runner keeps the swing stop (ict: breakeven stops sit where the measured stop runs land). Web: Nystrup et al. https://backend.orbit.dtu.dk/ws/files/139272081/Dynamic_Portfolio_Optimization_Across_Hidden_Market_Regimes_ACCEPTED.pdf
- **Build:** `tp_fraction` option, default OFF, wired in `backtest_sim`, `backtest_hybrid`, `paper_sim`. Live: MNQ or ≥ 2 lots; beware the IBKR paper split-stop artefact.
- **Test:** in-engine 0.67 (cousin 0.5), Asia primary, both intrabar bounds, P2-X concentration check. Pass: IS and HO each ≥ S6 Asia +3R; DD ≤ 1.25×; no year > 40% of gain; bootstrap over nights p ≤ 0.05. R6 cousin (hold only on low-VXN/VIX long nights) must beat this in both halves. Kill if 2026 run-up > half the gain.
- **Overfit risk:** medium. **Effort:** medium.

**6. Protocol upgrade (do before any test): power-first, family-wise, live-safe, join-checked** — method — quant (Q1) + regime (F4) + ict
- **Why:** this session showed the failure modes: R1's adjusted p went 0.03 → 0.46 when the full screen was counted; R2's HO edge was a publication-lag lookahead; the director's verification pasted ict's labels onto regime's table by row position (24% misaligned; verdicts survived by luck).
- **Checklist for the `optimize-research` pre-registration:** (1) power pre-check — null SD ≈ 0.98·√(q(1-q)N) for a filter removing fraction q of N; do not run below 2 SD; (2) stage-1 pass = beating ≥ 90% of 200 random-thinning / size-shuffle draws; (3) Romano-Wolf (stationary bootstrap, block ~20 trades) over **every cell any role screened**, pooled and IS-alone; pass needs pooled adjusted ≤ 0.10 and IS single ≤ 0.10; (4) gains by period IS \| 2023-H2 \| 2024 \| 2025 \| 2026; ≥ 80% from 2025-26 → forward-only; (5) mandatory short cousins "all shorts 0.5×" and "no Asia shorts" in **raw R at fixed long size** (renormalised sizing fakes +8-10R in Asia); (6) record each external series' publication time and the lag `paper_sim` reads at 18:00 ET; backtest only at that lag; (7) cross-lane merges join on (fill, side) with asserts on length and net-R; (8) a 2020-26 pass is confirmed only on unseen data (forward reserve, pre-2020 by exception, another instrument); (9) Deflated Sharpe with N = all cells ever run on S6.
- **Sources:** Romano & Wolf 2005 https://www.econ.uzh.ch/dam/jcr:ffffffff-935a-b0d6-ffff-ffffa286d4d1/etca.pdf ; Politis & Romano https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870 ; Harvey, Liu & Zhu https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2249314 ; White https://www.researchgate.net/publication/2551052_A_Reality_Check_For_Data_Snooping ; Bailey & López de Prado https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551
- **Overfit risk:** low. **Effort:** small.

**7. Risk budget from the bootstrap drawdown (deliverable, computed)** — survival — quant (Q6)
- **Numbers (stationary block bootstrap, 10,000 paths):** one year (312 trades) max DD p50/p95/p99 = 12.7 / 22.9 / 29.1R; P(losing year) 11.5%; longest stretch under a prior peak p95 = 272 trades. Full 6.75y: 22.1 / 36.1 / 46.0R (real 14.7R). At 1% risk/trade: P(DD ≥ 20%) 54%, P(≥ 30%) 7.4%. At 0.5%: one-year p95 11.0%, p99 13.7%; full-period p99 20.9%.
- **Recommendation:** ≤ 0.5% risk/trade; budget for 25-35R drawdown; alerts at 25R and 35R. Web: Moreira & Muir https://www.nber.org/system/files/working_papers/w22208/w22208.pdf
- **Overfit risk:** low. **Effort:** done.

### B. Needs new data (free unless stated)

**8. One pooled event-calendar test (BLS CPI/NFP/PPI 08:30 inside London; FOMC; BEA PCE/GDP; exact mega-cap after-hours earnings nights; opex-week shorts)** — loss-shrinking — regime (F3, replacing R3/R4 and the release screen) + ict's direction-aware arm
- **Why:** scheduled shocks move price one way through 1m swing stops. Each event type alone is under-powered; pooled, the sample is large enough. Jan/Apr/Jul (weakest calendar months, n = 7) are earnings season — this turns a useless month label into a date label.
- **Evidence:** London fills 07:00-09:30 on CPI/NFP days: 65 trades, -0.083 vs +0.099 R/trade (p 0.07 pooled, losses in 2024-26; claims-only Thursdays control +0.092). Opex-week short veto IS +6.9R p 0.20, HO +5.9R p 0.30. Approximate earnings window shorts -0.052 R/trade, 6/7 years negative, p 0.48. X9 tested an earnings *proxy* and found the vol channel; this uses the real calendar. Web: Lou, Polk & Skouras http://eprints.lse.ac.uk/87481/7/Polk_Tug%20of%20War.pdf ; opex (practitioner) https://www.gexmetrix.com/blog/opex-effects
- **New data:** BLS dates scraped (`work/regime/r2/bls_release_dates.csv`, 240 days); FOMC on disk; BEA schedule (free); earnings dates/times for AAPL/MSFT/NVDA/AMZN/GOOGL/META/AVGO/TSLA from SEC EDGAR 8-K 2.02 (free, ~1 day) or FMP API (tens $/mo, https://site.financialmodelingprep.com/developer/docs/earnings-calendar-confirmed-api ). Known in advance → live-safe.
- **Test:** flag = (London fills 07:00-09:30 on CPI/NFP/PCE/FOMC mornings) OR (Asia nights after a mega-cap after-hours report) OR (opex-week shorts). Arm A: skip flagged setups. Arm B (ict): on earnings nights veto only the side fading the 16:00→17:59 move when > 1 ATR. Three rows; installed-ratio + trade-matched nulls; **power pre-check first** (7-10% coverage needs ~-0.3 R/trade to detect). Pass: both halves, 5/7 years, adjusted p ≤ 0.10. Kill if the effect vanishes within vol24 terciles. Component contributions reported only after the pooled verdict.
- **Overfit risk:** medium. **Effort:** medium.

**9. Asia-session foreign drivers: skip Asia longs after a ≥ 2% 5-day yen appreciation (USDJPY) and on BoJ decision nights** — loss-shrinking — regime (F6), director gap 2
- **Why:** the 18:00-02:00 ET tape is driven by Tokyo/Hong Kong flows never measured here (failed cross-ticker work used ES/ZN/BTC/CL). A carry unwind (2024-08-05) is a one-way de-risking flow where sweeps of lows do not revert. **Deliberately unscreened** → no multiplicity cost.
- **Evidence (web only):** AMRO https://www.amro-asia.org/wp-content/uploads/2024/12/20241219-Analytical_Note_Carry_Trade.pdf ; CNBC https://www.cnbc.com/2024/09/09/carry-trade-unwind-could-replicate-august-mayhem-suggests-bks-lein.html
- **New data:** FRED DEXJPUS (free, prior day for live safety) https://fred.stlouisfed.org/series/DEXJPUS ; BoJ dates (boj.or.jp). Optional Databento 6J (~$1.2/symbol-year).
- **Test:** fixed rule, cousin 3%. Three rows; installed-ratio + trade-matched; power pre-check (5-8% coverage → full pool with per-year signs). Pass: both halves, 5/7 years. Kill if it vanishes within vol24 terciles.
- **Overfit risk:** medium. **Effort:** small.

**10. True aggressor order flow at higher-timeframe sweeps: grab vs breakout for the losers no flag sees** — loss-shrinking — ict, supported by regime and quant — **paid, ~$50-400**
- **Why:** continuation losers in the worst months (19 of 22) sit on unflagged nights, and every 1m-OHLCV feature was null. Wyckoff/ICT: a low-volume poke that closes back inside is a grab; heavy, persistent with-poke aggressor delta that holds is a breakout. Only tick data measures that. The purchase also **restores the three lost tick-exact months** — quant's view is that this alone justifies buying 2020-26 once.
- **Evidence:** 30-bar tick-rule delta proxy inconsistent across halves (shorts by tercile IS/HO +5.2/+0.9, +1.2/-10.2, +5.8/+29.3). ~600 level-sweep nights bound the scope. Web: Databento GLBX.MDP3 https://databento.com/datasets/GLBX.MDP3 (from $0.50/GB; prior 3-month buy ~$17); Wyckoff https://tradingwyckoff.com/en/spring-shakeout/ ; Osler https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf
- **Test (rule fixed before buying):** features over [setup candle, trigger close]: with-poke aggressor delta beyond the swept level / trailing 20-day median; delta sign flip inside the setup candle; volume beyond level vs preceding 30 bars. Skip when with-poke delta is in the top tercile (IS-calibrated); cousin median split. Three rows; nulls restricted to level-sweep trades; power pre-check (~130 removed needs ~-0.3 R/trade). Kill if IS WR gap < 3 pts or HO inverts.
- **Overfit risk:** medium. **Effort:** large.

### C. Longer-term / speculative

**11. Meta-labeling as size: capacity-limited logistic over the surviving weak features** — winner-amplifying — quant (Q5) + ict feature pack
- Features fixed in advance (≤ 6-8): stop/vol24, VIX9D/VIX, GEX pct (lag 2), prior-week sweep by side, London 20d drift alignment, vol24; ict: first-of-night × market, beyond prior-day level, same-night prior-loss count. hunt5 excluded.
- L2 logistic, expanding yearly walk-forward, 5-session purge + embargo; size = clip(1 + 2(p − p̄), 0.5, 1.5). **Kill before looking at R:** pooled OOS AUC < 0.53 or < 5/7 years AUC > 0.5. Nulls: permuted-label AUC (200 refits), size shuffle. Then Q1.
- Sources: López de Prado https://www.garp.org/hubfs/Whitepapers/a1Z1W0000054wyoUAA.pdf ; QuantConnect https://www.quantconnect.com/forum/discussion/14706/why-meta-labeling-is-not-a-silver-bullet/
- Overfit risk high; effort medium.

**12. London breaker-retest continuation track after an S6 stop-out (2R target), additional setup** — winner-amplifying in ordinary months — ict
- Shadow: London +16.1R at 2R (IS +3.6, HO +12.5); Asia -0.2R; **worst-10 months -13.1R**, others +29.5R; 2025 -11.5R. Not a losing-month cure. Needs a second state-machine track (not built). Test: London primary; S6+track > S6 both halves; DD not worse > 20%; 5/7 years; P2-X check; random post-stop-entry null. Kill if London IS < +2R. Web: https://www.luxalgo.com/library/concept/liquidity-sweep/ ; https://arongroups.co/technical-analyze/ict-swing-failure-pattern-sfp-trading-failed-highs-lows-forex/
- Overfit risk medium; effort medium-large.

**13. Era diagnostic row (0DTE share covariate)** — method — regime (F5). For each stage-2 idea, regress delta R/trade on monthly 0DTE share (Cboe, free), weekly-block bootstrap. Labels "era-dependent"; never a pass criterion or a rescue.

**14. Drawdown-contrarian sizing (Q2) and trailing-30-day contrarian sizing — forward-test shadow log only.** Holdout-only (Q2 IS +0.02R, path-shuffle p 0.69, block-bootstrap P(gain ≤ 0) 0.20-0.23). Not research leads. Shadow sizes with a 1.5× cap, nothing more.

### Data shopping list

| Series | Source | Cost | History | Live timing | Status |
|---|---|---|---|---|---|
| VIX9D, VIX, VIX3M, VXN | CBOE / FRED | $0 | 2011+ | 16:15 ET close, live-safe | on disk |
| SPX GEX / DIX | SqueezeMetrics CSV | $0 | 2011+ | ~05:30 ET next day → **2-day lag** | on disk |
| NDX/QQQ gamma | SpotGamma / SqueezeMetrics plan | $299/mo / $720/mo | tbc | — | **dropped** |
| CPI/NFP/PPI dates | BLS archive | $0 | 2020-26 scraped | known in advance | on disk |
| FOMC, BEA PCE/GDP | Fed / BEA | $0 | — | known in advance | FOMC on disk; BEA to add |
| Mega-cap earnings dates/times | SEC EDGAR 8-K 2.02 (or FMP) | $0 (~1 day) / tens $/mo | 2020+ | known in advance | to build |
| USDJPY, BoJ dates | FRED DEXJPUS, boj.or.jp | $0 | daily | prior day | to download |
| 6J futures 18:00 ET | Databento | ~$1.2/symbol-year | 2020+ | live | optional |
| NQ trades / tbbo (aggressor side) | Databento GLBX.MDP3 | ~$50-400 | 2020-26 | — | **the one purchase worth making** (restores lost tick months) |
| 0DTE share by month | Cboe | $0 | 2020+ | — | diagnostic only |

---

## 3. Ideas considered and rejected

| Idea | Owner | Why |
|---|---|---|
| P1: skip shorts that swept the prior-week high | ict | Correctly joined null fails IS (Asia p 0.24, London p 0.71; pooled 0.18); holdout-only (2021-23 positive, 2025-26 negative); raw veto IS 54.2 vs 58.7. **Withdrawn.** |
| P2: prior-week-low long tilt standalone | ict | Fails within-longs shuffle IS (Asia 0.37, London 0.38); partial +0.09 (SE 0.11) once GEX is in. **Merged into idea 3.** |
| Stop-hunt-density veto (hunt5 > 0.6) | ict | IS p 0.17 (Asia 0.18, London 0.31); all significance HO; hunted label has zero persistence (r -0.002). **Dropped without variants.** |
| Second raid: skip first London short (= quant's "+0.136R after same-night loss") | ict / quant | IS +9.6R p 0.095, HO p 0.33 (ict); IS +2.7R adjusted p 0.50 (quant); negative first-short R in only 4/7 years; removes ~half of London shorts. Standalone withdrawn; feature kept for idea 11. |
| R2-A: skip Asia shorts on low GEX | regime | IS -1.3R; partial on shorts +0.007; raw IS 55.7 vs 58.7. Captured by idea 2. |
| R3: opex-week short veto standalone | regime | IS +6.9R p 0.20, HO +5.9R p 0.30; a 22% filter cannot detect -0.07 R/trade; practitioner-only evidence. Folded into idea 8. |
| R4: mega-cap earnings standalone | regime | Approximate window p 0.48; coverage < 10%. Folded into idea 8. |
| R5: 10-year yield impulse | regime | Fails HO per market; with fixed bp levels the long arm is inverted (London longs after +15bp: IS +0.228 / HO +0.142 vs +0.014 / +0.045); family IS -1.1R. **Withdrawn to do-not-run.** |
| R6: VXN/VIX switch to no-target hold | regime | Does not separate the hold advantage (IS +0.005 R/trade p 0.49; HO p 0.37). **Merged into idea 5** as a cousin. |
| Q2: drawdown-contrarian sizing as a lead | quant | IS +0.02R; path-shuffle p 0.69; P(gain ≤ 0) 0.20-0.23; +1.7R only over 2023-06 → 2024. **Withdrawn**; shadow log only. |
| Trailing-30-day contrarian sizing | quant | 5.6 / -2.9 / 3.2 / 10.3 / 12.8 by period — the 2025-26 family. |
| Results-driven 1R / hold switch | quant | Hold advantage \|corr\| ≤ 0.02 with own history; vol/efficiency switches fail random allocation; too slow at 25-50 trades/month. |
| BOCPD as primary London feature | quant | Adds tuning freedom over the plain 20-day sign. Demoted to cousin of idea 4. |
| Activity-normalised / inverse-vol sizing; more gating for 2023 | quant | R/trade does not fall at low activity; shuffle p 0.41-0.86; constant monthly risk would size UP dead months; 2023 is 1.1 SE below mean. |
| Absolute vol gate (`vol_gate_pts 7.75`) on S6 | quant / project prior | Asia IS +7.5 / HO -3.7 (p 0.20 / 0.65), London p 0.32 / 0.26; removes 98 of 2023's 107 trades for -1.3R. Prior result was on the S1 base. **Base-specific; memory note should be annotated** (not done here). |
| Paid gamma data | regime | Free GEX is IS-only at a live-safe lag. |
| Risk shifted to the lagging market | quant | Circular-shift p 0.27-0.73. |
| Pause after a losing month / night / streak | all | Failed before; serial structure points the other way. |
| Month-level / calendar-month gating | all | n = 7 per cell; no month-start predictor; autocorrelation alignment-sensitive. |
| Day-of-week / fill-hour filters | ict | Uniform losses; no stable sign across halves. |
| Wider stop at 1R target | ict | Worst-10 months -52 → -31R at 1.25×, but other months +195 → +155R. |
| Same-side re-entry after a stop reclaim | ict | -37.0R overall. |

**Do-not-run list:** pause-after-losses in any form; Q2 drawdown sizing; trailing-P&L sizing at any window; second-raid first-short skip; hunt5 and variants; risk shifted to the lagging market; results-driven 1R/hold switch; absolute vol gate on S6; R5; R2-A; P1; 20-day SMA side *filters* (the *tilt* in idea 4 is the one revisit, differences stated); premium/discount on the three range definitions; setup-wick families; T36 setup-flow gates.

---

## 4. Conflicts and resolutions

**1 — "86% ordering noise" (quant) vs "one veto recovers 27R" (regime) vs "worst months have a stop-hunt shape" (ict).** *Ruling:* all correct at their own resolution; quant withdrew the unqualified headline. The shuffle bound constrains timing/sequence rules only, not per-trade-edge filters (R1, stop-width cap). Ict's chop shape says the worst months are mostly stop runs that neither R1 nor any external flag catches — the case for order-flow data, not against R1. R1 passes the pooled session-family bar, fails IS adjustment and its own 400-cell search. *Decides it:* in-engine mechanics run, then confirmation on unseen data (forward reserve ≥ 40 flagged Asia shorts, or 2016-19 by RULE 4 exception). Not adopted until then.

**2 — ict P1 vs quant's power pre-check.** *Ruling:* settled by data; P1 withdrawn, long side merged into idea 3. The director's own P1 verification was on misaligned rows (Conflict 7); the re-joined numbers reach the same verdict.

**3 — R2-B (low GEX) vs P2 (prior-week-low): one factor or two?** *Ruling:* substitutes. GEX carries IS (+0.66, t 3.66), prior-week-low carries HO (+0.21); prior-week-low partial +0.09 (SE 0.11) once GEX is in. GEX survives ES-20d and vol24 but is IS-only at the live-safe 2-day lag and dead 2023-H2 → 2025. One composite (idea 3), ES-20d as free cousin, paid gamma dropped. *Unresolved:* the mechanism (Baltussen predicts trend; we see reversion asymmetry with no extra overnight drift). Nobody builds on it.

**4 — hunt5 (stand aside) vs Q2 (size up under water) vs second raid (trade after a failure).** *Ruling:* dissolved; all three withdrawn by their owners. Ict's crosstab shows "under water" and "hunted" are mostly different trades (not-hunted-under-water +0.18 / +0.22 R/trade both halves), so they never actually conflicted in the data; each failed IS independently.

**5 — Q3 fixed runner vs R6 conditional switch.** *Ruling:* merged. Regime ran the owed test (VXN/VIX tercile vs hold advantage, p 0.49 IS) and withdrew R6; it stays a registered cousin that must beat the runner in both halves.

**6 — "No gating justified" (quant) vs project prior that the vol gate was exploitable.** *Ruling:* both right on their own base. The prior is from S1 (`stop_mode extreme`, `min_r 8`, `vol_gate_pts 7.75`, `max_r_vol_mult 2.0`), removed together at S2. On S6 the absolute gate fails and switches 2023 off. **But** `max_r_vol_mult = 2.0` never ran on S6 and is positive in all four cells (idea 1) — the session's one new on-disk lead. Memory note to be annotated as S1-specific.

**7 — Data-join integrity (regime and ict against the director).** *Ruling:* upheld. `work/director/verify_nulls.py` attached ict's columns to regime's CSV by row position; net R agreed on 76% of rows. Every director number mixing lanes (P1 nulls, beyond_pw × GEX crosstab, "71 of 106") is withdrawn and replaced by the re-joined figures. Conclusions survived; the process did not. Join-on-(fill, side) with asserts is protocol item 7.

**8 — Romano-Wolf results differ (regime pooled 0.028 / IS 0.45; quant 0.067 / 0.66).** *Ruling:* same verdict from different bootstrap implementations on the same 11-idea family. The number that matters is regime's 400-cell p 0.46 — the honest multiplicity cost. Protocol fixes the family as every screened cell.

**9 — Holdout-only shape: structural break (regime) vs 2025-26 sample artefact (quant).** *Ruling:* quant's period split is the evidence (shape appears in 2025-26, not at the 2023-24 0DTE plateau). Era covariate kept as a diagnostic row (idea 13), never a rescue. Disputed on mechanism, recorded.

**10 — Release mornings inside London (regime weak negative; ict bucket positive).** *Ruling:* both below power and measuring different sets (release days vs all days). Pooled into idea 8 with a power pre-check.

---

## 5. Recommended order of the next sweep (≤ 8 tests) and forward-test logging

**Step 0 — adopt the protocol upgrade (idea 6)** and register T1-T8 as one family before running anything.

| # | Test | Kind | Build | Why here |
|---|---|---|---|---|
| T1 | **Stop-width cap** `max_r_vol_mult = 2.0` (cousins 1.75, 2.5), in-engine, three rows, IS/HO, installed-ratio + trade-matched nulls | loss-shrinking | none | Strongest Round-2 cell, positive in all four cells, option already wired. Cheapest test. |
| T2 | **Build the external-flag engine option** (both drivers, default OFF), then **R1 in-engine** (VIX9D/VIX ≥ 1.0 Asia shorts; cousins 0.95, VIX/VIX3M ≥ 0.95) — mechanics check | loss-shrinking | one option | Lead filter. Confirmation waits for the reserve (≥ 40 flagged Asia shorts) or a RULE 4 exception for 2016-19. |
| T3 | **R1 × composite long tilt 2×2** (idea 3), exact re-score at GEX lag 2, ES-20d cousin, raw R, weekly-block shuffle | winner-amplifying | none | Expected to fail HO; closes the dip-buy question cheaply so it is not tested a fourth time. |
| T4 | **London 20-day drift tilt** (idea 4), exact re-score, BOCPD cousin, size-shuffle + circular shift | winner-amplifying | none | Positive in every period; expected underpowered → forward shadow log. |
| T5 | **Event-calendar build + pooled event test** (idea 8); power pre-check gates the run | loss-shrinking | ~1 day data build | Free, new date-level axis, replaces three underpowered screens. |
| T6 | **USDJPY / BoJ Asia long veto** (idea 9), fixed rule, cousin 3% | loss-shrinking | FRED download | Unscreened → zero multiplicity cost; new axis for the Asia row. |
| T7 | **`tp_fraction` Asia runner** (idea 5), build then in-engine, cousin 0.5, R6 as conditional cousin | winner-amplifying | one option + MNQ live handling | Separate product; biggest expected R but bigger losing months; behind the loss-shrinkers. |
| T8 | **Databento purchase decision** (NQ trades/tbbo 2020-26, ~$50-400) + **order-flow grab-vs-breakout** (idea 10), rule fixed before buying | loss-shrinking | purchase + tick build | Only candidate for the unexplained calm-grind months; restores lost tick months (the stronger reason). |

Deferred behind T1-T8: meta-labeling (idea 11; needs the survivors of T1-T6), London breaker-retest track (idea 12; large build, winner-only), era diagnostic (idea 13; once stage-2 results exist).

**Forward-test logging (from 2026-10-02, untouched by this session):**
- Per night: VIX9D/VIX and VIX/VIX3M at 16:15 ET; GEX trailing-252d percentile at lag 2 (with publication timestamp); NQ 20-day return sign and BOCPD posterior; USDJPY 5-day change; BoJ/FOMC/CPI/NFP/PCE/earnings flags; monthly 0DTE share.
- Per trade: stop in points and stop/vol24 ratio (so T1's label is on every live trade); swept-level class (1m / prior-day / prior-week / Asia-session); same-night prior-loss count; first-of-night flag; combined-curve drawdown before fill; shadow sizes for ideas 3, 4 and 14 (never applied; 1.5× cap if ever applied).
- Counters: flagged Asia shorts under R1 (target ≥ 40 before any verdict) and their summed R vs the trade-matched null; per-market, per-half rows as always.
- Risk: ≤ 0.5% per trade; alerts at 25R and 35R drawdown; a 25-35R drawdown is normal, not a signal.
- A failed test in this sweep is "did not pass on S6 under the protocol", never "closed".