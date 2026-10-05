from load import *
b=bars(); t=trades(); F=pd.read_pickle(W+'/features.pkl').set_index('i')
idx=b.index; H=b.high.values; L=b.low.values; C=b.close.values
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
s=t[(t.outcome==1)&t.short&t.month.isin(worst)].copy()
s=s.groupby('month',group_keys=False).apply(lambda g:g.head(3)).head(27)
for i,r in s.iterrows():
    R=abs(r.stop-r.entry); j=idx.searchsorted(r.fill_t); x=idx.searchsorted(r.exit_t)
    path=[]
    for a in range(x+1,x+241,30):
        path.append(f"{(H[a:a+30].max()-r.entry)/R:+.1f}/{(L[a:a+30].min()-r.entry)/R:+.1f}")
    # pre-trade: 60-bar trend before setup in R, and overnight high relative to entry
    sidx=idx.searchsorted(r.setup_t); pre=(C[sidx]-C[sidx-60])/R
    f=F.loc[i]
    print(f"{r.fill_t:%Y-%m-%d %H:%M} {r.mkt[:3]} R={R:5.2f} stop_in={x-j:3d}b lvl={'PW' if f.beyond_pw else 'PD' if f.beyond_pd else 'ON' if f.beyond_on else 'in'} drift5={f.drift5:+.1f} pre60={pre:+.1f}R disp={f.disp:.1f} touch={f.touches:2d} | post-stop 30b hi/lo (R vs entry): {' '.join(path)}")
