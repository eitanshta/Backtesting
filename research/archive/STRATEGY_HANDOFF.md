# Strategy handoff — NQ overnight sweep-reversion

**Purpose of this doc.** Give a capable outsider (human or agent) enough context to
propose *new, non-redundant* ideas for improving this trading strategy. It explains
(1) what the strategy is and exactly how the code executes it, (2) the deployed config
and what every parameter does in the code, (3) everything we *added* after testing,
(4) everything we *tried and scrapped* — and *why*, (5) what is therefore already
**mapped/closed**, and (6) the **open frontiers** we have *not* explored. If you only
read for one thing, read §7 (closed) and §8 (open) — that is where a fresh idea has to live.

> **Scope & honesty rules.** This is a personal-use strategy that trades real money.
> It does not need to scale, but it must be *accurate and report exactly what it did*.
> Numbers below are net-of-cost R (NQ economics) and are all traceable to `CONFIG.md`,
> `research/IDEAS.md`, `src/version.py`, or the memory files. Where a result is
> regime-dependent, that is stated — do not read a headline number as a forward promise.

---

## 0. Orientation — where the source-of-truth lives

| File | What it holds |
|---|---|
| `CONFIG.md` | The **proven deployed config** + per-param OOS evidence + candidate ledger (promote/reject). |
| `research/IDEAS.md` | The **lab notebook**: every idea, its result, and the "what we already know" tail. Append-only. |
| `research/idea-batch-handoff.md` | The **mindset** for testing ideas (a "scrap" is "scrapped-as-configured", reopenable). |
| `src/state_machine.py` | The **signal engine**: setup → breakout → replace → arm/reject. Shared by backtest & live. |
| `src/sim_engine.py` | The **fill/exit simulator**: touch-fill, SL-before-TP, session flatten, vol24. Shared by backtest & live. |
| `src/version.py` | `STRATEGY_VERSION` (single source of truth) + the full changelog v0.1.0 → v0.4.3. |
| `config/paper_sim_nq.yaml` | The deployed NQ config (full-size). `paper_sim.yaml` is the MNQ mirror. |
| `scripts/backtest_sim.py` | Backtest driver (drives the shared engine). `scripts/paper_sim.py` = live driver (same engine). |
| `scripts/test_idea.py` | The **idea screener**: one config override, in-engine, train/test/full, prints PROMOTE/SCRAP. |
| `scripts/oos_update.py` | The **forward OOS harness**: pulls fresh unseen NQ days and accumulates a real out-of-sample record. |
| `.claude/skills/optimize-research/` | The skill that runs the whole test-an-idea protocol. |
| `mtls_v1_spec.md` | **Historical only** — the original QQQ/backtrader spec. The live system diverged from it (see §1.5). |

Two non-negotiable project rules (from `CLAUDE.md`), because both were violated and caused real bugs:
- **RULE 1** — bump `STRATEGY_VERSION` (the constant, not just the changelog) before any run after a code change. `-dirty` runs are drafts.
- **RULE 2** — backtest and live MUST share the same engine + config. Any new engine option must be read from config and passed into `PaperSimEngine(...)` in **both** `backtest_sim.py` and `paper_sim.py`, or neither. If one side reads a key the other ignores, the backtest no longer predicts live.

---

## 1. The strategy

### 1.1 The edge, in one sentence
On 1-minute index-futures candles **outside** NY cash hours, **fade a liquidity sweep**:
when a candle closes beyond the prior candle's extreme (a stop-run), bet that price
reverts, entering on a retest of the sweep candle's own level, risking to a structural
stop and targeting **1R**. It is a **mean-reversion / fade-the-extreme** edge, symmetric
long and short, **one position at a time**.

### 1.2 The exact signal lifecycle (`src/state_machine.py`)
State is single-track: `None | ("SETUP", st) | ("PENDING", st)`. Per completed bar, in this order (`on_bar`, lines 106-229):

