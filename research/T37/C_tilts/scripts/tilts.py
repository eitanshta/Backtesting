"""T37.C_tilts — exact sizing re-score of the S6 OFF trade lists (prereg sections 4-6).
Outputs: out/results.json, pertrade/<cell>.csv, stdout tables."""
import json, sys
import numpy as np, pandas as pd
ROOT = '/Users/eitanshtainkort/Documents/Backtesting'
D = ROOT + '/research/T37/C_tilts'
sys.path.insert(0, ROOT)
from src.ext_flags import load_ext_flags

MK = {'asia': 'ASIA', 'london': 'LONDON', 'ny': 'NEWYORK'}
F = {m: pd.read_csv(f'{D}/out/features_{m}.csv', parse_dates=['fill_dt', 'exit_dt', 'setup_dt', 'sd']) for m in MK}
for m, t in F.items():
    t['win'] = t.outcome == 'win'
    t['dec'] = t.outcome.isin(['win', 'loss'])
    t['wk'] = t.sd.dt.to_period('W-SUN').astype(str)
    t['period'] = np.select([t.fill_dt < '2023-06-01', t.fill_dt < '2024-01-01', t.year == 2024, t.year == 2025],
                            ['IS', '2023H2', '2024', '2025'], '2026')

vix = load_ext_flags(ROOT + '/research/T37/flags/vix_flags.csv', labels='vix9d_vix_ge_1.00')
F['asia']['f_r1'] = [vix.match(s, d.to_pydatetime()) is not None for s, d in zip(F['asia'].side, F['asia'].setup_dt)]


def sizes_c3(t, flag):
    pool = t.long.values
    s = np.ones(len(t)); s[pool & flag] = 1.5
    return s, pool


def sizes_c4(t, w):
    pool = np.ones(len(t), bool)
    s = np.where(w > 0, 1.5, np.where(w < 0, 0.5, 1.0))
    return s, pool


CELLS = []   # (name, role, market, kind, fn)
CELLS += [('C3P', 'primary', 'asia', lambda t: sizes_c3(t, (t.f_gex | t.f_pwl).values)),
          ('C3C', 'cousin', 'asia', lambda t: sizes_c3(t, (t.f_es | t.f_pwl).values)),
          ('C3G', 'report-row', 'asia', lambda t: sizes_c3(t, t.f_gex.values)),
          ('C3W', 'report-row', 'asia', lambda t: sizes_c3(t, t.f_pwl.values)),
          ('C3E', 'report-row', 'asia', lambda t: sizes_c3(t, t.f_es.values)),
          ('C3P_lon', 'report-row', 'london', lambda t: sizes_c3(t, (t.f_gex | t.f_pwl).values)),
          ('C3P_ny', 'report-row', 'ny', lambda t: sizes_c3(t, (t.f_gex | t.f_pwl).values)),
          ('C3C_lon', 'report-row', 'london', lambda t: sizes_c3(t, (t.f_es | t.f_pwl).values)),
          ('C3C_ny', 'report-row', 'ny', lambda t: sizes_c3(t, (t.f_es | t.f_pwl).values)),
          ('C4P', 'primary', 'london', lambda t: sizes_c4(t, t.w_r20.values)),
          ('C4C', 'cousin', 'london', lambda t: sizes_c4(t, t.w_bo.values)),
          ('C4P_asia', 'report-row', 'asia', lambda t: sizes_c4(t, t.w_r20.values)),
          ('C4P_ny', 'report-row', 'ny', lambda t: sizes_c4(t, t.w_r20.values)),
          ('C4C_asia', 'report-row', 'asia', lambda t: sizes_c4(t, t.w_bo.values)),
          ('C4C_ny', 'report-row', 'ny', lambda t: sizes_c4(t, t.w_bo.values))]


def maxdd(x):
    c = np.cumsum(x)
    return float((np.maximum.accumulate(np.r_[0, c])[1:] - c).max()) if len(x) else 0.0


def norm(s, pool):
    s = s.astype(float).copy(); s[pool] = s[pool] / s[pool].mean(); return s


