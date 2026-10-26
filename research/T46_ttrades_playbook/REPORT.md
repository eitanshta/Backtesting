# T46 — TTrades playbook: morning report (2026-10-27)

**Bottom line.** We took TTrades' 10 most-viewed videos, turned them into 18 testable rules, and tested every one
that could be tested on 1-minute bars. **33 pre-registered tests, 0 passed.** S6 is unchanged and still the best
config. An independent audit re-checked the work and found it sound (7/7 checks). Three engine options were added
for the tests, all OFF by default, and S6 reproduces exactly with them in place.

## What was done

1. **Transcripts → playbook.** Downloaded the transcripts of the 10 most-viewed videos (Daily Bias, A+ Entry
   Checklist, Liquidity, Silver Bullet, two Order Block videos, Killzones, CISD, Power of 3, FVG). Three Fable
   agents each took a theme and wrote testable rules → `PLAYBOOK.md` (18 entries).
2. **A Fable manager ran it like the earlier batteries:** wrote the rules down before any result was seen,
   chose the order, judged each result against its pre-registered pass rule. I built and ran everything.
3. **Every test, every market (Asia / London / New York), both halves** (2020-01 → 2023-06 and 2023-06 → 2026-10),
   against a random-veto null, with a neighbouring "cousin" wording, an engine re-run that must match exactly,
   and a check that each rule only uses information available at the setup candle (0 leaks found anywhere).

## Results, in plain words

| # | Rule from the videos | What happened on S6 |
|---|---|---|
| B2 | A one-tick sweep is not a real raid | One-tick sweeps trade like every other setup. No gain. |
| C3 | A gap closed past its midpoint is "used up" | Those trades are ordinary (Asia slightly better). No gain. |
| A3 | Power of 3: don't trade inside the range / against the expansion | Asia loses good longs; London's "against" trades are slightly better. No gain. |
| A1 | Previous day's close sets the bias | Asia's counter-bias trades are its *better* ones. No gain. |
| A2 | Which of yesterday's high/low was taken today | Nothing in Asia/London. **New York: first rule ever to make NY positive in both halves** (+15.5 / +0.7R) — but the second half is no better than random. Lead, not a rule. |
| C1 | Silver Bullet hour (NY 10-11) | That hour *loses* in both halves (−18R). The presenter's own 45 days: S6 went 3 wins / 4 losses there. |
| B4 | Order block must have a full-bodied candle | Nothing in Asia; in London the full-bodied ones are the *worst*. |
| A5 / A4 | Weekly bias; sell above / buy below the day's open | Too few trades to judge. Asia "sell above the open" is strongly *reversed*. |
| B1 | Enter at the order block's open instead of S6's line | **Clearly worse everywhere** (Asia +22 vs +72R, London +6 vs +51R). S6's own line is the better level. |
| C4 | The setup must be the candle that raids the previous hour | Reversed in London: that candle *loses*; the best trades come 1-5 minutes after the raid. |
| C2 | A broken gap flips role (inverted FVG) | Adds ~30 % more trades in Asia/London that are coin flips. In New York, trading *only* inverted-gap setups: +23.8R, positive both halves (lead). |
| C6 | Hold trades past the window close | Asia: −1.8R overall (better in one half, worse in the other). London held into NY: worse. |

## The three patterns that kept showing up (all post-hoc — leads, not rules)

- **London likes the stretched setup.** In nine different wordings, the trades the ICT rules would cancel were
  London's *better* ones. It's the same signal T44/T45 found earlier. Its one pre-registered test failed, so it
  stays unproven; only fresh data (after 2026-10-02) can settle it.
- **Asia's edge is its longs.** Shorts are weak in every state; "sell premium / buy discount" is reversed on every
  anchor (the open, and — from T47 — the POC, VWAP, range midpoint).
- **New York points the ICT way but never pays.** Three rules (A2 draw veto, C4 fresh raid, C2 inverted-gap only)
  made NY positive in at least one half; none beat random in the second half.

## How we know the testing was done properly

- Independent audit, separate code: reserve never loaded; version stamps exact; re-scored three tests from scratch
  with a different random seed (within ±.02); recomputed 40 flags from the raw candles (0 mismatches); re-ran an
  engine confirmation byte-for-byte; all arithmetic identities hold. Details: `wave3/AUDIT.md`.
- One mistake of mine was caught by the checks and fixed before any number was used (a research config with an
  empty trading day; C6's London row only). It's recorded in `wave3/VERDICTS.md`.
- Caveat that applies to everything: each test could only see a large effect (≈ 11-18 win-rate points). A
  "did not pass" means "no large effect", not "proven useless".

## Decisions for you

1. **Do nothing new — start the S6 forward test** (the manager's recommendation).
2. **One look at fresh data** (needs your go; pre-registered in `wave3/PREREG.md` §2, one look each):
   (a) New York package: inverted-gap setups only; (b) London: T44's "large opposing hourly run" keep-only rule.
   Both are cheap once 1-3 months of post-2026-10-02 data exist.
3. Trader questions raised (Q20-Q23): what counts as a real sweep; does a doji break an order block; which candle
   of an OB series to use.

Files: `PLAYBOOK.md`, `wave1/`, `wave2/`, `wave3/` (each with `PREREG.md` and `VERDICTS.md`). Commits f97553c → 8acdc62.
