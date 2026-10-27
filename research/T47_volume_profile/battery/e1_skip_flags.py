"""T47 Wave E, E.1.5 (WO#9 step 5) — the 'too close to pay' skip-row flag files from the v0.50.0 record runs.
No outcome column is read. VP10skip: nearest candidate in the trade direction < 0.5R (vp_cand_r < 0.5);
VP10skip6: < 6 pt. Distance recovered on the 0.25 grid from vp_cand_r x R (csv rounds vp_cand_r to 4 dp).
Rows [S, S+1min), the trade's side (Wave-L §1.3 convention). Fills without any candidate are not flagged.
-> flags/E1/VP10skip_<M>.csv, VP10skip6_<M>.csv, results/E1/skip_counts.json, power/E1/jobs.txt"""
import csv, json
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPLIT = datetime(2023, 6, 1)
MKTS = {"ASIA": "asia", "LONDON": "london", "NEWYORK": "ny_c2", "NEWYORK_noc2": "ny_noc2"}
USE = ["setup_dt", "fill_dt", "side", "r", "vp_tp_src", "vp_cand_r"]
counts, jobs = {}, []
for M, m in MKTS.items():
    df = pd.read_csv(HERE / "runs" / "E1" / f"REC_{m}.csv", usecols=USE)
    for stem, rule in (("VP10skip", lambda d, r: d < 0.5 * r), ("VP10skip6", lambda d, r: d < 6.0)):
        rows, c = [], {}
        for x in df.itertuples():
            h = "IS" if datetime.fromisoformat(x.fill_dt) < SPLIT else "HO"
            c.setdefault(f"{h}_n", 0); c[f"{h}_n"] += 1
            if pd.isna(x.vp_cand_r):
                continue
            d = round(x.vp_cand_r * x.r / 0.25) * 0.25
            if rule(d, x.r):
                S = datetime.fromisoformat(x.setup_dt)
                rows.append((S, S + timedelta(minutes=1), x.side, stem.lower()))
                c[f"{h}_flag"] = c.get(f"{h}_flag", 0) + 1
                c[f"{h}_{x.side}_flag"] = c.get(f"{h}_{x.side}_flag", 0) + 1
        p = HERE / "flags" / "E1" / f"{stem}_{M}.csv"
        with p.open("w", newline="") as f:
            w = csv.writer(f); w.writerow(["start_et", "end_et", "side", "label"])
            for a, b, sd, lab in rows:
                w.writerow([a, b, sd, lab])
        c["ALL_flag"] = len(rows); c["ALL_n"] = len(df)
        for h in ("ALL", "IS", "HO"):
            c[f"{h}_share"] = round(c.get(f"{h}_flag", 0) / max(1, c[f"{h}_n"]), 4)
        counts[f"{stem}_{M}"] = c
        print(stem, M, c)
        jobs.append(f".venv/bin/python scripts/power_check.py --trades research/T47_volume_profile/battery/runs/E1/OFF_{m}.csv "
                    f"--flags research/T47_volume_profile/battery/flags/E1/{stem}_{M}.csv --reps 300 --draws 2000 --seed 1 "
                    f"--save research/T47_volume_profile/battery/power/E1/power_{stem}_{M}.json "
                    f"> research/T47_volume_profile/battery/power/E1/power_{stem}_{M}.log 2>&1")
(HERE / "results" / "E1" / "skip_counts.json").write_text(json.dumps(counts, indent=1))
(HERE / "power" / "E1" / "jobs.txt").write_text("\n".join(jobs) + "\n")
