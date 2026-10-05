# T37.B confirmation on 2016-19 — pre-registration (written 2026-10-05, BEFORE any 2016-19 run)

**One-time RULE 4 exception, granted by the user on 2026-10-05:** a single confirm-only look at Asia shorts
before 2020 under the T37.B rule exactly as passed. The look is spent whatever it shows. No parameter,
threshold, window, config or definition may change after this file is committed; no second look.

## Rule under test (identical to T37.B PRIMARY, research/T37/B_vix/prereg.md)
- Base: S6 Asia cell, `config/t31_asia.yaml`, unchanged; code v0.47.0 (commit 06ff4b3 or later, no `-dirty`,
  no engine change between this file and the run). `same_bar_tp: defer`, NQ $20/pt, $2.86 RT, 1 tick slippage
  on non-TP exits (bar_window FR).
- Flag `r9_100`: VIX9D / VIX >= 1.00 at calendar day D's close (forward-filled over weekends/holidays) flags
  setups whose setup candle is in `[D 18:00 ET, D+1 18:00 ET)`, side **short**. Same mapping as
  `research/T37/B_vix/scripts/build_flags.py`.
- Action: `filter_action: phantom` (primary). Skip is a report row.
- Data: VIX9D = `research/brainstorm_2026-10-05/work/regime/ext/VIX9D.csv` (CBOE, 2011+). VIX = CBOE
  `VIX_History.csv` (downloaded 2026-10-05 to `data/` in this folder; identical to FRED VIXCLS on all 1,981
  overlapping days 2019-2026, 0 mismatches).
- Window: first NQ bar on disk (2016-05-31 20:00 ET) → 2020-01-01 00:00 ET (exclusive). No bar from 2020 on is
  part of the verdict.

## Verdict rule (decided now)
Let G = phantom gain = −(sum of net R of the flagged Asia shorts) = net(phantom) − net(OFF), and
p = trade-matched phantom null (random same-size subsets of 2016-19 Asia shorts, `sweep_tools.py phantom-null`,
5,000 draws, seed 1, one-sided "flagged set loses more than random").
1. If fewer than **20** flagged Asia shorts exist in the window → **INCONCLUSIVE** (look still spent).
2. Else if **G ≤ 0** → **NOT CONFIRMED** (the flag failed out of sample; T37.B stays "did not confirm").
3. Else if **G > 0 and p ≤ .10** → **CONFIRMED** on 2016-19.
4. Else (G > 0, p > .10) → **CONSISTENT, NOT SIGNIFICANT** (weak confirmation).

## Reported, not part of the verdict
OFF Asia result 2016-19; flagged vs unflagged Asia shorts (n, WR, net R, R/trade); G per year 2016/17/18/19;
the skip arm; cousins r9_095 and r3m_095 (phantom); Asia longs on flagged nights; London shorts on flagged
nights (`config/t31_london.yaml`, phantom). Flag frequency (share of nights flagged) vs 2020-26.

## Known caveats (stated before the look)
- NQ traded ~4,400-8,900 in 2016-19 vs ~7,000-29,000 after; the fixed 12-pt floor and 3-pt swing buffer are
  relatively larger, so trade counts will be lower and the trade population differs (RULE 4's reason).
- Pre-2020 VIX regimes (Feb 2018 "Volmageddon", Q4 2018 selloff) are included as they come.
