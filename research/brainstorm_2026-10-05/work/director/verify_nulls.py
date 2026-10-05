"""Director verification: trade-matched thinning nulls for the two rank-1 filter claims,
and overlap of the 'rebound' flags. Post-hoc re-score only; no engine."""
import numpy as np, pandas as pd, pickle
rng=np.random.default_rng(7)
R=pd.read_csv('work/regime/trades_with_features.csv')
I=pickle.load(open('work/ict/features.pkl','rb'))
assert len(R)==len(I)==2097
df=R.copy(); df['beyond_pw']=I['beyond_pw'].values; df['beyond_pd']=I['beyond_pd'].values
df['IS']=pd.to_datetime(df['ts'])<'2023-06-01'
df['short']=df['short'].astype(bool)
# low GEX flag from regime's lag1 file
g=pd.read_csv('work/regime/trades_gex_lag1.csv'); print('gex cols',list(g.columns)[:40])
def tm_null(pool, flag, n=5000):
    """remove flagged trades from pool; compare gain vs removing same count at random from pool"""
    k=flag.sum(); real=pool.loc[flag,'net'].sum()
    vals=pool['net'].values
    sims=np.array([vals[rng.choice(len(vals),k,replace=False)].sum() for _ in range(n)])
    p=(sims<=real).mean()   # fraction of random removals that would remove at least as much loss
    return k, real, sims.mean(), sims.std(), p
def report(name,pool,flag):
    for lab,m in [('ALL',np.ones(len(pool),bool)),('IS',pool['IS'].values),('HO',~pool['IS'].values)]:
        pp=pool[m]; ff=flag[m]
        k,real,mu,sd,p=tm_null(pp,ff)
        print(f'{name:38s} {lab:3s} n_pool={len(pp):4d} removed={k:3d} sumR_removed={real:7.1f} null_mean={mu:6.1f} null_sd={sd:5.1f} gain_vs_null={mu-real:6.1f} p={p:.4f}')
asia_sh=df[(df.mkt=='ASIA')&df.short]
report('R1 VIX9D/VIX>=1.0, pool=Asia shorts',asia_sh,(asia_sh['ts9']>=1.0).values)
asia=df[df.mkt=='ASIA']
report('R1 VIX9D/VIX>=1.0, pool=all Asia',asia,((asia['ts9']>=1.0)&asia.short).values)
for mk in ['ASIA','LONDON']:
    sh=df[(df.mkt==mk)&df.short]
    report(f'ICT prior-week-high short skip {mk}',sh,sh['beyond_pw'].values)
sh=df[df.short]
report('ICT prior-week-high short skip pooled',sh,sh['beyond_pw'].values)
# Overlap of flags on Asia shorts
print('\nASIA shorts: ts9>=1 vs beyond_pw crosstab (sum net)')
print(pd.crosstab(asia_sh['ts9']>=1.0, asia_sh['beyond_pw'], values=asia_sh['net'], aggfunc=['sum','count']))
# Asia longs: beyond_pw vs es_ret20 tercile (rebound proxy)
al=df[(df.mkt=='ASIA')&~df.short]
al=al.assign(es_t=pd.qcut(al['es_ret20'],3,labels=['dn','mid','up']))
print('\nASIA longs: beyond_pw x ES 20d-return tercile, mean net / n')
print(al.groupby(['beyond_pw','es_t'])['net'].agg(['mean','count','sum']).round(3))
print('\nASIA shorts by ts9 flag x ES 20d tercile')
asia_sh=asia_sh.assign(es_t=pd.qcut(asia_sh['es_ret20'],3,labels=['dn','mid','up']))
print(asia_sh.groupby([asia_sh['ts9']>=1.0,'es_t'])['net'].agg(['mean','count','sum']).round(3))
# year signs for R1 delta
print('\nR1 per-year: sum net of flagged Asia shorts')
print(asia_sh[asia_sh['ts9']>=1.0].groupby('yr')['net'].agg(['sum','count']).round(1))
