"""T46 Wave 3 — WO#14 Part B: independent validation audit of Waves 1-2 (PREREG wave3 §3, seven checks).

Independence: imports NOTHING from research/T46_ttrades_playbook/wave1 or wave2. Allowed imports only:
src/ext_flags.py (the shared flag lookup the engine itself uses) and scripts/bar_window.py's raw-CSV loader.
The scorer, the side-stratified null, and the four feature recomputations (A3 package, A1, C3 replica, C4) are
re-implemented here from the WRITTEN definitions (wave1/PREREG.md §1-§2, wave2/PREREG.md §5), not from their code.
Wave-1/2 artefacts are READ as data (results JSONs, run JSON/CSV/logs, flag files, base lists).

The one engine re-run (check 5, A2-NY at HEAD) is executed separately with scripts/t27_c1.py (command in AUDIT.md);
this script only reads its outputs from wave3/audit_runs/.

    .venv/bin/python research/T46_ttrades_playbook/wave3/audit_waves12.py
"""
from __future__ import annotations

import bisect
import csv
import glob
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from src.ext_flags import load_ext_flags          # noqa: E402  (shared engine lookup — allowed)
from scripts.bar_window import load_window, SOURCES   # noqa: E402  (raw CSV loader — allowed)

T46 = ROOT / "research/T46_ttrades_playbook"
W1, W2, W3 = T46 / "wave1", T46 / "wave2", T46 / "wave3"
RES = ROOT / "research/results/T46"
BASE = {"ASIA": "OFF_asia", "LONDON": "OFF_london", "NEWYORK": "OFF_ny_c2", "NEWYORK_noc2": "OFF_ny_noc2"}
T45 = ROOT / "research/T45_range_used/runs"
RESERVE = datetime(2026, 10, 2)
SPLIT = datetime(2023, 6, 1)
OUT = {}


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT))


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


# ---------------------------------------------------------------------------------------------- base trades
def load_trades(path):
    df = pd.read_csv(path)
    for c in ("fill_dt", "exit_dt", "setup_dt"):
        df[c] = pd.to_datetime(df[c])
    df["half"] = np.where(df["fill_dt"] < SPLIT, "IS", "HO")
    df["year"] = df["fill_dt"].dt.year
    return df


def exact_sum(df, mask):
    """Exact decimal sum of net_rr (4-dp values) over mask — to tell a rounding tie (x.xx5) from a real difference."""
    from decimal import Decimal
    return sum((Decimal(repr(float(v))) for v in df["net_rr"][mask]), Decimal(0))


def is_tie(dec):
    return (abs(dec) * 1000) % 10 == 5 and (abs(dec) * 10000) % 10 == 0


def flag_mask(df, flag_path):
    X = load_ext_flags(flag_path)
    return np.array([X.match(s, d.to_pydatetime()) is not None for s, d in zip(df["side"], df["setup_dt"])])


# ============================================================================================ CHECK 1 — reserve
def check1():
    files = sorted(set(glob.glob(str(W1 / "**/*.json"), recursive=True) + glob.glob(str(W2 / "**/*.json"), recursive=True)
                       + glob.glob(str(RES / "**/*.json"), recursive=True)))
    logs = sorted(set(glob.glob(str(W1 / "**/*.log"), recursive=True) + glob.glob(str(W2 / "**/*.log"), recursive=True)
                      + glob.glob(str(RES / "**/*.log"), recursive=True)))
    files = [f for f in files if "/wave3/" not in f]      # Wave-3 (C6) archive is out of scope for Waves 1-2
    logs = [f for f in logs if "/wave3/" not in f]
    run_json, other_json, exc = [], [], []
    for f in files:
        d = json.load(open(f))
        if isinstance(d, dict) and "last_bar" in d:
            lb = datetime.fromisoformat(d["last_bar"])
            run_json.append({"file": rel(f), "last_bar": d["last_bar"], "code_version": d.get("code_version")})
            if not lb < RESERVE:
                exc.append({"file": rel(f), "why": f"last_bar {lb} >= reserve"})
        else:
            other_json.append(rel(f))
    run_logs, other_logs = [], []
    for f in logs:
        txt = open(f).read()
        is_run = bool(re.search(r"\[v0\.\d+\.\d+\+", txt)) or "last bar loaded" in txt
        if not is_run:
            other_logs.append(rel(f)); continue
        m = re.findall(r"last bar loaded: (\S+ \S+)", txt)
        row = {"file": rel(f), "reserve_line": m[0] if m else None}
        run_logs.append(row)
        if not m:
            j = Path(f).with_suffix(".json")
            exc.append({"file": rel(f), "why": "engine log has no 'last bar loaded' (reserve assertion) line",
                        "sibling_json_last_bar": json.load(open(j)).get("last_bar") if j.exists() else None})
        elif not datetime.fromisoformat(m[0]) < RESERVE:
            exc.append({"file": rel(f), "why": f"last bar {m[0]} >= reserve"})
    # run JSONs without a sibling log (cannot see the assertion line)
    no_log = [r["file"] for r in run_json if not (ROOT / r["file"]).with_suffix(".log").exists()]
    # every trade CSV / flag file under T46 + results: max datetime
    maxdt = {}
    for f in sorted(glob.glob(str(W1 / "**/*.csv"), recursive=True) + glob.glob(str(W2 / "**/*.csv"), recursive=True)):
        try:
            hdr = open(f).readline().strip().split(",")
        except Exception:
            continue
        cols = [c for c in hdr if c in ("fill_dt", "exit_dt", "setup_dt", "start_et", "end_et", "setup", "dt")]
        if not cols:
            continue
        df = pd.read_csv(f, usecols=cols)
        mx = None
        for c in cols:
            s = pd.to_datetime(df[c], errors="coerce").max()
            if pd.notna(s) and (mx is None or s > mx):
                mx = s
        if mx is not None:
            maxdt[rel(f)] = str(mx)
    over_start = {}
    for k, v in maxdt.items():
        if datetime.fromisoformat(v) >= RESERVE:
            over_start[k] = v
    data_last = {}
    for s in SOURCES:
        with open(ROOT / s, "rb") as fh:
            fh.seek(-200, 2)
            data_last[s] = fh.read().decode().strip().splitlines()[-1].split(",")[0]
    OUT["check1"] = {
        "compared": "every run JSON (has last_bar) and engine log under wave1/, wave2/, research/results/T46/: last_bar < "
                    "2026-10-02 and the 'last bar loaded' assertion line; plus max datetime in every CSV (trades, flags, features)",
        "n_run_json": len(run_json), "n_run_logs": len(run_logs), "n_nonrun_json": len(other_json),
        "n_nonrun_logs": len(other_logs), "last_bars_seen": sorted({r["last_bar"] for r in run_json}),
        "exceptions": exc, "run_json_without_sibling_log": no_log, "csv_files_scanned": len(maxdt),
        "csv_with_datetime_ge_reserve": over_start, "max_csv_datetime": max(maxdt.values()) if maxdt else None,
        "data_files_last_bar_on_disk": data_last,
        "run_json": run_json, "run_logs": run_logs,
    }


