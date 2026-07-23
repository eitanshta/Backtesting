# Handoff — creating & testing NEW idea batches (NQ sweep-reversion strategy)

For a fresh agent whose job is to **generate and test new ideas to improve the
deployed strategy**, using the existing optimize-research system. Read this, then
`.claude/skills/optimize-research/SKILL.md`, `research/IDEAS.md`, and `CONFIG.md`.

---

## 0. THE MINDSET (the reason this handoff exists — read first)

A **"scrapped" idea is only "scrapped AS CONFIGURED," not impossible.** Our past
batches sometimes closed an idea after only a couple of small tests. That's a bias to
correct.

- Before concluding an idea fails, test **multiple variations / formulations /
  parameterizations of its core hypothesis** — not one config. One config failing ≠
  the idea failing.
- Always **record exactly which configs were tried** in `research/IDEAS.md`, so a
  "scrap" is precise and **reopenable** (the next person knows what's left to try).
- Distinguish **"the core hypothesis fails"** from **"this implementation/params fail."**
  Only the first justifies a hard close.
- This is **NOT lowering the bar.** Keep the full discipline (§3). Open-mindedness
  means testing *thoroughly enough* before concluding and logging what's untried —
  not promoting weak results.
- **Counter-balance (don't thrash forever):** if a strong *mechanistic* reason explains
  failure across several genuinely-different variations, it's fine to close — but still
  log the untried angles. Use judgment; the cost is real-money decisions, so be honest.

**Prime example — G1 (dynamic/relative vol-gate), `IDEAS.md` "scrapped".** It was closed
after testing only a few `vol_gate_mult` values + one baseline window + a vol-relative
floor. The mechanistic reason (friction needs absolute $-movement per trade) is real and
strong — BUT these variations were **never tried** and could change the conclusion:
- a **friction-relative floor**: require R_$ ≥ k × round-trip-friction_$ (the economically
  correct generalization — ties the floor to *cost*, not vol or price).
- a **hybrid** floor/gate = `max(absolute, relative)` (keeps the friction-protection of
  the absolute floor while adapting upward in high-vol regimes).
- different baseline **windows/measures** for the gate (EWMA, %-of-price, rolling
  percentile rather than a flat mean).
- apply the dynamic gate **only above a price floor** (so it never relaxes thresholds in
  the cheap-index regime where friction kills tiny trades).
Treat G1 as **reopenable**, not dead.

---

## 1. What's deployed (the current best — beat THIS)

- **Version v0.4.1**, `config/paper_sim_nq.yaml` (+ `paper_sim.yaml` for MNQ). NQ, overnight.
- Full param rationale + evidence: **`CONFIG.md`**. In brief, the 5 ingredients on top of
  the raw sweep→breakout→touch→1R engine:
  1. `min_r_pts: 8` — skip trades risking < 8 pts (clear fixed fees).
  2. `vol_gate_pts: 7.75` — only trade when rolling 24h avg-true-range ≥ 7.75 (halves DD).
  3. `max_r_vol_mult: 2.0` — skip trades risking > 2× current vol (regime-adaptive cap).
  4. `same_side_replace: true` — a new setup replaces the pending one only if same side.
  5. `stop_mode: wick` (+`wick_stop_ticks: 1`) — **the one research-driven win so far**;
     stop at the setup candle's own far wick, not the running extreme.
- Deployed results (net of fees): 2025-26 **+134%**, 2024-25 **+94%** (OOS), 10yr +663R
  with ~half the drawdown of the old extreme stop. Numbers are regime-dependent (§4).

## 2. The system (how to test an idea)

- **Skill:** `.claude/skills/optimize-research/SKILL.md` — the full protocol (two-stage
  lifecycle, worktree-isolated sub-agents, the gate, bundling judge-rule, promotion steps).
- **Ledger:** `research/IDEAS.md` — backlog, results, scrapped record, the "what we already
  know" tail. APPEND every result here.
- **Harness:** `scripts/test_idea.py` — screens ONE config override in-engine vs the clean
  baseline across train/test/full and prints a PROMOTE/SCRAP verdict. e.g.
  `python scripts/test_idea.py --label X --set key=val [--set ...]`
- **OOS harness:** `scripts/oos_update.py` (built 2026-06-28 — verify it's committed) —
  backtests fresh unseen NQ days, accumulating a real out-of-sample track record.

## 3. The validation discipline (gate for promoting anything)

1. **In-engine, never post-hoc** — single-position substitution makes paper filters lie.
2. **Both-halves gate** — net-of-cost R ≥ baseline in BOTH train (<2026-02-01) AND test,
   strictly better in ≥1 (or equal-R + lower drawdown).
3. **Robustness re-check** — for any idea with a free proxy/parameter, re-run 2-3
   alternative formulations; if the pass hinges on one, it's an artifact (this killed A1).
4. **Fresh-data OOS** — confirm on `data/NQ_1m_prior12mo.csv` (2024-25, untouched) and
   ideally the 10yr file. (This killed A1's "directional signal"; confirmed B2.)
5. **Promote** = RULE 1 version bump + RULE 2 parity (plumb into BOTH backtest_sim AND
   paper_sim) + anchor green (`pytest -q tests/test_sim_engine.py`, +211R) + update
   `CONFIG.md` + `IDEAS.md`. See `CLAUDE.md` for RULE 1/RULE 2.

## 4. Hard-won learnings — CURRENT BEST-UNDERSTANDING, not dogma (challenge them)

Each is a working belief; the mindset (§0) says try to *break* it with a new variation.
- **WR ceiling ~53-55%; WR and net-R are coupled.** Don't chase win-rate. *(Challenge:
  an idea that changes WHICH trades, not just WR.)*
- **Pure entry filters wash out** via single-position substitution. *(Challenge: filters
  that change which-of-two competing setups, or that change the R-distribution.)*
- **Static exit levers reduce R; trailing exits are unverifiable on 1m** (intrabar bounds
  diverge — see C1, trail_mode). *(Challenge: needs tick/second data, or exits that don't
  depend on intrabar path.)*
- **Friction needs absolute $-movement → absolute floor is economically meaningful;
  relativizing both thresholds blew up the cheap-index years (G1).** *(Challenge: the G1
  variations in §0 — especially the friction-relative floor.)*
- **Regime/price-level dependent** — strong in active/high-price years, near-silent when
  NQ is low or calm (only meaningfully trades 2020+). Forward expectation ≈ +20-50%/yr in
  a typical active year, not the recent +100%. See `memory/tenyear-regime-and-absolute-thresholds.md`.

## 5. Data assets (all gitignored, in `data/`)

- `NQ_1m_12mo.csv` (2025-26, in-sample) · `NQ_1m_prior12mo.csv` (2024-25, OOS, untouched)
  · `NQ_1m_10yr.csv` (2016-26, 3.5M bars) · `NQ_1m_train.csv` / `NQ_1m_test.csv` (split
  2026-02-01) · `ES_1m_12mo.csv` (cross-instrument).
- **Databento** for new pulls (`DATABENTO` key in `.env`): GLBX.MDP3, `NQ.v.0`, continuous,
  `ohlcv-1m`. ~$1.30/yr of 1m. **WATCH THE PORTAL SPEND BUDGET** — it has repeatedly hit a
  `402 account_insufficient_funds` cap that is a *budget setting*, not the $115 balance;
  raise it in the portal before big pulls.

## 6. Seeded idea directions (the brainstorm — each with variations to try, per §0)

- **G1 reopened** (highest priority per the mindset): friction-relative floor;
  hybrid `max(absolute, relative)`; alt baseline (EWMA / %-of-price / percentile);
  gate-only-above-a-price-floor. (Goal: price-level-general WITHOUT the friction blow-up.)
- **C3 — vol-scaled target**: TP = k×vol instead of fixed 1R. Try k ∈ {1,1.5,2}, and
  vol = vol24 vs ATR-N; also a *hybrid* TP = max(1R, k×vol).
- **D1 — time-of-day sub-windows**: Asia vs Europe vs pre-NY blocks. Try gating by block,
  and separately *sizing* by block. (Filter form fights substitution — prefer the form
  that changes which-of-two or sizing.)
- **E1 — require 2 successive sweeps**; **E2 — breakout must close ≥k ticks beyond setup**
  (conviction). Try a few k; remember substitution.
- **F1 — vol-scaled position sizing** (constant $ risk) — affects $/drawdown not R; test on
  the account-sim, not just R.
- **Cross-instrument**: 6J/6E/CL looked structurally promising in the raw cross-ticker test
  (`memory/oos-and-cross-ticker-validation.md`) — re-test with proper per-instrument
  threshold tuning (their absolute floors/gates must be re-derived, NOT NQ's).
- **Direction selection** (A1/A2 closed, but the *axis* is open): a fundamentally different
  signal for picking the trade when both sides compete — but only if it survives fresh-data
  OOS (A1's "signal" was a regime artifact).

## Suggested skills to invoke

- **`optimize-research`** — the core loop for every idea batch (it IS this process).
- **`code-review`** (high) — before committing any promotion to the live config.

---
*Companion context lives in the memory files (`optimize-research-system`,
`tenyear-regime-and-absolute-thresholds`, `oos-and-cross-ticker-validation`,
`goal-60pct-winrate`) and `CONFIG.md` / `IDEAS.md` / `CLAUDE.md`. This doc references
them rather than repeating them.*
