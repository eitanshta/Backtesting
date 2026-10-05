import sys; sys.path.insert(0,'/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/ict')
from load import *
rng=np.random.default_rng(5)
t=pd.read_pickle(W+'/r2_trades.pkl')
def tm(pool,flag,n=5000):
    k=int(flag.sum()); real=pool.net.values[flag].sum(); v=pool.net.values
    s=np.array([v[rng.choice(len(v),k,replace=False)].sum() for _ in range(n)]); return k,round(real,1),round(s.mean()-real,1),round((s<=real).mean(),3)
print('P1 skip prior-week-high shorts, CORRECTLY ALIGNED: k, removedR, gain_vs_null, p')
for mk in ['ASIA','LONDON','ALL']:
    for lab,m in [('IS',t.IS),('HO',~t.IS),('ALL',t.IS|~t.IS)]:
        p=t[m&t.short&((t.mkt==mk) if mk!='ALL' else (t.mkt!='NEWYORK'))]
        print(mk,lab,tm(p,p.beyond_pw.values.astype(bool)))
print('\nby year prior-week-high shorts R:',t[t.short&t.beyond_pw].groupby('yr').net.sum().round(1).to_dict())
print('by year prior-week-low longs R:',t[~t.short&t.beyond_pw].groupby('yr').net.sum().round(1).to_dict())
# sizing tilt P2 vs trivial cousin all-shorts 0.5x
def rs(w,mask):
    w=w/w[mask].mean() if False else w
    return w
for name,wf in [('P2 tilt',lambda d: np.where(~d.short&d.beyond_pw,1.5,np.where(d.short&d.beyond_pw,0.5,1.0))),
                ('long-pw only 1.5',lambda d: np.where(~d.short&d.beyond_pw,1.5,1.0)),
                ('cousin all shorts 0.5',lambda d: np.where(d.short,0.5,1.0))]:
    for mk in ['ASIA','LONDON']:
        out=[]
        for lab,m in [('IS',t.IS),('HO',~t.IS)]:
            d=t[m&(t.mkt==mk)]; w=wf(d).astype(float); w=w/w.mean()
            out.append((lab,round((w*d.net).sum()-d.net.sum(),1)))
        print(name,mk,out)
# shuffle null for long-pw 1.5 tilt in each market/half
print('\nshuffle null for long-pw tilt (flag shuffled within longs):')
for mk in ['ASIA','LONDON']:
    for lab,m in [('IS',t.IS),('HO',~t.IS)]:
        d=t[m&(t.mkt==mk)]; f=(~d.short&d.beyond_pw).values; net=d.net.values
        def gain(f):
            w=np.where(f,1.5,1.0); w=w/w.mean(); return (w*net).sum()-net.sum()
        g0=gain(f); lo=(~d.short).values; sims=[]
        for _ in range(3000):
            ff=np.zeros(len(d),bool); ff[rng.choice(np.where(lo)[0],f.sum(),replace=False)]=True; sims.append(gain(ff))
        print(mk,lab,'n',f.sum(),'gain',round(g0,1),'p',round((np.array(sims)>=g0).mean(),3))
# joint OLS for Asia longs: lowGEX, beyond_pw, ES20 tercile, vol tercile (atr_pct from features)
I=pd.read_pickle(W+'/features.pkl'); t['atr_pct']=I.atr_pct.values
al=t[(t.mkt=='ASIA')&~t.short].dropna(subset=['gex_pct','es_ret20','atr_pct']).copy()
al['lowG']=(al.gex_pct<0.2).astype(float); al['pw']=al.beyond_pw.astype(float)
al['esdn']=(al.es_ret20<al.es_ret20.quantile(1/3)).astype(float); al['volhi']=(al.atr_pct>al.atr_pct.quantile(2/3)).astype(float)
al['wk']=al.fill_t.dt.to_period('W')
X=['lowG','pw','esdn','volhi']
def ols(d):
    A=np.column_stack([np.ones(len(d))]+[d[c].values for c in X]); return np.linalg.lstsq(A,d.net.values,rcond=None)[0][1:]
for lab,m in [('ALL',al.IS|~al.IS),('IS',al.IS),('HO',~al.IS)]:
    d=al[m]; b0=ols(d); wks=d.wk.unique(); bs=[]
    for _ in range(1000):
        s=rng.choice(wks,len(wks)); dd=pd.concat([d[d.wk==w] for w in s[:0]]) if False else d.set_index('wk').loc[s].reset_index(); bs.append(ols(dd))
    bs=np.array(bs); print('Asia long OLS',lab,'n',len(d),{c:(round(b0[i],3),round(bs[:,i].std(),3)) for i,c in enumerate(X)})
