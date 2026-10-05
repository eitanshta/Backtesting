import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
T=pd.read_pickle(W+'regime/r2/T2.pkl'); L2=pd.read_csv(W+'regime/trades_gex_lag2.csv')[['fill','gex_pct']].rename(columns={'gex_pct':'g2'})
T=T.merge(L2,on='fill'); rng=np.random.default_rng(1)
for nm,col in [('lag1 (NOT live-safe if GEX posts ~05:30 next day)','gex_pct'),('lag2 (live-safe)','g2')]:
    al=T[(T.mkt=='ASIA')&~T.short]; f=al[col]<0.2
    print(nm)
    for lab,m in [('ALL',np.ones(len(al),bool)),('IS',al.IS.values),('HO',~al.IS.values)]:
        x=al[m]; ff=f[m]
        print(f'   {lab}: lowGEX longs n={ff.sum()} R={x[ff].net.sum():+.1f} R/t={x[ff].net.mean():+.3f} | rest R/t={x[~ff].net.mean():+.3f}')
    print('   by year R:',al[f].groupby(al[f].ts.dt.year).net.sum().round(1).to_dict())
    as_=T[(T.mkt=='ASIA')&T.short]; f2=as_[col]<0.2; print(f'   Asia shorts lowGEX R={as_[f2].net.sum():+.1f} n={f2.sum()}')
print('agreement lag1 vs lag2 flag on Asia longs:',((T.gex_pct<0.2)==(T.g2<0.2))[(T.mkt=="ASIA")&~T.short].mean().round(3))
