"""Quant round 2: R1 under Q1 (block bootstrap + SPA/max-t family), Q2xP2 2x2, Q2 IS bootstrap,
short cousins, HO split at 2024-01, risk-of-ruin table, old vol-gate re-score. Post-hoc re-score only."""
import numpy as np, pandas as pd, pickle
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
rng=np.random.default_rng(11)
R=pd.read_csv(W+'regime/trades_with_features.csv'); G=pd.read_csv(W+'regime/trades_gex_lag1.csv')
I=pickle.load(open(W+'ict/features.pkl','rb')); H=pd.read_pickle(W+'ict/hunt5.pkl')
Q=pd.read_pickle(W+'quant/trades_feat.pkl')
assert len(R)==len(I)==len(G)==len(H)==2097
df=R.copy(); df['ts']=pd.to_datetime(df.ts)
df['bpw']=I['beyond_pw'].values.astype(bool); df['gexp']=G['gex_pct'].values; hh=H.assign(fill_t=pd.to_datetime(H.fill_t)); assert hh.fill_t.is_unique
df['hunt5']=df.ts.map(hh.set_index('fill_t').hunt5)
q=Q.set_index('t')[['r20','vol20']]; df=df.join(q,on='ts')
df=df.sort_values('ts').reset_index(drop=True)
df['short']=df.short.astype(bool); df['IS']=df.ts<'2023-06-01'; df['A']=df.mkt=='ASIA'; df['L']=df.mkt=='LONDON'
net=df.net.values; n=len(df); IS=df.IS.values; yr=df.ts.dt.year.values
print('base total %.1f IS %.1f HO %.1f'%(net.sum(),net[IS].sum(),net[~IS].sum()))
def ddstate(v):
    c=np.cumsum(v)-v; return np.maximum.accumulate(c)-c
def maxdd(x): c=np.cumsum(x); return (np.maximum.accumulate(np.r_[0,c])[1:]-c).max()
import sys
GATE_ONLY=len(sys.argv)>1
# ---------- per-trade delta series for the family (gain vs trade-matched random removal / normalised sizing)
def filt_delta(flag,pool):
    # removing flagged trades from pool: gain vs removing same count at random = sum over flagged of (poolmean - net)
    d=np.zeros(n); pm=net[pool].mean(); d[flag&pool]=pm-net[flag&pool]; return d
def size_delta(s,pool=None):
    s=s.copy()
    if pool is None: pool=np.ones(n,bool)
    s[pool]=s[pool]/s[pool].mean(); s[~pool]=1; return (s-1)*net, s
nights=df.ts.dt.floor('D')-pd.to_timedelta((df.ts.dt.hour<18).astype(int)*0,'h')
# night id: trading night starts 18:00 ET -> shift by +6h then floor day
nid=(df.ts+pd.Timedelta(hours=6)).dt.floor('D')
df['nid']=nid
# first London short of night
ls=df[df.L&df.short]; first=ls.groupby('nid').ts.transform('min')==ls.ts
fl=np.zeros(n,bool); fl[ls.index[first.values]]=True
asia_sh=(df.A&df.short).values; lon_sh=(df.L&df.short).values; sh=df.short.values
fam={}
fam['R1 VIX9D>=1 Asia short skip']=filt_delta((df.ts9>=1.0).values,asia_sh)
fam['R2A lowGEX Asia short skip']=filt_delta((df.gexp<0.2).values,asia_sh)
fam['R3 opex-wk short skip']=filt_delta(df.opex_wk.fillna(False).astype(bool).values,sh)
fam['R5 DGS10 5d<=-15bp short skip']=filt_delta((df.y10_chg5<=-0.15).values,sh)
fam['ICT P1 pw-high short skip']=filt_delta(df.bpw.values,sh)
fam['ICT hunt5>0.6 veto']=filt_delta((df.hunt5>0.6).values,np.ones(n,bool))
fam['ICT 2nd-raid: skip 1st London short']=filt_delta(fl,lon_sh)
s=np.ones(n); s[(~df.short&df.bpw).values]=1.5; s[(df.short&df.bpw).values]=0.5
fam['ICT P2 pw sizing'],sP2=size_delta(s)
s=np.ones(n); s[(df.A&~df.short&(df.gexp<0.2)).values]=2.0
fam['R2B lowGEX Asia long 2x'],_=size_delta(s)
d=ddstate(net); sQ2=1+0.5*np.minimum(d,10)/10
fam['Q2 DD sizing a=.5'],sQ2n=size_delta(sQ2)
s=np.ones(n); w=(np.sign(df.r20.values)*np.where(df.short,-1,1)); s[df.L.values&(w>0)]=1.5; s[df.L.values&(w<0)]=0.5
fam['Q4 London 20d drift tilt'],_=size_delta(s,df.L.values)
D=np.column_stack(list(fam.values())); names=list(fam.keys())
def stat_boot(idx_fn,B=3000):
    pass
