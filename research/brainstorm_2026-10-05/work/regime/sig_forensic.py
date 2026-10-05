import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/'
T=pd.read_csv(W+'trades_with_features.csv',parse_dates=['sd','ts'])
rng=np.random.default_rng(7)
T['wk']=T.sd.dt.to_period('W').astype(str)
def flag(name):
    if name in T and T[name].dtype==bool: return T[name].values
    s,q=name.rsplit('_',1); r=T[s].rank(pct=True); return (r>2/3).values if q=='top' else (r<1/3).values
def boot(name, side=True, B=2000):
    m=flag(name); s=T.short.values==side
    x=T.net.values; d0=x[s&m].mean()-x[s&~m].mean()
    # week-block permutation: shuffle the flag across weeks (keeps within-week clustering)
    wks=T.wk.values; uw=np.unique(wks); wf={w:m[wks==w].mean()>0.5 for w in uw}
    # simpler: permute week labels -> assign each week's flag vector from another week by flag-share
    cnt=0; ds=[]
    for b in range(B):
        perm=dict(zip(uw,rng.permutation(uw)))
        # map each trade's flag to the flag-rate of a random week, draw bernoulli
        rate=np.array([m[wks==perm[w]].mean() for w in uw]); rmap=dict(zip(uw,rate))
        mm=rng.random(len(m))<np.vectorize(rmap.get)(wks)
        ds.append(x[s&mm].mean()-x[s&~mm].mean())
    ds=np.array(ds); return d0, (np.abs(ds)>=abs(d0)).mean()
for n in ['ts9_top','y10_chg5_bot','earn_win','opex_wk','post_opex_wk','vvix_vix_top','fomc_post','vix_chg5_bot']:
    d,p=boot(n,True,600); print(f'SHORT {n:14s} in-out R/t {d:+.3f} two-sided week-block perm p={p:.3f}')
# combined "up-drift risk" flag for shorts: ts9_top or y10_chg5_bot
c=flag('ts9_top')|flag('y10_chg5_bot')
s=T[T.short]; cs=c[T.short.values]
print('combo shorts in',len(s[cs]),round(s[cs].net.sum(),1),'out',len(s[~cs]),round(s[~cs].net.sum(),1))
print('combo by yr', s.groupby([s.yr, cs]).net.sum().unstack().round(1).to_string())
