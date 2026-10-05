"""Round-2: assemble one aligned trade table keyed on `fill` (post-hoc screen only).
NOTE: regime/trades_with_features.csv is NOT in fill order; ict/features.pkl and quant pickles are.
Positional joins between them are misaligned (~25% of rows)."""
import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
R=pd.read_csv(W+'regime/trades_gex_lag1.csv',parse_dates=['ts','sd'])
Q=pd.read_pickle(W+'quant/trades_feat.pkl')
I=pd.read_pickle(W+'ict/features.pkl'); H=pd.read_pickle(W+'ict/hunt5.pkl')
assert np.allclose(I.net.values,Q.net.values)
Qx=Q[['fill','xt','hold','A','B','r20','vol20','er20']].copy()
for c in ['beyond_pw','beyond_pd','beyond_on']: Qx[c]=I[c].values
Qx['hunt5']=H.hunt5.values  # hunt5 sorted by fill_t == quant order
assert (pd.to_datetime(H.fill_t).values==Q.t.values).all()
T=R.merge(Qx,on='fill',how='left',validate='1:1').sort_values('fill').reset_index(drop=True)
assert np.isclose(T.net,Q.net).all()
T['IS']=T.ts<'2023-06-01'; T['short']=T.short.astype(bool)
T.to_pickle(W+'regime/r2/T.pkl')
# demonstrate the misalignment effect on the director's P1 check
R0=pd.read_csv(W+'regime/trades_with_features.csv')
mis=R0.copy(); mis['bpw']=I.beyond_pw.values
for nm,d in [('positional (director)',mis.rename(columns={'bpw':'beyond_pw'})),('fill-keyed (correct)',T)]:
    s=d[d.short.astype(bool)&d.beyond_pw.astype(bool)]
    print(nm,'pw-high shorts n=',len(s),'sumR=%.1f'%s.net.sum(), s.groupby('mkt').net.agg(['count','sum']).round(1).to_dict())
    l=d[~d.short.astype(bool)&d.beyond_pw.astype(bool)&(d.mkt=='ASIA')]; print('   Asia pw-low longs n=',len(l),'sumR=%.1f'%l.net.sum())
