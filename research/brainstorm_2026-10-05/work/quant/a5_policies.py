import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades_feat.pkl').reset_index(drop=True)
rng=np.random.default_rng(3)
def dd(x): c=np.cumsum(x); return (np.maximum.accumulate(c)-c).max()
IS=T.IS.values
print('=== Asia switch by start-of-night feature (IS-median threshold) ===')
A=T[T.market==0]
for f in ['vol20','er20','er10']:
    thr=A.loc[A.IS,f].median()
    on=A[f].values>thr
    pol=np.where(on,A.hold.values,A.net.values)
    ai=A.IS.values
    # null: random choose same fraction to hold
    nulls=[]
    for _ in range(2000):
        rr=rng.permutation(on); p=np.where(rr,A.hold.values,A.net.values); nulls.append((p[ai].sum(),p[~ai].sum()))
    nulls=np.array(nulls)
    print(f'{f}: frac hold {on.mean():.2f} IS {pol[ai].sum():.1f} HO {pol[~ai].sum():.1f} dd {dd(pol):.1f} | 1R {A.net[ai].sum():.1f}/{A.net[~ai].sum():.1f} dd {dd(A.net.values):.1f} | hold {A.hold[ai].sum():.1f}/{A.hold[~ai].sum():.1f} dd {dd(A.hold.values):.1f} | null p IS {(nulls[:,0]>=pol[ai].sum()).mean():.3f} HO {(nulls[:,1]>=pol[~ai].sum()).mean():.3f}')
# yearly for vol20 switch
thr=A.loc[A.IS,'vol20'].median(); on=A.vol20.values>thr
pol=np.where(on,A.hold.values,A.net.values)
print(pd.DataFrame({'yr':A.ft.dt.year.values,'sw':pol,'1R':A.net,'hold':A.hold}).groupby('yr').sum().round(1).T)
print('\n=== contrarian sizing on trailing P&L (alignment-free) ===')
T['dayn']=(T.day-T.day.min()).dt.days
daily=T.groupby('day').net.sum()
alld=pd.date_range(T.day.min(),T.day.max(),freq='D'); daily=daily.reindex(alld,fill_value=0)
for win in [21,30,42]:
    trail=daily.rolling(win,min_periods=win).sum().shift(1)  # strictly before session day
    sig=T.day.map(trail).values
    k=~np.isnan(sig)
    for up,dn in [(1.5,0.75),(1.25,0.875)]:
        s=np.where(sig<0,up,dn); s=s/s[k].mean()
        pnl=np.where(k,s*T.net.values,T.net.values)
        base=T.net.values
        # circular-shift null on sizes (keeps size autocorrelation)
        tot=pnl[k].sum(); nl=[]
        sk=s[k]; nk=base[k]
        for sh in rng.integers(50,len(sk)-50,size=2000):
            nl.append((np.roll(sk,sh)*nk).sum())
        nl=np.array(nl)
        print(f'win {win}d size {up}/{dn}: all {pnl.sum():.1f} (base {base.sum():.1f}) IS {pnl[IS].sum():.1f}/{base[IS].sum():.1f} HO {pnl[~IS].sum():.1f}/{base[~IS].sum():.1f} dd {dd(pnl):.1f}/{dd(base):.1f} | Asia {pnl[T.market==0].sum():.1f}/{base[T.market==0].sum():.1f} London {pnl[T.market==1].sum():.1f}/{base[T.market==1].sum():.1f} | circ-null p {(nl>=tot).mean():.3f} frac up {np.mean(sig[k]<0):.2f}')
# R per trade conditional on trailing 30d pnl tercile
trail=daily.rolling(30,min_periods=30).sum().shift(1); sig=T.day.map(trail)
q=pd.qcut(sig,3,labels=['low','mid','high'])
print(T.groupby([q,'IS'],observed=True).net.agg(['mean','count']).round(3).unstack())
