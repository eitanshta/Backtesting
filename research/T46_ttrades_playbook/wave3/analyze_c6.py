"""T46.C6 WO#14 Part A analysis (raw, no verdict): per-run stats, cut-trade subset, occupancy, P2-X numbers.

  .venv/bin/python research/T46_ttrades_playbook/wave3/analyze_c6.py
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from datetime import datetime, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNS = HERE / "runs"
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
sys.path.insert(0, str(ROOT / "research/T46_ttrades_playbook/wave1"))
from features import load_bars  # noqa: E402


def load(name):
    p = RUNS / f"{name}.csv" if not str(name).endswith(".csv") else Path(name)
    out = []
    for r in csv.DictReader(open(p)):
        f = datetime.fromisoformat(r["fill_dt"]); e = datetime.fromisoformat(r["exit_dt"]) if r["exit_dt"] else None
        out.append(dict(fill=r["fill_dt"], fill_dt=f, exit_dt=e, setup=r["setup_dt"], side=r["side"], net=float(r["net_rr"]),
                        rr=float(r["rr"]), r=float(r["r"]), stop=float(r["stop"]), outcome=r["outcome"], ek=r["exit_kind"],
                        bars=int(r["bars_held"] or 0), half="IS" if f < SPLIT else "HO", year=f.year))
    return out


def wr(L):
    d = sum(x["outcome"] in ("win", "loss") for x in L)
    return round(100 * sum(x["outcome"] == "win" for x in L) / d, 1) if d else None


def maxdd(L):
    pk = cum = dd = 0.0
    for x in sorted(L, key=lambda t: t["fill"]):
        cum += x["net"]; pk = max(pk, cum); dd = max(dd, pk - cum)
    return round(dd, 2)


def window_close(t):
    """the window the trade was filled in and its close datetime (Asia 20-00 -> next 00:00; London 02-09:30)."""
    f = t["fill_dt"]
    if f.time() >= time(20, 0):
        return datetime.combine(f.date(), time(0)) .replace() + (datetime(2000, 1, 2) - datetime(2000, 1, 1))
    if time(2, 0) <= f.time() < time(9, 30):
        return datetime.combine(f.date(), time(9, 30))
    return None


A = load_bars(); DT = A["dt"]


def gapped_through(t):
    """SL exit whose exit bar OPENED beyond the stop (a gap through the stop); bars-only check."""
    if t["ek"] != "SL" or t["exit_dt"] is None:
        return False
    i = int(np.searchsorted(DT, np.datetime64(t["exit_dt"], "m")))
    if i >= len(DT) or DT[i] != np.datetime64(t["exit_dt"], "m"):
        return False
    o = A["o"][i]
    return (o > t["stop"]) if t["side"] == "short" else (o < t["stop"])


def summ(T, J=None):
    s = {"n": len(T), "wr": wr(T), "gross": round(sum(x["rr"] for x in T), 2), "net": round(sum(x["net"] for x in T), 2)}
    for h in ("IS", "HO"):
        H = [x for x in T if x["half"] == h]
        s[h] = dict(n=len(H), net=round(sum(x["net"] for x in H), 2), wr=wr(H), dd=maxdd(H))
    s["years"] = {y: round(sum(x["net"] for x in T if x["year"] == y), 2) for y in YEARS}
    for sd in ("long", "short"):
        S = [x for x in T if x["side"] == sd]; s[sd] = dict(n=len(S), net=round(sum(x["net"] for x in S), 2))
    ek = sorted({x["ek"] for x in T})
    s["exit_kinds"] = {k: dict(n=sum(1 for x in T if x["ek"] == k), net=round(sum(x["net"] for x in T if x["ek"] == k), 2)) for k in ek}
    b = sorted(x["bars"] for x in T); s["median_bars_held"] = b[len(b) // 2] if b else None
    past = [x for x in T if window_close(x) and x["exit_dt"] and x["exit_dt"] > window_close(x)]
    s["held_past_window_close"] = dict(n=len(past), net=round(sum(x["net"] for x in past), 2))
    dead = [x for x in T if x["exit_dt"] and time(0, 0) <= x["exit_dt"].time() < time(2, 0)]
    s["exits_in_dead_hours_00_02"] = dict(n=len(dead), net=round(sum(x["net"] for x in dead), 2),
                                          sl_gapped_through=sum(gapped_through(x) for x in dead))
    s["sl_gapped_through_all"] = sum(gapped_through(x) for x in T)
    lon = [x for x in T if time(2, 0) <= x["fill_dt"].time() < time(9, 30)]
    asia = [x for x in T if x["fill_dt"].time() >= time(20, 0)]
    s["by_window"] = {"asia": dict(n=len(asia), net=round(sum(x["net"] for x in asia), 2)),
                      "london": dict(n=len(lon), net=round(sum(x["net"] for x in lon), 2))}
    if J:
        s["code_version"] = J.get("code_version"); s["last_bar"] = J.get("last_bar"); s["installed"] = J.get("setups_installed")
    return s


def cut_subset(OFF, ON):
    kon = {(x["fill"], x["side"]): x for x in ON}
    cut = [x for x in OFF if x["ek"] in ("session_end", "session_gap")]
    o = {}
    for h in ("ALL", "IS", "HO"):
        C = [x for x in cut if h == "ALL" or x["half"] == h]
        on = [kon.get((x["fill"], x["side"])) for x in C]
        o[h] = dict(n=len(C), off_net=round(sum(x["net"] for x in C), 2), on_found=sum(v is not None for v in on),
                    on_net=round(sum(v["net"] for v in on if v is not None), 2),
                    on_exit_kinds={k: sum(1 for v in on if v is not None and v["ek"] == k) for k in sorted({v["ek"] for v in on if v is not None})})
    koff = {(x["fill"], x["side"]): x for x in OFF if x["ek"] not in ("session_end", "session_gap")}
    shared = set(koff) & set(kon)
    mism = [k for k in shared if (koff[k]["outcome"], round(koff[k]["net"], 4)) != (kon[k]["outcome"], round(kon[k]["net"], 4))]
    lost = [koff[k] for k in set(koff) - set(kon)]
    new = [kon[k] for k in set(kon) - set(koff) - {(x["fill"], x["side"]) for x in cut}]
    o["noncut_shared"] = len(shared); o["noncut_mismatch"] = len(mism)
    o["noncut_lost"] = dict(n=len(lost), net=round(sum(x["net"] for x in lost), 2),
                            by_half={h: round(sum(x["net"] for x in lost if x["half"] == h), 2) for h in ("IS", "HO")})
    o["new_in_on"] = dict(n=len(new), net=round(sum(x["net"] for x in new), 2),
                          by_half={h: round(sum(x["net"] for x in new if x["half"] == h), 2) for h in ("IS", "HO")})
    return o, cut, kon


def p2x(OFF, ON, cousin, name):
    so, sn = summ(OFF), summ(ON)
    d = {h: round(sn[h]["net"] - so[h]["net"], 2) for h in ("IS", "HO")}
    gain = sn["net"] - so["net"]
    k_on = max(1, round(0.05 * len(ON))); k_off = max(1, round(0.05 * len(OFF)))
    top = sum(sorted((x["net"] for x in ON), reverse=True)[:k_on]) - sum(sorted((x["net"] for x in OFF), reverse=True)[:k_off])
    best = max(sn["years"], key=sn["years"].get)
    wo = (sn["net"] - sn["years"][best]) - (so["net"] - so["years"][best])
    yrs = sum(1 for y in YEARS if sn["years"][y] >= so["years"][y] - 1e-9)
    out = dict(delta=d, gain=round(gain, 2), stage_net_ok=bool(d["IS"] >= -3 and d["HO"] >= -3 and max(d.values()) > 0),
               years_not_worse=yrs, top5_on_minus_top5_off=round(top, 2), top5_share=None if gain <= 0 else round(top / gain, 3),
               best_on_year=best, gain_without_best_on_year=round(wo, 2),
               dd={h: dict(on=sn[h]["dd"], off=so[h]["dd"], ratio=round(sn[h]["dd"] / max(1e-9, so[h]["dd"]), 3)) for h in ("IS", "HO")})
    if cousin is not None:
        sc = summ(cousin)
        out["cousin240_delta"] = {h: round(sc[h]["net"] - so[h]["net"], 2) for h in ("IS", "HO")}
        out["cousin240_sign_agrees"] = all((out["cousin240_delta"][h] > 0) == (d[h] > 0) for h in ("IS", "HO"))
    return out


def guards(off_csv, on_csv):
    r = subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "scripts/p2x_guards.py"), "--off", str(off_csv), "--on", str(on_csv)],
                       capture_output=True, text=True, cwd=ROOT)
    return (r.stdout + r.stderr).strip()


def main():
    J = lambda n: json.loads((RUNS / f"{n}.json").read_text()) if (RUNS / f"{n}.json").exists() else {}
    base = {"asia": ROOT / "research/T45_range_used/runs/OFF_asia.csv"}
    res = {"runs": {}}
    names = ["OFF_combined", "ON_combined", "ON240_combined", "ON720_combined", "ON_asia", "ON240_asia", "ON720_asia", "OFFL16_london", "ONL16_london"]
    R = {n: load(n) for n in names if (RUNS / f"{n}.csv").exists()}
    R["OFF_asia"] = load(base["asia"])
    for n, T in R.items():
        res["runs"][n] = summ(T, J(n))
        s = res["runs"][n]
        print(f"{n:15s} n {s['n']:5d} wr {s['wr']} net {s['net']:+8.2f} IS {s['IS']['net']:+7.2f} HO {s['HO']['net']:+7.2f} dd {s['IS']['dd']}/{s['HO']['dd']} "
              f"medbars {s['median_bars_held']} past-close {s['held_past_window_close']} dead-hour exits {s['exits_in_dead_hours_00_02']} "
              f"gap-SL all {s['sl_gapped_through_all']} windows {s['by_window']} {s.get('code_version')} last {s.get('last_bar')}")
        print(f"                exits {s['exit_kinds']} L {s['long']['net']:+.1f} S {s['short']['net']:+.1f} years {s['years']}")
    # identity checks
    t45l = ROOT / "research/T45_range_used/runs/OFF_london.csv"
    res["identity"] = {
        "OFF_combined_vs_S6": dict(n=res["runs"]["OFF_combined"]["n"], net=res["runs"]["OFF_combined"]["net"],
                                   IS=res["runs"]["OFF_combined"]["IS"]["net"], HO=res["runs"]["OFF_combined"]["HO"]["net"]),
        "OFFL16_equals_T45_london": (RUNS / "OFFL16_london.csv").read_bytes() == t45l.read_bytes() if (RUNS / "OFFL16_london.csv").exists() else None}
    print("identity", res["identity"])
    for cell, off, on, cou in (("combined", "OFF_combined", "ON_combined", "ON240_combined"), ("asia", "OFF_asia", "ON_asia", "ON240_asia"),
                               ("london_hold", "OFFL16_london", "ONL16_london", None)):
        if on not in R:
            continue
        cs, cut, kon = cut_subset(R[off], R[on])
        px = p2x(R[off], R[on], R.get(cou) if cou else None, cell)
        offp = (RUNS / f"{off}.csv") if off != "OFF_asia" else base["asia"]
        g = guards(offp, RUNS / f"{on}.csv")
        res[cell] = dict(cut_subset=cs, p2x=px, guards=g)
        if cell == "combined":
            so, sn = res["runs"][off], res["runs"][on]
            res[cell]["london_window_trades"] = dict(off=so["by_window"]["london"], on=sn["by_window"]["london"])
            res[cell]["asia_window_trades"] = dict(off=so["by_window"]["asia"], on=sn["by_window"]["asia"])
        print(f"== {cell}: cut {json.dumps(cs)}\n   p2x {json.dumps(px)}\n   guards: {g}")
        if cell == "asia":
            print("   20 Asia cut trades OFF vs ON:")
            for x in cut[:20]:
                y = kon.get((x["fill"], x["side"]))
                print(f"    {x['fill']} {x['side']:5s} OFF {x['ek']:11s} {str(x['exit_dt'])[5:16]} rr {x['rr']:+.3f} bars {x['bars']:3d} | "
                      + ("ON missing" if y is None else f"ON {y['ek']:11s} {str(y['exit_dt'])[5:16]} rr {y['rr']:+.3f} bars {y['bars']:3d}"))
    (HERE / "results_c6.json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
