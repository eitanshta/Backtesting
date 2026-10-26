# WORK ORDER #6 — score T47.VP4 (premium / discount by the developing POC) ONLY

Issued 2026-10-27 after the VP9 verdicts were written. Executor: main Claude. Score **VP4 only**; VP6/VP1 outcomes stay
unseen. Return RAW numbers, no verdict. Working folder `research/T47_volume_profile/battery/` (absolute paths).
Row types (PREREG §7): **London and NY-c2 = verdict cells** (41 % flagged, underpowered); **Asia = sign row AND
"P31 restated"** (54 % flagged; Jaccard .59 with the T46 A4-Asia set) — scored identically, the row type is mine.

## Step 1 — score VP4
Per market (ASIA, LONDON, NEWYORK = ny_c2, NEWYORK_noc2 report), unchanged `wave1/score.py`:
```
score.py --market <M> --trades research/T45_range_used/runs/OFF_<m>.csv --flags flags/VP4_<M>.csv \
  --cousin flags/VP4_p_<M>.csv \
  --report h=flags/VP4_h_<M>.csv --report vp5=flags/VP4_rep_vp5_<M>.csv \
  --save results/results_VP4_<M>.json
```
(`--cousin` = prior-RTH POC as the line; VP4_h (hlc3) comes back as a report row — cousin rule: (p) G > 0 both
halves, (h) agreeing in sign.) Cross-check the primary's p with `phantom-null --strata market,side,half` (±.01).

## Step 2 — descriptive rows (`results/desc_VP4.json`; outcomes read only here), per market × half
1. **Distance quintiles:** (line − dev POC) / dev VA width, signed, in quintiles × side → n, R/t, WR (the T26 /
   A4 "range-position quintiles" read, on the volume definition).
2. **Asia P31 split (pre-registered §7c):** VP4-Asia flagged trades IN the A4-Asia flagged set vs NOT in it (per-trade
   via ExtFlags on `research/T46_ttrades_playbook/wave1/flags/A4_ASIA.csv`) → n, net, R/t, WR per half; and the
   A4-flagged trades NOT in VP4 (the 130 A4-only trades) → same. This says whether any VP4-Asia sign is P31 or
   something the volume definition adds.
3. **VP5 keep set** (the extremes: NOT flagged by VP4_rep_vp5) × side → n, R/t, WR; and the same for the trades
   beyond the dev VAH/VAL by ≥ 0.1R (deeper extremes).
4. **T26 range read (outcome-free feature, computed now):** line position in the Globex-day range at S
   ((line − day low) / (day high − day low), bars 18:00 → S) — flag "range p/d" = short below the midpoint / long above
   it; Jaccard with VP4's flagged set per market; and the G per half of the range flag as a report row (the T26
   object on the S6 base — report only, not a cell).

## Step 3 — engine confirmation of the pre-named cell (Asia primary, identity only)
`scripts/t27_c1.py --cell T47_vp4_asia --config config/t31_asia.yaml --keep-session --set filter_action=phantom
--set ext_flags_file=research/T47_volume_profile/battery/flags/VP4_ASIA.csv --output runs/ENGINE_vp4_asia.json
--trades-out runs/ENGINE_vp4_asia_trades.csv --phantoms-out runs/ENGINE_vp4_asia_phantoms.csv` + engine_confirm
(anchor 8d45338). Booked = base minus flagged trade by trade; phantoms = flagged set (±0.1R); stamp stated. If VP4
reaches stage 2 in London or NY, confirm that cell too.

## Return (raw)
VP4 per market × ALL/IS/HO: n_flag, flagged net (WR), G, ON, kept WR, flagged/kept R/t, side split; years + years_ok;
kept gross/t; stage 1; p ALL/IS/HO (stratified + cross-check); reverse p; the same for VP4_p, VP4_h, vp5; the four
descriptive rows (incl. the range-flag Jaccard and G); engine confirmation line; stamp; paths. **No verdict.**