def stationary_idx(n,mb,rng):
    idx=np.empty(n,int); i=rng.integers(n)
    for k in range(n):
        idx[k]=i
        i = rng.integers(n) if rng.random()<1/mb else (i+1)%n
    return idx
def maxt(D,B=2000,mb=20,label=''):
    m=D.mean(0); sd=D.std(0,ddof=1); nn=len(D); t=np.sqrt(nn)*m/np.where(sd>0,sd,np.inf)
    boots=np.empty((B,D.shape[1]))
    for b in range(B):
        ix=stationary_idx(nn,mb,rng); Db=D[ix]; boots[b]=np.sqrt(nn)*(Db.mean(0)-m)/np.where(sd>0,sd,np.inf)
    # single p and Romano-Wolf stepdown (one-sided, recentered = White/Hansen-style with SPA lower bound off)
    p_single=(boots>=t).mean(0)
    order=np.argsort(-t); adj=np.zeros(len(t)); prev=0
    for j,k in enumerate(order):
        rest=order[j:]; mx=boots[:,rest].max(1); pa=max(prev,(mx>=t[k]).mean()); adj[k]=pa; prev=pa
    print(f'\n== family max-t / Romano-Wolf stepdown, stationary bootstrap mean block {mb} trades, B={B} {label}')
    for k in order: print(f'  {names[k]:38s} gain {D[:,k].sum():7.1f}R t {t[k]:5.2f} p_single {p_single[k]:.4f} p_RW-adj {adj[k]:.4f}')
    return adj
maxt(D,label='ALL')
maxt(D[IS],label='IS only'); maxt(D[~IS],label='HO only')
# ---------- R1 detail: block bootstrap of gain within Asia shorts; years; cousins
print('\n== R1 detail')
dr1=fam['R1 VIX9D>=1 Asia short skip']
for lab,m in [('ALL',np.ones(n,bool)),('IS',IS),('HO',~IS)]:
    x=dr1[m&asia_sh]; g=[]
    for b in range(4000):
        ix=stationary_idx(len(x),20,rng); g.append(x[ix].sum())
    g=np.array(g); print(f'  {lab}: gain {x.sum():.1f} blockboot 90%CI [{np.percentile(g,5):.1f},{np.percentile(g,95):.1f}] P(gain<=0)={np.mean(g<=0):.4f}')
yy=pd.Series(dr1).groupby(yr).sum(); print('  per-year gain vs trade-matched:',yy.round(1).to_dict())
print('  per-year flagged Asia-short R:',pd.Series(net*((df.ts9>=1).values&asia_sh)).groupby(yr).sum().round(1).to_dict())
print('  gain excluding 2025: %.1f; excluding 2025+2026: %.1f'%(dr1[yr!=2025].sum(),dr1[(yr<2025)].sum()))
# ---------- short cousins (gap 4)
print('\n== short cousins (raw R, no renormalisation; and size-normalised to same total exposure)')
def rows(p,lab):
    out=[]
    for nm,m in [('Asia',df.A.values),('London',df.L.values)]:
        out.append(f'{nm} IS {p[m&IS].sum():6.1f} HO {p[m&~IS].sum():6.1f}')
    print(f'  {lab:40s} all {p.sum():6.1f} IS {p[IS].sum():6.1f} HO {p[~IS].sum():6.1f} | '+' | '.join(out)+f' | maxDD {maxdd(p):.1f}')
