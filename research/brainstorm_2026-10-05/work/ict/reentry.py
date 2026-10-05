from load import *
b=bars(); t=trades(); idx=b.index; O=b.open.values;H=b.high.values; L=b.low.values; C=b.close.values
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist(); up5=m[m.nq_month_ret_pct>5].month.tolist(); dn5=m[m.nq_month_ret_pct<-5].month.tolist()
def sim(r,win=30,minR=12,tpR=1.0):
    d=1 if r.short else -1   # +1 short
    x=idx.searchsorted(r.exit_t); end=idx.searchsorted(r.w1_t)
    ext=H[x] if r.short else L[x]
    for k in range(x+1,min(x+win,end)):
        ext=max(ext,H[k]) if r.short else min(ext,L[k])
        if (C[k]<r.stop if r.short else C[k]>r.stop):
            e=O[k+1]; st=ext+d*3.0; R=(st-e)*d
            if R<minR or R>80: return None
            tp=e-d*tpR*R
            for q in range(k+1,end+1):
                hs=(H[q]>=st) if d==1 else (L[q]<=st); ht=(L[q]<=tp) if d==1 else (H[q]>=tp)
                if hs: return -1-0.25/R-2.86/20/R
                if ht: return tpR-2.86/20/R
            return (e-C[end])*d/R-0.25/R-2.86/20/R
    return None
for minR in (8,12):
  rows=[]
  for i,r in t[t.outcome==1].iterrows():
    v=sim(r,minR=minR)
    if v is not None: rows.append(dict(month=r.month,mkt=r.mkt,short=r.short,net=v,IS=r.fill_t<pd.Timestamp('2023-06-01')))
  D=pd.DataFrame(rows); D['grp']=np.where(D.month.isin(worst),'worst10',np.where(D.month.isin(up5),'up>5',np.where(D.month.isin(dn5),'dn<-5','other'))); D['year']=D.month.str[:4]
  f=lambda g: pd.Series({'n':len(g),'wr':round(100*(g.net>0).mean(),1),'R':round(g.net.sum(),1)})
  print(f'\n### re-entry after stop-out (reclaim close within 30b, stop beyond post-stop extreme+3pt, minR {minR}) total',f(D).to_dict())
  print(D.groupby(['mkt','short','IS']).apply(f).unstack('IS').to_string()); print(D.groupby('grp').apply(f).to_string()); print(D.groupby('year').apply(f).T.to_string())
