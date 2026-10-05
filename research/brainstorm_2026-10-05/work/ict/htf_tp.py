from load import *
b=bars(); t=trades(); F=pd.read_pickle(W+'/features.pkl').set_index('i'); idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values
rows=[]
for i,r in t.iterrows():
    f=F.loc[i]
    if not (f.beyond_pw or f.beyond_pd): continue
    R=abs(r.stop-r.entry); j=idx.searchsorted(r.fill_t); end=idx.searchsorted(r.w1_t)
    hh=H[j:end+1]; ll=L[j:end+1]
    adv=(hh-r.entry)/R if r.short else (r.entry-ll)/R; fav=(r.entry-ll)/R if r.short else (hh-r.entry)/R
    out={}
    for tp in (1,1.5,2,3):
        ka=np.argmax(adv>=1) if (adv>=1).any() else 10**6; kt=np.argmax(fav>=tp) if (fav>=tp).any() else 10**6
        if ka<=kt and ka<10**6: v=-1-0.25/R
        elif kt<10**6: v=tp
        else: v=((r.entry-C[end]) if r.short else (C[end]-r.entry))/R-0.25/R
        out[f'tp{tp}']=v-2.86/20/R
    rows.append(dict(short=r.short,lvl='PW' if f.beyond_pw else 'PD',IS=f.IS,mkt=r.mkt,**out))
D=pd.DataFrame(rows)
print(D.groupby(['short','lvl','IS'])[[c for c in D.columns if c.startswith('tp')]].sum().round(1))
print(D.groupby(['short','lvl','mkt'])[[c for c in D.columns if c.startswith('tp')]].sum().round(1))
