"""Old S1-era gates (vol_gate_pts 7.75, max_r_vol_mult 2.0) re-scored on S6 trades; filter only."""
import numpy as np, pandas as pd
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
df=pd.read_csv(W+'regime/trades_with_features.csv'); df['ts']=pd.to_datetime(df.ts); df=df.sort_values('ts').reset_index(drop=True)
net=df.net.values; n=len(df); IS=(df.ts<'2023-06-01').values; yr=df.ts.dt.year.values
A=(df.mkt=='ASIA').values; L=(df.mkt=='LONDON').values
b=pd.read_pickle(W+'quant/bars.pkl'); b=b[b.index<'2026-10-02']
tr=np.maximum(b.high,b.close.shift())-np.minimum(b.low,b.close.shift())
v24=tr.rolling(1440,min_periods=1000).mean().shift(1)
vv=v24.reindex(df.ts,method='ffill').values; rp=df.r_pts.values
rng=np.random.default_rng(3)
def tm(rm,pool):
    k=(rm&pool).sum(); real=net[rm&pool].sum(); vals=net[pool]
    sims=np.array([vals[rng.choice(len(vals),k,replace=False)].sum() for _ in range(3000)])
    return k, sims.mean()-real, (sims<=real).mean()
for lab,keep in [('vol_gate 7.75',vv>=7.75),('max_r 2.0*vol24',rp<=2.0*vv),('max_r 1.75*vol24',rp<=1.75*vv),('both 7.75+2.0',(vv>=7.75)&(rp<=2*vv))]:
    rm=~keep; print(f'{lab}: removes {rm.sum()} ({rm.mean()*100:.0f}%)')
    for nm,m in [('Asia',A),('London',L)]:
        for h,mm in [('IS',IS),('HO',~IS)]:
            k,g,p=tm(rm,m&mm); print(f'   {nm} {h}: removed {k} R {net[rm&m&mm].sum():6.1f}  gain vs trade-matched {g:6.1f} p {p:.3f}')
    print('   removed per year',pd.Series(rm).groupby(yr).sum().to_dict()); print('   removed R per year',pd.Series(net*rm).groupby(yr).sum().round(1).to_dict())
print('\n== R/vol24 ratio (stop width in vol units): R/t by tercile per market x half, cap cousins pooled')
df['ratio']=rp/vv; df['IS']=IS
for nm,m in [('Asia',A),('London',L)]:
    for h,mm in [('IS',IS),('HO',~IS)]:
        x=df[m&mm]; t=pd.qcut(x.ratio,3,labels=False); print(f'  {nm} {h} R/t by ratio tercile',x.groupby(t).net.mean().round(3).tolist(),' edges',x.ratio.quantile([1/3,2/3]).round(2).tolist())
mo=df.ts.dt.to_period('M'); mR=pd.Series(net).groupby(mo.values).sum(); lose=mR[mR<0].index
for c in [1.5,2.0,2.5,3.0]:
    rm=rp>c*vv; k,g,p=tm(rm,np.ones(n,bool))
    yg=pd.Series(np.where(rm,net[~rm].mean()-net,0)).groupby(yr).sum()
    lm=np.isin(mo.values,lose)
    kept=net*(~rm)
    print(f'  cap {c}: removes {rm.mean()*100:.0f}% gain vs matched {g:.1f} p {p:.3f}; per-year {yg.round(1).to_dict()}; losing-month R base {net[lm].sum():.1f} -> kept {kept[lm].sum():.1f} (matched expectation {net[lm].sum()*(1-rm[lm].mean()):.1f})')