rows(net,'S6 base')
p=net.copy(); p[sh]*=0.5; rows(p,'all shorts 0.5x')
p=net.copy(); p[asia_sh]=0; rows(p,'no Asia shorts')
p=net.copy(); p[asia_sh]*=0.5; rows(p,'Asia shorts 0.5x')
p=net.copy(); p[sh]=0; rows(p,'no shorts at all')
p=net.copy(); p[asia_sh&(df.ts9>=1).values]=0; rows(p,'R1 veto (raw)')
p=net.copy(); p[asia_sh&(df.gexp<0.2).values]=0; rows(p,'R2A veto (raw)')
p=net.copy(); p[sh&df.bpw.values]=0; rows(p,'ICT P1 veto (raw)')
print('  per-year no-Asia-shorts delta:',pd.Series(-net*asia_sh).groupby(yr).sum().round(1).to_dict())
print('  per-year all-shorts-0.5x delta:',pd.Series(-0.5*net*sh).groupby(yr).sum().round(1).to_dict())
# R1 vs cousin: R/t of removed vs pool
print('  Asia shorts R/t all %.3f flagged %.3f unflagged %.3f'%(net[asia_sh].mean(),net[asia_sh&(df.ts9>=1).values].mean(),net[asia_sh&~(df.ts9>=1).values].mean()))
# ---------- 2x2 Q2 x P2 sizing
print('\n== 2x2 Q2 (DD a=.5 / a=1) x ICT P2 sizing; gains vs base')
for a in [0.5,1.0]:
    sq=1+a*np.minimum(d,10)/10; sq=sq/sq.mean()
    for lab,s in [('Q2 only',sq),('P2 only',sP2),('Q2*P2',sq*sP2/(sq*sP2).mean())]:
        p=s*net; g=p-net
        a26=(df.A.values&(yr==2026))
        print(f'  a={a} {lab:8s} gain all {g.sum():6.1f} IS {g[IS].sum():6.1f} HO {g[~IS].sum():6.1f} HO-2023/24 {g[(~IS)&(yr<=2024)].sum():6.1f} 2025 {g[yr==2025].sum():6.1f} 2026 {g[yr==2026].sum():6.1f} 2026Asia {g[a26].sum():6.1f} maxDD {maxdd(p):.1f}')
    gq=(sq-1)*net; gp=(sP2-1)*net
    print(f'  a={a} corr of per-trade gains Q2 vs P2: {np.corrcoef(gq,gp)[0,1]:.3f}; sum of singles HO {gq[~IS].sum()+gp[~IS].sum():.1f}')
# ---------- Q2 IS bootstrap
print('\n== Q2 IS-half nulls (rule re-run on resampled IS sequence)')
v=net[IS]
for a in [0.5,1.0]:
    def gain(x):
        dd=ddstate(x); s=1+a*np.minimum(dd,10)/10; s=s/s.mean(); return (s*x).sum()-x.sum()
    g0=gain(v)
    ps=np.array([gain(rng.permutation(v)) for _ in range(3000)])
    bb=np.array([gain(v[stationary_idx(len(v),20,rng)]) for _ in range(3000)])
    print(f'  a={a}: IS gain {g0:.2f}; path-shuffle p {(ps>=g0).mean():.3f} (null mean {ps.mean():.2f}); stationary block-boot (mb 20) 90%CI [{np.percentile(bb,5):.2f},{np.percentile(bb,95):.2f}] P(gain<=0) {(bb<=0).mean():.3f}')
    for blk in [50,100]:
        bb=np.array([gain(v[stationary_idx(len(v),blk,rng)]) for _ in range(2000)])
        print(f'      mb {blk}: P(gain<=0) {(bb<=0).mean():.3f} median {np.median(bb):.2f}')
    # HO without 2026 Asia
    m=(~IS)&~(df.A.values&(yr==2026)); x=net[m]; print(f'      HO excl 2026 Asia: gain {gain(x):.2f} of base {x.sum():.1f}; HO 2023-06..2024-12: {gain(net[(~IS)&(yr<=2024)]):.2f}; 2025: {gain(net[yr==2025]):.2f}')
# ---------- holdout-only family: split HO at 2024-01 (gap 5)
print('\n== holdout-only family split: IS | HO-a 2023-06..2023-12 | HO-b 2024 | 2025 | 2026  (gain vs base)')
tr30=np.zeros(n)
ts=df.ts.values
for i in range(n):
    m=(ts<ts[i])&(ts>=ts[i]-np.timedelta64(30,'D')); tr30[i]=net[m].sum()  # entry-time approx (closed trades ~ fills)
s=np.where(tr30<0,1.5,0.75); fam['Q trailing-30d contrarian size'],_=size_delta(s)
for k in ['Q2 DD sizing a=.5','Q trailing-30d contrarian size','ICT P2 pw sizing','Q4 London 20d drift tilt','R2B lowGEX Asia long 2x','ICT P1 pw-high short skip','R1 VIX9D>=1 Asia short skip']:
    g=fam[k]; seg=[g[IS].sum(),g[(~IS)&(yr==2023)].sum(),g[yr==2024].sum(),g[yr==2025].sum(),g[yr==2026].sum()]
    print(f'  {k:38s} '+' | '.join(f'{x:6.1f}' for x in seg))