# ============================================================================================ CHECK 2 — stamps
def check2():
    run_json = OUT["check1"]["run_json"]
    stamps = defaultdict(list)
    for r in run_json:
        stamps[str(r["code_version"])].append(r["file"])
    by_stamp = {}
    for s, fs in stamps.items():
        m = re.match(r"v(\d+\.\d+\.\d+)\+([0-9a-f]+)(-dirty)?", s)
        info = {"n_files": len(fs), "dirty": bool(m and m.group(3)), "files": fs}
        if m:
            vfile = git("show", f"{m.group(2)}:src/version.py")
            mv = re.search(r'^STRATEGY_VERSION = "([^"]+)"', vfile, re.M)
            info["version_at_commit"] = mv.group(1) if mv else None
            info["version_matches_commit"] = (mv.group(1) == m.group(1)) if mv else False
        else:
            info["version_matches_commit"] = None
        by_stamp[s] = info
    # base_check.json carries a stamp but no code_version key
    bc = json.load(open(W1 / "base_check.json"))
    diff_w1 = git("diff", "--stat", "dbf0872", "7845e55", "--", "src", "scripts", "config").strip()
    diff_w1_names = git("diff", "--name-only", "dbf0872", "7845e55").split()
    # build commits vs PREREG build specs (files NAMED in the specs)
    spec_files = {"src/state_machine.py", "src/sim_engine.py", "scripts/backtest_sim.py", "scripts/paper_sim.py",
                  "scripts/backtest_hybrid.py", "src/version.py"}
    commits = {}
    for c, ver, spec in (("cc3a91c", "0.48.0", "wave2 PREREG §1 Build: line_mode in state_machine (_protected_swing, install "
                           "block, _arm_on_break helper), PaperSimEngine kwarg (sim_engine), backtest_sim/paper_sim/"
                           "backtest_hybrid (RULE 2), version 0.48.0"),
                          ("b2c66f3", "0.49.0", "wave2 PREREG §6 Build: fvg_inversion kwargs through PaperSimEngine -> "
                           "StateMachine; backtest_sim/backtest_hybrid/paper_sim; version 0.49.0"),
                          ("270e3c9", "0.49.1", "wave2 PREREG §6a: one new option fvg_inversion_min_age_min, PATCH bump "
                           "0.49.1")):
        names = git("show", "--name-only", "--format=", c).split()
        vfile = git("show", f"{c}:src/version.py")
        mv = re.search(r'^STRATEGY_VERSION = "([^"]+)"', vfile, re.M)
        commits[c] = {"files": names, "spec": spec, "outside_spec": sorted(set(names) - spec_files),
                      "spec_files_not_touched": sorted(spec_files - set(names)),
                      "STRATEGY_VERSION_at_commit": mv.group(1) if mv else None, "expected_version": ver,
                      "stat": git("show", "--stat", "--format=%h %s", c).strip()}
    head = git("rev-parse", "--short", "HEAD").strip()
    diff_since = git("diff", "--name-only", "270e3c9", "HEAD", "--", "src", "scripts", "config").split()
    OUT["check2"] = {
        "compared": "code_version of every run JSON (+ version constant at the stamped commit); git diff dbf0872 7845e55 "
                    "-- src scripts config; git show --name-only of cc3a91c / b2c66f3 / 270e3c9 vs the PREREG build specs",
        "stamps": by_stamp,
        "dirty_stamps": [s for s, i in by_stamp.items() if i["dirty"]],
        "base_check_stamp": bc.get("stamp"), "base_check_identical": bc.get("identical"),
        "git_diff_dbf0872_7845e55_src_scripts_config": diff_w1 or "EMPTY",
        "git_diff_dbf0872_7845e55_all_paths": diff_w1_names,
        "build_commits": commits,
        "head_now": head, "diff_270e3c9_HEAD_src_scripts_config": diff_since,
        "dirty_detail_recorded": {f.name: json.load(open(f)).get("tracked_dirty")
                                  for f in sorted((W1 / "results").glob("engine_confirm_*.json"))},
    }


# ============================================================================================ CHECK 3 — re-score
def score(df, fl):
    """Phantom re-score from first principles: G = -sum net of flagged; per half, per year; kept gross/t."""
    out = {}
    for h in ("ALL", "IS", "HO"):
        m = np.ones(len(df), bool) if h == "ALL" else (df["half"] == h).values
        f = fl & m
        out[h] = {"n": int(m.sum()), "n_flag": int(f.sum()), "flag_net": round(float(df["net_rr"][f].sum()), 2),
                  "gain": round(-float(df["net_rr"][f].sum()), 2),
                  "base": round(float(df["net_rr"][m].sum()), 2),
                  "on": round(float(df["net_rr"][m & ~fl].sum()), 2)}
    out["years"] = {str(y): round(-float(df["net_rr"][fl & (df["year"] == y).values].sum()), 2)
                    for y in sorted(df["year"].unique())}
    out["years_ok"] = int(sum(v >= -0.5 for v in out["years"].values()))
    kept = ~fl
    out["kept_gross_per_t"] = round(float(df["rr"][kept].mean()), 4)
    return out


