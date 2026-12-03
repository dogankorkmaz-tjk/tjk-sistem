"""T217. python3 data/analiz/t217_alanlar.py  (ön kayıt: hipotez_defteri.md 'T217')"""
import gzip,json,glob,unicodedata,numpy as np,pandas as pd
from scipy.optimize import minimize
asc=lambda s:unicodedata.normalize('NFKD',str(s).replace('İ','I').replace('ı','i')).encode('ascii','ignore').decode().lower().strip()
def num(x):
    try: return float(str(x).replace(',','.'))
    except Exception: return 0.0
R=[]
for f in sorted(glob.glob('data/atyarisi/20*.json.gz')):
    t=f.split('/')[-1][:10]
    try: d=json.load(gzip.open(f))
    except Exception: continue
    for hip,rs in (d.get('program') or {}).items():
        for r in rs:
            for h in r.get('horses') or []:
                bg=h.get('bestGrade') or {}
                try: no=int(h['number'])
                except Exception: continue
                R.append((t,asc(hip),int(r['number']),no,num(h.get('last20')),1.0 if bg.get('value') else 0.0,1.0 if bg.get('bestDegreeHippodrome') else 0.0,0.0 if (h.get('foal') or 'TUR')=='TUR' else 1.0,num(h.get('weightLoss')),num(h.get('overweight'))))
A=pd.DataFrame(R,columns=['tarih','hk','kosu','no','last20','bg_var','bg_hip','yabanci','wl','ow']).drop_duplicates(['tarih','hk','kosu','no'])
T=pd.concat([pd.read_csv(f,usecols=['tarih','hipodrom','kosu','no','kosmadi','p_piyasa','kazandi']) for f in sorted(glob.glob('data/temiz/*.csv.gz'))])
T['hk']=T.hipodrom.map(asc);T=T[(T.kosmadi!=True)&T.p_piyasa.notna()&(T.p_piyasa>0)]
D=T.merge(A,on=['tarih','hk','kosu','no'],how='inner')
D['g']=D.groupby(['tarih','hk','kosu']).ngroup();n=D.groupby('g').no.transform('size');w=D.groupby('g').kazandi.transform('sum');D=D[(n>=5)&(w==1)].copy()
D['pm']=D.p_piyasa/D.groupby('g').p_piyasa.transform('sum');D['lp']=np.log(D.pm);D['ay']=D.tarih.str[:7]
print('at',len(D),'koşu',D.g.nunique(),D.tarih.min(),D.tarih.max(),'last20 sıfır oranı %.2f'%(D.last20==0).mean())
G={'G1_last20':['last20'],'G2_bestGrade':['bg_var','bg_hip'],'G3_foal':['yabanci'],'G4_kilo':['wl','ow']}
G['HEPSI']=sum(G.values(),[])
gi=D.g.values;_,gidx=np.unique(gi,return_inverse=True);D['gi']=gidx
def fit(S,cols,lam=1.0):
    X=S[['lp']+cols].values.copy();mu=X.mean(0);sd=X.std(0)+1e-9;mu[0]=0;sd[0]=1;X=(X-mu)/sd
    gg=S.gi.values;y=S.kazandi.values.astype(float);ng=gg.max()+1
    st=np.r_[0,np.flatnonzero(np.diff(gg))+1];
    def nll(b):
        s=X@b;m=np.maximum.reduceat(s,st);e=np.exp(s-np.repeat(m,np.diff(np.r_[st,len(s)])));Z=np.add.reduceat(e,st);p=e/np.repeat(Z,np.diff(np.r_[st,len(s)]))
        L=-(np.log(p[y==1]+1e-15)).sum()+lam*(b[1:]**2).sum();gr=-(X[y==1].sum(0))+ (X*p[:,None]).sum(0)+2*lam*np.r_[0,b[1:]];return L,gr
    b0=np.r_[1.0,np.zeros(len(cols))];r=minimize(nll,b0,jac=True,method='L-BFGS-B');return r.x,mu,sd
def logp_win(S,b,mu,sd,cols):
    X=(S[['lp']+cols].values-mu)/sd;s=X@b;gg=S.gi.values;st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(s)])
    m=np.maximum.reduceat(s,st);e=np.exp(s-np.repeat(m,cnt));Z=np.add.reduceat(e,st);p=e/np.repeat(Z,cnt)
    return pd.Series(np.log(p[S.kazandi.values==1]+1e-15),index=S.gi.values[S.kazandi.values==1]),S[S.kazandi==1].tarih.values
D=D.sort_values(['tarih','hk','kosu','no']).reset_index(drop=True);D['gi']=D.groupby(['tarih','hk','kosu']).ngroup()
aylar=sorted(D.ay.unique());test=[a for a in aylar if a>='2025-01']
res={k:[] for k in G};gunler=[]
for a in test:
    tr=D[D.ay<a];te=D[D.ay==a]
    if te.empty or tr.empty: continue
    bb,mb,sb=fit(tr,[]);lb,gun=logp_win(te,bb,mb,sb,[]);gunler.append(gun);
    for k,c in G.items():
        b,m,s=fit(tr,c);l,_=logp_win(te,b,m,s,c);res[k].append(l.values-lb.values)
gun=np.concatenate(gunler);rng=np.random.default_rng(217);u=np.unique(gun);ix={d:np.where(gun==d)[0] for d in u}
print('test koşu',len(gun),'ay',len(test))
for k in G:
    d=np.concatenate(res[k]);bs=[d[np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))])].mean() for _ in range(2000)]
    q=(0.625,99.375);lo,hi=np.percentile(bs,q);lo95,hi95=np.percentile(bs,[2.5,97.5])
    print('%-14s kazanç %+.5f nats/koşu  %%95 GA [%+.5f;%+.5f]  Bonferroni %%98,75 GA [%+.5f;%+.5f]  -> %s'%(k,d.mean(),lo95,hi95,lo,hi,'ADAY' if lo>0 and k!='HEPSI' else ('(birleşik) '+('alt sınır>0' if lo>0 else 'kapalı') if k=='HEPSI' else 'KAPALI')))
