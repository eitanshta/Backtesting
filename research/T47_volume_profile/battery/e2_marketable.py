"""T47 E.2 WO#11 — outcome-free check: was each filled order RESTING (price on the near side of the level at the close
of the bar before the fill) or MARKETABLE (that close already at/through the level — a limit could not rest there;
the engine books the level)? Reads fill_dt / side / entry only. -> results/E2/marketable.json"""
import json, sys
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from src import volume_profile as vp   # noqa: E402
df = vp.load_bars([ROOT / "data/NQ_1m_10yr.csv", ROOT / "data/NQ_1m_oos.csv"])
df = df[(df.index >= datetime(2019, 12, 1)) & (df.index < datetime(2026, 10, 2))]
pos = {t: i for i, t in enumerate(df.index)}
C, O = df["close"].values, df["open"].values
out = {}
for cell in ("P", "f", "t", "n", "sp", "sm", "L", "w19"):
    T = pd.read_csv(HERE / "runs" / "E2" / f"{cell}.csv", usecols=["fill_dt", "side", "entry", "vpb_gap_fill", "vpb_gap_pts"])
    r = {}
    for h in ("ALL", "IS", "HO"):
        S = T if h == "ALL" else T[(T.fill_dt < "2023-06-01") == (h == "IS")]
        mk = op = 0
        gp = []
        for x in S.itertuples():
            k = pos[pd.Timestamp(x.fill_dt)]
            c = C[k - 1]
            # v0.51.1: the ORDER level = the fill price minus the gap (a gap fill books the open)
            lvl = (x.entry - x.vpb_gap_pts) if x.side == "short" else (x.entry + x.vpb_gap_pts)
            mk += (c >= lvl) if x.side == "short" else (c <= lvl)
            op += (O[k] >= lvl) if x.side == "short" else (O[k] <= lvl)
            if x.vpb_gap_fill == 1:
                gp.append(x.vpb_gap_pts)
        r[h] = dict(n=len(S), marketable_at_last_close=int(mk), resting=int(len(S) - mk),
                    share_marketable=round(mk / max(1, len(S)), 4), fill_bar_open_through_level=int(op),
                    gap_fills=len(gp), gap_share=round(len(gp) / max(1, len(S)), 4),
                    gap_pts_p50=float(np.quantile(gp, .5)) if gp else None,
                    gap_pts_p90=float(np.quantile(gp, .9)) if gp else None)
    out[cell] = r
    print(cell, r)
(HERE / "results" / "E2" / "marketable.json").write_text(json.dumps(out, indent=1))