def strat_null(df, fl, seed, draws, chunk=2000):
    """Side-stratified trade-matched null: per (half x side) stratum draw the same flagged count without replacement;
    G_null = -sum net; p = (k+1)/(D+1), k = #draws with G_null >= G (ALL couples both halves in the same draw)."""
    rng = np.random.default_rng(seed)
    net = df["net_rr"].values
    G = {h: -float(net[fl & ((df["half"] == h).values if h != "ALL" else True)].sum()) for h in ("ALL", "IS", "HO")}
    k = {"ALL": 0, "IS": 0, "HO": 0}
    done = 0
    while done < draws:
        d = min(chunk, draws - done)
        gh = {"IS": np.zeros(d), "HO": np.zeros(d)}
        for h in ("IS", "HO"):
            for s in ("long", "short"):
                idx = np.where(((df["half"] == h) & (df["side"] == s)).values)[0]
                ks = int(fl[idx].sum())
                if ks == 0:
                    continue
                keys = rng.random((d, len(idx)))
                pick = np.argpartition(keys, ks - 1, axis=1)[:, :ks]
                gh[h] -= net[idx][pick].sum(axis=1)
        tot = gh["IS"] + gh["HO"]
        k["ALL"] += int((tot >= G["ALL"] - 1e-9).sum())
        k["IS"] += int((gh["IS"] >= G["IS"] - 1e-9).sum())
        k["HO"] += int((gh["HO"] >= G["HO"] - 1e-9).sum())
        done += d
    return {h: round((k[h] + 1) / (draws + 1), 4) for h in k}


def check3():
    cells = [("B2", "LONDON", W1 / "flags/B2_LONDON.csv", W1 / "results/results_B2_LONDON.json"),
             ("A2", "NEWYORK", W1 / "flags/A2_NEWYORK.csv", W1 / "results/results_A2_NEWYORK.json"),
             ("C4", "LONDON", W2 / "c4/flags/C4_LONDON.csv", W2 / "c4/results_C4_LONDON.json")]
    res = {}
    for e, mk, fp, rp in cells:
        rec = json.load(open(rp))
        assert Path(rec["flags"]).name == fp.name, (rec["flags"], fp)
        df = load_trades(T45 / f"{BASE[mk]}.csv")
        fl = flag_mask(df, fp)
        s = score(df, fl)
        P = rec["primary"]
        cmpd, mism = {}, []
        rounding = []
        for h in ("ALL", "IS", "HO"):
            for key in ("n", "n_flag", "flag_net", "gain", "base", "on"):
                a, b = s[h][key], P[h][key]
                cmpd[f"{h}.{key}"] = [a, b]
                if a != b:
                    m = np.ones(len(df), bool) if h == "ALL" else (df["half"] == h).values
                    ex = exact_sum(df, fl & m) if key in ("flag_net", "gain") else None
                    tie = abs(a - b) <= 0.011 and (key == "on" or (ex is not None and is_tie(ex)))
                    (rounding if tie else mism).append(
                        f"{h}.{key}: audit {a} vs recorded {b}" + (f" (exact decimal flagged sum {ex})" if ex is not None else ""))
        for y, v in s["years"].items():
            b = P["years"].get(y)
            cmpd[f"year.{y}"] = [v, b]
            if b is None or v != b:
                mism.append(f"year {y}: audit {v} vs recorded {b}")
        for key in ("years_ok", "kept_gross_per_t"):
            cmpd[key] = [s[key], P[key]]
            if s[key] != P[key]:
                mism.append(f"{key}: audit {s[key]} vs recorded {P[key]}")
        p7 = strat_null(df, fl, seed=7, draws=2000)
        p7big = strat_null(df, fl, seed=7, draws=20000)
        rp1 = P["p_strat"]
        dp = {h: round(p7[h] - rp1[h], 4) for h in ("ALL", "IS", "HO")}
        dp_fail = [h for h in dp if abs(dp[h]) > 0.02]
        res[f"{e}_{mk}"] = {"flags": rel(fp), "recorded": rel(rp), "audit": s, "compare": cmpd,
                            "mismatches": mism, "rounding_only_0.01_on_ON": rounding, "p_recorded_seed1_2000": rp1, "p_audit_seed7_2000": p7,
                            "dp_seed7_minus_seed1": dp, "dp_outside_0.02": dp_fail,
                            "p_audit_seed7_20000_supplement": p7big}
    OUT["check3"] = {"compared": "independent phantom re-score (OFF list + flag file via ExtFlags.match) vs the recorded "
                                 "results JSON: n_flag, G per half, per-year G, years_ok, kept gross R/t; fresh "
                                 "side-stratified null (half x side strata, 2,000 draws, seed 7) vs recorded seed-1 p",
                     "cells": res}


# ============================================================================================ CHECK 4 — causality
class BarSeq:
    def __init__(self, bars):
        self.b = bars
        self.dt = [x.dt for x in bars]

    def idx(self, dt):
        i = bisect.bisect_left(self.dt, dt)
        assert i < len(self.dt) and self.dt[i] == dt, f"setup bar {dt} not in raw CSV bars"
        return i


def td_of(dt):
    return (dt + timedelta(hours=6)).date()


def a3_london_pkg(pre, S):
    """A3 package, London cell (wave1 PREREG W1.3): R = H/L of bars 20:00-23:59 of the same TD; state over bars
    00:00..S inclusive; returns the set of flagged sides ({'long','short'} for ACC) or None (no R / outside window)."""
    sdt = S.dt
    if not (time(0, 0) <= sdt.time() < time(9, 30)):
        return None, {"why": "outside flag window"}
    td = td_of(sdt)
    r0 = datetime.combine(td - timedelta(days=1), time(20, 0)); r1 = datetime.combine(td, time(0, 0))
    Rb = [b for b in pre if r0 <= b.dt < r1]
    if not Rb:
        return None, {"why": "no R bars"}
    hi, lo = max(b.h for b in Rb), min(b.l for b in Rb)
    st = [b for b in pre if r1 <= b.dt <= sdt]
    last = None
    for b in st:                              # most recent bar outside R decides
        up, dn = b.h > hi, b.l < lo
        if up and dn:
            eh, el = b.h - hi, lo - b.l
            side = "hi" if eh > el else "lo" if el > eh else ("lo" if b.c < (hi + lo) / 2 else "hi")
            last = side
        elif up:
            last = "hi"
        elif dn:
            last = "lo"
    info = {"R_hi": hi, "R_lo": lo, "last_excursion": last, "S_close": S.c}
    if last is None:
        return {"long", "short"}, {**info, "state": "ACC"}
    c = S.c
    d = (1 if c > lo else -1) if last == "lo" else (-1 if c < hi else 1)
    info["dir"] = d
    return ({"short"} if d == 1 else {"long"}), info


