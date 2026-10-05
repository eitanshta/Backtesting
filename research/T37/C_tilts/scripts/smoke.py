"""Smoke test: print flagged trades, verify features independently from raw files."""
import pandas as pd, numpy as np
D='/Users/eitanshtainkort/Documents/Backtesting/research/T37/C_tilts'
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
A=pd.read_csv(D+'/out/features_asia.csv',parse_dates=['fill_dt','setup_dt','sd','gex_date','es_date','nq_date'])
L=A[A.long]
fl=L[L.f_gex|L.f_pwl]
print('C3P flagged Asia longs:',len(fl),'of',len(L),' (gex',L.f_gex.sum(),'pwl',L.f_pwl.sum(),'both',(L.f_gex&L.f_pwl).sum(),')')
cols=['fill_dt','setup_dt','sd','gex_date','gex_pct','f_gex','setup_low','pw_low','pw_week','f_pwl','es_date','es_ret20','es_pct','f_es','net_rr']
print(fl.sample(20,random_state=3).sort_values('fill_dt')[cols].to_string())
# 1) GEX publication check: gex_date D must satisfy D+1 BDay 05:30 <= night start (sd-1 day 18:00)
pub=A.gex_date+pd.tseries.offsets.BDay(1)+pd.Timedelta(hours=5,minutes=30)
ns=A.sd-pd.Timedelta(hours=6)
print('GEX published before night start: all', bool((pub<=ns).all()))
g=pd.read_csv('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/ext/DIX.csv',parse_dates=['date'])
g=g[g.date<='2026-10-01']
nxt=[]
for d,s in zip(A.gex_date,ns):
    later=g[(g.date>d)]
    nd=later.date.iloc[0] if len(later) else pd.NaT
    nxt.append(nd)
nxt=pd.Series(nxt)
nxt_pub=nxt+pd.tseries.offsets.BDay(1)+pd.Timedelta(hours=5,minutes=30)
print('a fresher GEX value was already public at night start (stale reads):',int((nxt_pub<=ns).sum()),'of',len(A))
# independent recompute of pct for 5 trades
gs=g.set_index('date').gex
for _,r in fl.head(5).iterrows():
    w=gs[gs.index<=r.gex_date].iloc[-252:]
    print('  pct recompute',r.gex_date.date(),round((w.iloc[:-1]<w.iloc[-1]).mean(),4),'vs',round(r.gex_pct,4))
# 2) PWL independent check from raw CSV for 5 PWL trades
raw=pd.read_csv('/Users/eitanshtainkort/Documents/Backtesting/data/NQ_1m_oos.csv',parse_dates=['datetime']).set_index('datetime')
raw=raw[raw.index<'2026-10-02']
p=fl[fl.f_pwl & (fl.setup_dt>=raw.index.min()+pd.Timedelta(days=10))]
for _,r in p.head(5).iterrows():
    sd=r.sd; start=sd-pd.Timedelta(hours=6)
    # prior trading week: Sunday 18:00 .. Friday 17:00 before start
    wd=start.weekday()  # start is evening of sd-1
    # find most recent Friday strictly before start's trading week
    fri=(start+pd.Timedelta(hours=6)).normalize()
    fri=fri-pd.Timedelta(days=(fri.weekday()-4)%7 or 7) if fri.weekday()!=5 else fri-pd.Timedelta(days=1)
    w0=fri-pd.Timedelta(days=5)+pd.Timedelta(hours=18)-pd.Timedelta(days=0)
    seg=raw[(raw.index>=fri-pd.Timedelta(days=4)-pd.Timedelta(hours=6))&(raw.index<fri+pd.Timedelta(hours=18))]
    print('  PWL',r.setup_dt,'setup low',raw.loc[r.setup_dt,'low'],'raw prior-week low',seg.low.min(),'(',seg.index.min(),'->',seg.index.max(),') feature',r.pw_low,r.pw_week)
# 3) r20 check for London
Ld=pd.read_csv(D+'/out/features_london.csv',parse_dates=['fill_dt','setup_dt','sd','nq_date'])
c=raw.close; dc=c[(c.index.hour==15)&(c.index.minute==59)]
for _,r in Ld[Ld.fill_dt>='2026-07-01'].sample(5,random_state=1).iterrows():
    prev=dc[dc.index.normalize()<r.sd]
    print('  r20',r.fill_dt,r.side,'last close',prev.index[-1],'manual %.5f'%np.log(prev.iloc[-1]/prev.iloc[-21]),'feature %.5f'%r.r20,'w_r20',r.w_r20,'nq_date',r.nq_date.date())
print('London r20 w/against/neutral', (Ld.w_r20>0).sum(), (Ld.w_r20<0).sum(), (Ld.w_r20==0).sum())
print('BOCPD pr3 quantiles',Ld.pr3.quantile([.05,.25,.5,.75]).round(3).to_dict(),' agree w_bo vs w_r20 (active):',((Ld.w_bo==Ld.w_r20)[Ld.w_bo!=0]).mean().round(3))
