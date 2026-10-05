import numpy as np,pandas as pd
T=pd.read_pickle('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/trades_feat.pkl').sort_values('ft').reset_index(drop=True)
rng=np.random.default_rng(4)
net=T.net.values; I=T.IS.values; mk=T.market.values; yr=T.ft.dt.year.values
def ddstate(v):
    c=np.cumsum(v)-v; return np.maximum.accumulate(c)-c
def ddf(x): c=np.cumsum(x); return (np.maximum.accumulate(c)-c).max()
d=ddstate(net)
# episodes
for th in [5,8,10]:
    k=d>=th; starts=np.sum(k[1:]&~k[:-1])+k[0]
    stat=net[k].mean()
    nul=[]
    for _ in range(4000):
        v=rng.permutation(net); dv=ddstate(v); kk=dv>=th
        nul.append(v[kk].mean() if kk.sum()>0 else np.nan)
    nul=np.array(nul)
    print(f'DD>={th}: n {k.sum()} episodes {starts} mean {stat:.3f} shuffle p {(np.nanmean(nul>=stat)):.4f} null mean {np.nanmean(nul):.3f}')
    # list episodes
    if th==8:
        idx=np.where(k)[0]; grp=np.split(idx,np.where(np.diff(idx)>1)[0]+1)
        for g in grp: print('   ep',T.ft.iloc[g[0]].date(),'->',T.ft.iloc[g[-1]].date(),'n',len(g),'R',net[g].sum().round(1))
# per-market own-equity drawdown state
for m,nm in [(0,'ASIA'),(1,'LONDON')]:
    v=net[mk==m]; dv=ddstate(v); Ii=I[mk==m]
    for th in [5,8]:
        k=dv>=th
        nul=np.array([ (lambda vv: vv[ddstate(vv)>=th].mean())(rng.permutation(v)) for _ in range(2000)])
        print(nm,f'own DD>={th}: n {k.sum()} mean {v[k].mean():.3f} IS {v[k&Ii].mean():.3f} HO {v[k&~Ii].mean():.3f} rest {v[~k].mean():.3f} shuffle p {np.nanmean(nul>=v[k].mean()):.3f}')
# sizing rule: size = 1 + a*min(dd,10)/10 normalised (anti-Grossman-Zhou), uses pooled equity
for a in [0.5,1.0]:
    s=1+a*np.minimum(d,10)/10; s=s/s.mean(); p=s*net
    # shuffle null: re-run the whole rule on permuted order (rule is path dependent)
    nul=[]
    for _ in range(3000):
        v=rng.permutation(net); dv=ddstate(v); ss=1+a*np.minimum(dv,10)/10; ss=ss/ss.mean(); nul.append((ss*v).sum())
    nul=np.array(nul)
    yrs=pd.DataFrame({'y':yr,'p':p,'b':net}).groupby('y').sum()
    print(f'anti-GZ a={a}: all {p.sum():.1f}/{net.sum():.1f} IS {p[I].sum():.1f}/{net[I].sum():.1f} HO {p[~I].sum():.1f}/{net[~I].sum():.1f} Asia {p[mk==0].sum():.1f} London {p[mk==1].sum():.1f} dd {ddf(p):.1f}/{ddf(net):.1f} maxsize {s.max():.2f} yrs>= {(yrs.p>=yrs.b-1e-9).sum()}/7 path-shuffle p {(nul>=p.sum()).mean():.4f}')
    print('    years',yrs.round(1).to_dict())
