"""T33+ sweep tooling: run many t27_c1 cells in parallel, judge stage 1 per market, score nulls.

  # jobs file: one job per line  "<name> <t27_c1 args...>"  (# comments allowed)
  python scripts/sweep_tools.py run  --dir reports/grid_sweep/T33 --jobs research/T33_jobs.txt -P 8
  python scripts/sweep_tools.py judge --dir reports/grid_sweep/T33 --off OFF_london --on V2b_london --market LONDON
  python scripts/sweep_tools.py null  --dir reports/grid_sweep/T33 --on V2b_london --null 'null_V2b_london_s*' --market LONDON
  # T37 trade-matched PHANTOM null (no engine run: phantoming leaves the sequence = the base run)
  python scripts/sweep_tools.py phantom-null --trades research/T37/x/OFF_asia.csv \
      --flagged research/T37/x/PH_asia_phantoms.csv --draws 5000 --seed 1 --save research/T37/x/pnull.json
  python scripts/sweep_tools.py phantom-null --trades OFF_asia.csv --flags flags.csv [--labels a,b]

Stage-1 rule (P2, pre-registered in every T3x doc): (1) net >= OFF in IS and HO (3R tolerance), strictly
better in one; (2) >= 4/7 years not worse (0.5R tolerance per year); (3) gross R/t of ON > 0. NEW YORK:
ON must be net-positive in both halves. Null p = (k+1)/(n+1), k = seeds with net >= ON.
"""
from __future__ import annotations

import argparse
import glob
import json
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv/bin/python")
YEARS = [str(y) for y in range(2020, 2027)]


def load(d, name):
    return json.loads((Path(d) / f"{name}.json").read_text())


def cmd_run(a):
    jobs = []
    for line in Path(a.jobs).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, *rest = shlex.split(line)
        out = Path(a.dir) / f"{name}.json"
        if out.exists() and not a.force:
            continue
        args = [PY, str(ROOT / "scripts/t27_c1.py"), "--keep-session", "--cell", name, "--output", str(out)] + rest
        if a.trades:
            args += ["--trades-out", str(Path(a.dir) / f"{name}.csv")]
        jobs.append((name, args))
    Path(a.dir).mkdir(parents=True, exist_ok=True)
    print(f"{len(jobs)} jobs, P={a.P}", flush=True)

    def go(j):
        name, args = j
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        tail = (r.stdout.strip().splitlines() or [""])[-1]
        if r.returncode != 0:
            tail = "FAILED: " + r.stderr.strip().splitlines()[-1]
        print(f"{name}: {tail}", flush=True)
        return r.returncode
    with ThreadPoolExecutor(a.P) as ex:
        rc = list(ex.map(go, jobs))
    sys.exit(1 if any(rc) else 0)


def row(d, M):
    s, i, h = d[M], d[f"{M}_IS"], d[f"{M}_HO"]
    yrs = [d["market_year"].get(f"{M}_{y}", {"net": 0.0})["net"] for y in YEARS]
    return dict(n=s["n"], wr=s["wr"], net=s["net"], IS=i["net"], HO=h["net"], dd=s["dd"], ddIS=i["dd"], ddHO=h["dd"],
                gper=s["gper"], years=yrs, nIS=i["n"], nHO=h["n"])


def judge(off, on, M, tol=3.0, ytol=0.5):
    o, n = row(off, M), row(on, M)
    yw = sum(1 for a, b in zip(n["years"], o["years"]) if a >= b - ytol)
    if M == "NEWYORK":
        c1 = n["IS"] > 0 and n["HO"] > 0
    else:
        c1 = (n["IS"] >= o["IS"] - tol and n["HO"] >= o["HO"] - tol and (n["IS"] > o["IS"] or n["HO"] > o["HO"]))
    c2, c3 = yw >= 4, n["gper"] > 0
    return dict(off=o, on=n, years_ok=yw, c1=c1, c2=c2, c3=c3, stage1=c1 and c2 and c3)


def fmt(name, r):
    return (f"{name:28s} {r['n']:5d}t WR {r['wr']:4.1f} net {r['net']:+7.1f} (IS {r['IS']:+6.1f} / HO {r['HO']:+6.1f}) "
            f"dd {r['dd']:5.1f} ({r['ddIS']:.1f}/{r['ddHO']:.1f}) g/t {r['gper']:+.3f} | "
            + " ".join(f"{y:+.1f}" for y in r["years"]))


def cmd_judge(a):
    off = load(a.dir, a.off)
    for on_name in a.on:
        on = load(a.dir, on_name)
        assert "-dirty" not in on["code_version"], f"{on_name} has a dirty stamp"
        j = judge(off, on, a.market)
        print(fmt(a.off, j["off"]))
        print(fmt(on_name, j["on"]) + f" | yrs>=OFF {j['years_ok']}/7 | c1 {j['c1']} c2 {j['c2']} c3 {j['c3']} "
              f"=> STAGE1 {'PASS' if j['stage1'] else 'no'}  [{on['code_version']}]")