def null_draws(t, s, pool, kind, n=3000, seed=0):
    """Normalised gains [IS, HO] under the null. Sizes are permuted within each half; each draw's
    combined (IS+HO) pool sizes are re-normalised to mean 1, as the observed sizes are."""
    rng = np.random.default_rng(seed)
    net = t.net_rr.values
    halves = []
    for mask in [t.IS.values, ~t.IS.values]:
        idx = np.where(pool & mask)[0]
        h = dict(sv=s[idx], nv=net[idx])
        if kind == 'block':
            wk = t.wk.values[idx]
            uw, inv = np.unique(wk, return_inverse=True)
            h['groups'] = [np.where(inv == g)[0] for g in range(len(uw))]
        halves.append(h)
    out = np.zeros((n, 2))
    for d in range(n):
        draws = []
        for h in halves:
            sv = h['sv']
            if kind == 'block':
                G = h['groups']; perm = rng.permutation(len(G))
                sn = np.empty(len(sv))
                for k, g in enumerate(G):
                    src = G[perm[k]]
                    sn[g] = sv[src[np.arange(len(g)) % len(src)]]
            else:
                sn = np.roll(sv, rng.integers(1, len(sv)))
            draws.append(sn)
        mu = np.concatenate(draws).mean()
        for k, (h, sn) in enumerate(zip(halves, draws)):
            out[d, k] = ((sn / mu - 1) * h['nv']).sum()
    return out


def stats(t, s_raw, pool):
    net = t.net_rr.values; IS = t.IS.values
    sn = norm(s_raw, pool)
    r = {}
    for lab, m in [('all', np.ones(len(t), bool)), ('IS', IS), ('HO', ~IS)]:
        r[lab] = dict(n=int(m.sum()), wr=float(t.win.values[m].sum() / max(1, t.dec.values[m].sum()) * 100), base=float(net[m].sum()),
                      raw=float((s_raw * net)[m].sum()), norm=float((sn * net)[m].sum()),
                      dd_base=maxdd(net[m]), dd_raw=maxdd((s_raw * net)[m]), dd_norm=maxdd((sn * net)[m]),
                      gross_t_norm=float((sn * t.rr.values)[m].mean()), mean_size_pool=float(s_raw[pool & m].mean()) if (pool & m).any() else None)
    yrs = {}
    for y in range(2020, 2027):
        m = t.year.values == y
        yrs[y] = dict(n=int(m.sum()), base=float(net[m].sum()), raw=float((s_raw * net)[m].sum()), norm=float((sn * net)[m].sum()))
    r['years'] = yrs
    per = {}
    for p in ['IS', '2023H2', '2024', '2025', '2026']:
        m = t.period.values == p
        per[p] = float(((sn - 1) * net)[m].sum())
    r['period_gain_norm'] = per
    contrib = (sn - 1) * net
    gain = contrib.sum()
    k = max(1, int(round(0.05 * len(t))))
    top = np.sort(contrib)[::-1][:k].sum()
    r['top5_share'] = float(top / gain) if gain > 0 else None
    r['flagged_pool'] = int((pool & (s_raw != 1.0)).sum()); r['pool_n'] = int(pool.sum())
    return r, sn


def stage1(r):
    gi = r['IS']['norm'] - r['IS']['base']; gh = r['HO']['norm'] - r['HO']['base']
    yn = sum(1 for y in r['years'].values() if y['norm'] - y['base'] >= -1e-9)
    ok = gi >= -3 and gh >= -3 and (gi > 0 or gh > 0) and yn >= 4 and r['all']['gross_t_norm'] > 0
    return ok, gi, gh, yn


