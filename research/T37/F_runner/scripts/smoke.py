"""T37.F smoke: verify 20 runner trades (F1_asia) against 1m bars by hand-rule."""
import sys; from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]; sys.path.insert(0, str(ROOT))
from datetime import datetime
import pandas as pd, numpy as np
from scripts.bar_window import load_window, SOURCES
d = pd.read_csv(ROOT/'research/T37/F_runner/runs/F1_asia.csv', parse_dates=['fill_dt','exit_dt'])
f = 0.6667
sel = pd.concat([d[d.exit_kind=='TP+session_end'].iloc[::25].head(8), d[d.exit_kind=='TP+SL'].iloc[::20].head(8),
                 d[d.exit_kind=='SL'].iloc[::50].head(2), d[d.exit_kind=='session_end'].iloc[::20].head(2)])
bars, _ = load_window(datetime(2020,1,1), datetime(2026,10,2), SOURCES)
B = pd.DataFrame([(b.dt,b.o,b.h,b.l,b.c) for b in bars], columns=['dt','o','h','l','c']).set_index('dt')
assert B.index[-1] < pd.Timestamp('2026-10-02')
bad = 0
for t in sel.itertuples():
    seg = B.loc[t.fill_dt:t.exit_dt]
    sh = t.side == 'short'
    tp_hit = seg[(seg.l <= t.tp) if sh else (seg.h >= t.tp)]
    tp_t = tp_hit.index[0] if len(tp_hit) else None
    st_hit = seg[(seg.h >= t.stop) if sh else (seg.l <= t.stop)]
    st_t = st_hit.index[0] if len(st_hit) else None
    ex = B.loc[t.exit_dt]
    if t.exit_kind.startswith('TP+'):
        if t.exit_kind == 'TP+SL':
            runner = -1.0
        else:
            px = ex.o  # engine flattens at the open of the first out-of-window bar
            runner = ((px - t.entry) if not sh else (t.entry - px)) / t.r
        exp = f * 1.0 + (1 - f) * runner
    elif t.exit_kind == 'SL':
        exp = -1.0
    else:
        px = ex.o; exp = ((px - t.entry) if not sh else (t.entry - px)) / t.r
    ok = abs(exp - t.rr) < 0.01
    bad += not ok
    print(f"{t.fill_dt} {t.side:5s} e {t.entry} s {t.stop} tp {t.tp} R {t.r} | first TP {tp_t} first SL {st_t} | exit {t.exit_dt} {t.exit_kind:15s} rr {t.rr:+.3f} exp {exp:+.3f} {'OK' if ok else 'MISMATCH'}")
print('mismatches', bad)
