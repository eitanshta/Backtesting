import numpy as np, pandas as pd
T=pd.read_pickle('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/trades.pkl')
def r1(x,lag=1):
    x=np.asarray(x,float); return np.corrcoef(x[:-lag],x[lag:])[0,1]
# weekly autocorr lags 1..8
T['w']=T['t'].dt.to_period('W')
wk=T.groupby('w')['net'].sum().reindex(pd.period_range(T.w.min(),T.w.max(),freq='W'),fill_value=0).values
print('weekly acf 1..10',[round(r1(wk,k),3) for k in range(1,11)])
# rolling fixed-length blocks with offsets (calendar days)
day0=pd.Timestamp('2020-01-01')
dd=(T['t']-day0).dt.days.values
for L in [21,28,30,35,42,60]:
    res=[]
    for off in range(0,L,max(1,L//10)):
        b=(dd+off)//L
        s=np.bincount(b,weights=T['net'].values)
        res.append(r1(s[1:-1]))
    print('block',L,'d: r1 by offset',np.round(res,2),'mean',np.mean(res).round(3))
# Calendar-month vs month-mid boundaries (15th to 14th)
T['m15']=(T['t']-pd.Timedelta(days=14)).dt.to_period('M')
s=T.groupby('m15')['net'].sum();print('mid-month aligned r1',round(r1(s.values),3))
# by-trade-count blocks: consecutive blocks of 25 trades
for K in [15,25,40]:
    v=T['net'].values; nb=len(v)//K; s=v[:nb*K].reshape(nb,K).sum(1); print('trade blocks',K,'r1',round(r1(s),3),'n',nb)
# Calendar-month seasonality: remove calendar-month mean then r1
months=pd.period_range('2020-01','2026-09',freq='M')
m=T.groupby('m')['net'].sum().reindex(months,fill_value=0)
cm=np.array([p.month for p in months])
res=m.values-pd.Series(m.values).groupby(cm).transform('mean').values
print('r1 after removing calendar-month means',round(r1(res),3))
# leave-one-calendar-month-out mean (honest)
loo=[]
for i in range(len(m)):
    mk=(cm==cm[i]); mk[i]=False; loo.append(m.values[mk].mean())
print('r1 after LOO cal-month mean',round(r1(m.values-np.array(loo)),3))
# year-demeaned
yr=np.array([p.year for p in months]); yd=m.values-pd.Series(m.values).groupby(yr).transform('mean').values
print('r1 year-demeaned',round(r1(yd),3))