def a1_bias(pre, S):
    """A1 (W1.4): bias from the previous completed TD P and the TD before it P2 (1m bars, 18:00 TD); flag short when
    +1, long when -1. Uses only bars <= S."""
    D = td_of(S.dt)
    tds = defaultdict(list)
    for b in pre:
        if time(17, 0) <= b.dt.time() < time(18, 0):
            continue
        t = td_of(b.dt)
        if t < D:
            tds[t].append(b)
    ks = sorted(tds)
    if len(ks) < 2:
        return None, {"why": "fewer than 2 prior TDs"}
    P, P2 = ks[-1], ks[-2]
    bp, bp2 = tds[P], tds[P2]
    HP, LP, CP = max(b.h for b in bp), min(b.l for b in bp), bp[-1].c
    H2, L2 = max(b.h for b in bp2), min(b.l for b in bp2)
    if CP > H2:
        bias = 1
    elif CP < L2:
        bias = -1
    elif HP > H2 and LP >= L2:
        bias = -1
    elif LP < L2 and HP <= H2:
        bias = 1
    else:
        bias = 0
    info = {"D": str(D), "P": str(P), "P2": str(P2), "PDH": HP, "PDL": LP, "PDC": CP, "PD2H": H2, "PD2L": L2, "bias": bias}
    return ({"short"} if bias == 1 else {"long"} if bias == -1 else set()), info


def c3_state(bars_from_2020, S):
    """C3 (W1.2): bars-only gap replica in fvg_side_mode any over every bar from 2020-01-01 up to and including S;
    gating gap judged on the gaps standing BEFORE S; n_ce over bars strictly between candle 3 and S."""
    down = up = None                                 # [lo, hi, t3_index, broken]
    g_at_S = None
    for i, b in enumerate(bars_from_2020):
        if i == len(bars_from_2020) - 1:             # S: judge against gaps standing before it
            cand = [x for x in (down, up) if x is not None]
            if cand:
                g = max(cand, key=lambda x: x[2])
                kind = "down" if g is down else "up"
                g_at_S = None if g[3] else (g, kind)
            break
        if down is not None and not down[3] and b.c > down[1]:
            down[3] = True
        if up is not None and not up[3] and b.c < up[0]:
            up[3] = True
        if i >= 2:
            c1 = bars_from_2020[i - 2]
            if b.h < c1.l:
                down = [b.h, c1.l, i, False]
            if b.l > c1.h:
                up = [c1.h, b.l, i, False]
    if g_at_S is None:
        return None, {"why": "no live gating gap at S"}
    (lo, hi, t3, _), kind = g_at_S
    ce = (lo + hi) / 2
    between = bars_from_2020[t3 + 1:len(bars_from_2020) - 1]
    n_ce = sum(1 for b in between if (b.c > ce if kind == "down" else b.c < ce))
    fvg_in = lo <= S.c <= hi
    info = {"gap_lo": lo, "gap_hi": hi, "kind": kind, "t3": str(bars_from_2020[t3].dt), "CE": ce, "n_ce": n_ce,
            "fvg_in_at_S": fvg_in}
    return ({"long", "short"} if n_ce >= 1 else set()), info


def c4_stale(pre, S, side):
    """C4 (wave2 PREREG §5): clock hour H of S; prevH/prevL over bars [H-60, H); pre-extreme over bars [H, S)."""
    H = S.dt.replace(minute=0, second=0)
    prev = [b for b in pre if H - timedelta(minutes=60) <= b.dt < H]
    cur = [b for b in pre if H <= b.dt < S.dt]
    if not prev:
        return None, {"why": "no previous-hour bars"}
    if side == "short":
        lvl = max(b.h for b in prev); ex = max((b.h for b in cur), default=None)
        stale = ex is not None and ex > lvl
    else:
        lvl = min(b.l for b in prev); ex = min((b.l for b in cur), default=None)
        stale = ex is not None and ex < lvl
    return ({side} if stale else set()), {"prev_hour_level": lvl, "hour_pre_extreme": ex, "n_pre_bars": len(cur),
                                         "stale": stale}


def check4():
    bars, _ = load_window(datetime(2019, 12, 1), RESERVE, SOURCES)
    assert bars[-1].dt < RESERVE
    seq = BarSeq(bars)
    i2020 = bisect.bisect_left(seq.dt, datetime(2020, 1, 1))
    df = load_trades(T45 / "OFF_london.csv")
    entries = [("A3_package", W1 / "flags/A3_LONDON.csv"), ("A1", W1 / "flags/A1_LONDON.csv"),
               ("C3", W1 / "flags/C3_LONDON.csv"), ("C4", W2 / "c4/flags/C4_LONDON.csv")]
    rng = np.random.default_rng(7)
    rows, mism = [], []
    for name, fp in entries:
        fl = flag_mask(df, fp)
        for want, kpick in ((True, 5), (False, 5)):
            pool = np.where(fl == want)[0]
            pick = sorted(rng.choice(pool, size=kpick, replace=False))
            for j in pick:
                t = df.iloc[j]
                sdt = t["setup_dt"].to_pydatetime()
                i = seq.idx(sdt)
                S = bars[i]
                pre = bars[max(0, i - 15000):i + 1]            # only bars <= the setup label
                assert pre[-1].dt == sdt and all(b.dt <= sdt for b in pre[-3:])
                if name == "A3_package":
                    sides, info = a3_london_pkg(pre, S)
                elif name == "A1":
                    sides, info = a1_bias(pre, S)
                elif name == "C3":
                    sides, info = c3_state(bars[i2020:i + 1], S)
                else:
                    sides, info = c4_stale(pre, S, t["side"])
                got = sides is not None and t["side"] in sides
                ok = got == want
                row = {"entry": name, "set": "flagged" if want else "unflagged (supplement)",
                       "setup_dt": str(sdt), "side": t["side"], "flag_file_says": bool(want),
                       "recomputed_flag": bool(got), "match": ok, "state": info}
                rows.append(row)
                if not ok:
                    mism.append(row)
    fl_rows = [r for r in rows if r["set"] == "flagged"]
    OUT["check4"] = {"compared": "20 random FLAGGED London base setups (5 each A3 package, A1, C3, C4; seed 7) + 20 "
                                 "unflagged (supplement): state recomputed from raw CSV bars via load_window (not the npz "
                                 "cache), hand-written logic over bars <= setup label only, vs the flag file",
                     "n_flagged_checked": len(fl_rows),
                     "flagged_mismatches": sum(1 for r in fl_rows if not r["match"]),
                     "n_unflagged_checked": len(rows) - len(fl_rows),
                     "unflagged_mismatches": sum(1 for r in rows if r["set"] != "flagged" and not r["match"]),
                     "c3_fvg_in_false": [r["setup_dt"] for r in rows if r["entry"] == "C3"
                                         and not r["state"].get("fvg_in_at_S", True)],
                     "rows": rows}


