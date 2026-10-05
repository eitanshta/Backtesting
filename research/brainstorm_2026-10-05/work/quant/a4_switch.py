import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades_hold.pkl'); B=pd.read_pickle(W+'bars.pkl')
T['d']=np.where(T.market==0,T.B-T.net,T.A-T.net)
T['hold']=np.where(T.market==0,T.B,T.A)
T['day']=T.ft.dt.normalize()-pd.to_timedelta((T.ft.dt.hour<12).astype(int),unit='D') # session date = evening date
T['IS']=T.ft<'2023-06-01'
# daily NQ closes at 16:00 ET (use 15:59 bar close) for start-of-night features
c=B.close; dc=c[(c.index.hour==15)&(c.index.minute==59)]; dc.index=dc.index.normalize()
ret=np.log(dc).diff()
feat=pd.DataFrame({'r10':np.log(dc).diff(10),'r20':np.log(dc).diff(20),
   'er10':np.log(dc).diff(10).abs()/ret.abs().rolling(10).sum(),
   'er20':np.log(dc).diff(20).abs()/ret.abs().rolling(20).sum(),
   'vol20':ret.rolling(20).std()})
# session date = date of the 16:00 close preceding the night; for London fills (morning) the preceding evening
feat=feat.reindex(pd.date_range(feat.index.min(),'2026-10-01',freq='D')).ffill(); feat.index=feat.index+pd.Timedelta(days=0)
T=T.join(feat,on='day')
for mk,name in [(0,'ASIA'),(1,'LONDON')]:
    D=T[T.market==mk].copy()
    print('\n==',name,'n',len(D),'1R',D.net.sum().round(1),'hold',D.hold.sum().round(1))
    # causal trailing d: mean of d over trades from sessions strictly before current session, last N
    days=D.day.values; dv=D.d.values
    for N in [10,20,40]:
        sig=np.full(len(D),np.nan)
        for i in range(len(D)):
            prev=np.where(days<days[i])[0]
            if len(prev)>=N: sig[i]=dv[prev[-N:]].mean()
        k=~np.isnan(sig)
        cor=np.corrcoef(sig[k],dv[k])[0,1]
        pol=np.where(sig>0,D.hold.values,D.net.values)
        print(f' trailing-{N} d -> next d corr {cor:.3f}; policy(hold if trailing d>0): all {pol[k].sum():.1f} IS {pol[k&D.IS.values].sum():.1f} HO {pol[k&~D.IS.values].sum():.1f} | 1R IS {D.net.values[k&D.IS.values].sum():.1f} HO {D.net.values[k&~D.IS.values].sum():.1f} | hold IS {D.hold.values[k&D.IS.values].sum():.1f} HO {D.hold.values[k&~D.IS.values].sum():.1f}; frac hold {np.mean(sig[k]>0):.2f}')
    for f in ['r10','r20','er10','er20','vol20']:
        x=D[f].values; k=~np.isnan(x)
        # side-aware for returns: signed with trade direction (short=1 => against drift if r>0)
        if f.startswith('r'):
            sgn=np.where(D.side.values==1,-1,1); xs=x*sgn  # positive = trade with the drift
            print(f' {f} (with-trade sign) corr d {np.corrcoef(xs[k],dv[k])[0,1]:.3f}, corr net {np.corrcoef(xs[k],D.net.values[k])[0,1]:.3f}')
            q=pd.qcut(xs[k],5,labels=False); print('   quintile mean net',pd.Series(D.net.values[k]).groupby(q).mean().round(3).tolist(),' hold',pd.Series(D.hold.values[k]).groupby(q).mean().round(3).tolist())
        else:
            print(f' {f} corr d {np.corrcoef(x[k],dv[k])[0,1]:.3f} corr net {np.corrcoef(x[k],D.net.values[k])[0,1]:.3f}')
            q=pd.qcut(x[k],5,labels=False); print('   quintile mean net',pd.Series(D.net.values[k]).groupby(q).mean().round(3).tolist(),' hold',pd.Series(D.hold.values[k]).groupby(q).mean().round(3).tolist())
T.to_pickle(W+'trades_feat.pkl')
