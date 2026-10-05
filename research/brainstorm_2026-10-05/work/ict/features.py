from load import *
b=bars(); t=trades(); e=bars('ES')
idx=b.index; O=b.open.values;H=b.high.values; L=b.low.values;C=b.close.values;V=b.volume.values
# --- daily structures (RTH 09:30-16:00) and trading-day (18:00->17:00) ---
rth=b.between_time('09:30','15:59')
rd=rth.groupby(rth.index.date).agg(h=('high','max'),l=('low','min'),c=('close','last'),o=('open','first'))
rd.index=pd.to_datetime(rd.index)
# trading day label: bars after 18:00 belong to next day
td=(b.index+pd.Timedelta(hours=6)).normalize()
dd=b.groupby(td).agg(h=('high','max'),l=('low','min'),c=('close','last'),o=('open','first'))
dd=dd[dd.index.dayofweek<5]
dd['tr']=np.maximum(dd.h,dd.c.shift())-np.minimum(dd.l,dd.c.shift())
dd['atr14']=dd.tr.rolling(14).mean()
dd['ret5']=dd.c/dd.c.shift(5)-1; dd['ret10']=dd.c/dd.c.shift(10)-1
dd['hi5']=dd.h.rolling(5).max(); dd['lo5']=dd.l.rolling(5).min()
dd['hi10']=dd.h.rolling(10).max(); dd['lo10']=dd.l.rolling(10).min()
# count of up closes last 5 days
dd['up5']=(dd.c>dd.c.shift()).astype(int).rolling(5).sum()
# daily efficiency ratio 10d: |c-c10|/sum|dc|
dd['er10']=(dd.c-dd.c.shift(10)).abs()/dd.c.diff().abs().rolling(10).sum()
dd['dir10']=np.sign(dd.c-dd.c.shift(10))
# weekly: previous calendar week high/low
wk=b.groupby((b.index+pd.Timedelta(hours=6)).to_period('W-FRI')).agg(h=('high','max'),l=('low','min'),c=('close','last'))
rows=[]
for i,r in t.iterrows():
    st=r.setup_t; tg=r.trig_t
    tday=(st+pd.Timedelta(hours=6)).normalize()
    prev=dd[dd.index<tday]
    if len(prev)<15: continue
    p=prev.iloc[-1]
    prd=rd[rd.index<tday.normalize()- (pd.Timedelta(0))]
    prd=rd[rd.index< (tday if st.hour<18 else tday)]  # RTH sessions strictly before the trading day
    prd=prd[prd.index<tday]; pr=prd.iloc[-1]
    s=idx.searchsorted(st); g=idx.searchsorted(tg)
    sh=H[s]; sl=L[s]; R=abs(r.stop-r.entry)
    # session open: 18:00 of trading day
    t0=idx.searchsorted(tday-pd.Timedelta(hours=6))
    onh=H[t0:s].max() if s>t0 else np.nan; onl=L[t0:s].min() if s>t0 else np.nan
    sgn=1 if r.short else -1   # +1 short: swept level is a high
    lvl = sh if r.short else sl
    # level type: setup extreme beyond overnight extreme so far / PDH / prev-week
    beyond_on = (sh>onh) if r.short else (sl<onl)
    beyond_pd = (sh>pr.h) if r.short else (sl<pr.l)
    pw=wk[wk.index.end_time< (tday-pd.Timedelta(hours=6))]
    pwr=pw.iloc[-1]
    beyond_pw=(sh>pwr.h) if r.short else (sl<pwr.l)
    # equal highs/touches: bars in last 120 (excluding s-1,s) whose extreme within 1.0pt of swept prev-bar extreme
    ref=H[s-1] if r.short else L[s-1]
    w=H[s-121:s-1] if r.short else L[s-121:s-1]
    touches=int((np.abs(w-ref)<=1.0).sum())
    # multi-day drift relative to trade side: +ve = trade is WITH multi-day drift
    atr=p.atr14
    drift5 = -sgn*(p.c - prev.iloc[-6].c)/atr
    # overnight gap vs prior RTH close in ATR, signed with trade: +ve = trade fades the overnight move
    on_move = sgn*(C[s]-pr.c)/atr
    # position of price in prior 10d range
    pos10=(C[s]-p.lo10)/(p.hi10-p.lo10)
    pos10_side = pos10 if r.short else 1-pos10   # high = trade fades the top of the range
    # trigger displacement vs median 1m range last 60
    rng=H[s-60:s]-L[s-60:s]; disp=(H[g]-L[g])/np.median(rng)
    # tick-rule delta proxy last 30 bars before setup signed against the trade (pressure we're fading)
    sg=np.sign(C[s-30:s+1]-O[s-30:s+1]); dlt=(sg*V[s-30:s+1]).sum()/max(V[s-30:s+1].sum(),1)
    fade_flow = sgn*dlt
    # prior S6 losses same side that trading night before this setup
    rows.append(dict(i=i,month=r.month,mkt=r.mkt,short=r.short,net=r.net,win=r.outcome==0,R=R,
       beyond_on=beyond_on,beyond_pd=beyond_pd,beyond_pw=beyond_pw,touches=touches,drift5=drift5,
       on_move=on_move,pos10_side=pos10_side,disp=disp,fade_flow=fade_flow,er10=p.er10,
       dir10_with=(-sgn*p.dir10), up5=p.up5 if r.short else 5-p.up5, atr_pct=atr/p.c, IS=r.fill_t<pd.Timestamp('2023-06-01')))
F=pd.DataFrame(rows); F.to_pickle(W+'/features.pkl'); print(len(F))