# ============================================================================================ CHECK 5 — identity chain
def cmp_files(a, b):
    return Path(a).read_bytes() == Path(b).read_bytes()


def cmp_first15(a, b):
    ra = [r[:15] for r in csv.reader(open(a))]
    rb = [r[:15] for r in csv.reader(open(b))]
    return ra == rb, len(ra) - 1, len(rb) - 1


def check5():
    ident = []
    names = {"asia": "OFF_asia", "london": "OFF_london", "ny_c2": "OFF_ny_c2", "ny_noc2": "OFF_ny_noc2"}
    for tag, d, stamp in (("v0.48.0 (wave2/runs)", W2 / "runs", "v0.48.0+cc3a91c"),
                          ("v0.49.0 (wave2/c2/runs)", W2 / "c2/runs", "v0.49.0+b2c66f3")):
        for k, n in names.items():
            a, b = d / f"{n}.csv", T45 / f"{n}.csv"
            js = json.load(open(d / f"{n}.json"))
            ident.append({"list": rel(a), "vs": rel(b), "byte_identical": cmp_files(a, b),
                          "stamp": js.get("code_version"), "expected_stamp": stamp})
    for k, n in names.items():                       # v0.49.1 OFF via run_c2.py (extra gate_source column)
        a, b = W2 / f"c2/runs2/{n}.csv", T45 / f"{n}.csv"
        eq, na, nb = cmp_first15(a, b)
        js = json.load(open(W2 / f"c2/runs2/{n}.json"))
        ident.append({"list": rel(a), "vs": rel(b), "byte_identical": cmp_files(a, b),
                      "first15_columns_identical": eq, "rows": [na, nb], "stamp": js.get("code_version"),
                      "note": "run_c2.py writes a 16th column gate_source; compared on the first 15 (= T45's columns)"})
    # A2-NY engine re-run at HEAD
    R = W3 / "audit_runs"
    rj = json.load(open(R / "AUDIT_a2_ny_c2.json"))
    oj = json.load(open(W1 / "runs/ENGINE_a2_ny_c2.json"))
    tr = load_trades(R / "AUDIT_a2_ny_c2_trades.csv")
    ph = pd.read_csv(R / "AUDIT_a2_ny_c2_phantoms.csv")
    base = load_trades(T45 / "OFF_ny_c2.csv")
    fl = flag_mask(base, W1 / "flags/A2_NEWYORK.csv")
    bk = set(zip(base["setup_dt"].astype(str), base["side"]))
    fk = set(zip(base["setup_dt"][fl].astype(str), base["side"][fl]))
    tk = list(zip(tr["setup_dt"].astype(str), tr["side"]))
    pk = list(zip(pd.to_datetime(ph["setup_dt"]).astype(str), ph["side"]))
    # trade-by-trade: booked rows == base rows minus flagged (all 15 columns)
    bcsv = [r for r in csv.reader(open(T45 / "OFF_ny_c2.csv"))]
    hdr, brows = bcsv[0], bcsv[1:]
    keep_rows = [r for r, f in zip(brows, fl) if not f]
    trows = [r for r in csv.reader(open(R / "AUDIT_a2_ny_c2_trades.csv"))][1:]
    log = open(R / "AUDIT_a2_ny_c2.log").read()
    OUT["check5"] = {
        "compared": "byte cmp of the Wave-2 OFF lists (v0.48.0, v0.49.0, v0.49.1) vs T45's; A2-NY Wave-1 engine "
                    "confirmation re-run at HEAD (all new options OFF) vs the recorded run",
        "off_list_identity": ident,
        "off_list_mismatches": [x["list"] for x in ident if not (x["byte_identical"] or x.get("first15_columns_identical"))],
        "a2ny_rerun": {
            "command": ".venv/bin/python scripts/t27_c1.py --cell T46_audit_a2_ny_c2 --config config/t31_ny_c2.yaml "
                       "--keep-session --set filter_action=phantom --set ext_flags_file=research/T46_ttrades_playbook/"
                       "wave1/flags/A2_NEWYORK.csv --output .../wave3/audit_runs/AUDIT_a2_ny_c2.json --trades-out "
                       "..._trades.csv --phantoms-out ..._phantoms.csv",
            "stamp": rj["code_version"], "last_bar": rj["last_bar"],
            "reserve_line_in_log": re.findall(r"last bar loaded: (\S+ \S+)", log),
            "booked_n": len(tr), "booked_net": round(float(tr["net_rr"].sum()), 2),
            "booked_IS": round(float(tr["net_rr"][tr["half"] == "IS"].sum()), 2),
            "booked_HO": round(float(tr["net_rr"][tr["half"] == "HO"].sum()), 2),
            "phantom_n": len(ph), "phantom_net": round(float(ph["net_rr"].sum()), 2),
            "recorded": {"booked_n": 1002, "booked_net": 16.26, "phantom_n": 770, "phantom_net": -54.67,
                         "stamp": oj["code_version"]},
            "json_ALL_IS_HO_rerun": [rj["ALL"], rj["IS"]["net"], rj["HO"]["net"]],
            "json_ALL_IS_HO_recorded": [oj["ALL"], oj["IS"]["net"], oj["HO"]["net"]],
            "gates_rerun_vs_recorded": [rj.get("setup_filtered_by_gate"), oj.get("setup_filtered_by_gate")],
            "installed_rerun_vs_recorded": [rj.get("setups_installed"), oj.get("setups_installed")],
            "trades_csv_byte_identical_to_wave1": cmp_files(R / "AUDIT_a2_ny_c2_trades.csv", W1 / "runs/ENGINE_a2_ny_c2_trades.csv"),
            "phantoms_csv_byte_identical_to_wave1": cmp_files(R / "AUDIT_a2_ny_c2_phantoms.csv", W1 / "runs/ENGINE_a2_ny_c2_phantoms.csv"),
            "booked_rows_equal_base_minus_flagged": trows == keep_rows,
            "phantom_keys_equal_flagged_keys": set(pk) == fk and len(pk) == len(fk),
            "booked_keys_equal_base_minus_flagged": set(tk) == (bk - fk) and len(tk) == len(bk - fk),
            "audit_flagged_n": int(fl.sum()), "audit_flagged_net": round(float(base["net_rr"][fl].sum()), 2),
        }}


