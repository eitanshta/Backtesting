"""T46 W2 WO#9: B1 run analysis — per-run stats, mechanism split vs OFF, stage-1 / stage-2 checks (raw, no verdict).

  .venv/bin/python research/T46_ttrades_playbook/wave2/analyze_b1.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
SPLIT = datetime(2023, 6, 1)
YEARS = list(range(2020, 2027))
MK = {"asia": "ASIA", "london": "LONDON", "ny_c2": "NEWYORK", "ny_noc2": "NEWYORK_noc2"}
TAGS = ("OFF", "ON", "CL", "OFF14", "ON14", "ONPS")


def load(tag, m):
    p = RUNS / f"{tag}_{m}.csv"
    if not p.exists():
        return None
    out = []
    for r in csv.DictReader(open(p)):
        f = datetime.fromisoformat(r["fill_dt"])
        out.append(dict(fill=r["fill_dt"], setup=r["setup_dt"], side=r["side"], net=float(r["net_rr"]), rr=float(r["rr"]),
                        r=float(r["r"]), outcome=r["outcome"], entry=r["entry"], half="IS" if f < SPLIT else "HO", year=f.year))
    return out


def meta(tag, m):
    p = RUNS / f"{tag}_{m}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def wr(L):
    d = sum(x["outcome"] in ("win", "loss") for x in L)
    return round(100 * sum(x["outcome"] == "win" for x in L) / d, 1) if d else None


def maxdd(L):
    pk = cum = dd = 0.0
    for x in sorted(L, key=lambda t: t["fill"]):
        cum += x["net"]; pk = max(pk, cum); dd = max(dd, pk - cum)
    return round(dd, 2)


def summ(T, feats, J):
    s = {"n": len(T), "wr": wr(T), "gross": round(sum(x["rr"] for x in T), 2), "net": round(sum(x["net"] for x in T), 2),
         "gross_per_t": round(sum(x["rr"] for x in T) / max(1, len(T)), 4)}
    for h in ("IS", "HO"):
        H = [x for x in T if x["half"] == h]
        s[h] = dict(n=len(H), net=round(sum(x["net"] for x in H), 2), wr=wr(H), dd=maxdd(H))
    s["years"] = {y: round(sum(x["net"] for x in T if x["year"] == y), 2) for y in YEARS}
    for sd in ("long", "short"):
        S = [x for x in T if x["side"] == sd]; s[sd] = dict(n=len(S), net=round(sum(x["net"] for x in S), 2), wr=wr(S))
    rs = sorted(x["r"] for x in T)
    s["median_R"] = rs[len(rs) // 2] if rs else None
    s["share_R_lt_17"] = round(sum(v < 17 for v in rs) / max(1, len(rs)), 4)
    s["share_R_lt_12"] = round(sum(v < 12 for v in rs) / max(1, len(rs)), 4)
    tas = [x for x in T if feats.get((x["setup"], x["side"]), {}).get("trigger_at_setup") == "1"]
    s["trigger_at_setup_feature"] = dict(n=len(tas), net=round(sum(x["net"] for x in tas), 2))
    s["installed"] = J.get("setups_installed"); s["rejected"] = J.get("rejected_by_reason"); s["code_version"] = J.get("code_version")
    return s


def depth_bucket(f):
    b = f["bucket"]
    if b in ("no_run", "line_eq"):
        return b
    shallow = (f["side"] == "short" and b == "line_above_S6") or (f["side"] == "long" and b == "line_below_S6")
    return "line_shallower" if shallow else "line_deeper"


def mechanism(ON, OFF, feats):
    kon = {(x["setup"], x["side"]): x for x in ON}; koff = {(x["setup"], x["side"]): x for x in OFF}
    out = {"price": {}, "depth": {}}
    for scheme in ("price", "depth"):
        for key in set(kon) | set(koff):
            f = feats.get(key)
            b = "not_in_base_features" if f is None else (f["bucket"] if scheme == "price" else depth_bucket(f))
            d = out[scheme].setdefault(b, dict(on_n=0, on_net=0.0, off_n=0, off_net=0.0, shared=0, only_on=0, only_off=0,
                                               only_on_net=0.0, only_off_net=0.0))
            if key in kon:
                d["on_n"] += 1; d["on_net"] += kon[key]["net"]
            if key in koff:
                d["off_n"] += 1; d["off_net"] += koff[key]["net"]
            if key in kon and key in koff:
                d["shared"] += 1
            elif key in kon:
                d["only_on"] += 1; d["only_on_net"] += kon[key]["net"]
            else:
                d["only_off"] += 1; d["only_off_net"] += koff[key]["net"]
        for d in out[scheme].values():
            for k in ("on_net", "off_net", "only_on_net", "only_off_net"):
                d[k] = round(d[k], 2)
            d["gain"] = round(d["on_net"] - d["off_net"], 2)
    # identity inside no_run / line_eq: shared setups must have identical fill/outcome
    mism = []
    for key in set(kon) & set(koff):
        f = feats.get(key)
        if f and f["bucket"] in ("no_run", "line_eq"):
            a, b = kon[key], koff[key]
            if (a["fill"], a["entry"], a["outcome"], round(a["net"], 4)) != (b["fill"], b["entry"], b["outcome"], round(b["net"], 4)):
                mism.append(dict(setup=key[0], side=key[1], on=(a["fill"], a["entry"], a["outcome"]), off=(b["fill"], b["entry"], b["outcome"])))
    out["identity_mismatches_no_run_line_eq"] = dict(n=len(mism), first5=mism[:5])
    return out


def tail(ON, OFF):
    gain = sum(x["net"] for x in ON) - sum(x["net"] for x in OFF)
    k_on = max(1, round(0.05 * len(ON))); k_off = max(1, round(0.05 * len(OFF)))
    top_on = sum(sorted((x["net"] for x in ON), reverse=True)[:k_on])
    top_off = sum(sorted((x["net"] for x in OFF), reverse=True)[:k_off])
    yon = {y: sum(x["net"] for x in ON if x["year"] == y) for y in YEARS}
    best = max(yon, key=yon.get)
    g_wo = (sum(x["net"] for x in ON if x["year"] != best)) - (sum(x["net"] for x in OFF if x["year"] != best))
    return dict(gain=round(gain, 2), top5_on_minus_top5_off=round(top_on - top_off, 2),
                top5_share_of_gain=None if gain <= 0 else round((top_on - top_off) / gain, 3),
                best_on_year=best, gain_without_best_on_year=round(g_wo, 2))


def main():
    res = {}
    for m, MKT in MK.items():
        feats = {(r["setup_dt"], r["side"]): r for r in csv.DictReader(open(HERE / f"features_b1_{MKT}.csv"))}
        R = {t: load(t, m) for t in TAGS}
        if R["OFF"] is None or R["ON"] is None:
            continue
        S = {t: summ(R[t], feats, meta(t, m)) for t in TAGS if R[t] is not None}
        o = {"runs": S, "mechanism_ON": mechanism(R["ON"], R["OFF"], feats)}
        if R["CL"] is not None:
            o["mechanism_CL"] = mechanism(R["CL"], R["OFF"], feats)
        off, on = S["OFF"], S["ON"]
        d = {h: round(on[h]["net"] - off[h]["net"], 2) for h in ("IS", "HO")}
        yrs_ok = sum(1 for y in YEARS if on["years"][y] >= off["years"][y] - 1e-9)
        s1 = d["IS"] >= -3 and d["HO"] >= -3 and max(d.values()) > 0 and yrs_ok >= 4 and on["gross_per_t"] > 0
        if MKT.startswith("NEWYORK"):
            s1 = s1 and on["IS"]["net"] > 0 and on["HO"]["net"] > 0
        chk = {"delta_ON_minus_OFF": d, "years_not_worse": yrs_ok, "gross_per_t_ON": on["gross_per_t"], "stage1": bool(s1)}
        if "CL" in S:
            dc = {h: round(S["CL"][h]["net"] - off[h]["net"], 2) for h in ("IS", "HO")}
            chk["cousin_delta"] = dc
            chk["cousin_sign_agrees_both_halves"] = all((dc[h] > 0) == (d[h] > 0) for h in ("IS", "HO"))
        chk["gain_by_depth_bucket"] = {b: v["gain"] for b, v in o["mechanism_ON"]["depth"].items()}
        chk["tail"] = tail(R["ON"], R["OFF"])
        chk["dd_ok"] = {h: bool(on[h]["dd"] <= 2 * off[h]["dd"]) for h in ("IS", "HO")}
        chk["dd"] = {h: dict(on=on[h]["dd"], off=off[h]["dd"]) for h in ("IS", "HO")}
        if "ON14" in S and "OFF14" in S:
            d14 = {h: round(S["ON14"][h]["net"] - S["OFF14"][h]["net"], 2) for h in ("IS", "HO")}
            chk["floor14_delta"] = d14
            chk["floor14_sign_agrees"] = all((d14[h] > 0) == (d[h] > 0) for h in ("IS", "HO"))
        chk["installed_ratio_ON_OFF"] = None if not off["installed"] else round(on["installed"] / off["installed"], 4)
        chk["n_ratio_ON_OFF"] = round(on["n"] / off["n"], 4)
        chk["null_needed"] = bool(chk["installed_ratio_ON_OFF"] is not None and chk["installed_ratio_ON_OFF"] < 0.9)
        chk["R_lt_12_pp_ON_minus_OFF"] = round(100 * (on["share_R_lt_12"] - off["share_R_lt_12"]), 2)
        o["checks"] = chk
        res[MKT] = o
        print(f"== {MKT}")
        for t, s in S.items():
            print(f"  {t:6s} n {s['n']:5d} wr {s['wr']} net {s['net']:+8.2f} IS {s['IS']['net']:+7.2f} HO {s['HO']['net']:+7.2f} "
                  f"dd {s['IS']['dd']}/{s['HO']['dd']} gross/t {s['gross_per_t']:+.4f} medR {s['median_R']} R<17 {s['share_R_lt_17']} "
                  f"R<12 {s['share_R_lt_12']} inst {s['installed']} tas {s['trigger_at_setup_feature']} L {s['long']['net']:+.1f} S {s['short']['net']:+.1f}")
            print(f"         years {s['years']} rej {s['rejected']}")
        for sch in ("price", "depth"):
            print(f"  mech[{sch}]: " + " | ".join(f"{b}: ON {v['on_n']}t {v['on_net']:+.1f} OFF {v['off_n']}t {v['off_net']:+.1f} gain {v['gain']:+.1f} (shared {v['shared']}, onlyON {v['only_on']} {v['only_on_net']:+.1f}, onlyOFF {v['only_off']} {v['only_off_net']:+.1f})"
                                             for b, v in sorted(o["mechanism_ON"][sch].items())))
        print(f"  identity no_run/line_eq mismatches: {o['mechanism_ON']['identity_mismatches_no_run_line_eq']}")
        print(f"  checks: {json.dumps(chk, default=str)}")
    (HERE / "results_b1.json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
