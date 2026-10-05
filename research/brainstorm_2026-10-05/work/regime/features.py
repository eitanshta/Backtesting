# Per-trade start-of-night external features + screens (POST-HOC SCREEN ONLY).
import pandas as pd, numpy as np, json
R='/Users/eitanshtainkort/Documents/Backtesting/'
W=R+'research/brainstorm_2026-10-05/work/regime/'
CUT=pd.Timestamp('2026-10-01')  # last allowed daily close
F=json.load(open(R+'dashboard/data/versions.json'))['trade_fields']
T=pd.DataFrame(json.load(open(R+'dashboard/data/trades_S6.json')),columns=F)
T['ts']=pd.Timestamp('2020-01-01')+pd.to_timedelta(T['fill'],unit='m')
T['sd']=(T.ts+pd.Timedelta(hours=6)).dt.normalize()      # night's session date
T['short']=(T.side==1)
T['mkt']=T.market.map({0:'ASIA',1:'LONDON',2:'NY'})
T['ym']=T.ts.dt.to_period('M').astype(str); T['yr']=T.ts.dt.year
def fred(s):
    d=pd.read_csv(W+f'ext/{s}.csv'); d.columns=['date',s]; d['date']=pd.to_datetime(d.date)
    d[s]=pd.to_numeric(d[s],errors='coerce'); return d.dropna().set_index('date')[s]
def cboe(s,col):
    d=pd.read_csv(W+f'ext/{s}.csv'); d.columns=[c.strip().upper() for c in d.columns]
    d['DATE']=pd.to_datetime(d.DATE); return d.set_index('DATE')[col].rename(s)
X=pd.concat([fred('VIXCLS'),fred('VXVCLS'),fred('VXNCLS'),fred('DGS10'),fred('DGS2'),fred('DTWEXBGS'),fred('BAMLH0A0HYM2'),
             cboe('VVIX','VVIX'),cboe('VIX9D','CLOSE'),cboe('SKEW','SKEW')],axis=1).sort_index()
X=X[(X.index>='2019-06-01')&(X.index<=CUT)].ffill()
nq=pd.read_csv(W+'nq_daily.csv',parse_dates=['sd']).set_index('sd'); es=pd.read_csv(W+'es_daily.csv',parse_dates=['sd']).set_index('sd')
nq=nq[nq.index<=CUT]; es=es[es.index<=CUT]
# kill roll jumps in ES overnight return (>2.5% |ret| on overnight with small intraday) -> clip
for d in (nq,es):
    for c in ('ret_on','ret_id','ret_cc'): d[c]=d[c].clip(-0.06,0.06)