def cmd_null(a):
    on = row(load(a.dir, a.on), a.market)
    files = sorted(glob.glob(str(Path(a.dir) / f"{a.null}.json")))
    rs = [row(json.loads(Path(f).read_text()), a.market) for f in files]
    n = len(rs)
    out = {"n_seeds": n, "on": on, "null_mean_trades": sum(r["n"] for r in rs) / n}
    for k in ("net", "IS", "HO"):
        kk = sum(1 for r in rs if r[k] >= on[k])
        out[f"p_{k}"] = round((kk + 1) / (n + 1), 3)
        out[f"null_mean_{k}"] = round(sum(r[k] for r in rs) / n, 1)
        out[f"null_max_{k}"] = round(max(r[k] for r in rs), 1)
    out["trade_gap_pct"] = round(100 * (out["null_mean_trades"] - on["n"]) / on["n"], 1)
    print(json.dumps(out, indent=1, default=str))
    if a.save:
        Path(a.save).write_text(json.dumps({"files": files, **out, "seeds": rs}, indent=1, default=str))


def _net_rr(r):
    """net R of one trades-out row: its net_rr column, else the bar_window FR friction."""
    if r.get("net_rr") not in (None, ""):
        return float(r["net_rr"])
    sys.path.insert(0, str(ROOT))
    from scripts.bar_window import FR
    r_usd = float(r["r"]) * FR["point_value"]
    slip = FR["slippage_ticks"] * FR["tick"] * FR["point_value"] if r["outcome"] in ("loss", "flatten") else 0.0
    return float(r["rr"]) - ((FR["commission_rt"] + slip) / r_usd if r_usd else 0.0)


