# T45 — phantom when the trading day has used most of its ADR: **DID NOT PASS** (0 of 3 markets)

Pre-registration `PREREG.md` (commit d602179, before any outcome). Base runs v0.47.0+8d45338, engine
confirmation v0.47.0+7322492 (HEAD moved only by the T44 research commits; `src/ scripts/ config/` unchanged).
Scripts: `feature.py` (definition), `prep.py` (thresholds, flag files, leak test), `score.py` (re-score, null,
engine check). All numbers: `results.json`. Window 2020-01-01 → 2026-10-01, defer, NQ costs, IS fill < 2023-06-01.

**Feature:** ru20 = (trading-day high − low so far, TD from 18:00 ET, through the setup candle inclusive) / mean
range of the 20 prior completed TDs. Cousin ru10 (ADR10). Phantom = the market's IN-SAMPLE top tercile of the
feature (thresholds Asia 0.388, London 0.599, NY 0.916), both sides.

## Primary (ru20), per market — gain = −(net R of flagged trades)

| market | half | flagged n | flagged net R (WR) | gain | ON (base) | null p | 
|---|---|---|---|---|---|---|
| Asia | ALL | 382 | +35.2 (55.9 %) | −35.2 | +37.1 (+72.3) | .73 |
| Asia | IS | 119 | +14.6 (57.5 %) | −14.6 | +18.2 (+32.8) | .67 |
| Asia | HO | 263 | +20.6 (55.2 %) | −20.6 | +18.9 (+39.4) | .68 |
| London | ALL | 339 | +43.7 (57.5 %) | −43.7 | +7.7 (+51.4) | .96 |
| London | IS | 152 | +19.4 (57.3 %) | −19.4 | +6.5 (+25.9) | .88 |
| London | HO | 187 | +24.3 (57.5 %) | −24.3 | +1.2 (+25.5) | .92 |
| New York (c2) | ALL | 607 | −8.0 (50.3 %) | +8.0 | −30.4 (−38.4) | .60 |
| New York (c2) | IS | 285 | +6.8 (52.2 %) | −6.8 | −31.4 (−24.6) | .87 |
| New York (c2) | HO | 322 | −14.8 (48.5 %) | +14.8 | +1.0 (−13.8) | .26 |

Per-year gain (2020…2026): Asia −14.0 −3.5 +1.0 +3.9 −3.4 −7.3 −11.9 (2/7 ok); London −3.3 −7.3 −7.9 −2.8 −10.3
−13.3 +1.1 (1/7); NY −6.8 +7.2 +1.4 −7.3 +7.4 +3.4 +2.7 (5/7, but ON negative in IS).

Sides (flagged net R, ALL): Asia longs +30.2 / shorts +5.0; London longs +19.1 / shorts +24.7; NY longs −8.0 /
shorts 0.0. Cousin ru10: Asia −11.2 / −10.5, London −15.5 / −26.1, NY −12.1 / +1.1 (gain IS / HO) — agrees with
the primary in sign (negative) everywhere except NY HO.

## Verdicts
- **T45 / ASIA: DID NOT PASS** — ru20 top tercile, base S6 Asia, 2020-01 → 2026-10: gain −14.6 IS / −20.6 HO, 2/7
  years, null p .73. The flagged trades earn +0.09 R/t, above the kept trades' +0.06.
- **T45 / LONDON: DID NOT PASS** — gain −19.4 IS / −24.3 HO, 1/7 years, null p .96. Phantoming cuts London from
  +51.4 to +7.7.
- **T45 / NEW YORK (c2): DID NOT PASS** — gain −6.8 IS / +14.8 HO; NY stays negative in IS (−31.4); null p .60.
- NY no-C2 (report only): flagged −75.9R, gain +17.6 IS / +58.3 HO, ON still −115.8 / −69.3, null p .63.
- Not tried: other thresholds (top quartile/decile), side-specific cells, the midnight day boundary, range used
  relative to the session's own ADR (e.g. Asia-only range), "range remaining in trade direction" (distance to the
  day's extreme vs ADR), and the TTrades context it came from (Candle-2 of a daily fractal). Next: if pursued, the
  reverse reading below needs its own pre-registration and the reserve.

## Post-hoc (NOT pre-registered — leads only)
- **Reverse sign in London:** the high-range-used trades are London's BEST. IS terciles low / mid / high: −0.026 /
  +0.069 / +0.128 R/t; HO: −0.040 / +0.044 / +0.130 R/t — monotone in both halves. Reverse-direction null p (flagged
  better than random): .036 ALL, .12 IS, .078 HO; cousin ru10 similar (.053 / .23 / .07). The low tercile is
  negative in both halves (−4.0 IS / −8.1 HO). T44 found the same London direction for its own feature on the
  same day; the overlap between the two flag sets was not measured.
- Asia high tercile is also positive (+0.12 IS / +0.08 HO R/t), but not monotone in HO (mid tercile −0.03).
- This contradicts the TTrades reading for S6: a 1R mean-reversion target does not need the day to expand, and a
  day that has already moved far gives larger sweeps to fade.

## Checks
- **Leak test:** an independent loop implementation on a prefix (bars ≤ t only), 400 points × 2 definitions, and
  the vectorised code on arrays truncated after t, 30 points × 2: **0 mismatches, max |diff| 0** (`leak_test.json`).
- **Engine confirmation** (ru20, `ext_flags_file` + `filter_action phantom`, all three markets): Asia 382 phantoms
  +35.2 / booked 662t +37.1; London 339 / +43.7, booked 714t +7.7; NY 607 / −8.0, booked 1165t −30.4 — **exact match**
  with the re-score: booked trades = base minus flagged trade by trade, phantoms = flagged set.
- Base reproduction: OFF cells = S6 exactly (Asia 1044t +72.3, London 1053t +51.4); NY-c2 −38.4, NY-noc2 −261.0.
- Reserve never loaded (last bar 2026-10-01 19:47). ADR look-back reads Nov–Dec 2019 bars as input only.
