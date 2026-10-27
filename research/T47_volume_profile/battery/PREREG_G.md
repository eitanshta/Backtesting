# T47 Wave G — pre-registration (the last testable leftovers, cheap forms)

Written 2026-10-27 by the Fable work manager after the Wave F closing summary. Shared protocol as PREREG.md /
PREREG_E.md / PREREG_F.md (base S6 OFF lists, window 2020-01 → 2026-10-01, reserve never loaded, definition check by
code on the user's behalf with the TradingView check recorded as not done, exit-kind counts banned from gate orders,
verdict wording). Excluded (user's go needed): X13 second slot, any reserve look.

## G.0 Triage of the six leftovers (prior-to-cost)

| leftover | decision | why |
|---|---|---|
| **reclaim as stop-tightening** (F.1's signal used to tighten the stop instead of flattening) | **G.1 — run**, re-score screen first | prior ~5 %: F.1's fired trades went 50 target / 97 stop / 22 flatten in OFF — a tightened stop could shrink the 97 full losses while keeping the 50 target-reachers alive; a new role (stop re-placement after the fill), not a duplicate of the flatten; exact on bars as a re-score (identity replay exists), slot effect tiny (F.1: 0 lost, 3-17 admitted) |
| **stacked-level fade (setup A)** | **G.2 — count only**, slice if ≥ 20 per half | prior ~3 %: as an S6 overlay the confluence count n ≥ 2 was 1-2 % of lines (Wave-L VP1), n ≥ 3 ≈ 0; as a family it is E.4's level entry restricted to stacked levels (E.4 −19 / −75 / −94R) — the only cheap honest look is a count of E.4's own fills with ≥ 2 levels within 2 pt, outcome-free, then a slice if the count allows |
| moving-POC target (target follows the developing POC after the fill) | **skip** | duplicates E.1's object: the node target was a pure distance effect (random targets at the same distances did as well); a moving version changes the distance over time, not the mechanism — prior < 3 % |
| prior-week levels (beyond `recent`) | **skip** | Wave L already used pW levels in VP1 / VP12 (nothing); adding them to the E.4 family that lost in every market — prior < 3 %, duplicates a failed object |
| 16:00 "CVP" anchor | **skip** | Wave-L VP7's dev4 report row behaved like dev (G −16 / −19 Asia, same London reverse); as an E.1 / E.3 variant it changes the anchor of a distance effect — prior < 3 % |
| stop-after-first-WIN cap on the balance fade | **skip** | F.4 showed the family's later fills are its BETTER ones (the removed trades netted +21.7R); any per-night cap removes them — prior < 3 %, and the family itself lost −39R |

## G.1 = T47.VP-X2 — reclaim as stop-tightening (stop moved to the reclaim bar's extreme instead of a flatten)

- **Role.** Stop management after the fill (a tightened stop on adverse acceptance), the source's "stop behind the
  node / exit when the reason dies" read as "do not pay the full stop once fair value has been accepted against you".
  Stage: **re-score screen** (exact on bars for a stop change on the same trade: the identity replay of
  `rescore_vpx1.py` reproduces every OFF outcome; a tightened stop can only shorten holds → the slot effect is a
  small admitted set, declared); an engine build only if the screen shows a sign in both halves in a market.
- **Definition.** On the OFF list with the F.1 `record` fields (`REC_<m>.csv`, `accept` wording, confirm 1): for a
  fired trade, from the reclaim bar b onward the stop is moved to **the reclaim bar's adverse extreme ± 1 tick**
  (short: `b.high + 0.25`; long: `b.low − 0.25`) — never farther than the original stop (if the extreme is beyond the
  original stop the stop is unchanged); the target stays 1R of the ORIGINAL R; the exit rr is measured on the
  original R (a tightened-stop loss is a fractional loss); the new stop applies from bar b+1 (bar b's own stop/target
  were already checked by the engine's order). Cousin (a): the stop moved to the **developing POC ± 1 tick** at bar b
  (short: `poc_b + 0.25`) — the source's level; cousin (b): the `recross` wording's fired set (RECX) with the primary's
  stop rule. Report row: the tightened stop applied only when the reclaim fires within 5 bars of the fill (the
  "fast" firings that carried F.1's loss).
- **Free parameter.** The buffer, fixed at 1 tick (the stop sits at the structure; cousin (a) is the other
  structure, not a buffer neighbour; a 3-pt buffer = report row).
- **Measured** per market × ALL / IS / HO: n fired, ΔR vs OFF on the fired trades (sum, q05 / q50 / q95), the fired
  trades' outcome mix under the new stop (target / tightened-stop loss / original stop / flatten), net ON = OFF + ΔR,
  per year, side split; dd of the re-scored stream per half; the mechanism split: fired trades that reached the
  target in OFF (50 Asia) → how many still reach it; fired trades that hit the stop in OFF (97) → their loss now.
- **Null.** Random-tighten null: the fired trades' (bars-to-reclaim, tightened-R-fraction) pairs reassigned at random
  to trades within half × side; each assigned trade gets its stop tightened to the same R fraction at the same bar
  offset if still open; 1,000 draws, seed 1; p = (k+1)/(D+1) ALL / IS / HO. Separates "tightening stops early helps"
  from "tightening at the reclaim helps".
- **Decision rule (screen).** ΔR ≥ 0 in IS and HO and > 0 in one, ≥ 4/7 years ≥ −0.5, p ≤ .05 pooled and ≤ .10 per
  half, cousin (a) agreeing in sign both halves → "proceed to an engine build (v0.56.0, P2-X)"; otherwise
  DID NOT PASS (screen). No PASS from a re-score.
- **Prior ~5 %** (F.1's exit at the same moments lost in every market; the fired trades' OFF losses are mostly full
  stops reached quickly, so the room for a tightened stop is the gap between the reclaim bar's extreme and the
  original stop — a few points on a 16-20-pt R).
- **Mechanics checks.** Identity replay (no tightening) 0 mismatches; 20 fired trades printed (fill, entry, original
  stop, reclaim bar, its extreme, the new stop, outcome OFF vs new) and hand-checked by code; the fraction
  `tightened R / original R` histogram; the share of fired trades where the extreme is already beyond the original
  stop (no change).
- **Power [slot].** From the null's SD: MDE G = 2.49 × SD per market × half vs 27R.
- **Definition slot [slot].** 20 trades, by code; TradingView not done.

## G.2 = T47.VP-A — stacked-level fade (setup A): count on the E.4 level-entry fills, slice if the count allows

- **Role.** Selection within the E.4 family (the A-rank subset of the first-tap level entries). Stage 0: count,
  outcome-free; slice only if ≥ 20 per half in a market.
- **Definition.** For every E.4 P fill (`runs/E4/P_<m>` trades), at the fill bar (bars ≤ the bar before the fill):
  n = number of the 12 value levels (pW, pRTH, pON, dev × VAH / POC / VAL; Wave-L `Levels`, roll-adjusted, at the
  bar before the fill) within 2 pt of the entry level, counted with multiplicity (the entry level itself counts
  once). **Keep = n ≥ 2** (the source's B / A grades: ≥ 2 overlapping levels); cousin: tolerance 4 pt; report: n ≥ 3.
- **Measured.** k per market × half; if ≥ 20 per half: n, WR, gross, net per half / year / side vs the rest of the
  E.4 fills, keep-better-than-random p (score.py on the E.4 trade list as the base). Decision rule: < 20 per half →
  UNJUDGEABLE (not widened); net < 0 both halves → DID NOT PASS (stage 0); otherwise "a sign inside a family that
  lost — a family build restricted to stacked levels would need its own PREREG".
- **Prior ~3 %** (Wave-L VP1: n ≥ 2 on 1-2 % of S6 lines; E.4's fills are AT a level, so n ≥ 2 will be commoner, but
  the family loses everywhere).

## Family count

Two entries; G.1 verdict rows Asia / London / NY-c2 (+ noc2 report) as a screen; G.2 count rows. Holm over G.1's three
p_ALL values reported beside each. After Wave G the on-disk, no-go-needed T47 list is exhausted; the remaining items
(X13, reserve looks, VP15) wait for the user.
