"""T37.C_tilts — causal per-trade features for the size tilts (prereg section 3).
Reads the OFF trade lists (runs/OFF_{asia,london,ny}.csv) and writes out/features_{mkt}.csv joined on
(fill_dt, side). No bar or external value dated >= 2026-10-02 is used."""
import numpy as np, pandas as pd, os
ROOT = '/Users/eitanshtainkort/Documents/Backtesting'
D = ROOT + '/research/T37/C_tilts'
EXT = ROOT + '/research/brainstorm_2026-10-05/work/regime/ext'
CUT = pd.Timestamp('2026-10-02')
WARM = pd.Timestamp('2019-12-01')


def load_bars(files, cache):
    p = D + '/out/' + cache
    if os.path.exists(p):
        return pd.read_pickle(p)
    df = pd.concat([pd.read_csv(ROOT + '/data/' + f, parse_dates=['datetime']) for f in files])
    df = df.drop_duplicates('datetime', keep='first')
    df = df[(df.datetime >= WARM) & (df.datetime < CUT)].sort_values('datetime').set_index('datetime')
    assert df.index.max() < CUT
    df.to_pickle(p)
    return df


def gex_lag2():
    g = pd.read_csv(EXT + '/DIX.csv', parse_dates=['date'])
    g = g[g.date <= '2026-10-01'].set_index('date').sort_index()
    g['pct'] = g.gex.rolling(252, min_periods=120).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)
    k = g[['pct', 'gex']].copy()
    k['gex_date'] = k.index
    k.index = k.index + pd.tseries.offsets.BDay(1) + pd.Timedelta(days=1)   # usable from session date >= key
    k.index.name = 'key'
    return k.reset_index().sort_values('key')


def es_feature(es):
    t = es.index
    sd = (t + pd.Timedelta(hours=6)).normalize()
    hm = t.hour * 100 + t.minute
    rth = es[(hm >= 930) & (hm < 1600)]
    c = rth.groupby((rth.index + pd.Timedelta(hours=6)).normalize()).close.last()
    r = np.log(c).diff().clip(-0.06, 0.06)
    r20 = r.rolling(20).sum()
    pct = r20.rolling(252, min_periods=60).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)
    out = pd.DataFrame({'es_ret20': r20, 'es_pct': pct})
    out['es_date'] = out.index
    out.index = out.index + pd.Timedelta(days=1)   # day d's close usable from sd >= d+1
    out.index.name = 'key'
    return out.reset_index().sort_values('key')


def nq_daily(nq):
    c = nq.close
    dc = c[(c.index.hour == 15) & (c.index.minute == 59)]
    dc.index = dc.index.normalize()
    return dc


def bocpd(x, hazard=1 / 20, mu0=0.0, k0=1.0, a0=1.0, b0=1e-4, rmax=400):
    """Adams & MacKay 2007, Normal-Inverse-Gamma. Returns P(run>=3) and mixture posterior mean per step."""
    n = len(x)
    pr3 = np.full(n, np.nan); drift = np.full(n, np.nan)
    R = np.array([1.0])
    mu = np.array([mu0]); kap = np.array([k0]); al = np.array([a0]); be = np.array([b0])
    from scipy.stats import t as st
    for i, xi in enumerate(x):
        # predictive Student-t for each run length
        scale = np.sqrt(be * (kap + 1) / (al * kap))
        pp = st.pdf(xi, 2 * al, loc=mu, scale=scale)
        growth = R * pp * (1 - hazard)
        cp = (R * pp * hazard).sum()
        Rn = np.concatenate([[cp], growth])
        Rn = Rn / Rn.sum()
        # update params
        mun = (kap * mu + xi) / (kap + 1)
        kapn = kap + 1
        aln = al + 0.5
        ben = be + kap * (xi - mu) ** 2 / (2 * (kap + 1))
        mu = np.concatenate([[mu0], mun]); kap = np.concatenate([[k0], kapn])
        al = np.concatenate([[a0], aln]); be = np.concatenate([[b0], ben])
        if len(Rn) > rmax:
            Rn = Rn[:rmax]; Rn /= Rn.sum(); mu = mu[:rmax]; kap = kap[:rmax]; al = al[:rmax]; be = be[:rmax]
        R = Rn
        pr3[i] = R[3:].sum()
        drift[i] = (R * mu).sum()
    return pr3, drift


