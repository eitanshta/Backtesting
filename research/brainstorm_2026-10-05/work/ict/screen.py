from load import *
F=pd.read_pickle(W+'/features.pkl')
def summ(g): return pd.Series({'n':len(g),'wr':round(100*g.win.mean(),1),'R':round(g.net.sum(),1),'Rpt':round(g.net.mean(),3)})
pd.set_option('display.width',250)
for col in ['beyond_on','beyond_pd','beyond_pw']:
    print('\n==',col); print(F.groupby([col,'short','IS']).apply(summ).unstack('IS').to_string())
for col in ['touches','drift5','on_move','pos10_side','disp','fade_flow','er10','up5']:
    F['q']=pd.qcut(F[col].rank(method='first'),3,labels=['lo','mid','hi'])
    print('\n==',col, 'tercile edges', np.round(F[col].quantile([1/3,2/3]).values,3))
    print(F.groupby(['q','short','IS']).apply(summ).unstack('IS').to_string())
