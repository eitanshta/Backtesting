"""Romano-Wolf over my WHOLE Round-1 screen (~200+ cells): every continuous feature x {top,bottom tercile}
x {short-veto, long-veto} x {Asia, London}, plus date flags, plus GEX<0.2 and VIX9D/VIX>=1.
Trade-matched (demeaned) gain, weekly-block bootstrap. Question: does R1 / R2 survive the search that found them?"""
import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/r2/'
T=pd.read_pickle(W+'T.pkl'); n=len(T); net=T.net.values; S=T.short.values
cont=['vix','ts_ratio','ts9','vvix','vvix_vix','vix_chg5','vxn_vix','skew','y10_chg5','y10_chg20','usd_chg20','hy_chg20','curve','es_on10','es_id10','es_onshare','es_on_pos10','es_ret20','nqes_rel20','gex_pct','dix_pct']
cells={}
for mk in ['ASIA','LONDON']:
    M=(T.mkt==mk).values
    for side,sm in [('short',S),('long',~S)]:
        pool=M&sm; mu=net[pool].mean()
        def add(name,flag):
            f=pool&flag; cells[f'{mk} {side} veto {name}']=np.where(f,-(net-mu),0.0)
            # sizing-up mirror (2x flagged): gain = +net*1 demeaned
            cells[f'{mk} {side} 2x {name}']=np.where(f,(net-mu),0.0)
        for c in cont:
            q=T[c].rank(pct=True).values
            add(c+'_top',q>2/3); add(c+'_bot',q<1/3)
        for c in ['fomc_pre','fomc_post','tom','opex_wk','post_opex_wk','earn_win']:
            add(c,T[c].astype(bool).values)
        add('ts9>=1',(T.ts9>=1).values); add('gex<0.2',(T.gex_pct<0.2).values)
names=list(cells); D=np.array([cells[k] for k in names]); K=len(names)
wk=T.ts.dt.to_period('W').astype(str).values
rng=np.random.default_rng(5); B=3000
def rw(mask,label,targets):
    uw,wi=np.unique(wk[mask],return_inverse=True); nW=len(uw)
    Ws=np.zeros((K,nW)); np.add.at(Ws.T,wi,D[:,mask].T); stat=Ws.sum(1)
    bo=np.empty((B,K))
    for b in range(B): bo[b]=Ws[:,rng.integers(0,nW,nW)].sum(1)
    sd=bo.std(0); sd[sd==0]=np.inf; t=stat/sd; cen=(bo-stat)/sd
    mx=cen.max(1)   # single-step max-t (conservative upper bound on stepdown for top cells)
    print(f'\n== {label}: K={K} cells, weeks={nW}')
    top=np.argsort(-t)[:8]
    for k in top: print(f'  {names[k]:40s} gain={stat[k]:+6.1f} t={t[k]:+.2f} p_unadj={(cen[:,k]>=t[k]).mean():.4f} p_maxT={(mx>=t[k]).mean():.4f}')
    for nm in targets:
        k=names.index(nm); print(f'  TARGET {nm:33s} gain={stat[k]:+6.1f} t={t[k]:+.2f} rank={int((t>t[k]).sum())+1} p_maxT={(mx>=t[k]).mean():.4f}')
tg=['ASIA short veto ts9>=1','ASIA long 2x gex<0.2','ASIA short veto ts9_top']
rw(np.ones(n,bool),'ALL',tg); rw(T.IS.values,'IS',tg); rw(~T.IS.values,'HO',tg)
