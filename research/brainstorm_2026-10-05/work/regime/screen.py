import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/'
T=pd.read_csv(W+'trades_with_features.csv',parse_dates=['sd','ts'])
feat=pd.read_csv(W+'daily_features.csv',index_col=0,parse_dates=True); fw=pd.read_csv(W+'nq_fwd.csv',index_col=0,parse_dates=True)
J=feat.join(fw,how='inner'); J=J[(J.index>='2020-01-01')]
print('Feature -> NQ fwd 10-session drift (Spearman, IS<2023-06 / HO), overnight-only and close-close')
cont=['vix','ts_ratio','ts9','vvix','vvix_vix','vix_chg5','vxn_vix','skew','y10_chg5','y10_chg20','usd_chg20','hy_chg20','curve','es_on10','es_id10','es_onshare','es_on_pos10','es_ret20','nqes_rel20']
for c in cont:
    a=J[J.index<'2023-06-01']; b=J[J.index>='2023-06-01']
    r=lambda d,t: d[[c,t]].corr('spearman').iloc[0,1]
    print(f'{c:12s} on10 IS {r(a,"fwd_on10"):+.3f} HO {r(b,"fwd_on10"):+.3f} | cc10 IS {r(a,"fwd_cc10"):+.3f} HO {r(b,"fwd_cc10"):+.3f}')
print()
def tab(mask_name, m):
    rows=[]
    for side in (True,False):
        s=T[T.short==side]
        for lab,mm in (('in',m[T.short==side]),('out',~m[T.short==side])):
            x=s[mm]; rows.append((('SHORT' if side else 'LONG'),lab,len(x),x.net.sum(),x.net.mean(), (x.net>0).mean()))
    print(mask_name, ' cover', round(m.mean()*100,1),'%')
    for r in rows: print('   %-5s %-3s n=%4d R=%+6.1f R/t=%+.3f WR=%.3f'%r)
    # per-year short R/t in vs out
    s=T[T.short]; ms=m[T.short]
    py=[(y, s[ms&(s.yr==y)].net.mean()-s[~ms&(s.yr==y)].net.mean(), (ms&(s.yr==y)).sum()) for y in range(2020,2027)]
    print('   short in-minus-out R/t by year:',' '.join(f'{y}:{d:+.2f}(n{n})' for y,d,n in py))
    l=T[~T.short]; ml=m[~T.short]
    py=[(y, l[ml&(l.yr==y)].net.mean()-l[~ml&(l.yr==y)].net.mean()) for y in range(2020,2027)]
    print('   long  in-minus-out R/t by year:',' '.join(f'{y}:{d:+.2f}' for y,d in py))
for c in cont:
    q=T[c].rank(pct=True)
    print(f'== {c} top tercile vs rest (full-pool terciles; screen)')
    tab(c+'_top',(q>2/3).values)
    tab(c+'_bot',(q<1/3).values)
for c in ['fomc_pre','fomc_post','tom','opex_wk','post_opex_wk','earn_win']:
    print('==',c); tab(c,T[c].values.astype(bool))
