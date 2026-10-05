"""Smoke test: print 20 flagged (phantom) trades per market with their calendar reason and the fill bar."""
import sys, pandas as pd, numpy as np
ROOT = '/Users/eitanshtainkort/Documents/Backtesting'; sys.path.insert(0, ROOT)
cal = pd.read_csv('data/calendar_days.csv', parse_dates=['date'])
B = pd.concat([pd.read_csv(f'{ROOT}/data/NQ_1m_10yr.csv', parse_dates=['datetime']), pd.read_csv(f'{ROOT}/data/NQ_1m_oos.csv', parse_dates=['datetime'])])
B = B[(B.datetime >= '2019-12-25') & (B.datetime < '2026-10-02')].drop_duplicates('datetime').set_index('datetime')
for m in sys.argv[1:]:
    ph = pd.read_csv(f'out/{m}_ph.csv', parse_dates=['fill_dt', 'setup_dt'])
    print(f'== {m}: {len(ph)} phantoms, reasons {ph.phantom.value_counts().to_dict()}')
    s = ph.sample(min(20, len(ph)), random_state=1).sort_values('fill_dt')
    for _, t in s.iterrows():
        sd = t.setup_dt; d = sd.normalize()
        ev = cal[cal.date.isin([d, d - pd.Timedelta(days=1)])]
        evs = ";".join(f"{r.date:%m-%d}{r.type}{('('+r.info+')') if isinstance(r.info,str) else ''}" for r in ev.itertuples())
        b = B.loc[t.fill_dt]; ok = b.low - 1e-9 <= t.entry <= b.high + 1e-9
        print(f"{t.setup_dt:%Y-%m-%d %a %H:%M} fill {t.fill_dt:%H:%M} {t.side:5s} {t.phantom:22s} entry {t.entry:9.2f} stop {t.stop:9.2f} bar[{b.low:.2f},{b.high:.2f}] in={ok} rr {t.rr:+.2f} | {evs}")
