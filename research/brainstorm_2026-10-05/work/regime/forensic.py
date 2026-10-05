import pandas as pd, numpy as np
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/regime/'
M=pd.read_csv(W+'../../s6_monthly.csv'); M=M[M.month<'2026-10']
F=pd.read_csv(W+'daily_features.csv',index_col=0,parse_dates=True)
F=F[F.index<='2026-10-01']
rows=[]
for _,r in M.iterrows():
    start=pd.Timestamp(r.month+'-01'); pre=F[F.index<start].iloc[-1]
    hist=F[F.index<start]
    def pct(c): h=hist[c].dropna(); return (h.iloc[-252*3:]<pre[c]).mean() if len(h)>50 else np.nan
    rows.append(dict(month=r.month,net=r.net_R,short=r.short_R,long=r.long_R,ret=r.nq_month_ret_pct,trades=r.trades,
        vix=pre.vix,ts=pre.ts_ratio,ts9=pre.ts9,vxn_vix=pre.vxn_vix,y10_20=pre.y10_chg20,usd20=pre.usd_chg20*100,es20=pre.es_ret20*100,
        vix_pct=pct('vix')))
D=pd.DataFrame(rows)
print('month-start feature vs month NQ return (Spearman), n=',len(D))
for c in ['vix','ts','ts9','vxn_vix','y10_20','usd20','es20','vix_pct']:
    print(f'  {c:8s} ret {D[[c,"ret"]].corr("spearman").iloc[0,1]:+.2f}  net {D[[c,"net"]].corr("spearman").iloc[0,1]:+.2f}  shortR {D[[c,"short"]].corr("spearman").iloc[0,1]:+.2f}')
pd.set_option('display.width',250)
print(D.sort_values('net').head(10).round(2).to_string(index=False))
print('\nall months NQ ret>5%:'); print(D[D.ret>5].round(2).to_string(index=False))
D.to_csv(W+'month_start_features.csv',index=False)
