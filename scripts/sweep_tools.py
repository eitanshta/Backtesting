"""T33+ sweep tooling: run many t27_c1 cells in parallel, judge stage 1 per market, score nulls.

  # jobs file: one job per line  "<name> <t27_c1 args...>"  (# comments allowed)
  python scripts/sweep_tools.py run  --dir reports/grid_sweep/T33 --jobs research/T33_jobs.txt -P 8
  python scripts/sweep_tools.py judge --dir reports/grid_sweep/T33 --off OFF_london --on V2b_london --market LONDON
  python scripts/sweep_tools.py null  --dir reports/grid_sweep/T33 --on V2b_london --null 'null_V2b_london_s*' --market LONDON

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
    a = ap.parse_args()
    {"run": cmd_run, "judge": cmd_judge, "null": cmd_null}[a.cmd](a)


if __name__ == "__main__":
    main()
