"""GAP 1: 08:30 ET macro releases inside the London window. Dates from BLS archive hrefs (cpi/empsit/ppi_MMDDYYYY.htm),
fetched 2026-10-05 from https://www.bls.gov/bls/news-release/{cpi,empsit,ppi}.htm ; Jan-2020 added by hand (CPI 01-14, NFP 01-10, PPI 01-15).
Post-hoc screen; week-block permutation of the release-day label."""
import pandas as pd, numpy as np, re
W='/Users/eitanshtainkort/Documents/Backtesting/research/brainstorm_2026-10-05/work/'
cpi="09112026 08122026 07142026 06102026 05122026 04102026 03112026 02132026 01132026 12182025 10242025 09112025 08122025 07152025 06112025 05132025 04102025 03122025 02122025 01152025 12112024 11132024 10102024 09112024 08142024 07112024 06122024 05152024 04102024 03122024 02132024 01112024 12122023 11142023 10122023 09132023 08102023 07122023 06132023 05102023 04122023 03142023 02142023 01122023 12132022 11102022 10132022 09132022 08102022 07132022 06102022 05112022 04122022 03102022 02102022 01122022 12102021 11102021 10132021 09142021 08112021 07132021 06102021 05122021 04132021 03102021 02102021 01132021 12102020 11122020 10132020 09112020 08122020 07142020 06102020 05122020 04102020 03112020 02132020 01142020"
nfp="10022026 09042026 08072026 07022026 06052026 05082026 04032026 03062026 02112026 01092026 12162025 11202025 09052025 08012025 07032025 06062025 05022025 04042025 03072025 02072025 01102025 12062024 11012024 10042024 09062024 08022024 07052024 06072024 05032024 04052024 03082024 02022024 01052024 12082023 11032023 10062023 09012023 08042023 07072023 06022023 05052023 04072023 03102023 02032023 01062023 12022022 11042022 10072022 09022022 08052022 07082022 06032022 05062022 04012022 03042022 02042022 01072022 12032021 11052021 10082021 09032021 08062021 07022021 06042021 05072021 04022021 03052021 02052021 01082021 12042020 11062020 10022020 09042020 08072020 07022020 06052020 05082020 04032020 03062020 02072020 01102020"
ppi="09102026 08132026 07152026 06112026 05132026 04142026 03182026 02272026 01302026 01142026 11252025 09102025 08142025 07162025 06122025 05152025 04112025 03132025 02132025 01142025 12122024 11142024 10112024 09122024 08132024 07122024 06132024 05142024 04112024 03142024 02162024 01122024 12132023 11152023 10112023 09142023 08112023 07132023 06142023 05112023 04132023 03152023 02162023 01182023 12092022 11152022 10122022 09142022 08112022 07142022 06142022 05122022 04132022 03152022 02152022 01132022 12142021 11092021 10142021 09102021 08122021 07142021 06152021 05132021 04092021 03122021 02172021 01152021 12112020 11132020 10142020 09102020 08112020 07102020 06112020 05132020 04092020 03122020 02192020 01152020"
P=lambda s:set(pd.to_datetime(s.split(),format='%m%d%Y'))
CPI,NFP,PPI=P(cpi),P(nfp),P(ppi); MAJ=CPI|NFP; ALL3=CPI|NFP|PPI
pd.Series(sorted(ALL3)).to_csv(W+'regime/r2/bls_release_dates.csv',index=False)
T=pd.read_pickle(W+'regime/r2/T2.pkl')
Lo=T[T.mkt=='LONDON'].copy(); Lo['d']=Lo.ts.dt.normalize()
Lo['hm']=Lo.ts.dt.hour+Lo.ts.dt.minute/60; Lo['xhm']=pd.to_datetime(Lo.xt).dt.hour+pd.to_datetime(Lo.xt).dt.minute/60
Lo['late']=Lo.hm>=7.0
Lo['across']=(Lo.hm<8.5)&((pd.to_datetime(Lo.xt).dt.normalize()>Lo.d)|(Lo.xhm>=8.5))   # open across 08:30 print
Lo['post']=Lo.hm>=8.5
Lo['thu']=Lo.ts.dt.dayofweek==3
rng=np.random.default_rng(2)
wk=Lo.ts.dt.to_period('W').astype(str).values
def perm_p(x,flag,n=3000):
    """permute the release-day flag across days within... simple: shuffle day labels (weeks kept as blocks)"""
    real=x[flag].mean()-x[~flag].mean(); days=Lo.loc[x.index,'d'].values
    ud,di=np.unique(days,return_inverse=True); df=pd.Series(flag).groupby(di).max().values
    sims=[]
    for _ in range(n):
        p=rng.permutation(df)[di]; sims.append(x[p].mean()-x[~p].mean())
    sims=np.array(sims); return real,(sims<=real).mean()
for evname,EV in [('CPI+NFP',MAJ),('CPI+NFP+PPI',ALL3)]:
    Lo['rel']=Lo.d.isin(EV)
    print(f'\n===== {evname} days (n days in window: {len([d for d in EV if d<pd.Timestamp("2026-10-02")])})')
    for sub,sm in [('fills 07:00-09:30',Lo.late),('fills 02:00-07:00',~Lo.late),('open across 08:30',Lo.across),('fills >=08:30',Lo.post)]:
        for side,ss in [('short',Lo.short),('long',~Lo.short),('both',np.ones(len(Lo),bool))]:
            row=[]
            for lab,hm in [('IS',Lo.IS),('HO',~Lo.IS),('ALL',np.ones(len(Lo),bool))]:
                x=Lo[sm&ss&hm]
                if x.rel.sum()<3: row.append(f'{lab} n<3'); continue
                r,p=perm_p(x.net,x.rel.values,1000)
                row.append(f'{lab} rel {x[x.rel].net.mean():+.3f}(n{x.rel.sum()},R{x[x.rel].net.sum():+.1f}) non {x[~x.rel].net.mean():+.3f} d{r:+.3f} p{p:.2f}')
            print(f'  {sub:18s} {side:5s} | '+' | '.join(row))
# control: Thursday (jobless claims 08:30) non-major days
Lo['rel']=Lo.thu&~Lo.d.isin(ALL3)
x=Lo[Lo.late]; print('\ncontrol: Thursday claims-only days, fills 07:00-09:30: R/t %+.3f (n%d) vs other %+.3f'%(x[x.rel].net.mean(),x.rel.sum(),x[~x.rel].net.mean()))
# by year for CPI+NFP late fills
Lo['rel']=Lo.d.isin(MAJ); x=Lo[Lo.late&Lo.rel]
print('\nCPI+NFP, London fills 07:00-09:30, by year sumR (n):',{y:(round(g.net.sum(),1),len(g)) for y,g in x.groupby(x.ts.dt.year)})
x=Lo[Lo.across&Lo.rel]; print('CPI+NFP, open across 08:30, by year:',{y:(round(g.net.sum(),1),len(g)) for y,g in x.groupby(x.ts.dt.year)})
print('share of London trades filled 07:00-09:30:',Lo.late.mean().round(3),' across 08:30:',Lo.across.mean().round(3))
