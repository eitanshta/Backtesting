# T37.B_vix — pre-registration (written 2026-10-05, BEFORE any run)

Owner: T37 parallel sweep, lane B_vix (brainstorm 2026-10-05 idea 2 / sweep-order T2).
Isolation: every file of this test lives in `research/T37/B_vix/`. No tracked file is edited.

## 1. Hypothesis (one line)

Asia shorts taken on nights when the front of the VIX curve is inverted (VIX9D/VIX >= 1.00 at the
prior trading-day close) lose money; making them phantom (not traded, slot still held) raises Asia net R
in both halves.

## 2. Base, window, code

- Base = S6 per-market cells: `config/t31_asia.yaml` (primary), `config/t31_london.yaml`,
  `config/t31_ny_c2.yaml` (NY reference row, S6 rules + 1h C2, as in T36). No config file is edited;
  options are passed with `--set`.
- Runner: `scripts/t27_c1.py --keep-session` (same_bar_tp defer, NQ costs, bar_window friction).
- Window 2020-01-01 -> 2026-10-01 (RULE 4). IS < 2023-06-01 <= HO. Years 2020..2026 (7).
- Fresh reserve: no bar dated 2026-10-02 or later is loaded; no VIX close dated 2026-10-02 or later is used.
- Code: v0.47.0+06ff4b3 (must carry no `-dirty`).
- Expected OFF (identity): Asia 1044t +72.3R (IS +32.8 / HO +39.4); London 1053t +51.4R (IS +25.9 / HO +25.5).

## 3. Definitions (causal)

- Data: CBOE VIX9D daily close, CBOE VIX3M daily close, FRED VIXCLS (= CBOE VIX daily close), files in
  `research/brainstorm_2026-10-05/work/regime/ext/`. All three are 16:15 ET index closes (CBOE publishes
  the close at ~16:15 ET; FRED republishes VIX the next day, but the same number is on CBOE live at 16:15).
  Live read lag: paper_sim reads the file at start-up (before 18:00 ET), using the close of the prior
  trading day -> live-safe.
- Night mapping: calendar day D's close (forward-filled over weekends / holidays) flags the interval
  `[D 18:00 ET, D+1 18:00 ET)`. The ext-flag gate matches the SETUP-candle bar time (half-open).
- Ratio flags (each one label in my own interval file `research/T37/B_vix/flags/b_vix_flags.csv`,
  built by `research/T37/B_vix/scripts/build_flags.py`):
  - PRIMARY `r9_100`  : VIX9D / VIX >= 1.00, side short.
  - COUSIN 1 `r9_095` : VIX9D / VIX >= 0.95, side short   (neighbouring threshold, fixed now).
  - COUSIN 2 `r3m_095`: VIX / VIX3M >= 0.95, side short   (alternative wording of "inverted front", fixed now).
  - REPORT ROW `r9_100_long`: VIX9D / VIX >= 1.00, side long (Asia longs; brainstorm saw the opposite
    sign — NOT a veto candidate, measured only).
  My file must reproduce the shared `research/T37/flags/vix_flags.csv` intervals for the three short labels
  (checked before use).
- ONE value per primary: threshold 1.00, nothing else is tuned.

## 4. Cells

| cell | config | action | label | role |
|---|---|---|---|---|
| OFF_asia / OFF_london / OFF_ny | t31_asia / t31_london / t31_ny_c2 | — | — | base |
| PH_r9_100_asia | t31_asia | phantom | r9_100 | **PRIMARY** |
| SK_r9_100_asia | t31_asia | skip | r9_100 | primary, skip variant (substitution measured) |
| PH_r9_095_asia, PH_r3m_095_asia | t31_asia | phantom | cousins | cousin |
| SK_r9_095_asia, SK_r3m_095_asia | t31_asia | skip | cousins | cousin (skip) |
| PH_r9_100_london / SK_r9_100_london | t31_london | phantom / skip | r9_100 | report row (London shorts) |
| PH_r9_095_london, PH_r3m_095_london | t31_london | phantom | cousins | report row |
| PH_r9_100_ny / SK_r9_100_ny | t31_ny_c2 | phantom / skip | r9_100 | report row (NY shorts) |
| PH_r9_100L_asia | t31_asia | phantom | r9_100_long | report row (Asia longs, NOT a veto) |

