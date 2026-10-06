# T38 — phantom trades when price is far below the 20-session SMA: **DID NOT PASS** (0 of 162 cells)

Pre-registration `prereg.md` (commit b98b431). Code v0.47.0+b98b431. Phantom identity verified in-engine on the
pre-named cell (Asia, t = 1 %, any slope, both sides): engine 480 phantoms +33.8R = re-score 480 trades +33.8R.
Script `sweep.py`, all cells `results.json`.

**Count:** 162 cells, 10 stage-1 passes, 0 stage-2, 0 family passes (max-T over 244 circular shifts).

## The main finding: in S6's markets the trades below the fast MA are WINNERS
Net R of the trades that would be phantomed (in-sample / holdout):

| market, side | t = 0 % | t = 1 % | t = 2 % | t = 3 % |
|---|---|---|---|---|
| Asia longs | 287t **+48.5** (+25.8 / +22.7) | 229t +42.4 | 180t +36.2 | 130t +33.3 |
| Asia shorts | 316t −0.7 (+9.5 / −10.2) | 251t −8.7 (+9.7 / −18.3) | 196t −11.2 (+7.9 / −19.1) | 139t −6.3 |
| London longs | 283t +10.8 | 226t +10.6 | 170t +1.4 | 117t +5.2 |
| London shorts | 270t +18.2 | 220t +17.8 | 162t +17.8 | 118t +12.0 |

Asia longs below the 20 SMA earn ~+0.17 R/trade, about double S6's average: the dip-buying edge (brainstorm
2026-10-05 found the same). Phantoming them throws that away. Asia shorts below the MA lose only in the holdout
(+IS / −HO, sign flips) — not a stable effect.

## Closest cell: New York longs below the MA
NY longs with prior close ≥ 0.5 % below the 20 SMA: 340 trades, −41.0R (WR 44.5 %); phantom gain IS +21.2 /
HO +19.8, trade-matched p .007 / .072 / .022, family p .073, neighbours (t = 0, 1) agree. Fails only the NY rule
(NY must be positive in both halves after the change: IS −24.6 + 21.2 = −3.4). NY is not traded by S6. Logged as
a lead for any future NY rule set, not a filter for S6.
