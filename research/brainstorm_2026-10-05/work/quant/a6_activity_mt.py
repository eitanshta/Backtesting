import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades_feat.pkl').reset_index(drop=True)
T['yr']=T.ft.dt.year
# trailing activity: trades in previous 20 sessions (calendar 28 days) per market
daily=T.groupby('day').size(); alld=pd.date_range(T.day.min(),T.day.max(),freq='D'); daily=daily.reindex(alld,fill_value=0)
act=daily.rolling(28).sum().shift(1); T['act28']=T.day.map(act)
for f in ['act28','vol20']:
    q=pd.qcut(T[f],3,labels=['lo','mid','hi'])
    g=T.groupby([q,'IS'],observed=True).net.agg(['mean','count','sum']).round(3).unstack(); print(f); print(g)
print('2023 trades',(T.yr==2023).sum(),'R',T[T.yr==2023].net.sum().round(1),'R/trade',T[T.yr==2023].net.mean().round(3),'WR',(T[T.yr==2023].net>0).mean().round(3))
print('R/trade by year', T.groupby('yr').net.mean().round(3).to_dict())
print('trades by year', T.groupby('yr').size().to_dict())
# how much R/trade could plausibly be predicted? SE of mean per tercile
print('sd net',T.net.std().round(3),'SE of mean for n=350',(T.net.std()/np.sqrt(350)).round(3))
# ---- multiple testing: null stage-1 pass rate for random thinning (re-score approximation)
rng=np.random.default_rng(11)
def stage1(on,off,yrs):
    isd=on['IS']-off['IS']; hod=on['HO']-off['HO']
    c1=(isd>=-3) and (hod>=-3) and (isd>0 or hod>0)
    worse=sum(1 for y in yrs if on['y'][y] < off['y'][y]-1e-9)
    c2=(len(yrs)-worse)>=4
    return c1 and c2
for mk,name in [(0,'ASIA'),(1,'LONDON')]:
    D=T[T.market==mk]; yrs=sorted(D.yr.unique())
    def agg(d): return {'IS':d[d.IS].net.sum(),'HO':d[~d.IS].net.sum(),'y':d.groupby('yr').net.sum().reindex(yrs,fill_value=0).to_dict()}
    off=agg(D)
    for q in [0.05,0.1,0.2,0.3]:
        p=np.mean([stage1(agg(D[rng.random(len(D))>q]),off,yrs) for _ in range(2000)])
        print(name,'random-thin q',q,'null stage-1 pass rate',round(p,3))
    # random sizing tilt (size 1.5/0.5 at random half, mean 1)
    ps=[]
    for _ in range(2000):
        s=np.where(rng.random(len(D))<0.5,1.5,0.5); d=D.copy(); d['net']=d.net*s; ps.append(stage1(agg(d),off,yrs))
    print(name,'random 1.5/0.5 sizing null stage-1 pass',round(np.mean(ps),3))