# ============================================================================================ CHECK 6 — power
def check6():
    files = sorted(glob.glob(str(T46 / "**/power*.json"), recursive=True))
    rows, exc = [], []
    for f in files:
        if "/wave3/" in f or Path(f).name == "power_table.json":
            continue
        d = json.load(open(f))
        for mk, m in d.get("markets", {}).items():
            pc = [x for x in m.get("positive_control", []) if x.get("shift") == 0.0 and x.get("flip", 0.0) == 0.0]
            if not pc:
                rows.append({"file": rel(f), "market": mk, "shift0": None}); exc.append(f"{rel(f)} {mk}: no shift-0 row")
                continue
            r = pc[0]["det_null_all"]
            ok = 0.02 <= r <= 0.09
            rows.append({"file": rel(f), "market": mk, "shift0_det_null_all": r, "reps": pc[0].get("reps"),
                         "det_stage2_null": pc[0].get("det_stage2_null"), "within_2_9pct": ok})
            if not ok:
                exc.append(f"{rel(f)} {mk}: shift-0 rate {r}")
    pt = W1 / "power/power_table.json"
    OUT["check6"] = {"compared": "every recorded shift-0 detection rate (positive_control shift 0, det_null_all = "
                                 "p_ALL <= .05 firing rate, 300 reps) in every power JSON under T46 vs the band 2-9 %",
                     "n": len(rows), "exceptions": exc, "rows": rows,
                     "power_table_json_present": pt.exists()}


# ============================================================================================ CHECK 7 — arithmetic
def close(a, b, tol=0.011):
    return a is not None and b is not None and abs(a - b) <= tol


