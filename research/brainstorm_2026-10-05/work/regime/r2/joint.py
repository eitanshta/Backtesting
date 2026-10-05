"""(a) Joint OLS of Asia-long R on {lowGEX, pw-low sweep, ES20d tercile, vol24 tercile}, per half, weekly-cluster bootstrap.
(b) Same for Asia-short R with ts9>=1 added (does R1 survive ES20d / GEX / vol24?).
(c) Overnight drift sign on low-GEX nights (director's mechanism check).
(d) R6: Asia-long hold advantage (B - net) by causal VXN/VIX trailing-252d tercile.
(e) R5 fixed-bp rule per market x half x side."""
import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
T=pd.read_pickle(W+'regime/r2/T.pkl'); Bars=pd.read_pickle(W+'quant/bars.pkl')
Bars=Bars[Bars.index<'2026-10-02']
lr=np.log(Bars.close).diff()
rv=(lr**2).rolling(1440,min_periods=600).sum()**0.5   # trailing 24h of 1m bars (prior to fill)
T['vol24']=rv.reindex(T.ts-pd.Timedelta(minutes=1),method='ffill').values
T['vol24n']=T.vol24/T.vol20   # robustness: 24h vol relative to 20d
rng=np.random.default_rng(3)
def ols(df,cols,label,B=2000):
    X=pd.get_dummies(df[cols],drop_first=True).astype(float); X.insert(0,'const',1.0)
    y=df.net.values; Xv=X.values; beta=np.linalg.lstsq(Xv,y,rcond=None)[0]
    wk=df.ts.dt.to_period('W').astype(str).values; uw,wi=np.unique(wk,return_inverse=True)
    groups=[np.where(wi==g)[0] for g in range(len(uw))]
    bs=[]
    for b in range(B):
        idx=np.concatenate([groups[g] for g in rng.integers(0,len(uw),len(uw))])
        bs.append(np.linalg.lstsq(Xv[idx],y[idx],rcond=None)[0])
    bs=np.array(bs); se=bs.std(0)
    print(f'  {label}: n={len(df)}')
    for c,bb,s,pp in zip(X.columns,beta,se,(bs<=0).mean(0)):
        if c=='const': continue
        print(f'     {c:22s} {bb:+.3f} R/t  se {s:.3f}  t {bb/s:+.2f}  P(boot<=0) {pp:.3f}')
al=T[(T.mkt=='ASIA')&~T.short].copy()
al['lowGEX']=al.gex_pct<0.2; al['pwlow']=al.beyond_pw.astype(bool)
for c,src in [('es_t','es_ret20'),('v24_t','vol24'),('vix_t','vix')]:
    al[c]=pd.qcut(al[src],3,labels=['1lo','2mid','3hi']).astype(str)
print('(a) ASIA LONGS joint OLS')
for lab,m in [('ALL',np.ones(len(al),bool)),('IS',al.IS.values),('HO',~al.IS.values)]:
    ols(al[m],['lowGEX','pwlow','es_t','v24_t'],lab)
print('  robustness: + VIX tercile, ALL'); ols(al,['lowGEX','pwlow','es_t','v24_t','vix_t'],'ALL+vix')
print('\n  crosstab Asia longs (fill-keyed): lowGEX x pwlow  sum/count/mean')
print(al.groupby(['lowGEX','pwlow']).net.agg(['sum','count','mean']).round(3))
print('  lowGEX x ES20d tercile'); print(al.groupby(['es_t','lowGEX']).net.agg(['sum','count','mean']).round(3))
as_=T[(T.mkt=='ASIA')&T.short].copy()
as_['inv9']=as_.ts9>=1.0; as_['lowGEX']=as_.gex_pct<0.2; as_['pwhigh']=as_.beyond_pw.astype(bool)
for c,src in [('es_t','es_ret20'),('v24_t','vol24')]:
    as_[c]=pd.qcut(as_[src],3,labels=['1lo','2mid','3hi']).astype(str)
print('\n(b) ASIA SHORTS joint OLS (R1 partial effect)')
for lab,m in [('ALL',np.ones(len(as_),bool)),('IS',as_.IS.values),('HO',~as_.IS.values)]:
    ols(as_[m],['inv9','lowGEX','pwhigh','es_t','v24_t'],lab)
