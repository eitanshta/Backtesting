from load import *
b=bars(); t=trades(); idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist(); up5=m[m.nq_month_ret_pct>5].month.tolist(); dn5=m[m.nq_month_ret_pct<-5].month.tolist()
def sim(r,tpR,conf_close=True,stopref='entry'):
    R=abs(r.stop-r.entry); d=-1 if r.short else 1   # d = direction of ORIGINAL trade; continuation goes -d
    x=idx.searchsorted(r.exit_t); end=idx.searchsorted(r.w1_t)
    lvl=r.stop
    # confirmation: a close beyond the stop level within 30 bars
    k=x
    if conf_close:
        ok=False
        for k in range(x,min(x+30,end)):
            if (C[k]>lvl if r.short else C[k]<lvl): ok=True; break
        if not ok: return None
    # retest fill: limit at lvl within 60 bars after confirm
    f=None
    for q in range(k+1,min(k+61,end)):
        if (L[q]<=lvl if r.short else H[q]>=lvl): f=q; break
    if f is None: return None
    e=lvl; cd=1 if r.short else -1  # continuation direction: +1 long
    st=e-cd*R; tp=e+cd*tpR*R
    for q in range(f,end+1):
        hit_st = (L[q]<=st) if cd==1 else (H[q]>=st)
        hit_tp = (H[q]>=tp) if cd==1 else (L[q]<=tp)
        if q==f: hit_tp = hit_tp and ((C[q]>=tp) if cd==1 else (C[q]<=tp))  # pessimistic on fill bar
        if hit_st: return -1-(0.25)/R-2.86/20/R
        if hit_tp: return tpR-2.86/20/R
    fin=(C[end]-e)*cd/R; return fin-0.25/R-2.86/20/R
rows=[]
for i,r in t[t.outcome==1].iterrows():
    for tpR in (1,2):
        v=sim(r,tpR)
        if v is not None: rows.append(dict(month=r.month,mkt=r.mkt,orig_short=r.short,tpR=tpR,net=v,IS=r.fill_t<pd.Timestamp('2023-06-01')))
D=pd.DataFrame(rows); D['grp']=np.where(D.month.isin(worst),'worst10',np.where(D.month.isin(up5),'up>5',np.where(D.month.isin(dn5),'dn<-5','other')))
D['year']=D.month.str[:4]
f=lambda g: pd.Series({'n':len(g),'wr':round(100*(g.net>0).mean(),1),'R':round(g.net.sum(),1)})
for tpR in (1,2):
    d=D[D.tpR==tpR]; print(f'\n#### breaker continuation tp={tpR}R  total',f(d).to_dict())
    print(d.groupby(['mkt','orig_short','IS']).apply(f).unstack('IS').to_string())
    print(d.groupby('grp').apply(f).to_string()); print(d.groupby('year').apply(f).T.to_string())
