# T51 wave 5 — Dirk-faithful core reversal model — REPORT (2026-11-23)

Rules: `PREREG_W5.md`. Code: `run5.py` (K0 with all options off reproduces wave-2 `Core` K trade-for-trade).
Window NQ 1m 2020-01 → 2026-09; halves split 2023-06; net R after friction, pessimistic bound (optimistic was
identical in every cell: resting-limit entries with level targets almost never meet the same-bar ambiguity).
Independent code review: no lookahead, no material bug (minor notes below).

| Cell | Change vs K0 | Trades | Net R | First / second half | p(mean ≤ 0) | Asia / London / NY |
|---|---|---|---|---|---|---|
| K0 | wave-2 model on 2020+ | 1122 | −81.1 | −33.0 / −48.1 | 0.89 | −9.3 / −4.3 / −67.5 |
| W5a | entry at FVG/IFVG 50 % | 592 | −5.5 | +22.0 / −27.5 | 0.55 | −6.6 / −23.1 / +24.2 |
| W5b | any 1m swing counts as liquidity | 12115 | −380.9 | −18.5 / −362.4 | 0.95 | −273 / −28 / −80 |
| W5c | 15m structure trend filter | 226 | −59.7 | −40.2 / −19.5 | 0.99 | −5.9 / −29.6 / −24.2 |
| W5d | VA must be hit (prior NY or current profile) | 1115 | −91.4 | −37.9 / −53.5 | 0.92 | −9.3 / −10.7 / −71.4 |
| W5e | macro :45–:15 | 938 | −36.1 | +2.2 / −38.3 | 0.73 | −0.9 / −8.4 / −26.8 |
| W5_FULL | a+b+c+d+e | 1783 | −117.7 | −6.8 / −111.0 | 0.91 | −54.9 / −35.2 / −27.6 |
| W5_FULL_noM | a+b+c+d | 2525 | −256.4 | −126.0 / −130.4 | 0.995 | −85.8 / −144.0 / −26.5 |
| W5d2 *(post-hoc)* | VA must be hit, prior NY profile only | 720 | −79.6 | −19.5 / −60.1 | 0.94 | −9.3 / −12.5 / −57.8 |
| W5_FULL2 *(post-hoc)* | FULL with d2 | 1279 | −122.0 | −30.4 / −91.6 | 0.95 | −76.2 / −17.0 / −28.8 |

Per year (net R): K0 +14.8, +0.6, −25.5, −23.1, +3.9, −27.7, −24.1 (2020…2026). W5a +11.8, +5.3, +14.4, −12.1,
−20.5, +11.3, −15.7. W5e +21.1, −9.4, −3.7, +13.3, +10.3, −32.7, −34.9.

## Verdict
**No cell passes** (bar: both halves positive, p < 0.01). Dirk's core model, coded closer to how he teaches it,
did not pass on these definitions.
- **Helped (per trade, vs K0):** W5a entry at the FVG/IFVG 50 % (−0.072 → −0.009 R/trade; first half positive,
  second half negative) and W5e macro with buffer (−0.072 → −0.038). Neither reaches break-even on its own.
- **Hurt:** W5b any-swing liquidity (12× the trades, much worse), W5c trend filter, W5d VA rule.
- W5d as pre-registered was near-vacuous (51 setups blocked): a swept session low is almost always below the
  current session's own VAL. The prior-NY-only version (W5d2, post-hoc) blocks 1,093 setups and is no better.
- NY under W5a (+24.2 R, +20.9 / +3.3) is the only positive session-cell; one of ~30 session-cells, second half
  barely positive — not a lead without a fresh pre-registration.

## Reviewer notes (minor, not material)
W5a falls back to an older zone when the latest FVG's midpoint is beyond the close; splice rebuilds reset the
trend and profile state for hours to days (~26 splices), slightly biasing W5c/W5d/FULL against K0; no
multiple-testing correction on p (moot — nothing is near 0.01).

## What remains untestable from the classes
Dirk's discretionary layer (which FVG "has strength", where to anchor a trend profile, "no man's land") — see his
2026-11-23 reply. The only remaining route is to record his own decisions (blind replay calls) and test those.