def main():
    res = {}
    for name, role, mkt, fn in CELLS:
        t = F[mkt]
        s, pool = fn(t)
        if name == 'C3P_R1':
            pass
        r, sn = stats(t, s, pool)
        ok, gi, gh, yn = stage1(r)
        r.update(name=name, role=role, market=MK[mkt], stage1=ok, gain_IS=gi, gain_HO=gh, years_not_worse=f'{yn}/7')
        # nulls (computed for every primary/cousin; verdict uses them only after a stage-1 pass)
        if role in ('primary', 'cousin') or name in ('C3G', 'C3W', 'C3E', 'C4P_ny', 'C4C_ny', 'C3P_lon', 'C4P_asia'):
            obs = np.array([gi, gh])
            for kind, seed in [('block', 0), ('circ', 1)]:
                nd = null_draws(t, s, pool, kind, seed=seed)
                pooled = nd.sum(1)
                r[f'null_{kind}'] = dict(
                    p_pooled=float(((pooled >= obs.sum() - 1e-12).sum() + 1) / (len(nd) + 1)),
                    p_IS=float(((nd[:, 0] >= gi - 1e-12).sum() + 1) / (len(nd) + 1)),
                    p_HO=float(((nd[:, 1] >= gh - 1e-12).sum() + 1) / (len(nd) + 1)),
                    mean_pooled=float(pooled.mean()), sd_pooled=float(pooled.std()),
                    sd_IS=float(nd[:, 0].std()), sd_HO=float(nd[:, 1].std()))
        res[name] = r
        out = t[['fill_dt', 'exit_dt', 'setup_dt', 'side', 'market', 'r', 'rr', 'outcome', 'net_rr', 'IS', 'year']].copy()
        out['size_raw'] = s; out['size_norm'] = sn
        out['net_off'] = t.net_rr; out['net_on_raw'] = s * t.net_rr; out['net_on_norm'] = sn * t.net_rr
        out['flag'] = (s != 1.0) & pool
        out.to_csv(f'{D}/pertrade/{name}.csv', index=False)
    # 2x2 report row: C3P + R1 (Asia shorts flagged VIX9D/VIX>=1 at size 0), raw R only (fixed long size)
    t = F['asia']; s, pool = sizes_c3(t, (t.f_gex | t.f_pwl).values)
    sn = norm(s, pool); s0 = sn.copy(); s0[(~t.long.values) & t.f_r1.values] = 0.0
    r, _ = stats(t, s0, np.zeros(len(t), bool))
    r.update(name='C3P_R1', role='report-row', market='ASIA', note='C3P normalised long sizes, R1-flagged Asia shorts size 0 (raw)',
             n_r1=int(((~t.long.values) & t.f_r1.values).sum()))
    res['C3P_R1'] = r
    out = t[['fill_dt', 'exit_dt', 'setup_dt', 'side', 'market', 'r', 'rr', 'outcome', 'net_rr', 'IS', 'year']].copy()
    out['size_raw'] = s0; out['net_off'] = t.net_rr; out['net_on_raw'] = s0 * t.net_rr; out['flag'] = s0 != 1.0
    out.to_csv(f'{D}/pertrade/C3P_R1.csv', index=False)
    # base rows
    base = {}
    for m, t in F.items():
        b = {}
        for lab, mm in [('all', np.ones(len(t), bool)), ('IS', t.IS.values), ('HO', ~t.IS.values)]:
            b[lab] = dict(n=int(mm.sum()), wr=float(t.win[mm].sum() / max(1, t.dec[mm].sum()) * 100), net=float(t.net_rr[mm].sum()), dd=maxdd(t.net_rr.values[mm]))
        b['years'] = {int(y): float(v) for y, v in t.groupby('year').net_rr.sum().items()}
        b['long'] = float(t.net_rr[t.long].sum()); b['short'] = float(t.net_rr[~t.long].sum())
        base[MK[m]] = b
    json.dump(dict(code_version='v0.47.0+06ff4b3', base=base, cells=res), open(f'{D}/out/results.json', 'w'), indent=1, default=float)
    # print
    for m, b in base.items():
        print(f"BASE {m:8s} n {b['all']['n']} WR {b['all']['wr']:.1f} net {b['all']['net']:+.1f} IS {b['IS']['net']:+.1f} HO {b['HO']['net']:+.1f} dd IS {b['IS']['dd']:.1f} HO {b['HO']['dd']:.1f} | long {b['long']:+.1f} short {b['short']:+.1f}")
    for n, r in res.items():
        a = r
        s = f"{n:9s} {r['role']:10s} {r['market']:8s} pool {r.get('pool_n')} flagged {r.get('flagged_pool')} | base IS {a['IS']['base']:+.1f} HO {a['HO']['base']:+.1f} | raw IS {a['IS']['raw']:+.1f} HO {a['HO']['raw']:+.1f} | norm IS {a['IS']['norm']:+.1f} HO {a['HO']['norm']:+.1f}"
        if 'stage1' in r:
            s += f" | gainN IS {r['gain_IS']:+.2f} HO {r['gain_HO']:+.2f} yrs {r['years_not_worse']} S1 {'PASS' if r['stage1'] else 'no'}"
        for k in ('null_block', 'null_circ'):
            if k in r:
                s += f" | {k[5:]} p {r[k]['p_pooled']:.3f}/{r[k]['p_IS']:.3f}/{r[k]['p_HO']:.3f}"
        print(s)


if __name__ == '__main__':
    main()
