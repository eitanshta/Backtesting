from load import *
b=bars(); t=trades().sort_values('fill_t').reset_index(drop=True); idx=b.index; H=b.high.values; L=b.low.values
# aftermath (60 bars after stop): hunted = back to entry before 1R beyond stop
A=60; hunted={}; done={}
for i,r in t[t.outcome==1].iterrows():
    R=abs(r.stop-r.entry); x=idx.searchsorted(r.exit_t)+1
    hh=H[x:x+A]; ll=L[x:x+A]
    adv=(hh-r.entry)/R if r.short else (r.entry-ll)/R; fav=(r.entry-ll)/R if r.short else (hh-r.entry)/R
    ka=np.argmax(adv>=2) if (adv>=2).any() else 999; ke=np.argmax(fav>=0) if (fav>=0).any() else 999
    if ka==999 and ke==999: continue
    hunted[i]=int(ke<ka); done[i]=r.exit_t+pd.Timedelta(minutes=A+1)
H_=pd.DataFrame({'h':pd.Series(hunted),'done':pd.Series(done)})
print('base hunted rate',H_.h.mean().round(3),'n',len(H_))
# lag-1 persistence among losers, using only previous ones completed
hs=H_.sort_values('done'); 
feat=[]
for i,r in t.iterrows():
    prev=H_[H_.done<=r.fill_t].tail(5)
    feat.append(prev.h.mean() if len(prev)==5 else np.nan)
t['hunt5']=feat
L_=t.join(H_,how='inner')
print('corr hunted(current loser) vs hunt5 of previous 5 losers:', L_[['h','hunt5']].corr().iloc[0,1].round(3))
L_['q']=pd.cut(L_.hunt5,[-.1,.2,.4,.6,1.1]); print(L_.groupby('q').h.agg(['mean','size']).round(3))
t['IS']=t.fill_t<pd.Timestamp('2023-06-01'); t['q']=pd.cut(t.hunt5,[-.1,.2,.4,.6,1.1])
print(t.groupby(['q','IS']).apply(lambda g: pd.Series({'n':len(g),'wr':round(100*(g.outcome==0).mean(),1),'R':round(g.net.sum(),1)})).unstack('IS'))
t[['fill_t','hunt5']].to_pickle(W+'/hunt5.pkl')
