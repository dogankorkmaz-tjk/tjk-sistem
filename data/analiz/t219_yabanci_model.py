"""T219. python3 data/analiz/t219_yabanci_model.py  (ön kayıt + düzeltme: hipotez_defteri.md 'T219')
Yürüyen (aylık yeniden eğitim) koşul-logit; M1 = ln p_piyasa + sızıntı güvenli özellikler, M0 = yalnız piyasa."""
import numpy as np, pandas as pd
from scipy.optimize import minimize
D=pd.read_csv('data/yabanci_temiz/yarislar.csv.gz')
D=D[(~D.kosmadi.astype(bool))&D.ganyan.notna()&(D.ganyan>1)].copy()
D['g']=D.groupby(['tarih','hid','kosu']).ngroup();n=D.groupby('g').no.transform('size');D['kazandi']=(D.sira==1).astype(int);w=D.groupby('g').kazandi.transform('sum')
D=D[(n>=5)&(w==1)].copy()
D['pm']=(1/D.ganyan)/D.groupby('g').ganyan.transform(lambda s:(1/s).sum());D['lp']=np.log(D.pm);D['ay']=D.tarih.str[:7]
D=D.sort_values(['tarih','hid','kosu','no']).reset_index(drop=True);D['gi']=D.groupby(['tarih','hid','kosu']).ngroup()
D['nf']=D.groupby('gi').no.transform('size')
# --- sızıntı güvenli özellikler (yalnız tarih < bugün) ---
K=20.0;at={};jk={};ba={}
F={c:np.zeros(len(D)) for c in ['at_n','at_res','at_pct','gap','jk_res','ba_res']}
def gun_ozellik(S):
    for i,r in zip(S.index,S.itertuples()):
        a=at.get(r.at);j=jk.get(r.jokey);b=ba.get(r.baba)
        if a: F['at_n'][i]=np.log1p(a[0]);F['at_res'][i]=a[1]/(a[0]+K);F['at_pct'][i]=(a[2]+0.5*K)/(a[0]+K)-0.5;F['gap'][i]=min((pd.Timestamp(r.tarih)-pd.Timestamp(a[3])).days,180)/30
        else: F['gap'][i]=6.0
        if j: F['jk_res'][i]=j[1]/(j[0]+K)
        if b and r.baba: F['ba_res'][i]=b[1]/(b[0]+K)
def gun_guncelle(S):
    for r in S.itertuples():
        res=r.kazandi-r.pm;pct=(r.sira-1)/(r.nf-1) if r.sira>0 else 0.5
        for dct,key in ((at,r.at),(jk,r.jokey),(ba,r.baba)):
            if not key: continue
            v=dct.setdefault(key,[0,0.0,0.0,r.tarih]);v[0]+=1;v[1]+=res;v[2]+=pct;v[3]=r.tarih
for t,S in D.groupby('tarih',sort=True):
    gun_ozellik(S);gun_guncelle(S)
for c,v in F.items(): D[c]=v
D['kilo_r']=D.kilo-D.groupby('gi').kilo.transform('mean');D['hnd_r']=D.hnd-D.groupby('gi').hnd.transform('mean');D['st_r']=(D.start/D.nf).fillna(0.5)-0.5
D[['kilo_r','hnd_r']]=D[['kilo_r','hnd_r']].fillna(0)
COLS=['at_n','at_res','at_pct','gap','jk_res','ba_res','kilo_r','hnd_r','st_r']
print('at',len(D),'koşu',D.gi.nunique(),D.tarih.min(),D.tarih.max(),flush=True)
def fit(S,cols,lam=1.0):
    X=S[['lp']+cols].values.copy();mu=X.mean(0);sd=X.std(0)+1e-9;mu[0]=0;sd[0]=1;X=(X-mu)/sd
    gg=S.gi.values;y=S.kazandi.values.astype(float);st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(gg)])
    def nll(b):
        s=X@b;m=np.maximum.reduceat(s,st);e=np.exp(s-np.repeat(m,cnt));Z=np.add.reduceat(e,st);p=e/np.repeat(Z,cnt)
        return -(np.log(p[y==1]+1e-15)).sum()+lam*(b[1:]**2).sum(),-(X[y==1].sum(0))+(X*p[:,None]).sum(0)+2*lam*np.r_[0,b[1:]]
    r=minimize(nll,np.r_[1.0,np.zeros(len(cols))],jac=True,method='L-BFGS-B');return r.x,mu,sd
