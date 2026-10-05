"""Family-wise correction over the session's ideas (post-hoc re-score; path effects ignored).
Per-trade improvement d_k vs S6. Weekly-block bootstrap (resample ISO weeks, B=4000).
Romano-Wolf stepdown (studentized max-t) + Hansen SPA_c for 'best beats S6'.
Two benchmarks: RAW (vs S6 itself; removing trades costs their mean) and TM (trade-matched:
filter d demeaned by its pool mean = gain vs random removal of the same count)."""
import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/r2/'
T=pd.read_pickle(W+'T.pkl'); n=len(T); net=T.net.values
A=(T.mkt=='ASIA').values; L=(T.mkt=='LONDON').values; S=T.short.values
def filt(flag,pool):
    raw=np.where(flag,-net,0.0); tm=np.where(flag,-(net-net[pool].mean()),0.0); return raw,tm
def size(s):
    s=s/s.mean(); d=(s-1)*net; return d,d
fam={}
fam['R1 Asia short veto VIX9D/VIX>=1']=filt(A&S&(T.ts9>=1.0).values, A&S)
g=(T.gex_pct<0.2).values
fam['R2A Asia short veto lowGEX']=filt(A&S&g, A&S)
fam['R2B Asia long 2x lowGEX']=size(np.where(A&~S&g,2.0,1.0))
fam['R3 opex-wk short veto A+L']=filt(S&T.opex_wk.astype(bool).values&(A|L), S&(A|L))
y=T.y10_chg5.values
fam['R5 rates +/-15bp side veto']=filt(((S&(y<=-0.15))|(~S&(y>=0.15)))&(A|L), (A|L))
pw=T.beyond_pw.astype(bool).values
fam['ICT P1 pw-high short skip']=filt(S&pw&(A|L), S&(A|L))
fam['ICT P2 pw tilt 1.5/0.5']=size(np.where(~S&pw,1.5,np.where(S&pw,0.5,1.0)))
fam['ICT hunt5>0.6 veto']=filt((T.hunt5>0.6).values, np.ones(n,bool))
# first London short of the night (trade-list approximation of shadow ledger)
Ls=T[L&S].sort_values('fill'); first=Ls.groupby('sd').head(1).index
fl=np.zeros(n,bool); fl[first]=True
fam['ICT skip first London short']=filt(fl, L&S)
# Q2 drawdown sizing on combined closed-trade curve
order=np.argsort(T.fill.values); ft=T.ts.values; xt=T.xt.values
ex_order=np.argsort(xt); cum=np.cumsum(net[ex_order]); xts=xt[ex_order]
peak=np.maximum.accumulate(cum)
dd=np.zeros(n)
for i in range(n):
    k=np.searchsorted(xts,ft[i],side='left')
    dd[i]=0 if k==0 else peak[k-1]-cum[k-1]
fam['Q2 DD sizing a=0.5']=size(1+0.5*np.minimum(dd,10)/10)
sg=np.where(S,-1,1); with_=np.sign(T.r20.values)*sg>0
fam['Q4 London drift tilt']=size(np.where(L,np.where(with_,1.5,0.5),1.0))
names=list(fam)
wk=T.ts.dt.to_period('W').astype(str).values; uw,wi=np.unique(wk,return_inverse=True)
rng=np.random.default_rng(11); B=4000
def run(mask,which,label):
    D=np.array([fam[k][which][mask] for k in names])   # K x n
    w=wi[mask]; nw=w.max()+1 if len(w) else 0
    uwm,wim=np.unique(w,return_inverse=True); nW=len(uwm)
    Wsum=np.zeros((len(names),nW)); np.add.at(Wsum.T,wim,D.T)
    stat=Wsum.sum(1)
    boots=np.empty((B,len(names)))
    for b in range(B):
        idx=rng.integers(0,nW,nW); boots[b]=Wsum[:,idx].sum(1)
    sd=boots.std(0); t=stat/sd
    cen=(boots-stat)/sd
    # Romano-Wolf stepdown
    order=np.argsort(-t); adj=np.ones(len(names)); active=list(order); prev=0
    for k in order:
        mx=cen[:,active].max(1); p=(mx>=t[k]).mean(); prev=max(prev,p); adj[k]=prev; active.remove(k)
    # SPA_c (Hansen): recenter poor models
    nn=mask.sum(); thr=-np.sqrt(2*np.log(np.log(nn)))
    mu_c=np.where(t<=thr, stat, 0.0)
    spa=((((boots-stat)+mu_c)/sd).max(1) >= max(t.max(),0)).mean()
    print(f'\n== {label} [{which}] weeks={nW}  SPA_c p(best beats S6)={spa:.4f}')
    for k in np.argsort(-t):
        unadj=(cen[:,k]>=t[k]).mean()
        print(f'  {names[k]:34s} gain={stat[k]:+7.1f}R  t={t[k]:+5.2f}  p_unadj={unadj:.4f}  p_RomanoWolf={adj[k]:.4f}')
for which,wn in [(0,'RAW vs S6'),(1,'TM vs random removal')]:
    for lab,m in [('ALL',np.ones(n,bool)),('IS <2023-06',T.IS.values),('HO >=2023-06',~T.IS.values)]:
        run(m,which,lab+' / '+wn)