def check7():
    w1 = {}
    flag_idx = {}
    rounding_notes = []
    for f in sorted(list((W1 / "results").glob("results_*.json")) + list((W2 / "c4").glob("results_C4_*.json"))):
        d = json.load(open(f))
        cell = f.stem.replace("results_", "")
        issues = []
        base_df = load_trades(ROOT / d["trades"])
        for blk in ("primary", "cousin"):
            if blk not in d:
                continue
            B = d[blk]
            for h in ("ALL", "IS", "HO"):
                x = B[h]
                if not close(x["on"], x["base"] + x["gain"]):
                    issues.append(f"{blk}.{h}: on {x['on']} != base {x['base']} + G {x['gain']}")
                if not close(x["gain"], -x["flag_net"]):
                    issues.append(f"{blk}.{h}: G {x['gain']} != -flag_net {x['flag_net']}")
                if not close(x["base"], d["base"][h]):
                    issues.append(f"{blk}.{h}: base {x['base']} != file base {d['base'][h]}")
            if B["IS"]["n_flag"] + B["HO"]["n_flag"] != B["ALL"]["n_flag"]:
                issues.append(f"{blk}: n_flag IS+HO != ALL")
            if not close(B["IS"]["gain"] + B["HO"]["gain"], B["ALL"]["gain"], 0.021):
                issues.append(f"{blk}: G IS+HO {B['IS']['gain'] + B['HO']['gain']:.2f} != ALL {B['ALL']['gain']}")
            ys = sum(B.get("years", {}).values())
            if B.get("years") and not close(ys, B["ALL"]["gain"], 0.05):
                issues.append(f"{blk}: sum of per-year G {ys:.2f} != ALL G {B['ALL']['gain']}")
        # independent recomputation of the primary from the base list + its flag file
        fl = flag_mask(base_df, ROOT / d["flags"])
        flag_idx[cell] = fl
        s = score(base_df, fl)
        for h in ("ALL", "IS", "HO"):
            for key in ("n_flag", "gain", "base", "on"):
                a, b = s[h][key], d["primary"][h][key]
                mm = np.ones(len(base_df), bool) if h == "ALL" else (base_df["half"] == h).values
                tie = abs(a - b) <= 0.011 and (key == "on" or (key == "gain" and is_tie(exact_sum(base_df, fl & mm))))
                if a != b and tie:
                    rounding_notes.append(f"{cell} primary.{h}.{key}: audit {a} vs recorded {b} — rounding tie, exact "
                                          f"decimal flagged sum {exact_sum(base_df, fl & mm)}")
                if a != b and not tie:
                    issues.append(f"recompute primary.{h}.{key}: audit {s[h][key]} vs recorded {d['primary'][h][key]}")
        # base list totals vs the documented base (wave1 PREREG §0)
        w1[cell] = {"file": rel(f), "issues": issues, "base": d["base"],
                    "primary_ALL": {k: d["primary"]["ALL"][k] for k in ("n_flag", "gain", "on")},
                    "primary_IS_HO_G": [d["primary"]["IS"]["gain"], d["primary"]["HO"]["gain"]]}
    # engine confirmations: booked = base + G, phantoms = flagged; recomputed from the engine CSVs
    ec = {}
    pairs = [("B2_ASIA", "b2_asia", W1), ("C3_LONDON", "c3_london", W1), ("A3_LONDON", "a3c2_london", W1),
             ("A1_LONDON", "a1_london", W1), ("A2_LONDON", "a2_london", W1), ("A2_NEWYORK", "a2_ny_c2", W1),
             ("B4_LONDON", "b4_london", W1), ("C4_LONDON", "c4_london", W2 / "c4")]
    for cell, tag, d0 in pairs:
        conf = json.load(open((W1 / "results" if d0 == W1 else d0) / f"engine_confirm_{cell}.json"))
        rd = json.load(open((W1 / "results" if d0 == W1 else d0) / f"results_{cell}.json"))
        rdir = d0 / "runs" if d0 == W1 else d0
        tr = pd.read_csv(rdir / f"ENGINE_{tag}_trades.csv"); ph = pd.read_csv(rdir / f"ENGINE_{tag}_phantoms.csv")
        mk = rd["market"]
        base_csv = [r for r in csv.reader(open(ROOT / rd["trades"]))][1:]
        fl = flag_idx[cell]
        keep_rows = [r for r, f in zip(base_csv, fl) if not f]
        trows = [r for r in csv.reader(open(rdir / f"ENGINE_{tag}_trades.csv"))][1:]
        P = rd["primary"]["ALL"]
        row = {"booked_n_csv": len(tr), "booked_net_csv": round(float(tr["net_rr"].sum()), 2),
               "phantom_n_csv": len(ph), "phantom_net_csv": round(float(ph["net_rr"].sum()), 2),
               "recorded_booked": [conf["booked_n"], conf["booked_net"]], "recorded_phantom": [conf["phantom_n"], conf["phantom_net"]],
               "rescore_ON": P["on"], "rescore_flag": [P["n_flag"], P["flag_net"]],
               "booked_rows_equal_base_minus_flagged": trows == keep_rows}
        row["ok"] = (close(row["booked_net_csv"], P["on"]) and row["booked_n_csv"] == P["n"] - P["n_flag"]
                     and row["phantom_n_csv"] == P["n_flag"] and close(row["phantom_net_csv"], P["flag_net"])
                     and row["booked_rows_equal_base_minus_flagged"]
                     and close(conf["booked_net"], P["on"]) and close(conf["phantom_net"], P["flag_net"]))
        ec[cell] = row
    # C1 stage 0 slice — recompute from the NY-c2 base list
    ny = load_trades(T45 / "OFF_ny_c2.csv")
    sl = ((ny["setup_dt"].dt.hour == 10) & (ny["fill_dt"] < ny["fill_dt"].dt.normalize() + pd.Timedelta(hours=11))
          & (ny["fill_dt"].dt.normalize() == ny["setup_dt"].dt.normalize()))
    c1 = json.load(open(W1 / "results/c1_s0.json"))["NY_c2_10_11"]
    c1row = {}
    for h in ("ALL", "IS", "HO"):
        m = sl if h == "ALL" else sl & (ny["half"] == h)
        c1row[h] = {"audit_n": int(m.sum()), "audit_net": round(float(ny["net_rr"][m].sum()), 2),
                    "audit_long": int((m & (ny["side"] == "long")).sum()), "audit_short": int((m & (ny["side"] == "short")).sum()),
                    "recorded_n": c1[h]["slice"]["n"], "recorded_net": c1[h]["slice"]["net"],
                    "recorded_long": c1[h]["slice"]["long"], "recorded_short": c1[h]["slice"]["short"]}
    # B1 / C2 occupancy reconciliations re-added (JSON parts) and recomputed from the run CSVs
    b1 = json.load(open(W2 / "results_b1.json"))
    occ = {"B1": {}, "C2": {}}
    runmap = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
    for mk, r in b1.items():
        for mech, arm in (("mechanism_ON", "ON"), ("mechanism_CL", "CL")):
            if mech not in r:
                continue
            on, off = r["runs"][arm], r["runs"]["OFF"]
            for bk in ("price", "depth"):
                bks = r[mech][bk]
                sg = round(sum(v["gain"] for v in bks.values()), 2)
                son = sum(v["on_n"] for v in bks.values()); soff = sum(v["off_n"] for v in bks.values())
                per_bucket_bad = [k for k, v in bks.items() if not close(v["gain"], v["on_net"] - v["off_net"])
                                  or v["shared"] + v["only_on"] != v["on_n"] or v["shared"] + v["only_off"] != v["off_n"]]
                occ["B1"][f"{mk}.{arm}.{bk}"] = {
                    "sum_bucket_gain": sg, "on_minus_off": round(on["net"] - off["net"], 2),
                    "gain_ok": close(sg, on["net"] - off["net"], 0.03),
                    "sum_on_n": son, "on_n": on["n"], "sum_off_n": soff, "off_n": off["n"],
                    "n_ok": son == on["n"] and soff == off["n"], "bad_buckets": per_bucket_bad}
            # recompute shared / only from CSVs
            A = load_trades(W2 / f"runs/{arm}_{runmap[mk]}.csv"); O = load_trades(W2 / f"runs/OFF_{runmap[mk]}.csv")
            ka = set(zip(A["setup_dt"].astype(str), A["side"])); ko = set(zip(O["setup_dt"].astype(str), O["side"]))
            sh = ka & ko
            mA = np.array([k in sh for k in zip(A["setup_dt"].astype(str), A["side"])])
            mO = np.array([k in sh for k in zip(O["setup_dt"].astype(str), O["side"])])
            rec_shared = sum(v["shared"] for v in r[mech]["depth"].values())
            rec_only_on = sum(v["only_on"] for v in r[mech]["depth"].values())
            rec_only_off = sum(v["only_off"] for v in r[mech]["depth"].values())
            parts = (A["net_rr"][mA].sum() - O["net_rr"][mO].sum()) + A["net_rr"][~mA].sum() - O["net_rr"][~mO].sum()
            occ["B1"][f"{mk}.{arm}.csv"] = {
                "csv_shared": len(sh), "rec_shared": rec_shared, "csv_only_on": int((~mA).sum()), "rec_only_on": rec_only_on,
                "csv_only_off": int((~mO).sum()), "rec_only_off": rec_only_off,
                "csv_on_n": len(A), "csv_off_n": len(O), "csv_on_net": round(float(A["net_rr"].sum()), 2),
                "rec_on_net": on["net"], "csv_off_net": round(float(O["net_rr"].sum()), 2), "rec_off_net": off["net"],
                "readd_parts": round(float(parts), 2), "on_minus_off_csv": round(float(A["net_rr"].sum() - O["net_rr"].sum()), 2),
                "ok": (len(sh) == rec_shared and int((~mA).sum()) == rec_only_on and int((~mO).sum()) == rec_only_off
                       and close(float(A["net_rr"].sum()), on["net"], 0.015) and close(float(O["net_rr"].sum()), off["net"], 0.015))}
    c2 = json.load(open(W2 / "c2/results_c2.json"))
    for mk, r in c2.items():
        O = load_trades(W2 / f"c2/runs2/OFF_{runmap[mk]}.csv")
        ko = list(zip(O["setup_dt"].astype(str), O["side"]))
        for mode in ("ON", "ONLY", "MINAGE", "ANY"):
            key = f"occupancy_{mode}"
            if key not in r:
                continue
            rec = r[key]
            A = load_trades(W2 / f"c2/runs2/{mode}_{runmap[mk]}.csv")
            A["gate_source"] = A["gate_source"].fillna("")
            ka = list(zip(A["setup_dt"].astype(str), A["side"]))
            sh = set(ka) & set(ko)
            mA = np.array([k in sh for k in ka]); mO = np.array([k in sh for k in ko])
            # shared rows identical?
            cols = ["fill_dt", "exit_dt", "entry", "stop", "tp", "rr", "net_rr", "exit_kind"]
            As = A[mA].set_index(["setup_dt", "side"])[cols].sort_index()
            Os = O[mO].set_index(["setup_dt", "side"])[cols].sort_index()
            shared_mismatch = int((As.astype(str) != Os.astype(str)).any(axis=1).sum())
            lost = {h: (int(((~mO) & ((O["half"] == h).values if h != "ALL" else True)).sum()),
                        round(float(O["net_rr"][(~mO) & ((O["half"] == h).values if h != "ALL" else True)].sum()), 2))
                    for h in ("ALL", "IS", "HO")}
            isif = (A["gate_source"] == "ifvg").values
            add = (~mA) & isif                         # ON-only keys sourced by the inverted zone
            added = {h: (int((add & ((A["half"] == h).values if h != "ALL" else True)).sum()),
                         round(float(A["net_rr"][add & ((A["half"] == h).values if h != "ALL" else True)].sum()), 2))
                     for h in ("ALL", "IS", "HO")}
            newnon = (~mA) & ~isif
            parts = (A["net_rr"][add].sum() + A["net_rr"][newnon].sum() - O["net_rr"][~mO].sum()
                     + A["net_rr"][mA].sum() - O["net_rr"][mO].sum())
            rec_parts = rec["added_ifvg"]["ALL"]["net"] + rec["new_non_ifvg"]["net"] - rec["lost"]["ALL"]["net"]
            ifvg_in_shared = int((mA & isif).sum())
            row = {"csv_shared": len(sh), "rec_shared": rec["shared"], "csv_shared_mismatch": shared_mismatch,
                   "rec_shared_mismatch": rec["shared_mismatch"]["n"],
                   "csv_lost": lost, "rec_lost": {h: (rec["lost"][h]["n"], rec["lost"][h]["net"]) for h in lost},
                   "csv_added_ifvg": added, "rec_added_ifvg": {h: (rec["added_ifvg"][h]["n"], rec["added_ifvg"][h]["net"]) for h in added},
                   "csv_new_non_ifvg": (int(newnon.sum()), round(float(A["net_rr"][newnon].sum()), 2)),
                   "rec_new_non_ifvg": (rec["new_non_ifvg"]["n"], rec["new_non_ifvg"]["net"]),
                   "ifvg_trades_whose_key_is_also_in_OFF": ifvg_in_shared, "csv_ifvg_total": int(isif.sum()),
                   "rec_ifvg_total": rec.get("ifvg_trades_total"),
                   "rec_reconcile": rec["reconcile"], "readd_recorded_parts": round(rec_parts, 2),
                   "csv_on_minus_off": round(float(A["net_rr"].sum() - O["net_rr"].sum()), 2),
                   "csv_parts": round(float(parts), 2),
                   "n_identity_on": [len(A), len(sh) + int(add.sum()) + int(newnon.sum())],
                   "n_identity_off": [len(O), len(sh) + int((~mO).sum())]}
            row["ok"] = (len(sh) == rec["shared"] and shared_mismatch == rec["shared_mismatch"]["n"]
                         and all(lost[h] == row["rec_lost"][h] for h in lost)
                         and all(added[h] == row["rec_added_ifvg"][h] for h in added)
                         and row["csv_new_non_ifvg"] == tuple(row["rec_new_non_ifvg"])
                         and close(rec_parts, rec["reconcile"]["on_minus_off"], 0.03)
                         and close(rec["reconcile"]["on_minus_off"], row["csv_on_minus_off"], 0.015))
            occ["C2"][f"{mk}.{mode}"] = row
    OUT["check7"] = {
        "compared": "Wave-1 (+C4) results JSONs: ON = base + G and G = -flagged net per half for primary and cousin, "
                    "IS+HO = ALL, sum of per-year G = ALL G, primary recomputed from OFF list + flag file; engine "
                    "confirmations booked = base + G / phantoms = flagged from the engine CSVs; C1-s0 slice recomputed; "
                    "B1 mechanism buckets and C2 occupancy reconciliations re-added and recomputed from the run CSVs",
        "wave1_cells": w1, "n_wave1_files": len(w1), "rounding_ties": rounding_notes,
        "wave1_files_with_issues": {k: v["issues"] for k, v in w1.items() if v["issues"]},
        "engine_confirmations": ec, "engine_confirmations_not_ok": [k for k, v in ec.items() if not v["ok"]],
        "c1_s0": c1row, "occupancy": occ,
        "occupancy_not_ok": [k for g in occ.values() for k, v in g.items()
                             if not v.get("ok", v.get("gain_ok", True) and v.get("n_ok", True)) or v.get("bad_buckets")],
    }


def main():
    which = sys.argv[1:] or ["1", "2", "3", "4", "5", "6", "7"]
    p = W3 / "audit_waves12.json"
    if p.exists() and which != ["1", "2", "3", "4", "5", "6", "7"]:
        OUT.update(json.load(open(p)))
    for c in which:
        print(f"check {c} ...", flush=True)
        if c == "2" and "check1" not in OUT:
            check1()
        {"1": check1, "2": check2, "3": check3, "4": check4, "5": check5, "6": check6, "7": check7}[c]()
    OUT["meta"] = {"script": rel(__file__), "head": git("rev-parse", "--short", "HEAD").strip(),
                   "run_at": datetime.now().isoformat(timespec="seconds"),
                   "independence": "imports only src.ext_flags and scripts.bar_window (raw CSV loader); nothing from "
                                   "wave1/ or wave2/; wave1/flags/ present, not regenerated"}
    p.write_text(json.dumps(OUT, indent=1, default=str))
    print("wrote", rel(p))


if __name__ == "__main__":
    main()