def probs(S,b,mu,sd,cols):
    X=(S[['lp']+cols].values-mu)/sd;s=X@b;gg=S.gi.values;st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(s)])
    m=np.maximum.reduceat(s,st);e=np.exp(s-np.repeat(m,cnt));return e/np.repeat(np.add.reduceat(e,st),cnt)
rows=[]
for a in [x for x in sorted(D.ay.unique()) if x>='2025-01']:
    tr=D[D.ay<a];te=D[D.ay==a].copy()
    if te.empty or len(tr)<50000: continue
    bb=fit(tr,[]);b1=fit(tr,COLS)
    te['p0']=probs(te,*bb,[]);te['p1']=probs(te,*b1,COLS);rows.append(te)
    print(a,len(te),'ok',flush=True)
T=pd.concat(rows);T['kz']=T.kazandi==1
W=T[T.kz].copy();W['d']=np.log(W.p1)-np.log(W.p0)
# ikincil: Harville ilk-2 kazancı (2. at ganyanlıysa)
sec=T[T.sira==2][['gi','p0','p1']].rename(columns={'p0':'q0','p1':'q1'});W=W.merge(sec,on='gi',how='left')
W['d2']=W.d+np.log(W.q1/(1-W.p1))-np.log(W.q0/(1-W.p0))
ix=np.arange(len(W));W=W.reset_index(drop=True);W['half']=np.where(W.index<len(W)//2,'A','B')
rng=np.random.default_rng(219)
def boot(x,days):
    u=np.unique(days);g={d:np.where(days==d)[0] for d in u};bs=[x[np.concatenate([g[u[i]] for i in rng.integers(0,len(u),len(u))])].mean() for _ in range(2000)]
    return np.percentile(bs,[2.5,97.5])
def raporla(ad,m):
    x=W.loc[m,'d'].values;lo,hi=boot(x,W.loc[m,'tarih'].values);return '%-8s koşu %5d  M1−M0 kazanan %+.5f nats/koşu  %%95 GA [%+.5f;%+.5f]'%(ad,m.sum(),x.mean(),lo,hi),lo
sonuc={}
for ad,m in (('TOPLAM',W.index>=0),('A',W.half=='A'),('B',W.half=='B')):
    s,lo=raporla(ad,np.asarray(m));print(s);sonuc[ad]=lo
m2=W.d2.notna().values;x=W.loc[m2,'d2'].values;lo,hi=boot(x,W.loc[m2,'tarih'].values);print('ikincil sıralı-ikili(Harville) kazanç %+.5f [%+.5f;%+.5f] (%d koşu)'%(x.mean(),lo,hi,m2.sum()))
print('M0 kayıp %.4f  M1 kayıp %.4f  eşit %.4f'%(-np.log(W.p0).mean(),-np.log(W.p1).mean(),-np.log(1/W.nf).mean()))
for esik in (1.10,1.25):
    B=T[(T.p1*T.ganyan>esik)];getiri=np.where(B.kz,B.ganyan,0.0);day=B.tarih.values
    u=np.unique(day);g={d:np.where(day==d)[0] for d in u};bs=[getiri[np.concatenate([g[u[i]] for i in rng.integers(0,len(u),len(u))])].mean() for _ in range(2000)]
    print('ROI(model p×ganyan>%.2f) bahis %d ROI %.3f %%95 GA [%.3f;%.3f] (büyük ödemeler dahil)'%(esik,len(B),getiri.mean(),*np.percentile(bs,[2.5,97.5])))
print('KARAR:','SAĞLANDI (A ve B alt sınır>0)' if sonuc['A']>0 and sonuc['B']>0 else 'KAPALI (ön kayıtlı kural sağlanmadı)')