1. **Session guard** (`state_machine.py:114-120`). A gap > 90 min (`SESSION_GAP_MIN`) or a bar outside the session clears all state (`reset`). No cross-session carry of setups.
2. **Sweep detection** (`sweep_of`, lines 51-57). `close < prev.low` → **long** setup; `close > prev.high` → **short** setup. (Close-vs-prior-extreme, *not* close-vs-close.) This is a *reversion*: a close below the prior low arms a **long**.
3. **Setup install** (lines 211-227). The sweep candle becomes the setup. `line` = its **high** (long) / **low** (short) — the retest entry price. Frozen at install: `ext` (running extreme, seeded to the sweep candle's far side), `setup_wick` (the sweep candle's *own* far wick — low for long, high for short — used by the wick stop), `setup_dt`.
4. **Breakout** (lines 134-198). While in SETUP, a later candle that **closes back through `line`** (close > line for long) confirms the breakout and **arms** a PENDING entry. The breakout bar is *consumed* (no same-bar re-setup). Between install and breakout, `ext` tracks the running structural extreme (lines 137-142).
5. **Stop / R / TP computation at arm** (stop/R/TP `state_machine.py:146-175`, rejection filters `:176-189`). Stop depends on `stop_mode` (see §2). `r = |line − stop|`; **TP = line ± r (always 1R)**. The arm is then **filtered**: rejected if `r < min_r_pts`, or `r > max_r_pts` (if set), or `r > max_r_vol_mult × vol24` (if set), or by `extra_arm_filter`/`overext_filter` (research options, off). A rejected breakout emits `rejected` and clears state; an accepted one emits `armed` → PENDING.
6. **Touch / fill** (lines 124-132). While PENDING, if the bar's range **touches `line`** (low ≤ line for long), it emits `touch` — the fill. (Live: a resting limit order at the line.)
7. **Replace** (lines 200-227). A *newer* sweep before the fill **replaces** the setup/pending. With `same_side_replace=true`, only a **same-side** sweep replaces; an opposite-side sweep is ignored and the incumbent lives on (lines 207-212).

### 1.3 The fill / exit simulator (`src/sim_engine.py`, `PaperSimEngine`)
The touch/`armed` events feed a **single-position** fill simulator that resolves the bracket against candle OHLC exactly as the backtester does — so a *live delayed* feed can't corrupt P&L (a late candle just means we act late; the OHLC and therefore P&L are exact). Key mechanics:

- **Open on touch** only if flat and we didn't just close a position on this same bar (`_on_touch`, lines 231-243) — mirrors a real single-contract bot.
- **Exit resolution** (`_walk_one`, lines 156-203, and the fill-bar check in `_open`, 255-271):
  - **SL is checked before TP** on every bar (pessimistic; ties go to the loss).
  - Session gap > 90 min → flatten at the **prior** bar's close; leaving the session → flatten at **this** bar's open.
  - `MAX_HOLD_BARS = 480` (8h) cap → flatten at close.
  - SL books exactly **−1R**, TP exactly **+1R** (stop & tp are 1R by construction); session/hold flattens book the marked-to-market fraction.
