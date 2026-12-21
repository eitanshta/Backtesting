# T50 — daily ATR(20) fade on 1h — REPORT (2026-11-12)
Run `python research/T50_atr_daily_reversion/run.py`. Verdict: **did not pass on this base.**
- NQ primary (open ± ATR20, 1.25R): 363 trades 2020-01→2026-10, WR 41.6% (breakeven ≈ 44.4%), −26.2R;
  IS −37.5R / HO +11.3R; coin-flip side on the same entries: 43.8%, −8.7R (the rule does worse than random).
  Sessions: Asia 93t −17.1R · London 40t −4.2R · NY 230t −4.8R. Years: 5 of 7 negative.
- ES primary: 387t, 41.3%, −34.2R, negative both halves; coin flip +17.8R.
- All 6 cells × NQ/ES negative overall. 12-month sanity (6E, 6J, GC, CL): only CL positive (~55t, noise level).
- Related prior result: T45 (phantom when the day has used much of ADR20) — London trades after a big
  range are S6's BETTER ones, i.e. "range used up" does not mark exhaustion on NQ.