def cmd_phantom_null(a):
    """T37 trade-matched phantom null. Phantoming a flagged set leaves the trade sequence equal to
    the base run, so the phantom result = base minus the flagged trades and gain = -(their R). The
    null draws random subsets of the SAME size from the same eligible pool, stratified by the
    --strata keys (default market x side x half, so IS and HO counts match too), and asks how often
    random phantoming gains at least as much. p = (k+1)/(D+1), k = draws with gain >= observed."""
    import csv as _csv
    import numpy as np
    from datetime import datetime
    split = datetime(2023, 6, 1)
    rows = list(_csv.DictReader(open(a.trades)))
    assert rows, f"{a.trades}: no trades"
    for r in rows:
        r["_fill"] = datetime.fromisoformat(r["fill_dt"])
        r["_half"] = "IS" if r["_fill"] < split else "HO"
        r["_mkt"] = r.get("market") or ""
        if not r["_mkt"]:
            from src.sessions import coarse_of
            r["_mkt"] = coarse_of(r["_fill"])
        r["_v"] = _net_rr(r) if a.metric == "net" else float(r["rr"])
    key = {(r["_fill"], r["side"]): i for i, r in enumerate(rows)}
    assert len(key) == len(rows), "duplicate (fill_dt, side) in the base trades"
    flagged = set()
    if a.flagged:
        for f in _csv.DictReader(open(a.flagged)):
            fd = datetime.fromisoformat(f["fill_dt"])
            sides = [f["side"]] if f.get("side") else ["long", "short"]
            hit = [key[(fd, sd)] for sd in sides if (fd, sd) in key]
            if not hit:
                msg = f"flagged fill {fd} {f.get('side')} is not a base trade"
                if a.strict:
                    raise SystemExit(msg + " (join on fill_dt+side failed; --no-strict to drop)")
                print("WARN " + msg, file=sys.stderr)
            flagged.update(hit)
    if a.flags:
        sys.path.insert(0, str(ROOT))
        from src.ext_flags import load_ext_flags
        ef = load_ext_flags(a.flags, a.labels)
        for i, r in enumerate(rows):
            assert r.get("setup_dt"), "--flags needs a setup_dt column (t27_c1 --trades-out, v0.47.0+)"
            if ef.match(r["side"], datetime.fromisoformat(r["setup_dt"])) is not None:
                flagged.add(i)
    if a.market:
        keep_m = set(a.market)
        flagged = {i for i in flagged if rows[i]["_mkt"] in keep_m}
    assert flagged, "no base trade is flagged"
    sk = [k.strip() for k in a.strata.split(",") if k.strip()]
    kmap = {"market": "_mkt", "side": "side", "half": "_half"}
    strata = {}
    for i, r in enumerate(rows):
        strata.setdefault(tuple(r[kmap[k]] for k in sk), []).append(i)
    rng = np.random.default_rng(a.seed)
    D = a.draws
    vals = np.array([r["_v"] for r in rows])
    mk = np.array([r["_mkt"] for r in rows])
    hf = np.array([r["_half"] for r in rows])
    flag_arr = np.zeros(len(rows), bool)
    flag_arr[list(flagged)] = True
    # per-draw membership counts are accumulated as sums per (market, half) cell
    cells = sorted({(m, h) for m in set(mk[flag_arr]) for h in ("IS", "HO")})
    sums = {c: np.zeros(D) for c in cells}
    for st, idx in strata.items():
        idx = np.array(idx)
        k = int(flag_arr[idx].sum())
        if k == 0:
            continue
        pick = np.argpartition(rng.random((D, len(idx))), k - 1, axis=1)[:, :k] if k < len(idx) \
            else np.tile(np.arange(len(idx)), (D, 1))
        chosen = idx[pick]                                   # D x k base-trade indices
        for c in cells:
            m_ok = (mk[chosen] == c[0]) & (hf[chosen] == c[1])
            sums[c] += (vals[chosen] * m_ok).sum(axis=1)
    out = {"trades": a.trades, "flagged_from": a.flagged or a.flags, "metric": a.metric, "draws": D,
           "seed": a.seed, "strata": sk, "rows": {}}
    markets = sorted(set(mk[flag_arr])) + ["ALL"]
    for m in markets:
        rowo = {}
        for part in ("pooled", "IS", "HO"):
            hs = ("IS", "HO") if part == "pooled" else (part,)
            ms = [x for x in markets if x != "ALL"] if m == "ALL" else [m]
            sel = flag_arr & np.isin(mk, ms) & np.isin(hf, hs)
            obs_gain = -float(vals[sel].sum())
            null_gain = -sum(sums[(mm, h)] for mm in ms for h in hs if (mm, h) in sums)
            null_gain = np.asarray(null_gain, float) if np.ndim(null_gain) else np.zeros(D)
            kk = int((null_gain >= obs_gain - 1e-9).sum())
            base_sel = np.isin(mk, ms) & np.isin(hf, hs)
            rowo[part] = {"n_flagged": int(sel.sum()), "n_base": int(base_sel.sum()),
                          "flagged_R": round(-obs_gain, 2), "base_R": round(float(vals[base_sel].sum()), 2),
                          "phantom_R": round(float(vals[base_sel].sum()) + obs_gain, 2),
                          "gain": round(obs_gain, 2), "null_mean_gain": round(float(null_gain.mean()), 2),
                          "null_sd_gain": round(float(null_gain.std()), 2),
                          "null_p95_gain": round(float(np.quantile(null_gain, 0.95)), 2),
                          "p": round((kk + 1) / (D + 1), 4)}
        out["rows"][m] = rowo
    for m, ro in out["rows"].items():
        print(f"{m:8s} " + " | ".join(
            f"{p}: n {v['n_flagged']}/{v['n_base']} flagged {v['flagged_R']:+.1f} gain {v['gain']:+.1f} "
            f"(null {v['null_mean_gain']:+.1f}±{v['null_sd_gain']:.1f}) p {v['p']:.4f}" for p, v in ro.items()))
    if a.save:
        Path(a.save).write_text(json.dumps(out, indent=1, default=str))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--dir", required=True); r.add_argument("--jobs", required=True)
    r.add_argument("-P", type=int, default=8); r.add_argument("--force", action="store_true")
    r.add_argument("--trades", action="store_true")
    j = sub.add_parser("judge"); j.add_argument("--dir", required=True); j.add_argument("--off", required=True)
    j.add_argument("--on", nargs="+", required=True); j.add_argument("--market", required=True)
    n = sub.add_parser("null"); n.add_argument("--dir", required=True); n.add_argument("--on", required=True)
    n.add_argument("--null", required=True); n.add_argument("--market", required=True); n.add_argument("--save")
    pn = sub.add_parser("phantom-null", help="T37 trade-matched phantom null (no engine run)")
    pn.add_argument("--trades", required=True, help="BASE run trades csv (t27_c1 --trades-out)")
    g = pn.add_mutually_exclusive_group(required=True)
    g.add_argument("--flagged", help="csv with fill_dt[,side] of the flagged trades (e.g. a --phantoms-out file)")
    g.add_argument("--flags", help="ext-flag interval csv (start_et,end_et,side,label) matched on setup_dt")
    pn.add_argument("--labels", default=None, help="with --flags: keep only these labels (a,b)")
    pn.add_argument("--market", nargs="*", help="restrict the flagged set to these markets (ASIA LONDON NEWYORK)")
    pn.add_argument("--strata", default="market,side,half")
    pn.add_argument("--metric", choices=["net", "gross"], default="net")
    pn.add_argument("--draws", type=int, default=5000)
    pn.add_argument("--seed", type=int, default=0)
    pn.add_argument("--no-strict", dest="strict", action="store_false")
    pn.add_argument("--save")
    a = ap.parse_args()
    {"run": cmd_run, "judge": cmd_judge, "null": cmd_null, "phantom-null": cmd_phantom_null}[a.cmd](a)


if __name__ == "__main__":
    main()
