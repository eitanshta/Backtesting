import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades_feat.pkl').reset_index(drop=True); T['yr']=T.ft.dt.year
rng=np.random.default_rng(5)
def dd(x): c=np.cumsum(x); return (np.maximum.accumulate(c)-c).max()
# 1) side-relative trailing performance: does trailing (short R - long R) predict next trade's side outcome?
daily_s=T[T.side==1].groupby('day').net.sum(); daily_l=T[T.side==-1].groupby('day').net.sum()
alld=pd.date_range(T.day.min(),T.day.max(),freq='D')
ds=daily_s.reindex(alld,fill_value=0); dl=daily_l.reindex(alld,fill_value=0)
for win in [10,20,40]:
    spread=(ds-dl).rolling(win).sum().shift(1)  # >0 shorts have been earning
    sig=T.day.map(spread).values*np.where(T.side==1,1,-1)  # >0 = this trade's side has been earning
    k=~np.isnan(sig)
    print('win',win,'corr(side-trailing-edge, net)',np.corrcoef(sig[k],T.net.values[k])[0,1].round(3),
          '| IS',np.corrcoef(sig[k&T.IS.values],T.net.values[k&T.IS.values])[0,1].round(3),'HO',np.corrcoef(sig[k&~T.IS.values],T.net.values[k&~T.IS.values])[0,1].round(3))
    # hedge-like sizing 1.25 if side has been earning else 0.75
    s=np.where(sig>0,1.25,0.75); s=s/s[k].mean(); p=np.where(k,s*T.net.values,T.net.values)
    print('    size tilt: all',p.sum().round(1),'IS',p[T.IS].sum().round(1),'HO',p[~T.IS].sum().round(1),'dd',dd(p).round(1),'| base',T.net.sum().round(1),T.net[T.IS].sum().round(1),T.net[~T.IS].sum().round(1),dd(T.net.values).round(1))
# 2) r20 with-trade sign by market x IS (screen for ict/regime; feature is a multi-day drift)
T['wd']=T.r20*np.where(T.side==1,-1,1)
for mk,nm in [(0,'ASIA'),(1,'LONDON')]:
    D=T[T.market==mk].dropna(subset=['wd'])
    q=pd.qcut(D.wd,3,labels=['against','flat','with'])
    print(nm); print(D.groupby([q,'IS'],observed=True).net.agg(['mean','count']).round(3).unstack())
# 3) Losing-month anatomy: per-trade loss concentration (stop-outs per night) in losing months
M=pd.read_csv('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/s6_monthly.csv')
lose=set(M[M.result=='LOSS'].month); T['ms']=T.m.astype(str); T['L']=T.ms.isin(lose)
n=T.groupby('day').agg(nt=('net','size'),R=('net','sum'),L=('L','first'))
print('nights per losing vs winning month: mean trades/night',n.groupby('L').nt.mean().round(2).to_dict())
print('share of losing-month loss from nights with <=-2R:',(n[(n.L)&(n.R<=-2)].R.sum()/n[n.L].R.sum()).round(3), 'count',((n.L)&(n.R<=-2)).sum(),'of',n.L.sum())
print('share of winning-month gain from nights >=+2R:',(n[(~n.L)&(n.R>=2)].R.sum()/n[~n.L].R.sum()).round(3))
# night-level distribution comparison
print('night R distribution losing months', n[n.L].R.describe().round(2).to_dict())
print('night R distribution winning months', n[~n.L].R.describe().round(2).to_dict())
# 4) intra-night: R of 2nd+ trade after a loss on the same night vs after a win
T=T.sort_values('ft'); T['prev_same_night']=T.groupby('day').net.shift(1)
print('next trade same night after loss mean',T[T.prev_same_night<0].net.mean().round(3),'n',(T.prev_same_night<0).sum(),' after win',T[T.prev_same_night>0].net.mean().round(3),'n',(T.prev_same_night>0).sum(),'first trade',T[T.prev_same_night.isna()].net.mean().round(3))
for side in [1,-1]:
    S=T[T.side==side].copy(); S['prev_side']=S.groupby('day').net.shift(1)
    print(' side',side,'after same-side loss same night',S[S.prev_side<0].net.mean().round(3),(S.prev_side<0).sum(),'after same-side win',S[S.prev_side>0].net.mean().round(3),(S.prev_side>0).sum())
