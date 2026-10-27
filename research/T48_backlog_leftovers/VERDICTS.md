# T48 — verdicts (written by the Fable work manager, one entry at a time, in PREREG §4 order)

Base S6 per-market cells, window 2020-01-01 → 2026-10-01, phantom identity (G = −Σ net R of flagged trades), rules in
`PREREG.md`. Each verdict: `T48.<id> / MARKET: PASS | DID NOT PASS | UNJUDGEABLE — definition D, base S6, window W:
<numbers>. MDE: … Definition status: … Role: … Not tried: … Next: …` + one plain sentence for the user.

## Gate record (filled from WO#1 before any scoring)

| entry | definition confirmed (who / date / k of 20) | power label per judged market, full-rule MDE G | base / cross-checks |
|---|---|---|---|
| T48.1 B27 | main session on the user's behalf, by code / 2026-10-27 / 20 (NY) + 20 (London); visual check not done | London sign row (60.2R); NY sign row (not reached — planting design cannot move the kept set) | NY-c2 identity byte-exact at v0.53.0+1587e77; against20 ⇔ T37 size_raw 0.5 on 100 % |
| T48.2 B29 | same / 20 (London) | London underpowered (37.2R ≈ .34 R/t ≈ 17 WR pts) | flag rows identical to T37.D pooled.csv opex_short (81) |
| T48.3 B33 | same / 20 (London) + 20 (Asia); vol24 = 1,440 TRs ending AT the fill bar | Asia underpowered (46.8R); London underpowered (52.0R); NY sign row (not reached); cap24 Asia sign-only (IS k 16) | cap18 counts 9/9 as expected; Jaccard vs T37.A arm-time phantoms flag12 .93-.96, flag18 .50-.64 |

Ruling (PREREG §7): the battery runs as a screen. Sign rows and underpowered cells: a non-pass is uninformative below
the MDE; only a stage-2 PASS with its cousin counts, and then as a reserve lead. Base and T37 origin lists are the
same trades (0 differing rows, 6 pairs). No outcome was read in WO#1 (commit 3c4ee1c).

## Verdicts

(none yet — WO#2 scores T48.1 first)
