import pandas as pd, numpy as np
df = pd.read_csv('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/s6_monthly.csv')
df = df[df.trades>0].copy()
df['year']=df.month.str[:4]
print("=== per year ===")
for y,g in df.groupby('year'):
    w=g[g.net_R>0]; l=g[g.net_R<=0]
    print(f"{y}: months {len(g)} win {len(w)} loss {len(l)} | netR {g.net_R.sum():+.1f} | win sum {w.net_R.sum():+.1f} loss sum {l.net_R.sum():+.1f} | trades {g.trades.sum()} | asia {g.asia_R.sum():+.1f} london {g.london_R.sum():+.1f} | long {g.long_R.sum():+.1f} short {g.short_R.sum():+.1f}")
print("\n=== losing months: concentration ===")
l=df[df.net_R<=0].sort_values('net_R')
print(l[['month','trades','wr','net_R','asia_R','london_R','long_R','short_R','nq_month_ret_pct','day_range_pct','trendiness_body_over_range']].to_string(index=False))
print("\nworst 10 losing months sum:", l.head(10).net_R.sum(), "of total losses", l.net_R.sum())
print("\n=== small-sample months (<10 trades) ===")
s=df[df.trades<10]; print(len(s), "months, netR", s.net_R.sum().round(2))
print("\n=== correlations with net_R (monthly) ===")
for c in ['trades','wr','nq_month_ret_pct','day_range_pct','avg_day_range_pts','trendiness_body_over_range','avg_stop_pts']:
    print(f"{c:35s} rho={df[['net_R',c]].corr(method='spearman').iloc[0,1]:+.2f}")
print("\n=== abs NQ month return vs result ===")
df['abs_ret']=df.nq_month_ret_pct.abs()
df['ret_bucket']=pd.cut(df.nq_month_ret_pct,[-100,-5,-2,2,5,100],labels=['<-5','-5..-2','-2..2','2..5','>5'])
print(df.groupby('ret_bucket').agg(n=('net_R','size'),wins=('result',lambda s:(s=='WIN').sum()),netR=('net_R','sum'),meanR=('net_R','mean')).to_string())
print("\n=== session split: which session dragged the losing months ===")
l=df[df.net_R<=0]
print("losing months where Asia<0 & London<0:", ((l.asia_R<0)&(l.london_R<0)).sum(), "| only London<0:", ((l.asia_R>=0)&(l.london_R<0)).sum(), "| only Asia<0:", ((l.asia_R<0)&(l.london_R>=0)).sum())
print("losing months London R sum", l.london_R.sum().round(1), "Asia R sum", l.asia_R.sum().round(1))
print("\n=== autocorr of monthly net R ===")
print("lag1:", df.net_R.autocorr(1).round(3), "lag2:", df.net_R.autocorr(2).round(3))
print("\n=== short vs long in losing months ===")
print("losing: long", l.long_R.sum().round(1), "short", l.short_R.sum().round(1))
w=df[df.net_R>0]; print("winning: long", w.long_R.sum().round(1), "short", w.short_R.sum().round(1))
print("\n=== trades per month vs result ===")
df['tbucket']=pd.cut(df.trades,[0,9,19,39,200],labels=['<10','10-19','20-39','40+'])
print(df.groupby('tbucket').agg(n=('net_R','size'),wins=('result',lambda s:(s=='WIN').sum()),netR=('net_R','sum'),wr=('wr','mean')).to_string())
print("\n=== seasonality by calendar month ===")
df['mm']=df.month.str[5:]
print(df.groupby('mm').agg(n=('net_R','size'),wins=('result',lambda s:(s=='WIN').sum()),netR=('net_R','sum')).to_string())