def main():
    nq = load_bars(['NQ_1m_10yr.csv', 'NQ_1m_oos.csv'], 'nq_bars.pkl')
    es = load_bars(['ES_1m_2020_2026-10.csv'], 'es_bars.pkl')
    print('NQ last bar', nq.index.max(), ' ES last bar', es.index.max())
    G = gex_lag2(); E = es_feature(es)
    dc = nq_daily(nq)
    lr = np.log(dc).diff()
    r20 = (np.log(dc) - np.log(dc).shift(20))
    pr3, drift = bocpd(lr.dropna().values)
    bo = pd.DataFrame({'pr3': pr3, 'bdrift': drift}, index=lr.dropna().index)
    F = pd.DataFrame({'r20': r20}).join(bo)
    F['nq_date'] = F.index
    F.index = F.index + pd.Timedelta(days=1); F.index.name = 'key'
    F = F.reset_index().sort_values('key')
    # weekly lows for PWL
    wkp = (nq.index + pd.Timedelta(hours=6)).to_period('W-FRI')
    wk = nq.groupby(wkp).agg(wl=('low', 'min'), wh=('high', 'max'))
    wk_end = wk.index.end_time
    for m in ['asia', 'london', 'ny']:
        T = pd.read_csv(f'{D}/runs/OFF_{m}.csv', parse_dates=['fill_dt', 'exit_dt', 'setup_dt'])
        T['sd'] = (T.setup_dt + pd.Timedelta(hours=6)).dt.normalize()
        T['ord'] = np.arange(len(T))
        T = T.sort_values('sd')
        T = pd.merge_asof(T, G.rename(columns={'pct': 'gex_pct'}), left_on='sd', right_on='key', direction='backward').drop(columns='key')
        T = pd.merge_asof(T, E, left_on='sd', right_on='key', direction='backward').drop(columns='key')
        T = pd.merge_asof(T, F, left_on='sd', right_on='key', direction='backward').drop(columns='key')
        T = T.sort_values('ord').reset_index(drop=True)
        # setup candle
        sb = nq.reindex(T.setup_dt)
        assert sb.low.notna().all(), 'missing setup bars'
        T['setup_low'] = sb.low.values; T['setup_high'] = sb.high.values
        start = T.sd - pd.Timedelta(hours=6)
        pwl = []; pwh = []; pwk = []
        for s0 in start:
            j = np.searchsorted(wk_end.values, s0.to_datetime64(), side='left') - 1   # last week ending before s0
            pwl.append(wk.wl.iloc[j]); pwh.append(wk.wh.iloc[j]); pwk.append(str(wk.index[j]))
        T['pw_low'] = pwl; T['pw_high'] = pwh; T['pw_week'] = pwk
        T['long'] = T.side == 'long'
        T['f_gex'] = (T.gex_pct < 0.20).fillna(False)
        T['f_pwl'] = T.long & (T.setup_low < T.pw_low)
        T['f_es'] = (T.es_pct < 1 / 3).fillna(False)
        sg = np.where(T.long, 1, -1)
        T['w_r20'] = np.sign(T.r20.fillna(0)) * sg            # +1 with, -1 against, 0 neutral
        act = (T.pr3 > 0.7).fillna(False)
        T['w_bo'] = np.where(act, np.sign(T.bdrift.fillna(0)) * sg, 0)
        T['IS'] = T.fill_dt < '2023-06-01'
        T['year'] = T.fill_dt.dt.year
        T.to_csv(f'{D}/out/features_{m}.csv', index=False)
        print(m, len(T), 'gex nan', T.gex_pct.isna().sum(), 'es nan', T.es_pct.isna().sum(), 'r20 nan', T.r20.isna().sum(),
              '| longs', T.long.sum(), 'f_gex&long', (T.f_gex & T.long).sum(), 'f_pwl', T.f_pwl.sum(), 'f_es&long', (T.f_es & T.long).sum(),
              '| r20 with/against/neutral', (T.w_r20 > 0).sum(), (T.w_r20 < 0).sum(), (T.w_r20 == 0).sum(),
              '| bocpd with/against/inactive', (T.w_bo > 0).sum(), (T.w_bo < 0).sum(), (T.w_bo == 0).sum())


if __name__ == '__main__':
    main()
