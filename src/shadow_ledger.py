"""Shadow setup ledger (T36, v0.46.0) — every qualifying setup, both sides, resolved
WITHOUT the one-position constraint, so "setup flow" features can be read causally.

Why: the engine is single-track (one SETUP / PENDING at a time, a newer setup replaces
the waiting one) and single-position, so its own trade stream sees only a small,
biased sample of the setups the tape produced (Asia base: 15,058 qualifying setups,
1,306 ever armed, 1,044 filled). The user's idea (2026-10-03): the RATE of long vs
short setups and the rate at which each side's setups SUCCEED, over a recent window,
may say whether to take the next one. That needs the whole population, each setup
resolved by the strategy's own rules — this ledger.

Each entry is one setup (side, line = the setup candle's far extreme) and walks the
same path a real trade would, independently of every other entry:
  "setup"   -> a later candle CLOSES through the line  -> "pending"  (the breakout bar
               is consumed: no touch on it, as in the engine)
  "pending" -> a later candle TOUCHES the line          -> fill AT the line; the stop
               comes from stop_fn (the machine's swing_entry scan over the completed
               bars BEFORE the entry bar), R must clear the floor, else "rejected"
  "open"    -> SL before TP on every bar (pessimistic), the fill-bar TP never credited
               (same_bar_tp "defer"; "allow" credits it), hold cap -> "flat"
  session gap / out of session -> waiting entries "expired", open ones "flat"
Outcomes: win | loss | flat | rejected | expired. Only win / loss feed the success
rates; the others resolve the entry without saying anything about the side.

CAUSALITY (the lookahead rule of T36): an entry's outcome exists only from the bar on
which it resolved (resolved_dt = that bar's close). The ledger is advanced at the TOP
of the machine's on_bar, before any gate reads it, so a feature read on bar t sees
every resolution up to and including bar t's own OHLC and nothing later — the same
information a trader has at that candle's close. Unresolved entries count as
unresolved. tests/test_t36_setup_flow.py checks prefix invariance: features at bar t
from a ledger fed bars[:t+1] equal those from a ledger fed every bar.

Features (window = minutes before `now`, inclusive of `now`):
  n_same / n_opp         entries of the setup's side / the other side whose setup
                         candle closed inside the window
  w_same l_same          win / loss resolutions of the setup's side inside the window
  w_opp  l_opp           the same for the other side
"""
from __future__ import annotations

from datetime import timedelta

SESSION_GAP_MIN = 90


