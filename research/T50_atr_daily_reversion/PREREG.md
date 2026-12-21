# T50 — daily ATR(20) high/low fade on 1h (IPDATrader, youtube KW29P_geCeY, 2026-11-09) — PREREG

Written 2026-11-12 before the first run. Claim: "simple, works on any market"; video shows 1 week of FX
trades (EURUSD W, EURUSD L, USDCAD L (closed early), AUDUSD W). No win rate or sample stated.
Rules: levels = daily open ± ATR(20, daily); touch upper -> first bearish 1h close -> sell at close;
stop just above the extreme reached; target 1.25R (mirror below). Breakeven WR at 1.25R ≈ 44.4% + costs.
Mechanics: CME day 18:00-17:00 ET; one long + one short max per day; exit on 1m bars (both-touch = loss);
time cap 5 days. Cells: base ∈ {open, prevclose} × touch bar may be the entry bar {yes, no} × target
{1.25R; 1.0R for yes}. Primary = open / yes / 1.25R. Markets: NQ, ES 2020-01 → 2026-10-01 (RULE 4 halves,
RULE 3 sessions by entry time), plus 6E, 6J, GC, CL 12 months (sanity only). Null: coin-flip side, same R.
Pass = positive net R/trade in both halves on NQ AND beats the coin-flip null; else "did not pass".
