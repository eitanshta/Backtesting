import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades_feat.pkl').reset_index(drop=True); T['yr']=T.ft.dt.year
rng=np.random.default_rng(9)
def dd(x): c=np.cumsum(x); return (np.maximum.accumulate(c)-c).max()
for f in ['r10','r20']:
  for mk,nm in [(0,'ASIA'),(1,'LONDON')]:
    D=T[T.market==mk].dropna(subset=[f])
    w=np.sign(D[f].values)*np.where(D.side.values==1,-1,1)  # +1 trade with drift
    for up in [1.25,1.5]:
        s=np.where(w>0,up,2-up); s=s/s.mean(); p=s*D.net.values; b=D.net.values; I=D.IS.values
        nl=np.array([(rng.permutation(s)*b).sum() for _ in range(3000)])
        nli=np.array([(rng.permutation(s[I])*b[I]).sum() for _ in range(2000)]); nlh=np.array([(rng.permutation(s[~I])*b[~I]).sum() for _ in range(2000)])
        yrs=pd.DataFrame({'y':D.yr,'p':p,'b':b}).groupby('y').sum(); better=(yrs.p>=yrs.b).sum()
        print(f'{f} {nm} tilt {up}: all {p.sum():.1f}/{b.sum():.1f} IS {p[I].sum():.1f}/{b[I].sum():.1f} HO {p[~I].sum():.1f}/{b[~I].sum():.1f} dd {dd(p):.1f}/{dd(b):.1f} yrs not worse {better}/7 shuffle p all {(nl>=p.sum()).mean():.3f} IS {(nli>=p[I].sum()).mean():.3f} HO {(nlh>=p[~I].sum()).mean():.3f} frac-with {np.mean(w>0):.2f}')