- **vol24** (lines 113-123): the rolling mean **true range** over the last `VOL_WIN = 1440` bars (~24h), valid only after `VOL_MIN_SAMPLES = 200` bars (else returns 0 → gates/caps can't judge → they *allow*). This single number drives both the vol-gate and the vol-relative cap.
- **The vol-gate is applied here at fill time** (`_on_touch`, lines 239-242), not in the state machine: if `vol24 < vol_gate_pts` the touch is `gated` (skipped), not traded.

### 1.4 Instrument, session, economics
- **Instrument:** NQ (full-size E-mini Nasdaq-100, **$20/pt**). MNQ is the micro mirror but is marginal/negative after fees — the proven edge is NQ (and ES).
- **Session:** overnight only, **16:00–09:30 ET** (outside NY cash hours). This is the validated regime; all NQ backtests were overnight.
- **Friction used in all tests:** **$2.86/round-turn commission + 1 tick slippage**, `risk_pct = 0.5%`. Break-even is sensitive to commission — this edge is thin per-trade (~+0.057 R/trade at extreme, ~+0.06–0.08 at wick) and lives or dies on cost.
- **Core constants:** `tick = 0.25` (instrument-fixed) and `min_successive_sweeps = 1` — but note the latter is only the *current value*: raising it to ≥2 (idea **E1**) is a **proposed, never-tested** setup-formation lever, not a settled constant (see §8).

### 1.5 How the live system differs from the original spec & from the trader
- **vs `mtls_v1_spec.md`:** that was QQQ / RTH / backtrader / fixed-dollar sizing. The live system is a rewrite: NQ futures, overnight, a custom streaming single-position engine, structural stops. Treat the spec as historical background only.
- **vs the source trader (`memory/strategy-trader-definition.md`):** the trader's real stop is the *closest swing high/low* (implemented as `stop_mode="swing"` but **not deployed** — it lost to `extreme`/`wick` in backtest); the trader does **not** replace a setup after the break (our code still can cancel a waiting entry on a newer sweep — `pending_replaced`); and the trader sometimes books partial/early exits by feel (our code is strict 1R). These are known, deliberate divergences: we optimize backtested net-R, the trader is inspiration.

---

## 2. The deployed config — every parameter, what it does, how it works in code

Deployed in `config/paper_sim_nq.yaml`, read into the engine by `backtest_sim.run()` (`backtest_sim.py:47-83`) and identically by `paper_sim.py` (RULE 2). Every value below is individually OOS-justified — added one at a time and kept only if it helped or was neutral on net-of-cost R in **both** halves of the train/test split.

| Param | Value | One-line role |
|---|---|---|
| `stop_mode` | `wick` | Stop at the setup candle's **own far wick** ± `wick_stop_ticks` (a tighter structural stop than the running extreme). |
| `wick_stop_ticks` | `1` | Ticks beyond the setup-candle wick. |
| `min_r_pts` | `8` | Reject any setup risking < 8 pts. |
| `vol_gate_pts` | `7.75` | Only take a fill when `vol24 ≥ 7.75`. |
| `same_side_replace` | `true` | A newer sweep replaces the setup only if it's the **same** side. |
| `max_r_vol_mult` | `2.0` | Reject setups with `R > 2.0 × vol24` (regime-adaptive risk cap). |
| `tick` | `0.25` | Instrument tick (core constant). |
| `min_successive_sweeps` | `1` | Sweeps in a row required to install a setup (*currently* 1; raising to ≥2 = untested idea E1, §8). |

### 2.1 `stop_mode = "wick"` (+ `wick_stop_ticks = 1`) — the one research-driven win
- **What it does:** at breakout, the stop is placed just beyond the **setup (sweep) candle's own far wick** ± `k` ticks — long: `setup_wick − k·tick`; short: `setup_wick + k·tick` — instead of at the running `[setup..breakout]` extreme (`stop_mode="extreme"`, the old default that the +211R anchor test pins).
- **In code:** `state_machine.py:146-176`. `setup_wick` is frozen at install (line 222): the sweep candle's low (long) / high (short), so it can't drift like `ext`. `wkstop` overrides the extreme-based stop when `stop_mode=="wick"` (lines 150-154). `r = line − stop`, `tp = line + r`.
- **Why it's better (mechanism):** a tighter stop → smaller R → a closer 1R TP that's hit more often, **and** the `min_r_pts` floor then trims the widest, lowest-conviction setups. It's the mirror image of the scrapped B1 (widening the stop *hurts*): for a fade-the-extreme system that enters *at* the extreme, tightening helps and widening hurts.
- **Why it's trusted:** promoted only after it held in **both halves of two independent years** (in-sample 2025-26 train +29.5 / test +38.6 R vs extreme; out-of-sample untouched 2024-25 train +8.7 / test +40.3 R), with lower drawdown, and positive even at `min_r=0` (intrinsic, not a floor artifact). Full 12mo: **+268.4R vs +206.4R** for extreme; WR 53.3 → 54.2%. Over 10yr: **+663R vs +495.5R**, drawdown halved (91R → 46R).

### 2.2 `min_r_pts = 8` — the R-floor
- **What it does:** rejects any breakout whose risk `r < 8` points.
- **In code:** `state_machine.py:176-177` (`ok = r > 0 and r >= self.min_r_pts`; reason `below_floor`).
- **Why 8:** lower floors (e.g. 6) win on train but are the **worst** on test — they overfit. 8 is the robust choice and the best risk-adjusted (lowest drawdown). It also does **economically-correct** work: it guarantees enough absolute $-movement per trade to clear fixed ~$5–8/RT friction (see §7.5 — this is why cheap-year "no trades" is partly *correct*, not a bug).

### 2.3 `vol_gate_pts = 7.75` — the volatility floor
- **What it does:** at fill time, skip the trade if `vol24 < 7.75`.
- **In code:** `sim_engine.py:239-242` (emits `gated`). `vol24` = rolling-24h mean true range (`sim_engine.py:113-123`).
- **Why:** train-critical (+51R on train vs off) and it **halves drawdown**. Without it, the strategy trades in dead regimes where the reversion doesn't pay for costs. Its value is its **lower bound only** — capping the *upper* side (D2) throws away profitable high-vol reversions.

### 2.4 `same_side_replace = true`
- **What it does:** an opposite-side sweep does **not** cancel the current setup/pending; only a same-side sweep (or a cleared slate) replaces it.
- **In code:** `state_machine.py:207-212` (`blocked = same_side_replace and cur_side is not None and cur_side != side`).
- **Why:** better net-R in **both** halves (with the gate on). Keeps a valid setup alive through opposite-side chop instead of flip-flopping.

### 2.5 `max_r_vol_mult = 2.0` — the vol-relative risk cap
- **What it does:** reject a breakout whose `R > 2.0 × vol24`. A *relative* cap, not an absolute one, so it adapts to regime (in high vol, R scales up across the board and a fixed cap would reject everything).
- **In code:** `state_machine.py:180-183` (reason `above_vol_cap`; `vol_fn` is wired to `PaperSimEngine.vol24`, `sim_engine.py:99`). If `vol24 ≤ 0` (warmup) it can't judge → allows.
- **Why:** **neutral net-R, strictly lower drawdown in both halves** — the "R-or-drawdown" promotion path. It clips the fat-tail wide-R trades without touching the edge.

### 2.6 The config→engine plumbing (and RULE 2)
`backtest_sim.run()` merges `cfg["strategy"]` with any override and constructs one `PaperSimEngine` (`backtest_sim.py:66-78`), which constructs the shared `SweepStateMachine` (`sim_engine.py:97-102`). `paper_sim.py` reads the identical keys and builds the identical engine. **Every engine lever must be plumbed into both** — this is why research levers (`overext_filter`, `be_r`, `trail_*`) are wired through both files even though they default OFF.

### 2.7 Position sizing (F1) — the LIVE money-management policy, not an engine change
- **The rule:** size each trade to a **constant dollar risk**: `contracts = round(risk_budget_$ / (R_pts × $/pt))`. Because R varies per setup, a flat-1-contract book over-bets wide-R trades (where the big swings cluster) and makes the $-curve lumpy.
- **In code:** reporting/sizing only, in `src/perf.py`, exposed via `backtest_sim --risk-per-trade-usd / --contract-cap`. **The R-stream is byte-identical** — WR, net-R, R-drawdown are unchanged; it does not touch the engine, so there is no `paper_sim` parity to do.
- **Why:** at equal $-exposure, constant-$ cuts **max-$ drawdown ~20-23%** in both halves (train 11.2→8.6%, test 8.6→6.8% of peak). It's a **variance/drawdown** win, **not** a WR or edge win. Apply the constant-$ rule when sizing real orders.

---

## 3. How an idea is tested (the discipline you must satisfy)

An idea is only real if it survives this gate. All screening is on **NQ**, net-of-cost R.

1. **In-engine, never post-hoc.** The book is single-position, so a filter that "removes bad trades" in a spreadsheet usually does *nothing* live — the freed slot just takes the next setup (**substitution**). Every idea is judged by re-running the real engine with the override ON vs OFF (`scripts/test_idea.py`).
2. **Both-halves gate** (`test_idea.py:133-146`). Split at **2026-02-01** (train = first 8mo, test = held-out last 4mo). **PROMOTE** iff net-R ≥ baseline in **both** halves (within `tol_r = 5R`) **and** either strictly better net-R in ≥1 half, **or** neutral net-R in both with strictly lower drawdown in **both** (the vol-cap path). **SCRAP** if it regresses net-R in either half or improves nothing.
3. **Robustness re-check.** Any idea with a free proxy/parameter must be re-run in 2–3 alternative formulations; if the pass hinges on one choice, it's an artifact. (This is what unmasked A1.)
4. **Fresh-data OOS** — the decisive step. Re-confirm on `data/NQ_1m_prior12mo.csv` (untouched 2024-25) and ideally `data/NQ_1m_10yr.csv`. This **killed** A1 and E2 (both inverted on the fresh year) and **confirmed** B2.
5. **Promote** = version bump (RULE 1) + parity into both drivers (RULE 2) + anchor test green (`tests/test_sim_engine.py`, +211.0R, uses `stop_mode="extreme"`) + update `CONFIG.md` + `IDEAS.md`.

**Baseline to beat.** Post-B2 the baseline *is* the deployed wick config (`test_idea.py` loads `paper_sim_nq.yaml`). The historical extreme-stop reference is full **+206.4R / dd 39.0R / 53.3% WR** (train +54.1 / test +151.4). Magnitude is regime-dependent — the headline leans on a hot test window; de-risked forward expectation is ~+20-50%/yr in a *typical* active year, **not** the recent +100%.

**Data assets (all in `data/`, gitignored):** `NQ_1m_12mo.csv` (2025-26 in-sample), `NQ_1m_prior12mo.csv` (2024-25 OOS untouched), `NQ_1m_10yr.csv` (2016-26, 3.5M bars), `NQ_1m_train.csv`/`NQ_1m_test.csv` (split 2026-02-01), `ES_1m_12mo.csv` (cross-instrument), `NQ_1m_oos.csv` (growing forward record). New pulls via **Databento** (`GLBX.MDP3`, `NQ.v.0` continuous, `ohlcv-1m`; watch the portal *budget* cap, not just the balance).

---

## 4. Everything we ADDED after testing (the promotions)

The deployed strategy is the raw sweep→breakout→touch→1R engine **plus** these, each earned through the §3 gate:

| Addition | Version | What it did | Evidence |
|---|---|---|---|
| **R-floor `min_r_pts=8`** | baseline (v0.1.0) | Rejects sub-8pt-risk setups | Robust across halves; lower floors overfit train & fail test; clears fixed friction |
| **vol-gate `vol_gate_pts=7.75`** | baseline (v0.1.0) | Skips fills in low-vol regimes | Train-critical (+51R), halves drawdown |
| **`same_side_replace=true`** | baseline (v0.1.0) | Opposite sweeps don't cancel the setup | Better net-R in both halves |
| **vol-cap `max_r_vol_mult=2.0`** | v0.1.0 (re-validated v0.1.4) | Rejects R > 2× vol24 | Neutral net-R, lower drawdown both halves (the "R-or-DD" path) |
| **B2 wick stop `stop_mode=wick`** | **v0.4.0** | Tighter structural stop at the setup-candle wick | **First research-driven improvement.** Held both halves of two independent years; +268.4R vs +206.4R (12mo); +663R vs +495.5R (10yr), half the drawdown |
| **F1 constant-$ sizing** | v0.4.2 | Sizes each trade to fixed $-risk (reporting/live policy) | R-stream byte-identical; ~20-23% lower max-$ drawdown at matched exposure |

Everything else in the changelog (v0.1.1-v0.1.3 analysis tooling, v0.2.0 version-plumbing fix, v0.3.0 the optimize-research system + honest trailing primitive, v0.4.1 account sim, v0.4.3 the OOS-pull ops fix) is **infrastructure**, not a strategy change. The anchor stays +211.0R throughout because every new lever defaults OFF.

---

## 5. Everything we TRIED and SCRAPPED (with the reason — do not re-run these as-is)

Grouped by axis. Each was tested one-at-a-time, in-engine, against the baseline. "OOS-inverted" = passed in-sample but flipped sign on the untouched year (the A1 fingerprint — a regime artifact, not an edge).

### 5.1 Direction / selection-at-contention (when two opposite sweeps compete)
- **A1 trend-aligned tiebreak** — pick the trend-aligned side when both sides are executable. In-sample it looked real (even a clean counter-trend *mirror*), but **OOS-inverted** on 2024-25 (full −108R, the exact opposite of its +37R in-sample). **Closed.**
- **A2 / A4 tighter-stop (better-R) tiebreak** — train +21.4 / test −47.6, the same overfit signature, in both R-formulations. **Scrapped.**
- **A3 trend *filter*** (all trades, not a tiebreak) — test −66.8R; it *destroys* edge: demanding trend-alignment blocks the counter-trend reversions that ARE the edge. **Trend is the wrong axis for a reversion system.**
- **A5 higher-volume selection** — train +3.8 (noise) / test −47.4; the lower-volume mirror *also* hurts both halves → no directional info, pure churn. **Scrapped.**
- **Net:** the selection-at-contention axis is **closed across three orthogonal signal families** (trend, R-geometry, volume). Both competing sweeps are ~54% setups; swapping which you take just trades one coin for another plus churn.

### 5.2 Stop placement
- **B1 ATR-widened stop** (extreme ± k·ATR) — −60 / −144R both halves, every multiplier. Widening is the wrong direction. **Scrapped.**
- **B2 wick stop** — **PROMOTED** (§4). Tightening is the right direction.
- **B3 wick-buffer scaled to candle size** (`wick_stop_frac`) — every frac/mode regresses the test half; monotonic damage (net-R +268→+50 as frac 0.10→0.33). Any candle-proportional buffer just *widens* the flat 1-tick wick. **Scrapped.** → The stop-tightness axis is now **mapped**: B1 widen−, B2 flat-1-tick-wick=sweet spot, B3 scale−.
- **swing stop** (`stop_mode="swing"`, the trader's real rule) — −6.1 / −18.2R vs extreme, worse both halves. Implemented and available, but not deployed.
- **B4 sweep-origin stop / B5 multi-sweep anchor** — *proposed, never tested* (see §8).

### 5.3 Exit
- **C1 trailing stop** — **unverifiable on 1m data.** The intrabar path is unobservable; the honest `adverse` (worst-case) bound = −270R while the optimistic `lagged` bound = +180R — a ~450R swing decided by an assumption OHLC can't resolve. Not promotable without tick/second data. (The engine now carries an honest trailing primitive, default OFF, with both bounds exposed via `trail_mode`.)
- **C1 swing-to-swing target** (extend TP to the nearest opposing swing) — the one untested *exit* lever; **hurts everywhere** (12mo test −34R, fresh-OOS −28R, 10yr +663→+559R). Extending the target lowers WR (reversions bounce partway, not to the full pool) and the bigger wins don't compensate. **1R is hard to beat.**
- **C2 partial + breakeven runner** — WR jumps to ~78% but net-R **drops** (−25.6 / −20.4R). Cutting winners to a fractional partial while losers stay full −1R wrecks the symmetric ±1R distribution (+ a 2nd commission). **Scrapped.**
- **C4 time-stop** — near no-op by N=60 (+1.8 / +1.5R); tight N just bleeds R. **Scrapped.**
- **C3 vol-scaled target** `TP = max(1R, k·vol)` (only extends, never clips) — *proposed, never fully tested* (see §8).

### 5.4 Regime / thresholds / WR
- **D2 two-sided vol band** (cap the upper vol side) — best train ceiling gives test −21R; high-vol reversions are *profitable* here. **Scrapped.** (The vol-gate's value is its lower bound only.)
- **be_r breakeven stop** — raises WR ≤1.6pt, reduces net-R every time. Confirms WR↑ and net-R are coupled. **Scrapped** (kept as an OFF option).
- **overext entry filter** — looked like +WR post-hoc (52.5→56%), but **washed out in-engine** (WR stayed ~53%, net-R cut proportionally) — the canonical substitution failure. **Scrapped** (kept as an OFF option).
- **E2 breakout-confirmation** (close ≥k ticks beyond setup) — screened as a genuine both-halves WR win (K4 train +24.1 / test +10.8, WR→55.1%, *not* a substitution washout — R/trade rose as trades fell), then **OOS-inverted** on 2024-25 (train +24.1→−11.8). The most sobering result: even a 1-parameter entry-conviction rule manufactures an in-sample both-halves mirage. **Scrapped.**
- **G1 relativize both thresholds** (dynamic vol-gate + vol-relative R-floor) — tested from the **low-price** side over 10yr: relativizing **blew up** the cheap years (2016-19 full −3228R, 56-57% WR — the small-R + friction trap). The absolute floor is doing economically-correct work. **Scrapped from the low side.**
- **G1 high-price hybrid floor** `min_r = max(min_r_pts, k·vol24)` + "stop-trading" circuit breakers (daily-loss stop, trade-cap, cooldown, trend-gate) — built to fix the June over-trading blow-up (§6). Every K that cuts June **guts** the in-sample winners and fresh-OOS; the breakers cut the mean-reversion recoveries more than they save the bad month. **The bad-regime losing trades are the same high-vol/high-price/small-R trades that make the profit — price/vol can't separate them.** **Scrapped.**
- **G2 friction-relative R-floor** `R_$ ≥ k·friction_$` — economically correct and price-level-agnostic, but at today's prices it reproduces the absolute floor **bit-for-bit** (the vol-gate fires first anyway). **Sound but behaviorally neutral** — no perf reason to deploy.

### 5.5 Meta / machine-learning / alternative data derived from 1m
- **H1 calibrated win-probability model** (logistic/GBM on 10yr labeled trades) — walk-forward OOS **AUC 0.518** on basic features (greenlight bar was ≥0.55); a real but faint +3.8pt top-vs-bottom quintile spread. Gating is dead at this signal; sizing is marginal over F1. **Killed** (reopenable only with genuinely richer *data*, not more 1m-derived features).
- **H2 5m-derived features** — OOS AUC 0.517 (no gain); the only separating feature (`m5_atr`) correlates 0.57 with vol24 → redundant. A 5m candle is a lossy aggregation of its five 1m candles — **no new information**, by construction. **Killed.**
- **H3 setup_momentum** (# same-side replacements before breakout) — WR by build-up depth is flat/non-monotonic; replacement depth carries no signal (even though 71.5% of fills build up ≥1). **Killed.**
- **Activity-density probes** — 15m/30m setup/swing density is **not** a vol proxy (corr ~0.02) and adds no OOS signal. **Dead.**
- **Long/short WR asymmetry** — short beats long +2.8pt overall (2020-26) and in 5/7 years, but **flips** in 2024 (the untouched OOS year) → non-stationary, the A1 signature. The most interesting directional finding, *not cleanly bankable*; testable only as a substitution-proof **sizing** tilt through the full gate.
- **Swing-penetration feature** — deeper penetration beyond a swing = *worse* fade (it's the continuation-vs-reversion signal); washes out as a filter via substitution. Closes the swing/level angle on the *entry* side.

---

## 6. The live/forward situation (a STANDING risk you should know)

The first forward OOS month (`oos_update.py`, unseen 2026-05-31→06-30, NQ ~30k) was the **worst month on record by ~4×**: 981 trades, 47.3% WR, −71.9R (vs worst prior month −19.2R; −3.7σ). Diagnosed:
- **Not** a data artifact and **not** caused by any accepted config change (ablation: extreme is *worse* than wick even here; B2/F1 did not cause it).
- **Cause = price-level over-trading.** The absolute thresholds (`min_r=8`, `vol_gate=7.75`), calibrated at NQ ~10-15k, are ~2-3× too **loose** at 30k → **37 trades/day** (most ever; bad historical months had only 139-273 trades *total*, because low price/vol naturally throttled them). The strategy lost its natural brake and fed a record trade count into a violent trend month (reversion-hostile).
- **The threshold flaw cuts both ways:** too **tight** at low price (cheap-year zero-trades) and too **loose** at high price (over-trading). Scaling thresholds up rescues June (`min_r=24` → −15R, a normal bad month; ×3 both → +2.8R / 55% WR / 29 trades) — but §5.4 G1-high-price showed **no static or hybrid threshold** does this without gutting the winners, because the bad trades and the good trades are indistinguishable on price/vol.
- **Conclusion so far:** the −36% tail is the structural *price* of the +100%/yr returns. Honest responses on the table: **F1 sizing** to make the tail survivable, **accept it**, or **new data** (order-flow / cross-asset) to separate good vs bad high-vol regimes.

---

## 7. What is therefore MAPPED / CLOSED (don't waste an idea re-discovering)

1. **WR has a structural ceiling ~53-55%.** In a symmetric ±1R single-position book, WR and net-R are **coupled** — you cannot buy net-R with win-rate. Ideas aimed purely at raising WR are dead ends. *(Refinement: this is a 1m-OHLCV-signal / this-structure ceiling, not a law of nature — see §8.)*
2. **Pure entry filters wash out** via single-position substitution — unless they change *which-of-two competing* setups is taken, or change the *R-distribution*. (overext, A3.)
3. **Selection-at-contention is a closed axis** across trend (A1), R-geometry (A2/A4), and volume (A5). Signals that mirror in-sample invert OOS; signals that don't mirror are churn. Only a *fundamentally new mechanism* (not another proxy) could reopen it.
4. **Stop placement is mapped & tapped.** B1 widen−, B2 flat-1-tick-wick = sweet spot (deployed), B3 scale−. Don't propose more buffer-width tweaks.
5. **Static exit levers reduce R; 1R is hard to beat.** Trailing (C1) is unverifiable on 1m; swing-target and partials hurt. The only *open* exit territory is *adaptive* targets that don't depend on the intrabar path (C3).
6. **Relativizing the absolute thresholds fails on both regime extremes** (G1 low-price friction blow-up; G1 high-price can't-separate). The absolute floor is economically meaningful (clears fixed friction).
7. **1m-OHLCV + derived features carry no exploitable win-prediction signal** (H1/H2/H3, density). New *features* off the same feed don't surface signal — only a different *data feed* could.
8. **The edge is instrument-specific.** It works on **NQ + ES** (large-cap index), fails on RTY/YM/SI/HG. 6J/6E/CL looked structurally promising in raw cross-ticker tests (good WR, 13/13 +months) but are **not friction-tuned** — see §8.

---

## 8. OPEN FRONTIERS — where a genuinely new idea can live

These are the directions we have **not** meaningfully explored, or explicitly flagged reopenable. This is the launchpad.

- **New data feeds (the biggest lever, per §6/§7.7).** Everything we can compute from 1m OHLCV is near-exhausted for win-prediction and for separating good vs bad high-vol regimes. **Order-flow, tick/second bars, volume-profile, cross-asset lead-lag (e.g. ES↔NQ, VIX, breadth)** are all untested and are the *only* thing that could reopen WR (§7.1), the trailing exit (C1, needs tick data), and the June-tail separation (§6).
- **Circuit breakers / risk overlays that don't touch selection.** The in-strategy "stop trading" forms failed (§5.4), but a portfolio-level overlay judged on the *account sim* (survivability, not net-R) — e.g. a slow trailing-equity breaker, a volatility-targeting position scaler on top of F1 — is only lightly explored. Frame it as **surviving the −36% tail**, not preventing it.
- **G1 reopened (still the highest-priority regime idea) — but read §5.4 first.** The *intuitive* forms are already dead: the pure-relative floor blew up the cheap years, the `max(min_r_pts, k·vol24)` hybrid and ~6 circuit-breaker forms (daily-loss stop, trade-cap, cooldown, trend-gate) all gutted the winners (§5.4). **Do not re-propose those.** What remains genuinely untried: a **friction-relative** floor combined with a **price-relative upper gate** (`G3: max(vol_gate_pts, mult·rolling_baseline)`, upper-only so it can only *tighten*, never relax below the absolute floor); alternative baselines (EWMA / %-of-price / rolling percentile). Goal: a price-level-general gate that throttles over-trading at NQ 30k **without** the cheap-year blow-up. (Caution: D2 showed capping high-vol hurts the test half; the June diagnosis showed price/vol can't separate good from bad high-vol trades — a purely threshold-based fix may be structurally impossible, which is why "new data" above ranks higher.)
- **C3 adaptive vol-scaled target** — `TP = max(1R, k·vol)`, extend-only (dodges the WR-clip that killed C2/partials), testable on completed 1m bars (unlike trailing C1). Vary `k ∈ {1,1.5,2}`, `vol24` vs ATR-N; pure `k·vol` (no 1R floor) as the falsification. This is the **only open exit-side R-distribution lever**.
- **Asymmetric / level-based structure** — the whole program assumes symmetric ±1R single-position. Genuinely untested: **asymmetric R:R**, **multiple concurrent positions** (which would break the substitution logic that caps WR — the single biggest structural assumption), scaling in/out at structural levels.
- **Cross-instrument, properly tuned** — 6J / 6E / CL had solid raw-core WR and 13/13 positive months but were never given per-instrument threshold tuning (their own `min_r`/`vol_gate` must be re-derived, *not* NQ's). A diversified 3-4 instrument book could smooth the NQ regime tail. ES is already proven.
- **Time-of-day, as sizing not gating** — `D1/D3`: block-weight $-risk across Asia/Europe/pre-NY sessions (sizing sidesteps substitution; judge on the account sim, weights from train only). Gating forms fight substitution; sizing forms don't.
- **Setup-formation levers (untested).** `E1` require **≥2 successive sweeps** to install a setup (currently 1) — a stricter, higher-conviction entry that changes *which* setups exist rather than filtering after the fact; proposed, never run (mind substitution — a rarer setup just frees the slot). Untested stop anchors: `B4` sweep-origin stop (the pre-sweep level price reverted *from*), `B5` multi-sweep anchor (on a ≥2-sweep run, anchor at the first/deepest sweep). Caution on B4/B5: if the anchor is *wider* than the wick, expect the B1 widening blow-up — use a `min(wick, origin)` hybrid.
- **Regime *detection* (vs regime *thresholds*)** — everything so far tries to separate good/bad trades on price/vol *magnitude* and fails. An explicit regime classifier (trend vs range, e.g. efficiency-ratio, Hurst, realized-vol-of-vol) that switches the strategy *off* in strong-trend regimes is only lightly touched (the efficiency-ratio gate was a June no-op because June was whipsaw, not clean trend — but that's one test of one measure).
- **Long/short asymmetry as a sizing tilt** — short's +2.8pt WR edge is real-but-non-stationary; a substitution-proof *sizing* tilt (not a gate) through the full both-halves + fresh-OOS gate is the honest way to test it.

**Before proposing anything, sanity-check it against §7.** If it's a new WR-only idea, a new entry filter, a new contention-selection proxy, a new stop-width tweak, or a static exit rule — it's already mapped closed. The live, unmapped territory is: **different data, adaptive/asymmetric structure, regime detection, cross-instrument diversification, and account-level risk overlays.**

---

*Companion reading: `CONFIG.md` (param evidence), `research/IDEAS.md` (full ledger), `research/idea-batch-handoff.md` (testing mindset), and the memory files `optimize-research-system`, `tenyear-regime-and-absolute-thresholds`, `oos-and-cross-ticker-validation`, `goal-60pct-winrate`. This doc synthesizes them for a first-time reader; they hold the primary evidence.*
