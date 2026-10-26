# T46.B1 — definition review (WO#8 step 4)

Checked by the main session on the user's behalf, 2026-10-27 (user's instruction: they do not do the validation).
Sample: `definition_sample_b1.csv` (London, 10 line-differs + 10 not, seed 1). Each row re-derived by an independent
walk over the raw candles (printed S−4..S with o/c and colour) and read against video 07/10's OB: "the last up-close
candle(s) before the down move (short), entry at the open of the first one". Result **20/20**, no definition change.

Ambiguity (for the trader, Q23 — not a definition bug): long runs give far lines. Example 2026-06-12 05:22 short:
an 11-candle up-close run → OB open 29510.5 vs the S6 line 29564.0 (53.5 pt below). |delta| distribution: median
3-4.75 pt, p90 11.5-17.5, p99 30-50, max 53.5 (London) / 159.5 (Asia). The videos' "series" rule (first candle's
open) is followed literally; the lowest-body alternative is not built (Q23 open).
