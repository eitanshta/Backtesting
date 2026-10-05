# T37.B confirmation on 2016-19 — RESULT: **INCONCLUSIVE** (look spent)

Pre-registration: `prereg.md` (commit 0c4579e, sha256 27704010…87a2), written and committed before any run.
Runs: code `v0.47.0+0c4579e` (no `-dirty`), window 2016-05-31 20:00 → 2019-12-31 16:59 ET (last bar), S6 Asia cell
`config/t31_asia.yaml`, defer, NQ costs. One run per cell; no parameter changed. (An earlier launch attempt failed
in argparse before any backtest ran — zsh did not split a variable holding the date flags; nothing was computed.)

## Verdict (rule 1 of the pre-registration)
**5 flagged Asia shorts < 20 → INCONCLUSIVE.** The one-time RULE 4 exception is spent.
For the record only: the 5 flagged shorts netted **+0.9R** (3 wins, 2 losses), so G = −0.9 (the wrong sign);
with n = 5 this carries no information either way. The trade-matched null was not run (rule 1 pre-empts it).

## Why so few trades
S6's Asia cell took only **28 trades in 3.6 years** (WR 28.6%, −9.9R) vs ~155 a year in 2020-26. With NQ at
~4,400-8,900, the fixed 12-point stop floor removes almost every setup — exactly the price-level problem
RULE 4 exists for. The flag itself fired on 22.5% of weekdays (r9_100), so the shortage is S6's, not the flag's.

## Cells (trades / WR / net R; phantoms = flagged trades held, not booked)
| cell | booked | phantoms |
|---|---|---|
| OFF Asia | 28t / 28.6% / −9.9 (12 shorts) | — |
| PH r9_100 Asia (primary) | 23t / 18.8% / −10.8 | 5t, net +0.9 |
| SK r9_100 Asia | 26t / 27.8% / −8.5 | — |
| PH r9_095 Asia (cousin) | 20t / 13.3% / −11.5 | 8t, net +1.7 |
| PH r3m_095 Asia (cousin) | 22t / 18.8% / −10.4 | 6t, net +0.5 |
| PH r9_100_long Asia (report) | 17t / 41.7% / −2.9 | 11t, net −7.0 |
| OFF London | 30t / 54.5% / +1.6 | — |
| PH r9_100 London (report) | 18t / 61.5% / +1.8 | 12t, net −0.2 |

Flagged phantoms: 2016-11-08 20:15 short +1R; 2016-11-08 22:35 short −1R; 2018-02-07 20:44 short −1R;
2018-02-08 20:38 short +1R; 2018-12-19 22:46 short +1R.

## What this means
T37.B stays a **moderate, unconfirmed research candidate**. Its only remaining confirmation route is the fresh
reserve (≥ 40 flagged Asia shorts, ~1.5 years of forward data), so the forward test (paper_sim with the flag logged
as a phantom shadow) is what starts its clock. Lesson for any future pre-2020 look: check the base's trade count in
the window BEFORE spending a look — a fixed-point floor makes pre-2020 S6 nearly empty.
