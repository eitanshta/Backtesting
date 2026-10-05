import sys; sys.path.insert(0,'/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/ict')
from load import *
B=ROOT+'/research/brainstorm_2026-10-05/work/'
rng=np.random.default_rng(11)
t=trades(); R_=pd.read_csv(B+'regime/trades_with_features.csv'); I=pd.read_pickle(W+'/features.pkl')
g=pd.read_csv(B+'regime/trades_gex_lag1.csv')
assert len(t)==len(R_)==len(I)==len(g)
t['beyond_pw']=I.beyond_pw.values; t['beyond_pd']=I.beyond_pd.values
t=t.merge(R_[['fill','side','ts9','es_ret20']],on=['fill','side'],how='left').merge(g[['fill','side','gex_pct']],on=['fill','side'],how='left')
assert len(t)==2097 and t.ts9.notna().mean()>0.9
t['IS']=t.fill_t<pd.Timestamp('2023-06-01'); t['yr']=t.fill_t.dt.year
print(t.exit_kind.value_counts(), t.outcome.value_counts())
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv'); worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
mres=m.set_index('month').result
# ---- A: forensic class x regime flags (all losers, recompute with index)
b=bars(); idx=b.index; H=b.high.values; L=b.low.values; N=240
cls={}
for i,r in t[t.outcome==1].iterrows():
    R=abs(r.stop-r.entry); j=idx.searchsorted(r.exit_t)+1; hh=H[j:j+N]; ll=L[j:j+N]
    adv=(hh-r.entry)/R if r.short else (r.entry-ll)/R; fav=(r.entry-ll)/R if r.short else (hh-r.entry)/R
    def first(x,th):
        k=np.argmax(x>=th); return k if x.size and x[k]>=th else 10**6
    k3=first(adv,3);k2=first(adv,2);ke=first(fav,0);kt=first(fav,1)
    cls[i]='CONT3' if k3<ke else ('REVERT_TP' if kt<k2 else ('REVERT_ENTRY' if ke<k2 else ('CONT2' if k2<ke else 'STALL')))
t['cls']=pd.Series(cls)
t['flag']=np.where(t.ts9>=1.0,'VIXinv',np.where(t.gex_pct<0.2,'lowGEX','none'))
t['anyflag']=(t.ts9>=1.0)|(t.gex_pct<0.2)
ws=t[(t.outcome==1)&t.short&t.month.isin(worst)]
print('\nA. worst-10 losing shorts n',len(ws)); print(pd.crosstab(ws.cls,ws.anyflag,margins=True))
print(pd.crosstab(ws.cls,ws.anyflag,normalize='columns').round(2))
ls=t[(t.outcome==1)&t.short]
print('\nA2. ALL losing shorts class by flag (col %)'); print(pd.crosstab(ls.cls,ls.flag,normalize='columns').round(3)); print(ls.flag.value_counts())
print('\nA3. ALL losing shorts by mkt x flag, share CONT3, REVERT_TP')
print(ls.groupby(['mkt','anyflag']).cls.apply(lambda s: pd.Series({'n':len(s),'cont3':round((s=='CONT3').mean(),3),'revTP':round((s=='REVERT_TP').mean(),3)})).unstack())
# ---- B: hunt5
h=pd.read_pickle(W+'/hunt5.pkl'); t=t.merge(h.drop_duplicates('fill_t'),on='fill_t',how='left')
def tm(pool,flag,n=5000):
    k=int(flag.sum()); real=pool.net.values[flag].sum(); v=pool.net.values
    s=np.array([v[rng.choice(len(v),k,replace=False)].sum() for _ in range(n)]); return k,real,s.mean(),(s<=real).mean()
