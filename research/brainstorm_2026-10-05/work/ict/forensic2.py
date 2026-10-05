from load import *
f=pd.read_csv(W+'/forensic_losers.csv')
b=bars(); t=trades(); idx=b.index; H=b.high.values; L=b.low.values;C=b.close.values
# symmetric stats: P(2R further adverse before TP) [RW=.5]; P(3R adverse before entry)[RW=.333]
N=240; out=[]
for i,r in t[t.outcome==1].iterrows():
    R=abs(r.stop-r.entry); j=idx.searchsorted(r.exit_t)+1
    hh=H[j:j+N]; ll=L[j:j+N]
    adv=(hh-r.entry)/R if r.short else (r.entry-ll)/R
    fav=(r.entry-ll)/R if r.short else (hh-r.entry)/R
    def first(x,th):
        k=np.argmax(x>=th); return k if x[k]>=th else 10**6
    a2=first(adv,3); tp=first(fav,1); en=first(fav,0)
    # drift after stop: close 60 bars later minus stop, in R, signed with adverse direction
    c60=C[min(j+59,len(C)-1)]; d60=((c60-r.stop) if r.short else (r.stop-c60))/R
    out.append(dict(short=r.short,month=r.month,mkt=r.mkt,adv_before_tp=a2<tp,adv3_before_entry=a2<en,d60=d60))
o=pd.DataFrame(out); m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
up5=m[m.nq_month_ret_pct>5].month.tolist()
o['grp']=np.where(o.month.isin(worst),'worst10',np.where(o.month.isin(up5),'up>5%','other'))
print(o.groupby(['short','grp']).agg(n=('d60','size'),p_2R_more_before_TP=('adv_before_tp','mean'),p_3R_before_entry=('adv3_before_entry','mean'),d60_mean=('d60','mean'),d60_med=('d60','median')).round(3).to_string())
print('RW baselines: .500 / .333 / 0')
