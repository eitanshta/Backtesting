from load import *
b=bars(); t=trades(); idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
ks=[1.0,1.25,1.5,2.0]; rows=[]
for i,r in t.iterrows():
    R=abs(r.stop-r.entry); j=idx.searchsorted(r.fill_t); end=idx.searchsorted(r.w1_t)  # flatten at window end
    hh=H[j:end+1]; ll=L[j:end+1]; cc=C[j:end+1]
    if hh.size==0: continue
    adv=(hh-r.entry)/R if r.short else (r.entry-ll)/R
    fav=(r.entry-ll)/R if r.short else (hh-r.entry)/R
    res={}
    for k in ks:
        ka=np.argmax(adv>=k) if (adv>=k).any() else 10**6
        kt=np.argmax(fav>=1) if (fav>=1).any() else 10**6
        if ka<kt or (ka==kt and ka<10**6): res[k]=-1.0  # pessimistic same bar
        elif kt<10**6: res[k]=1.0/k
        else:
            fin=((r.entry-cc[-1]) if r.short else (cc[-1]-r.entry))/R; res[k]=fin/k
    fr=(2.86/20+0.25)/R  # cost in original R
    rows.append(dict(month=r.month,short=r.short,mkt=r.mkt,net=r.net,**{f'k{k}':res[k]-fr/k for k in ks}))
D=pd.DataFrame(rows); D['grp']=np.where(D.month.isin(worst),'worst10','rest'); D['year']=D.month.str[:4]
print('identity check k1 vs actual net:',D["k1.0"].sum().round(1),D.net.sum().round(1))
cols=[f'k{k}' for k in ks]
print(D.groupby('grp')[cols+['net']].sum().round(1)); print(D.groupby('year')[cols].sum().round(1).T)
print(D.groupby(['mkt','short'])[cols].sum().round(1))