The verdict is on the PRIMARY (Asia, phantom). Skip is the second action of the same definition and is
judged by the same rules (it is what a plain filter would do). London / NY / Asia-long rows are measured
and reported; London shorts with r9_100 also get the stage-1 rule applied as a report (the brainstorm
said London shows the reverse sign, so the prior there is "does not pass").

## 5. Pass rules

Stage 1 (per market cell, ON vs OFF, net R with friction):
1. net ON >= net OFF - 3R in IS AND in HO, and strictly better (> OFF) in at least one half;
2. >= 4 of 7 years not worse (year net ON >= year net OFF; a year with no flagged trade counts as not worse);
3. gross R/trade of ON > 0.
(Protocol idea 6 item 2, reported, not decisive: the gain beats >= 90% of 200 trade-matched random draws.)

Stage 2 (only for a stage-1 pass):
- Null, phantom cells: trade-matched phantom null `sweep_tools.py phantom-null`, strata market,side,half,
  metric net, 5000 draws, seed 1. Skip cells: in-engine `skip_prob` null on the OFF cell,
  q = 1 - installed_ON / installed_OFF, seeds 1..25, p = (k+1)/26; if the null's trade count differs
  from the cell's by > 10%, a trade-matched q is run and is decisive.
- Pass: p <= .05 pooled AND p <= .10 in IS AND p <= .10 in HO;
- AND both pre-named cousins (r9_095, r3m_095) show a positive gain (ON - OFF > 0) in IS AND in HO
  in the same action.
- A stage-2 pass is still only "research candidate pending unseen-data confirmation" (reserve >= 40 flagged
  Asia shorts, or a RULE 4 exception for 2016-19). Nothing is adopted here.

Additional protocol-idea-6 rows (reported, not decisive): gains by period IS | 2023-H2 | 2024 | 2025 | 2026
(>= 80% of the gain from 2025-26 -> "forward-only"); mandatory short cousins "all Asia shorts 0.5x" and
"no Asia shorts" in raw R at fixed long size; max drawdown per half; gain within VIX-level terciles
(terciles of the prior-close VIX over Asia shorts); family-wise max-statistic bootstrap over the cells
of this lane (Asia/London x 3 short labels, phantom); Deflated Sharpe is NOT computed (no N of all S6
cells is on record in this lane).

## 6. Power pre-check (protocol idea 6 item 1)

Null SD ~= 0.98 * sqrt(q(1-q)N):
- Asia pooled: N 1044, q 0.169 -> SD 11.9R. Brainstorm point estimate of gain over the null mean ~ +30R
  -> 2.5 SD (runnable).
- Asia IS: N 357, q 0.241 -> SD 7.9R; point estimate ~ +10R -> 1.3 SD: **IS is below 2 SD — the IS
  p <= .10 requirement is expected to fail on power alone even if the effect is real.**
- Asia HO: N 687, q 0.131 -> SD 8.7R; point estimate ~ +20R -> 2.3 SD.
- The point estimate is the max of a ~400-cell screen and is biased upward; a shrunk effect (half) is
  below 2 SD everywhere. The test runs because it was assigned and the mechanics/identity are worth having;
  the prior is stated below.

## 7. Multiplicity (stated plainly, before the run)

This flag was selected from ~400 screened cells in the brainstorm. Its Romano-Wolf adjusted p over that
screen was 0.46 (regime lane), 0.028-0.067 only inside the 11-idea family. In-engine reproduction of the
same 176 trades on the same 2020-26 data is NOT independent confirmation: any pass here is in-sample to
the screen. Only unseen data (fresh reserve from 2026-10-02, or 2016-19 by exception) can confirm.

## 8. Honest prior

Phantom stage 1 for Asia: likely pass (it is the brainstorm's own cell, -27.0R flagged). Stage 2: IS p
expected ~0.05-0.10 (brainstorm trade-matched p 0.0545 IS) — on the edge. Overall probability of a real,
transferable effect: low-to-moderate (~20-25%) given the 400-cell search.

## 9. Per-trade files (for the family-wise synthesis)

For every cell: `pertrade/<cell>.csv` with fill_dt, side, market, setup_dt, net_off, net_on, flag
(and the label), joined on (fill_dt, side) with asserts on length and net-R totals.