print('  trades per segment:',[int(IS.sum()),int(((~IS)&(yr==2023)).sum()),int((yr==2024).sum()),int((yr==2025).sum()),int((yr==2026).sum())])
print('  base R/t per segment:',[round(net[m].mean(),3) for m in [IS,(~IS)&(yr==2023),yr==2024,yr==2025,yr==2026]])
# ---------- risk of ruin (gap 8)
print('\n== block-bootstrap risk table (stationary, mean block 20 trades, 10000 paths)')
tpy=n/ (df.ts.iloc[-1]-df.ts.iloc[0]).days*365.25
for horizon,lab in [(int(round(tpy)),'1 year'),(n,'full 6.75y')]:
    dds=[];ends=[];uw=[];ddp={0.005:[],0.01:[]}
    for b in range(10000):
        x=net[stationary_idx(n,20,rng)[:horizon]] if horizon<=n else None
        c=np.cumsum(x); pk=np.maximum.accumulate(np.r_[0,c])[1:]; dds.append((pk-c).max()); ends.append(c[-1])
        under=(pk-c)>0; # longest underwater run in trades
        r=0;best=0
        for u in under:
            r=r+1 if u else 0; best=max(best,r)
        uw.append(best)
        for f in ddp:
            eq=np.cumprod(1+f*x); pk2=np.maximum.accumulate(np.r_[1,eq])[1:]; ddp[f].append((1-eq/pk2).max())
    dds=np.array(dds); ends=np.array(ends); uw=np.array(uw)
    print(f'  {lab} ({horizon} trades): maxDD R p50 {np.percentile(dds,50):.1f} p90 {np.percentile(dds,90):.1f} p95 {np.percentile(dds,95):.1f} p99 {np.percentile(dds,99):.1f}; P(end<0) {np.mean(ends<0):.3f}; longest underwater (trades) p50 {np.percentile(uw,50):.0f} p95 {np.percentile(uw,95):.0f}')
    for f in ddp:
        a=np.array(ddp[f]); print(f'     risk {f*100:.1f}%/trade: maxDD% p50 {100*np.percentile(a,50):.1f} p95 {100*np.percentile(a,95):.1f} p99 {100*np.percentile(a,99):.1f}; P(DD>=20%) {np.mean(a>=0.2):.3f} P(DD>=30%) {np.mean(a>=0.3):.3f}')
print('  trades/yr %.0f; real maxDD %.1f'%(tpy,maxdd(net)))
# ---------- old vol gate re-score (vol24 = mean 1m TR over the prior 1440 bars)
print('\n== old S1-era gate re-score on S6 trades (filter only; engine substitution not modelled)')
b=pd.read_pickle(W+'quant/bars.pkl'); b=b[b.index<'2026-10-02']
tr=np.maximum(b.high,b.close.shift())-np.minimum(b.low,b.close.shift())
v24=tr.rolling(1440,min_periods=1000).mean().shift(1)
vv=v24.reindex(df.ts,method='ffill').values; df['v24']=vv
rpts=df.r_pts.values  # entry/stop columns are in ticks
for lab,keep in [('vol_gate 7.75',vv>=7.75),('max_r 2.0*vol24',rpts<=2.0*vv),('both',(vv>=7.75)&(rpts<=2*vv))]:
    rm=~keep; dd_=filt_delta(rm,np.ones(n,bool))
    o=[]
    for nm,m in [('Asia',df.A.values),('London',df.L.values)]:
        o.append(f'{nm} removed {int((rm&m).sum())} R {net[rm&m&IS].sum():.1f}/{net[rm&m&~IS].sum():.1f} gain-vs-matched IS {dd_[m&IS].sum():.1f} HO {dd_[m&~IS].sum():.1f}')
    print(f'  {lab:16s} removes {int(rm.sum())} trades; '+' ; '.join(o))
    print('     removed per year:',pd.Series(rm).groupby(yr).sum().to_dict(),' removed R per year:',pd.Series(net*rm).groupby(yr).sum().round(1).to_dict())
for mk,m in [('Asia',df.A.values),('London',df.L.values)]:
    for h,mm in [('IS',IS),('HO',~IS)]:
        x=df[m&mm]; t3=pd.qcut(x.v24,3,labels=False)
        print(f'  {mk} {h} R/t by vol24 tercile:',x.groupby(t3).net.mean().round(3).tolist(),' n',x.groupby(t3).size().tolist())
