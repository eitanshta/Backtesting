import json, numpy as np, pandas as pd
R='/Users/eitanshtainkort/Documents/Backtesting/'
F=json.load(open(R+'dashboard/data/versions.json'))['trade_fields']
T=pd.DataFrame(json.load(open(R+'dashboard/data/trades_S6.json')),columns=F)
ep=pd.Timestamp('2020-01-01')
T['t']=ep+pd.to_timedelta(T['fill'],unit='m')
T['m']=T['t'].dt.to_period('M')
T=T[T.t<'2026-10-01']
T.to_pickle(R+'research/brainstorm_2026-10-05/work/quant/trades.pkl')
months=pd.period_range('2020-01','2026-09',freq='M')
def monthly(df,col='net'):
    return df.groupby('m')[col].sum().reindex(months,fill_value=0.0).values
def r1(x,lag=1):
    x=np.asarray(x,float); return np.corrcoef(x[:-lag],x[lag:])[0,1]
m=monthly(T); n=T.groupby('m').size().reindex(months,fill_value=0).values
print('months',len(m),'sum',m.sum().round(1))
print('r1 netR',r1(m).round(3),'r2',r1(m,2).round(3),'r3',r1(m,3).round(3))
print('r1 count',r1(n).round(3))
wr=T.groupby('m')['net'].apply(lambda s:(s>0).mean()).reindex(months).values
ok=~np.isnan(wr)
mean_per=np.where(n>0,m/np.maximum(n,1),np.nan)
def r1nan(x):
    a=x[:-1];b=x[1:];k=~(np.isnan(a)|np.isnan(b));return np.corrcoef(a[k],b[k])[0,1]
print('r1 WR',round(r1nan(wr),3),'r1 R/trade',round(r1nan(mean_per),3))
# Spearman
from scipy.stats import spearmanr
print('spearman r1 netR',round(spearmanr(m[:-1],m[1:])[0],3))
# drop 2020
k=np.array([p.year>2020 for p in months])
print('r1 ex2020',r1(m[k]).round(3), ' ex 2020-03/04 pair-> set both to median:')
mm=m.copy(); i3=list(months).index(pd.Period('2020-03'));
print(' r1 without the Mar->Apr 2020 transition',)
a=m[:-1].copy();b=m[1:].copy();msk=np.ones(len(a),bool);msk[i3]=False
print('  ',np.corrcoef(a[msk],b[msk])[0,1].round(3))
# leave-one-transition-out influence
infl=[]
for j in range(len(a)):
    mk=np.ones(len(a),bool);mk[j]=False;infl.append((np.corrcoef(a[mk],b[mk])[0,1],str(months[j])))
infl.sort(); print(' most influential transitions (r1 when removed):',[(round(x,3),s) for x,s in infl[-5:]],infl[:3])
rng=np.random.default_rng(7)
# null 1: permute months
obs=r1(m)
perm=np.array([r1(rng.permutation(m)) for _ in range(20000)])
print('perm months p(r1<=obs)',(perm<=obs).mean().round(4),'null mean',perm.mean().round(3),'sd',perm.std().round(3))
# null 2: shuffle trade outcomes across trades, keep timestamps (counts fixed)
net=T['net'].values; mi=pd.Index(months).get_indexer(T['m'])
def fromtr(v): return np.bincount(mi,weights=v,minlength=len(months))
p2=np.array([r1(fromtr(rng.permutation(net))) for _ in range(20000)])
print('trade-shuffle (counts fixed) p',(p2<=obs).mean().round(4),'null mean',p2.mean().round(3),'sd',p2.std().round(3))
# null 3: within-year trade shuffle (keeps year-level edge differences)
yr=T['t'].dt.year.values
def wy():
    v=net.copy()
    for y in np.unique(yr):
        idx=np.where(yr==y)[0]; v[idx]=rng.permutation(v[idx])
    return v
p3=np.array([r1(fromtr(wy())) for _ in range(5000)])
print('within-year trade shuffle p',(p3<=obs).mean().round(4),'null mean',p3.mean().round(3))
# block bootstrap CI (moving block, L=6) of r1
L=6;bs=[]
for _ in range(10000):
    starts=rng.integers(0,len(m)-L+1,size=int(np.ceil(len(m)/L)))
    x=np.concatenate([m[s:s+L] for s in starts])[:len(m)]
    bs.append(r1(x))
bs=np.array(bs); print('block-bootstrap r1 95% CI',np.percentile(bs,[2.5,97.5]).round(3))
# IS/HO halves
isk=np.array([p< pd.Period('2023-06') for p in months])
print('r1 IS',r1(m[isk]).round(3),'HO',r1(m[~isk]).round(3))
# per market
for mk,name in [(0,'ASIA'),(1,'LONDON')]:
    s=monthly(T[T.market==mk]);print(name,'r1',r1(s).round(3))
# weekly
T['w']=T['t'].dt.to_period('W')
wk=T.groupby('w')['net'].sum().reindex(pd.period_range(T.w.min(),T.w.max(),freq='W'),fill_value=0).values
print('weekly r1',r1(wk).round(3),'r2',r1(wk,2).round(3),'n',len(wk))
d=T.groupby(T['t'].dt.date)['net'].sum(); print('daily(active) r1',r1(d.values).round(3))
# trade level
print('trade-level r1 of net',r1(net).round(3))
# Strategy: size 1.5 after losing month, 0.75 after win (size-neutral-ish) -- post-hoc on monthly table
prev=np.r_[0,m[:-1]]
for up,dn in [(1.5,0.75),(1.25,0.9)]:
    s=np.where(prev<0,up,dn); s=s/ s[1:].mean()
    pnl=s*m
    def dd(x): c=np.cumsum(x);return (np.maximum.accumulate(c)-c).max()
    print('size',up,dn,'net',pnl.sum().round(1),'vs',m.sum().round(1),'dd',dd(pnl).round(1),'vs',dd(m).round(1), 'IS',pnl[isk].sum().round(1),m[isk].sum().round(1),'HO',pnl[~isk].sum().round(1),m[~isk].sum().round(1))
    # shuffle null for sizing: permute sizes
    sp=np.array([ (rng.permutation(s[1:])*m[1:]).sum() for _ in range(10000)])
    print('   shuffle-size p',(sp>=pnl[1:].sum()).mean().round(4))
