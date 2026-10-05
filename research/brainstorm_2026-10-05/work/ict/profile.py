from load import *
b=bars(); t=trades(); F=pd.read_pickle(W+'/features.pkl').set_index('i')
idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values; V=b.volume.values
rth=b.between_time('09:30','15:59')
va={}
for d,g in rth.groupby(rth.index.date):
    if len(g)<300: continue
    px=((g.high+g.low+g.close)/3).values; v=g.volume.values.astype(float)
    bw=max(g.close.iloc[-1]*0.0005,0.25); bins=np.floor(px/bw)
    s=pd.Series(v).groupby(bins).sum().sort_index()
    poc=s.idxmax(); tot=s.sum(); keys=list(s.index); pi=keys.index(poc); lo=hi=pi; acc=s.iloc[pi]
    while acc<0.7*tot:
        up=s.iloc[hi+1] if hi+1<len(s) else -1; dn=s.iloc[lo-1] if lo>0 else -1
        if up>=dn: hi+=1; acc+=up
        else: lo-=1; acc+=dn
    va[pd.Timestamp(d)]=dict(vah=(keys[hi]+1)*bw,val=keys[lo]*bw,poc=(poc+.5)*bw,rh=g.high.max(),rl=g.low.min(),vwap=(px*v).sum()/v.sum())
VA=pd.DataFrame(va).T.sort_index()
rows=[]
for i,r in t.iterrows():
    st=r.setup_t; tday=(st+pd.Timedelta(hours=6)).normalize()
    p=VA[VA.index<tday]
    if len(p)==0: continue
    p=p.iloc[-1]; s=idx.searchsorted(st); t0=idx.searchsorted(tday-pd.Timedelta(hours=6))
    cl=C[t0:s+1]
    if r.short:
        acc=(cl>p.rh).mean(); oob=(C[s]>p.vah); open_oob=C[t0]>p.vah; above_vwap=(cl>p.vwap).mean()
    else:
        acc=(cl<p.rl).mean(); oob=(C[s]<p.val); open_oob=C[t0]<p.val; above_vwap=(cl<p.vwap).mean()
    rows.append(dict(i=i,acc=acc,oob=oob,open_oob=open_oob,frac_beyond_vwap=above_vwap))
P=pd.DataFrame(rows).set_index('i'); F=F.join(P); F.to_pickle(W+'/features2.pkl')
def summ(g): return pd.Series({'n':len(g),'wr':round(100*g.win.mean(),1),'R':round(g.net.sum(),1)})
F['accb']=pd.cut(F.acc,[-.01,0,0.25,0.6,1.01],labels=['0','<.25','.25-.6','>.6'])
F['vwb']=pd.cut(F.frac_beyond_vwap,[-.01,.25,.5,.75,1.01])
for c in ['accb','oob','open_oob','vwb']:
    print('\n==',c);print(F.groupby(['short',c,'IS']).apply(summ).unstack('IS').to_string())
