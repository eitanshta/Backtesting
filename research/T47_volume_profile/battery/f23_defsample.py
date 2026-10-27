"""WO#20 Part A.3: fill the F.2 / F.3 definition samples (defsample/definition_sample_<FLAG>_LONDON.csv, written by
scripts/definition_sample.py, no outcome columns) — note pre-filled with each level L, its break_dt, dev.val/vah,
line, setup close; matches_idea re-decided BY CODE with an independent day scan (own bar loader, own roll-shift loop
over the counts.json roll calendar, the levels taken from features_F23_LONDON.csv). TradingView check not done."""
import csv, json
from datetime import datetime, time, timedelta
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
fr = [pd.read_csv(ROOT / p, parse_dates=["datetime"], index_col="datetime") for p in ("data/NQ_1m_10yr.csv", "data/NQ_1m_oos.csv")]
B = pd.concat(fr).sort_index(); B = B[~B.index.duplicated(keep="last")]
B = B[(B.index >= datetime(2019, 12, 1)) & (B.index < datetime(2026, 10, 2))]
T = [t.to_pydatetime() for t in B.index]; C = B["close"].tolist(); POS = {t: i for i, t in enumerate(T)}
ROLLS = sorted((datetime.fromisoformat(k), v) for k, v in json.load(open(HERE / "counts.json"))["_meta"]["rolls"].items())
shift = lambda bt, st: sum(g for rt, g in ROLLS if bt < rt <= st)
gx = lambda t: datetime.combine(t.date() if t.time() >= time(17) else t.date() - timedelta(days=1), time(18))
F = {r["setup_dt"] + r["side"]: r for r in csv.DictReader(open(HERE / "features_F23_LONDON.csv"))}
fv = lambda x: None if x == "" else float(x)
tally = {}
for flag in ("F2_break_only", "F3_keep_c"):
    p = HERE / "defsample" / f"definition_sample_{flag}_LONDON.csv"
    rows = list(csv.DictReader(open(p)))
    k = 0
    for r in rows:
        f = F[r["setup_dt"] + r["side"]]
        S = datetime.fromisoformat(r["setup_dt"]); side = f["side"]; line = float(f["line"])
        i0, iS = POS[gx(S)] if gx(S) in POS else next(i for i, t in enumerate(T) if t >= gx(S)), POS[S]
        closes = [(T[i], C[i] + shift(T[i], S)) for i in range(i0, iS)]
        sc = C[iS]
        if flag == "F2_break_only":
            names, up = (("prth_vah", "pon_vah"), True) if side == "long" else (("prth_val", "pon_val"), False)
            m, tol, need_close = 30, 2.0, False
        else:
            names, up = ((("prth_vah", "prth_poc", "pon_vah", "pon_poc"), True) if side == "long"
                         else (("prth_val", "prth_poc", "pon_val", "pon_poc"), False))
            m, tol, need_close = 15, 4.0, True
        parts, dec = [], False
        for n in names:
            L = fv(f[n])
            if L is None:
                parts.append(f"{n} n/a"); continue
            b = next((t for t, cl in closes if (cl > L if up else cl < L)), None)
            ok = (b is not None and b <= S - timedelta(minutes=m) and abs(line - L) <= tol
                  and (not need_close or ((sc > L) if up else (sc < L))))
            dec |= ok
            parts.append(f"{n} {L} break {b:%H:%M}" if b else f"{n} {L} break none")
        r["matches_idea"] = "y" if int(dec) == int(r["flagged"]) else "n"
        r["note"] = (f"{side} line {line} setup close {sc}; dev val {f['dev_val']} vah {f['dev_vah']}; " + "; ".join(parts)
                     + f"; rule: break >= {m} min before S, |line - L| <= {tol}"
                     + (", setup close on the broken side" if need_close else "")
                     + f" -> independent {int(dec)} | checked by code on the user's behalf; TradingView visual check not done")
        k += r["matches_idea"] == "y"
    with open(p, "w", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    tally[flag] = f"{k}/{len(rows)}"
print(tally)
(HERE / "results" / "F23" / "definition_tally.json").write_text(json.dumps(tally, indent=1))
