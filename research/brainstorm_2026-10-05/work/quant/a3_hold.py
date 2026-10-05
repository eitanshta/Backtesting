import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/'
T=pd.read_pickle(W+'trades.pkl'); B=pd.read_pickle(W+'bars.pkl')
idx=B.index.values; H=B.high.values; L=B.low.values; C=B.close.values
ep=pd.Timestamp('2020-01-01')
# side check
T['ft']=ep+pd.to_timedelta(T['fill'],unit='m'); T['xt']=ep+pd.to_timedelta(T['exit'],unit='m')
print(T.groupby('side').apply(lambda d:((d.stop>d.entry).mean())))
out=[]
for r in T.itertuples():
    e=r.entry/4; s=r.stop/4; short = s>e; rp=abs(s-e)
    t0=np.searchsorted(idx,np.datetime64(r.ft)); 
    ft=r.ft
    if r.market==0: # asia: window end 00:00 next day if fill>=20:00
        endA=(ft.normalize()+pd.Timedelta(days=1)) if ft.hour>=12 else ft.normalize()
        endB=(ft.normalize()+pd.Timedelta(days=1, hours=9.5)) if ft.hour>=12 else ft.normalize()+pd.Timedelta(hours=9.5)
    else:
        endA=ft.normalize()+pd.Timedelta(hours=9.5); endB=endA
    res={}
    for nm,end in [('A',endA),('B',endB)]:
        end=min(end, ft+pd.Timedelta(minutes=480))
        t1=np.searchsorted(idx,np.datetime64(end))
        seg=slice(t0+1,t1)
        hh=H[seg]; ll=L[seg]; cc=C[seg]
        if short: hit=np.where(hh>=s)[0]
        else: hit=np.where(ll<=s)[0]
        if len(hit): g=-1.0-0.25/rp; mfe=None
        elif len(cc)==0: g=0.0
        else:
            x=cc[-1]; g=((e-x) if short else (x-e))/rp - 0.25/rp
        res[nm]=g-2.86/(rp*20)
        # MFE before stop / end
        if len(cc):
            k=hit[0] if len(hit) else len(cc)
            fav=(e-ll[:k+1].min()) if short else (hh[:k+1].max()-e)
            res['mfe'+nm]=fav/rp
    out.append(res)
O=pd.DataFrame(out,index=T.index); T=pd.concat([T,O],axis=1)
T.to_pickle(W+'trades_hold.pkl')
T['yr']=T.t.dt.year
print('total net 1R',T.net.sum().round(1),'holdA',T.A.sum().round(1),'holdB',T.B.sum().round(1))
print(T.groupby(['market'])[['net','A','B']].sum().round(1))
print(T.groupby(['yr','market'])[['net','A','B']].sum().round(1).unstack())
