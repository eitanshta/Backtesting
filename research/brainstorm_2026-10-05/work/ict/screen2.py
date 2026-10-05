from load import *
F=pd.read_pickle(W+'/features.pkl'); F['year']=F.month.str[:4]
def summ(g): return pd.Series({'n':len(g),'wr':round(100*g.win.mean(),1),'R':round(g.net.sum(),1)})
F['lvl']=np.where(F.beyond_pw,'PW',np.where(F.beyond_pd,'PD',np.where(F.beyond_on,'ON','int')))
print(F.groupby(['short','lvl','IS']).apply(summ).unstack('IS').to_string())
print('\nby market'); print(F.groupby(['short','lvl','mkt']).apply(summ).unstack('mkt').to_string())
print('\nshort PD|PW by year'); s=F[F.short&F.lvl.isin(['PD','PW'])]; print(s.groupby('year').apply(summ).T.to_string())
print('\nlong PD|PW by year'); s=F[~F.short&F.lvl.isin(['PD','PW'])]; print(s.groupby('year').apply(summ).T.to_string())
print('\nshort int|ON by year'); s=F[F.short&~F.lvl.isin(['PD','PW'])]; print(s.groupby('year').apply(summ).T.to_string())
m=pd.read_csv(ROOT+'/research/brainstorm_2026-10-05/s6_monthly.csv')
worst=m[m.trades>0].sort_values('net_R').head(10).month.tolist()
F['w']=F.month.isin(worst)
print('\nlevel mix of shorts, worst10 vs rest');print(pd.crosstab(F[F.short].w,F[F.short].lvl,normalize='index').round(3))
print(F[F.short].groupby(['w','lvl']).apply(summ).unstack('lvl').to_string())
