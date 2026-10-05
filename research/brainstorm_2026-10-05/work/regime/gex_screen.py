import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/'
T=pd.read_csv(W+'trades_with_features.csv',parse_dates=['sd','ts'])
G=pd.read_csv(W+'ext/DIX.csv',parse_dates=['date']).set_index('date'); G=G[G.index<='2026-10-01']
G['gex_b']=G.gex/1e9
G['gex_pct']=G.gex.rolling(252,min_periods=120).apply(lambda a:(a[:-1]<a[-1]).mean(),raw=True)  # trailing percentile
G['gex_neg']=G.gex<0
G['dix5']=G.dix.rolling(5).mean()
G['dix_pct']=G.dix5.rolling(252,min_periods=120).apply(lambda a:(a[:-1]<a[-1]).mean(),raw=True)
nq=pd.read_csv(W+'nq_daily.csv',parse_dates=['sd']).set_index('sd')
fw=pd.read_csv(W+'nq_fwd.csv',index_col=0,parse_dates=True)
# NQ realised |overnight| next 10 and abs fwd drift
J=G.join(fw,how='inner'); J=J[J.index>='2020-01-01']
for c in ['gex_b','gex_pct','dix5','dix_pct']:
    a=J[J.index<'2023-06-01'];b=J[J.index>='2023-06-01']
    print(c,'fwd_cc10 rho IS %+.3f HO %+.3f'%(a[[c,'fwd_cc10']].corr('spearman').iloc[0,1],b[[c,'fwd_cc10']].corr('spearman').iloc[0,1]),
          '| |fwd| IS %+.3f HO %+.3f'%(a[c].corr(a.fwd_cc10.abs(),'spearman'),b[c].corr(b.fwd_cc10.abs(),'spearman')))
for lag in (1,2):
    g=G[['gex_b','gex_pct','gex_neg','dix_pct']].copy(); g.index=g.index+pd.tseries.offsets.BDay(lag-1)+pd.Timedelta(days=1)
    X=pd.merge_asof(T.sort_values('sd'),g.reset_index().rename(columns={'index':'k','date':'k'}).sort_values('k'),left_on='sd',right_on='k',direction='backward')
    print(f'\n=== lag {lag} (GEX of close D used from night sd>=D+{lag})')
    X['gq']=pd.cut(X.gex_pct,[-.01,.2,.5,.8,1.01],labels=['p0-20','p20-50','p50-80','p80-100'])
    for side in (True,False):
        s=X[X.short==side]
        print(('SHORT' if side else 'LONG'), s.groupby('gq',observed=True).net.agg(['count','sum','mean']).round(3).to_string().replace('\n','\n   '))
    print('gex<0 nights:', X.gex_neg.mean().round(3), X[X.gex_neg==True].groupby('short').net.agg(['count','sum','mean']).round(3).to_string())
    s=X[X.short]; low=s.gex_pct<0.2
    print('short low-GEX(p<20) minus rest by yr:',' '.join(f'{y}:{s[low&(s.yr==y)].net.mean()-s[~low&(s.yr==y)].net.mean():+.2f}(n{(low&(s.yr==y)).sum()})' for y in range(2020,2027)))
    l=X[~X.short]; lowl=l.gex_pct<0.2
    print('long  low-GEX(p<20) minus rest by yr:',' '.join(f'{y}:{l[lowl&(l.yr==y)].net.mean()-l[~lowl&(l.yr==y)].net.mean():+.2f}(n{(lowl&(l.yr==y)).sum()})' for y in range(2020,2027)))
    a=X; lo=a.gex_pct<0.2
    print('ALL  low-GEX minus rest by yr:',' '.join(f'{y}:{a[lo&(a.yr==y)].net.mean()-a[~lo&(a.yr==y)].net.mean():+.2f}' for y in range(2020,2027)), 'markets:',a[lo].groupby('mkt').net.agg(['count','sum']).round(1).to_dict())
    X.to_csv(W+f'trades_gex_lag{lag}.csv',index=False)
