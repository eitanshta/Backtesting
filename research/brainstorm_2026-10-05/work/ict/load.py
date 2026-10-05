import pandas as pd, numpy as np, json, os
ROOT='/Users/eitanshtainkort/Documents/Backtesting'
W=ROOT+'/research/brainstorm_2026-10-05/work/ict'
HI=pd.Timestamp('2026-10-02')
def bars(sym='NQ'):
    p=f'{W}/{sym}_bars.pkl'
    if os.path.exists(p): return pd.read_pickle(p)
    if sym=='NQ':
        a=pd.read_csv(ROOT+'/data/NQ_1m_10yr.csv',parse_dates=['datetime'])
        b=pd.read_csv(ROOT+'/data/NQ_1m_oos.csv',parse_dates=['datetime'])
        df=pd.concat([a,b]).drop_duplicates('datetime',keep='first')
    else:
        df=pd.read_csv(ROOT+'/data/ES_1m_2020_2026-10.csv',parse_dates=['datetime'])
    df=df[(df.datetime>='2019-12-01')&(df.datetime<HI)].sort_values('datetime').set_index('datetime')
    assert df.index.max()<HI
    df.to_pickle(p); return df
def trades():
    v=json.load(open(ROOT+'/dashboard/data/versions.json'))
    t=pd.DataFrame(json.load(open(ROOT+'/dashboard/data/trades_S6.json')),columns=v['trade_fields'])
    ep=pd.Timestamp('2020-01-01')
    for c in ['fill','setup','trig','exit','swing','fvg','w0','w1']:
        t[c+'_t']=ep+pd.to_timedelta(t[c],unit='m')
    for c in ['entry','stop','tp','exit_px','fvg_lo','fvg_hi']:
        t[c]=t[c]/4.0
    t['short']=t.entry<t.stop
    t['mkt']=t.market.map({0:'ASIA',1:'LONDON',2:'NEWYORK'})
    t['month']=t.fill_t.dt.strftime('%Y-%m')
    return t
