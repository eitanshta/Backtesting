# T48 — Backlog leftovers: morning report (2026-10-27)

**Bottom line.** After T46 and T47 were done, the three untested ideas left in `BACKLOG_RESEARCH.md` were tested
overnight. They were run the same way as the other two programs: a Fable manager pre-registered them, chose the
order and judged the results; S6's own trades were used, in all three markets and both halves. **S6 is unchanged.**

| Idea | Result |
|---|---|
| B27 — skip trades against the 20-day trend | **London: did not pass** (those trades are coin flips). **New York: almost.** Skipping them makes NY positive in both halves (+6 / +27R), but 2020-23 is not quite better than random skipping (p .103 vs the .10 limit). Logged as lead P43. |
| B29 — skip London shorts in options-expiry week | **Did not pass.** 124 trades at −9R, but no better than random in 2023-26, and 7 big losers make up 80 % of it. Too few trades to see a modest effect. |
| B33 — skip trades whose stop is wider than max(18 pt, 2 × the recent 1-minute range) | **Asia, London: did not pass** (no effect; it trims drawdown slightly). **New York: passed every pre-registered gate.** It turns NY from −38R into **+48R**, positive in both halves, no year worse, beating random skipping (p .007 / .016). The engine re-run matched exactly. |

**Why the New York pass is a lead, not a rule (P44):**
- It was found on the same 2020-26 history that every other New York idea failed on, and New York is not traded.
- Most of it is simply "NY stops wider than 18 points lose": a plain 18-point cap gives +77R of the +86R.
- The trades it keeps are the 12-18-point-stop trades. That is where bar data prices fills least exactly, so it
  needs tick data, which is blocked by the no-purchase rule.
- Next step, if you want it: one pre-registered check on fresh data (after 2026-10-02, once ~30 flagged NY trades
  exist).

**A pattern worth a decision:** New York now has three nearly independent filters that each make it positive in
both halves on the same history: T46's "draw" veto, this drift veto and this stop cap. The manager proposes
pre-registering them as one New York package, judged only on fresh data and ticks. That needs your go.

**Housekeeping:** the backlog item B33 as written (a floor of 12) turned out to do nothing, because S6 already
requires 12 points. The manager re-derived it with a floor of 18 before any result was seen. All definitions were
checked by code on your behalf (20/20 each); the TradingView visual check was not done.

**Proposed next (not started):** the NY package on fresh data; a "reason dies" exit; value-migration retest;
the second-position-slot build decision; the remaining volume-profile level ideas; the TradingView check (needs you).

Files: `PREREG.md`, `VERDICTS.md` (verdicts + closing summary), `WO1-WO4.md`, `results/`.
