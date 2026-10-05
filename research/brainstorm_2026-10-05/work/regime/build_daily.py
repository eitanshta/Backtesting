# Build daily NQ & ES session table (RTH open/close, overnight return) for 2020-01-01..2026-10-01 only.
import pandas as pd, numpy as np
R='/Users/eitanshtainkort/Documents/Backtesting/'
W=R+'research/brainstorm_2026-10-05/work/regime/'
CUT=pd.Timestamp('2026-10-02')
def load(files):
    df=pd.concat([pd.read_csv(R+f,parse_dates=['datetime']) for f in files]).drop_duplicates('datetime').sort_values('datetime')
    df=df[(df.datetime>='2019-12-01')&(df.datetime<CUT)].set_index('datetime')
    return df
def daily(df):
    t=df.index
    # session date: bars from 18:00 belong to next day's session
    sd=(t+pd.Timedelta(hours=6)).normalize()
    df=df.assign(sd=sd, hm=t.hour*100+t.minute)
    g=df.groupby('sd')
    out=pd.DataFrame({'gopen':g.open.first(),'close':g.close.last()})
    rth=df[(df.hm>=930)&(df.hm<1600)].groupby('sd')
    out['rth_open']=rth.open.first(); out['rth_close']=rth.close.last()
    out=out.dropna()
    out['prev_close']=out.rth_close.shift(1)
    out['ret_on']=np.log(out.rth_open/out.prev_close)   # overnight (prev 16:00 -> 09:30)
    out['ret_id']=np.log(out.rth_close/out.rth_open)    # intraday
    out['ret_cc']=np.log(out.rth_close/out.prev_close)
    return out
nq=daily(load(['data/NQ_1m_10yr.csv','data/NQ_1m_oos.csv'])); nq.to_csv(W+'nq_daily.csv')
es=daily(load(['data/ES_1m_2020_2026-10.csv'])); es.to_csv(W+'es_daily.csv')
print(nq.tail(3)); print(es.tail(3)); print(len(nq),len(es))
