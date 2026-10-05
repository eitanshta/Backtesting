import pandas as pd
R='/Users/eitanshtainkort/Documents/Backtesting/data/'
a=pd.read_csv(R+'NQ_1m_10yr.csv',parse_dates=['datetime'])
b=pd.read_csv(R+'NQ_1m_oos.csv',parse_dates=['datetime'])
x=pd.concat([a,b]).drop_duplicates('datetime',keep='first').sort_values('datetime')
x=x[(x.datetime>='2019-11-01')&(x.datetime<'2026-10-02')]
assert x.datetime.max()<pd.Timestamp('2026-10-02')
x.set_index('datetime').to_pickle('/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/quant/bars.pkl')
print(len(x),x.datetime.min(),x.datetime.max())
