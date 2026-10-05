from load import *
b=bars(); t=trades()
idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values
pos=lambda ts: idx.searchsorted(ts)
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
print('worst10',worst)
N=240
rows=[]
for i,r in t.iterrows():
    if r.outcome!=1: continue
    R=abs(r.stop-r.entry); s=1 if r.short else -1   # s=+1 short: adverse = up
    j=pos(r.exit_t)+1
    hh=H[j:j+N]; ll=L[j:j+N]
    adv = (hh - r.entry)/R if r.short else (r.entry-ll)/R   # adverse excursion from entry in R
    fav = (r.entry-ll)/R if r.short else (hh-r.entry)/R
    # first index reaching 3R adverse, first reaching entry (fav>=0), first reaching TP (fav>=1)
    def first(x,th):
        k=np.argmax(x>=th); return k if x.size and x[k]>=th else 10**6
    k3=first(adv,3.0); k2=first(adv,2.0); ke=first(fav,0.0); kt=first(fav,1.0)
    cls='CONT3' if k3<ke else ('REVERT_TP' if kt<k2 else ('REVERT_ENTRY' if ke<k2 else ('CONT2' if k2<ke else 'STALL')))
    hold=(r.exit_t-r.fill_t).total_seconds()/60
    rows.append(dict(month=r.month,mkt=r.mkt,short=r.short,cls=cls,hold=hold,R=R,
        maxadv=adv.max() if adv.size else np.nan, worst=r.month in worst, year=r.month[:4]))
f=pd.DataFrame(rows); f.to_csv(W+'/forensic_losers.csv',index=False)
def tab(g): 
    c=g.cls.value_counts(normalize=True).round(3)*100; return pd.Series({**c.to_dict(),'n':len(g),'hold_med':g.hold.median()})
print('\nALL losers by side x worst10');print(f.groupby(['short','worst']).apply(tab).fillna(0).to_string())
print('\nby market, shorts');print(f[f.short].groupby(['mkt','worst']).apply(tab).fillna(0).to_string())
print('\nby year, shorts');print(f[f.short].groupby('year').apply(tab).fillna(0).to_string())
print('\nby year, longs');print(f[~f.short].groupby('year').apply(tab).fillna(0).to_string())