class ShadowLedger:
    def __init__(self, *, stop_fn, floor_fn, max_hold_bars: int = 480,
                 same_bar_tp: str = "defer", keep_min: int = 1440):
        # stop_fn(st, bars_before) -> {stop, r, tp, stop_dt} or None (the machine's entry_stop)
        self.stop_fn = stop_fn
        self.floor_fn = floor_fn
        self.max_hold_bars = int(max_hold_bars)
        self.same_bar_tp = same_bar_tp
        self.keep_min = int(keep_min)          # resolved entries older than this are dropped
        self.entries: list[dict] = []          # every entry still inside keep_min, oldest first
        self.archive = None                    # a list here collects pruned entries (research)
        self.n_added = 0
        self.resolved_counts = {"win": 0, "loss": 0, "flat": 0, "rejected": 0, "expired": 0}
        self._last_dt = None

    # ------------------------------------------------------------------ feed
    def add(self, side: str, bar) -> dict:
        """Register the setup candle `bar` (its close is the decision time)."""
        e = {"side": side, "line": bar.h if side == "long" else bar.l,
             "setup_dt": bar.dt, "state": "setup", "span": 0,
             "trigger_dt": None, "fill_dt": None, "entry": None, "stop": None,
             "tp": None, "r": None, "outcome": None, "resolved_dt": None}
        self.entries.append(e)
        self.n_added += 1
        return e

    def on_bar(self, bar, in_session: bool, bars_before) -> None:
        """Advance every live entry against the COMPLETED bar. `bars_before` = the
        completed bars before this one (oldest..newest) for the stop scan at a fill."""
        gap = self._last_dt is not None and (bar.dt - self._last_dt) > timedelta(minutes=SESSION_GAP_MIN)
        self._last_dt = bar.dt
        for e in self.entries:
            if e["state"] == "done":
                continue
            if gap or not in_session:
                if e["state"] == "open":
                    self._resolve(e, "flat", bar.dt)
                else:
                    self._resolve(e, "expired", bar.dt)
                continue
            if e["state"] == "open":
                self._walk(e, bar)
            elif e["state"] == "pending":
                touched = (bar.l <= e["line"]) if e["side"] == "long" else (bar.h >= e["line"])
                if touched:
                    self._fill(e, bar, bars_before)
            else:                                   # "setup": breakout on CLOSE?
                broke = (bar.c > e["line"]) if e["side"] == "long" else (bar.c < e["line"])
                if broke:
                    e["state"], e["trigger_dt"] = "pending", bar.dt
        cut = bar.dt - timedelta(minutes=self.keep_min)
        while self.entries and self.entries[0]["state"] == "done" and self.entries[0]["resolved_dt"] < cut:
            e = self.entries.pop(0)
            if self.archive is not None:
                self.archive.append(e)

    # ------------------------------------------------------------------ paths
    def _fill(self, e, bar, bars_before) -> None:
        plan = self.stop_fn({"side": e["side"], "line": e["line"]}, bars_before)
        if plan is None or not (plan["r"] > 0) or plan["r"] < self.floor_fn():
            self._resolve(e, "rejected", bar.dt)
            return
        e.update(state="open", fill_dt=bar.dt, entry=e["line"], stop=plan["stop"],
                 tp=plan["tp"], r=plan["r"], span=1)
        if e["side"] == "long":
            sl_hit, tp_hit = bar.l <= e["stop"], bar.h >= e["tp"]
        else:
            sl_hit, tp_hit = bar.h >= e["stop"], bar.l <= e["tp"]
        if self.same_bar_tp != "allow":
            tp_hit = False                       # defer: the fill-bar TP is never credited
        if sl_hit:
            self._resolve(e, "loss", bar.dt)
        elif tp_hit:
            self._resolve(e, "win", bar.dt)

    def _walk(self, e, bar) -> None:
        e["span"] += 1
        if e["side"] == "long":
            sl_hit, tp_hit = bar.l <= e["stop"], bar.h >= e["tp"]
        else:
            sl_hit, tp_hit = bar.h >= e["stop"], bar.l <= e["tp"]
        if sl_hit:
            self._resolve(e, "loss", bar.dt)
        elif tp_hit:
            self._resolve(e, "win", bar.dt)
        elif e["span"] >= self.max_hold_bars:
            self._resolve(e, "flat", bar.dt)

    def _resolve(self, e, outcome: str, dt) -> None:
        e["state"], e["outcome"], e["resolved_dt"] = "done", outcome, dt
        self.resolved_counts[outcome] += 1

    # ------------------------------------------------------------------ features
    def all_entries(self) -> list:
        return (self.archive or []) + self.entries

    def features(self, side: str, now, window_min: int) -> dict:
        """Counts over (now - window_min, now] for a setup of `side` decided at `now`
        (the current bar's close). Resolutions dated `now` are included: they come
        from this bar's completed OHLC, which the decision also has."""
        lo = now - timedelta(minutes=window_min)
        f = {"n_same": 0, "n_opp": 0, "w_same": 0, "l_same": 0, "w_opp": 0, "l_opp": 0}
        for e in self.entries:
            same = e["side"] == side
            if lo < e["setup_dt"] <= now:
                f["n_same" if same else "n_opp"] += 1
            if e["outcome"] in ("win", "loss") and lo < e["resolved_dt"] <= now:
                f[("w_" if e["outcome"] == "win" else "l_") + ("same" if same else "opp")] += 1
        return f

    def last_resolved_dt(self):
        return max((e["resolved_dt"] for e in self.entries if e["state"] == "done"), default=None)