print('  Asia shorts n total',len(as_),' inv9 n',as_.inv9.sum(),' R in/out %.1f / %.1f'%(as_[as_.inv9].net.sum(),as_[~as_.inv9].net.sum()))
# (c) overnight drift on low-GEX nights
nq=pd.read_csv(W+'regime/nq_daily.csv',parse_dates=['sd']).set_index('sd')
g=pd.read_csv(W+'regime/ext/DIX.csv',parse_dates=['date']).set_index('date')
gp=g.gex.rolling(252).apply(lambda x:(x[:-1]<x[-1]).mean(),raw=True)
# night sd uses prior trading day's GEX
nq=nq[(nq.index>='2020-01-01')&(nq.index<'2026-10-02')]
prev=gp.reindex(nq.index-pd.Timedelta(days=1),method='ffill').values
nq['low']=prev<0.2
print('\n(c) NQ session-day returns by prior-day GEX pct<0.2 (sd convention of nq_daily)')
for c in ['ret_on','ret_id','ret_cc']:
    for lab,m in [('IS',nq.index<'2023-06-01'),('HO',nq.index>='2023-06-01')]:
        x=nq[m]; print(f'  {c} {lab}: low mean {x[x.low][c].mean()*1e4:+.1f}bp (n {x.low.sum()}, up% {(x[x.low][c]>0).mean():.2f}) | other {x[~x.low][c].mean()*1e4:+.1f}bp (up% {(x[~x.low][c]>0).mean():.2f})')
# (d) R6 hold advantage by causal VXN/VIX tercile
vx=pd.read_csv(W+'regime/daily_features.csv',index_col=0,parse_dates=True).vxn_vix
pc=vx.rolling(252).apply(lambda x:(x[:-1]<x[-1]).mean(),raw=True)
al['vxp']=pc.reindex(al.k if 'k' in al else al.k_x,method='ffill').values if False else pc.reindex(pd.to_datetime(al.k_x),method='ffill').values
al['adv']=al.B-al.net
print('\n(d) Asia LONG hold advantage (hold-to-stop/09:30/8h minus S6), by causal VXN/VIX 252d pct tercile')
al['vxt']=pd.cut(al.vxp,[-.01,1/3,2/3,1.01],labels=['bot','mid','top'])
print(al.groupby(['IS','vxt']).adv.agg(['mean','count','sum']).round(3))
# shuffle null: weekly-block shuffle of flag
f=(al.vxt=='bot').values; adv=al.adv.values; wk=al.ts.dt.to_period('W').astype(str).values
uw,wi=np.unique(wk,return_inverse=True); wf=pd.Series(f).groupby(wi).mean().values
for lab,m in [('IS',al.IS.values),('HO',~al.IS.values)]:
    real=adv[m&f].mean()-adv[m&~f].mean(); sims=[]
    for _ in range(2000):
        perm=rng.permutation(len(uw)); ff=wf[perm][wi]>0.5
        sims.append(adv[m&ff].mean()-adv[m&~ff].mean())
    print(f'  {lab}: bottom-tercile minus rest hold-adv {real:+.3f} R/t, block-shuffle p={(np.array(sims)>=real).mean():.3f}')
# (e) R5 fixed bp
print('\n(e) R5 fixed-bp: R/t of trades in flag vs out, by market x half (y10_chg5 in pct pts)')
for thr in [0.10,0.15,0.20]:
    for side,sm,cond in [('short',True,T.y10_chg5<=-thr),('long',False,T.y10_chg5>=thr)]:
        for mk in ['ASIA','LONDON']:
            row=[]
            for lab,m in [('IS',T.IS),('HO',~T.IS)]:
                x=T[m&(T.mkt==mk)&(T.short==sm)]; c=cond[x.index]
                row.append(f'{lab} in {x[c].net.mean():+.3f}(n{c.sum()}) out {x[~c].net.mean():+.3f} skipgain {-x[c].net.sum():+.1f}')
            print(f'  thr {thr:.2f} {side:5s} {mk:6s} | '+' | '.join(row))
T.to_pickle(W+'regime/r2/T2.pkl')