for lab,mk in [('IS',t.IS),('HO',~t.IS),('ALL',t.IS|~t.IS)]:
    p=t[mk&t.hunt5.notna()]; print('B hunt5>0.6',lab,'k,removedR,nullmean,p =',[round(x,3) for x in tm(p,(p.hunt5>0.6).values)])
    for mm in ['ASIA','LONDON']:
        q=p[p.mkt==mm]; print('   ',mm,[round(x,3) for x in tm(q,(q.hunt5>0.6).values)])
# combined DD on closed trades before fill
ex=t.sort_values('exit_t'); cum=ex.net.cumsum().values; peak=np.maximum.accumulate(cum); exT=ex.exit_t.values
dd=[]
for ft in t.fill_t.values:
    k=np.searchsorted(exT,ft,side='right')-1; dd.append(0 if k<0 else peak[k]-cum[k])
t['dd']=dd; t['dd8']=t.dd>=8
print('\nB2 crosstab hunt5>0.6 x dd>=8: mean R / n');
x=t[t.hunt5.notna()].assign(h6=lambda d:d.hunt5>0.6)
print(x.groupby(['h6','dd8','IS']).net.agg(['mean','size','sum']).round(3))
# ---- C: stop pts & friction & same-bar
t['mres']=t.month.map(mres); t['stop_pts']=(t.stop-t.entry).abs(); t['fric']=t.rr-t.net
t['samebar']=(t.fill==t.exit)
print('\nC. by month result x mkt: stop pts median, friction R/trade, samebar win share, samebar R')
def cf(d): 
    w=d[d.outcome==0]
    return pd.Series({'n':len(d),'stop_med':d.stop_pts.median(),'fric_per_tr':d.fric.mean(),'fric_tot':d.fric.sum(),'net':d.net.sum(),
      'sb_win_share':(w.samebar).mean(),'sb_R':d[d.samebar].net.sum(),'small_stop_share':(d.stop_pts<10).mean()})
print(t[t.mkt!='NEWYORK'].groupby(['mres','mkt']).apply(cf).round(3).to_string())
print(t.groupby('mres').apply(cf).round(3).to_string())
print('same-bar trades by outcome', t[t.samebar].outcome.value_counts().to_dict())
# R from samebar wins by stop bucket
t['sb']=pd.cut(t.stop_pts,[0,5,8,12,20,1e9])
print(t[t.samebar].groupby(['sb','mres']).net.agg(['size','sum']).round(1).unstack())
# ---- D: DOW and fill time
et=t.fill_t  # assume ET timestamps
t['dow']=np.where(t.fill_t.dt.hour>=16,(t.fill_t.dt.dayofweek+1)%7,t.fill_t.dt.dayofweek) # session day: evening belongs to next day
t['night']=t.dow.map({0:'Sun-night',1:'Mon-n/Mon',2:'Tue',3:'Wed',4:'Thu',5:'Fri',6:'Sat'})
def hb(ts):
    hh=ts.hour+ts.minute/60
    return pd.cut([hh],[-1,2,4,6,7.5,8.5,9.5,16,18,20,22,24.1],labels=['00-02','02-04','04-06','06-0730','0730-0830','0830-0930','RTH','16-18','18-20','20-22','22-24'])[0]
t['hb']=t.fill_t.map(hb)
tt=t[t.mkt!='NEWYORK']
print('\nD1 by session-day x month result: n, R/t'); print(tt.groupby(['dow','mres']).net.agg(['size','mean','sum']).round(3).unstack())
print('\nD1b by session-day IS/HO R/t'); print(tt.groupby(['dow','IS']).net.agg(['size','mean']).round(3).unstack())
print('\nD2 fill hour bucket x month result'); print(tt.groupby(['hb','mres']).net.agg(['size','mean','sum']).round(3).unstack())
print('\nD2b fill hour bucket x IS'); print(tt.groupby(['hb','IS']).net.agg(['size','mean','sum']).round(3).unstack())
print('\nD2c fill hour x side'); print(tt.groupby(['hb','short']).net.agg(['size','mean']).round(3).unstack())
t.to_pickle(W+'/r2_trades.pkl')