f=pd.DataFrame(index=X.index)
f['vix']=X.VIXCLS; f['ts_ratio']=X.VIXCLS/X.VXVCLS          # >1 backwardation
f['ts9']=X.VIX9D/X.VIXCLS; f['vvix']=X.VVIX; f['vvix_vix']=X.VVIX/X.VIXCLS
f['vix_chg5']=np.log(X.VIXCLS).diff(5); f['vxn_vix']=X.VXNCLS/X.VIXCLS; f['skew']=X.SKEW
f['y10_chg5']=X.DGS10.diff(5); f['y10_chg20']=X.DGS10.diff(20); f['usd_chg20']=np.log(X.DTWEXBGS).diff(20)
f['hy_chg20']=X.BAMLH0A0HYM2.diff(20); f['curve']=X.DGS10-X.DGS2
e=pd.DataFrame(index=es.index)
e['es_on10']=es.ret_on.rolling(10).sum(); e['es_id10']=es.ret_id.rolling(10).sum()
e['es_onshare']=e.es_on10-e.es_id10          # overnight minus intraday drift, last 10 sessions
e['es_on_pos10']=(es.ret_on>0).rolling(10).mean()
e['es_ret20']=es.ret_cc.rolling(20).sum()
e['nqes_rel20']=(nq.ret_cc.rolling(20).sum()-es.ret_cc.rolling(20).sum()).reindex(e.index)  # mega-cap/tech leadership proxy
feat=f.join(e,how='outer').sort_index().ffill()
# forward NQ drift target: next 10 sessions overnight return sum and close-close
fw=pd.DataFrame(index=nq.index); fw['fwd_on10']=nq.ret_on[::-1].rolling(10).sum()[::-1].shift(-1)
fw['fwd_cc10']=nq.ret_cc[::-1].rolling(10).sum()[::-1].shift(-1)
# feature known at night sd = last row with date < sd (close of previous day, 16:00-16:15 ET)
T=T.sort_values('sd')
feat2=feat.copy(); feat2.index=feat2.index+pd.Timedelta(days=1)   # date D close usable from sd >= D+1
T=pd.merge_asof(T,feat2.reset_index().rename(columns={'index':'k'}).sort_values('k'),left_on='sd',right_on='k',direction='backward')
# calendar labels
FOMC=pd.to_datetime(['2020-01-29','2020-03-03','2020-03-15','2020-04-29','2020-06-10','2020-07-29','2020-09-16','2020-11-05','2020-12-16',
'2021-01-27','2021-03-17','2021-04-28','2021-06-16','2021-07-28','2021-09-22','2021-11-03','2021-12-15',
'2022-01-26','2022-03-16','2022-05-04','2022-06-15','2022-07-27','2022-09-21','2022-11-02','2022-12-14',
'2023-02-01','2023-03-22','2023-05-03','2023-06-14','2023-07-26','2023-09-20','2023-11-01','2023-12-13',
'2024-01-31','2024-03-20','2024-05-01','2024-06-12','2024-07-31','2024-09-18','2024-11-07','2024-12-18',
'2025-01-29','2025-03-19','2025-05-07','2025-06-18','2025-07-30','2025-09-17','2025-10-29','2025-12-10',
'2026-01-28','2026-03-18','2026-04-29','2026-06-17','2026-07-29','2026-09-16'])
sd=T.sd
bd=pd.bdate_range('2019-12-01','2026-10-31')
def nb(d):  # business-day index
    return np.searchsorted(bd.values,d.values)
idx=nb(sd)
fidx=nb(pd.Series(FOMC))
dist=np.array([ (fidx-i)[np.argmin(np.abs(fidx-i))] for i in idx])   # >0: FOMC ahead
T['fomc_pre']=(dist>=0)&(dist<=1)    # night before / of FOMC day session (sd = FOMC day or day before)
T['fomc_post']=(dist<0)&(dist>=-3)
# turn of month: sd in last trading day .. 3rd trading day of month
bdf=pd.Series(bd); m=bdf.dt.to_period('M')
rank_f=bdf.groupby(m).cumcount()+1; rank_b=bdf.groupby(m).cumcount(ascending=False)+1
tom=set(bdf[(rank_f<=3)|(rank_b<=1)])
T['tom']=sd.isin(tom)
# opex week (Mon-Fri of 3rd-Friday week) and week after
fr=bdf[(bdf.dt.weekday==4)]; third=fr.groupby(fr.dt.to_period('M')).nth(2)
T['opex_wk']=False; T['post_opex_wk']=False
for d in third:
    T.loc[(sd>d-pd.Timedelta(days=5))&(sd<=d),'opex_wk']=True
    T.loc[(sd>d)&(sd<=d+pd.Timedelta(days=7)),'post_opex_wk']=True
# mega-cap earnings window (approx: days 20..31 of Jan/Apr/Jul/Oct + days 1..7 of Feb/May/Aug/Nov)
mo=sd.dt.month; dd=sd.dt.day
T['earn_win']=((mo.isin([1,4,7,10]))&(dd>=20))|((mo.isin([2,5,8,11]))&(dd<=7))
T.to_csv(W+'trades_with_features.csv',index=False)
feat.to_csv(W+'daily_features.csv'); fw.to_csv(W+'nq_fwd.csv')
print(T[['net','short']].groupby('short').net.agg(['count','sum']))
