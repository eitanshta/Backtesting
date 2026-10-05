"""T37.A analysis: stage-1 judgement per market x arm x k, removal / friction shares, gains by period,
per-trade files for the family-wise bootstrap. Reads research/T37/A_stopcap/runs/*.json|csv."""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.sweep_tools import judge, row  # noqa: E402

R = D / "runs"
PT = D / "per_trade"
PT.mkdir(exist_ok=True)
MK = {"asia": "ASIA", "london": "LONDON", "ny": "NEWYORK"}
KS = {"k175": 1.75, "k200": 2.0, "k250": 2.5}
SPLIT = datetime(2023, 6, 1)
PERIODS = [("IS", lambda d: d < SPLIT), ("2023H2", lambda d: SPLIT <= d < datetime(2024, 1, 1)),
           ("2024", lambda d: d.year == 2024), ("2025", lambda d: d.year == 2025), ("2026", lambda d: d.year == 2026)]


def rd(p):
    rows = list(csv.DictReader(open(p)))
    for r in rows:
        r["_f"] = datetime.fromisoformat(r["fill_dt"])
        r["_net"] = float(r["net_rr"])
        r["_gross"] = float(r["rr"])
        r["_k"] = (r["fill_dt"], r["side"])
    return rows


def ssum(rows, key, pred=lambda d: True):
    return sum(r[key] for r in rows if pred(r["_f"]))


out = {}
for m, M in MK.items():
    off_j = json.loads((R / f"OFF_{m}.json").read_text())
    off = rd(R / f"OFF_{m}.csv")
    offk = {r["_k"]: r for r in off}
    fr_off = ssum(off, "_gross") - ssum(off, "_net")
    for t in KS:
        for arm in ("SK", "PH"):
            name = f"{arm}_{t}_{m}"
            jp = R / f"{name}.json"
            if not jp.exists():
                continue
            on_j = json.loads(jp.read_text())
            assert "-dirty" not in on_j["code_version"], name
            assert on_j["last_bar"] < "2026-10-02", name
            j = judge(off_j, on_j, M)
            on = rd(R / f"{name}.csv")
            onk = {r["_k"]: r for r in on}
            if arm == "PH":
                ph = rd(R / f"{name}_ph.csv")
                removed = ph
                assert len(on) + len(ph) == len(off), (name, len(on), len(ph), len(off))
                assert all(r["_k"] in offk for r in on) and all(r["_k"] in offk for r in ph), name
                subs = []
            else:
                removed = [r for r in off if r["_k"] not in onk]
                subs = [r for r in on if r["_k"] not in offk]
            fr_rem = ssum(removed, "_gross") - ssum(removed, "_net")
            d_net = ssum(on, "_net") - ssum(off, "_net")
            d_gross = ssum(on, "_gross") - ssum(off, "_gross")
            per = {p: round(ssum(on, "_net", f) - ssum(off, "_net", f), 2) for p, f in PERIODS}
            gain = d_net
            share_2526 = (per["2025"] + per["2026"]) / gain if gain > 0 else None
            rec = dict(cell=name, market=M, arm=arm, k=KS[t], code=on_j["code_version"],
                       off=j["off"], on=j["on"], years_ok=j["years_ok"], c1=j["c1"], c2=j["c2"], c3=j["c3"],
                       stage1=j["stage1"], n_removed=len(removed), removed_share=round(len(removed) / len(off), 3),
                       removed_net=round(ssum(removed, "_net"), 2), removed_gross=round(ssum(removed, "_gross"), 2),
                       n_subs=len(subs), subs_net=round(ssum(subs, "_net"), 2),
                       friction_share_removed=round(fr_rem / fr_off, 3) if fr_off else None,
                       d_net=round(d_net, 2), d_gross=round(d_gross, 2), d_friction_part=round(d_net - d_gross, 2),
                       gain_by_period=per, share_2025_26=None if share_2526 is None else round(share_2526, 2),
                       installed_on=on_j["setups_installed"], installed_off=off_j["setups_installed"],
                       q_inst=round(1 - on_j["setups_installed"] / off_j["setups_installed"], 4),
                       rejected=on_j.get("rejected_by_reason"),
                       phantom_by_reason=on_j.get("PHANTOM", {}).get("by_reason"))
            out[name] = rec
            # per-trade file: union of OFF and ON trades with net off / on and flags
            with open(PT / f"{name}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["fill_dt", "side", "market", "half", "net_off", "net_on", "gross_off", "gross_on",
                            "flag", "cell"])
                phk = {r["_k"] for r in removed} if arm == "PH" else set()
                for r in off:
                    o = onk.get(r["_k"])
                    flag = ("phantom" if r["_k"] in phk else "") if arm == "PH" else ("" if o else "removed")
                    w.writerow([r["fill_dt"], r["side"], r["market"], "IS" if r["_f"] < SPLIT else "HO",
                                r["net_rr"], o["net_rr"] if o else "", r["rr"], o["rr"] if o else "", flag, name])
                for r in subs:
                    w.writerow([r["fill_dt"], r["side"], r["market"], "IS" if r["_f"] < SPLIT else "HO",
                                "", r["net_rr"], "", r["rr"], "substitute", name])
(D / "stage1_summary.json").write_text(json.dumps(out, indent=1, default=str))

YEARS = list(range(2020, 2027))
for name, r in out.items():
    o, n = r["off"], r["on"]
    print(f"{name:15s} k {r['k']:4} {n['n']:5d}t WR {n['wr']:4.1f} net {n['net']:+6.1f} IS {n['IS']:+6.1f} "
          f"HO {n['HO']:+6.1f} dd {n['dd']:5.1f} g/t {n['gper']:+.3f} | dIS {n['IS']-o['IS']:+5.1f} "
          f"dHO {n['HO']-o['HO']:+5.1f} yrs {r['years_ok']}/7 S1 {'PASS' if r['stage1'] else 'no'} | rm "
          f"{r['removed_share']:.0%} rmNet {r['removed_net']:+.1f} subs {r['n_subs']} ({r['subs_net']:+.1f}) "
          f"frShare {r['friction_share_removed']} dNet {r['d_net']:+.1f}=gross {r['d_gross']:+.1f}"
          f"+fric {r['d_friction_part']:+.1f} q_inst {r['q_inst']}")
