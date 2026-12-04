"""T221. python3 data/analiz/t221_altili_sirali.py  (ön kayıt: hipotez_defteri.md 'T221'). T219 yürüyen tahminleri."""
import gzip,json,glob,math,itertools
import sys; sys.path.insert(0,".")
src=open('data/analiz/t219_yabanci_model.py').read().split("W=T[T.kz]")[0]
exec(src)
from tjk.kupon import kur
T=T.reset_index(drop=True);T['nos']=T.no.astype(int).astype(str)
# ---- ödemeler ----
ALT={};SIR={}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o=json.load(gzip.open(f,'rt'));t=o['tarih']
    for hid,kos in o['sonuc'].items():
        for k in kos:
            for m in k.get('raceMoneys') or []:
                bid=m.get('betTypeId');nm=(m.get('betTypeName') or '').upper()
                if not m.get('prize') or not m.get('result'): continue
                if bid==18 and "6'LI" in nm: ALT[(t,hid,int(k['number']))]=(float(m['prize']),str(m['result']))
                elif bid==8 and 'SIRALI' in nm and 'İKİLİ' in nm.replace('I','İ'):
                    r=str(m['result']).split('/')
                    if len(r)==2: SIR[(t,hid,int(k['number']))]=(r[0].strip(),r[1].strip(),float(m['prize']))
print('altılı ödeme kaydı',len(ALT),'sıralı ikili ödeme kaydı',len(SIR),flush=True)
R={}
for (t,hid,kosu),g in T.groupby(['tarih','hid','kosu']): R[(t,hid,kosu)]=g
rng=np.random.default_rng(221)
def ci(x,days,fn=np.mean,q=(1.25,98.75)):
    u=np.unique(days);ix={d:np.where(days==d)[0] for d in u};bs=[fn(x[np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))])]) for _ in range(2000)]
    return np.percentile(bs,q)
# ---- (A) altılı ----
rows=[];atla={'ayak eksik':0,'result ayrıştırılamadı':0}
for (t,hid,end),(prize,res) in ALT.items():
    gr=res.split('/')
    if len(gr)!=6: atla['result ayrıştırılamadı']+=1;continue
    ayk=[R.get((t,hid,k)) for k in range(end-5,end+1)]
    if any(a is None for a in ayk): atla['ayak eksik']+=1;continue
    W=[set(x.strip() for x in g.split(',')) for g in gr]
    def mk(pa,pb):return [{r.nos:(float(getattr(r,pa)),float(getattr(r,pb))) for r in a.itertuples()} for a in ayk]
    out={'tarih':t,'prize':prize}
    for ad,(ay,mod) in {'M':(mk('p1','pm'),'deger'),'C1':(mk('pm','pm'),'favori'),'C2':(mk('p1','pm'),'favori')}.items():
        sec=kur(ay,48,mod);out[ad+'_hit']=int(all(any(w in set(s) for w in Wi) for s,Wi in zip(sec,W)));out[ad+'_k']=int(np.prod([len(s) for s in sec]))
        out[ad+'_tut']=float(np.prod([sum(ay[i][n][0] for n in sec[i]) for i in range(6)]))   # model/piyasa olasılığına göre tutma
    # teşhis: ödeme birimi
    try:
        pg=1.0
        for a,Wi in zip(ayk,W):
            w=[r.ganyan for r in a.itertuples() if r.nos in Wi]
            pg*=min(w) if w else float('nan')
        out['oran']=prize/pg
    except Exception: out['oran']=float('nan')
    rows.append(out)
A=pd.DataFrame(rows);print('(A) altılı',len(A),'atlanan',atla,'| M isabet',int(A.M_hit.sum()),'C1',int(A.C1_hit.sum()),'C2',int(A.C2_hit.sum()),flush=True)
if len(A):
    d=A.tarih.values;print('teşhis: prize / Π(kazanan ganyanı) medyan %.2f (1 civarı = ödeme birimi tutarlı)'%A.oran.median())
    for ad in ('M','C1','C2'):
        h=A[ad+'_hit'].values.astype(float);pay=A.prize.values*h;k=A[ad+'_k'].values
        # ROI: Σödeme/Σkombinasyon (oran-of-sums) gün kümeli
        idx=np.arange(len(A));u=np.unique(d);ix={x:np.where(d==x)[0] for x in u}
        bs=[]
        for _ in range(2000):
            s=np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))]);bs.append(pay[s].sum()/k[s].sum())
        lo,hi=np.percentile(bs,[1.25,98.75])
        print('  %-3s isabet %4d/%d (%.2f%%)  model/piyasa tutma beklentisi Σ=%.1f  ROI %.3f %%97,5 GA [%.3f;%.3f]  ort kombinasyon %.1f  en büyük ödeme %.0f'%(ad,int(h.sum()),len(A),100*h.mean(),A[ad+'_tut'].sum(),pay.sum()/k.sum(),lo,hi,k.mean(),A.prize.max()))
    dif=(A.M_hit-A.C1_hit).values.astype(float);lo,hi=ci(dif,d)
    print('(A) ANA: isabet farkı M−C1 = %+.4f  %%97,5 GA [%+.4f;%+.4f]'%(dif.mean(),lo,hi));ka=lo>0
    print('(A) KARAR:', 'M kuponu C1\'den fazla tutuyor' if ka else 'fark kanıtlanmadı', '| ROI adayı' if False else '')
# ---- (B) sıralı ikili ----
B=[]
for (t,hid,kosu),(a,b,prize) in SIR.items():
    g=R.get((t,hid,kosu))
    if g is None: continue
    nos=g.nos.values;o={'tarih':t,'prize':prize}
    for ad,col in (('M','p1'),('C1','pm')):
        p=dict(zip(nos,g[col].values));c=sorted(((i,j,p[i]*p[j]/(1-p[i])) for i in nos for j in nos if i!=j),key=lambda z:-z[2])[:3]
        o[ad+'_hit']=int(any(i==a and j==b for i,j,_ in c))
    B.append(o)
B=pd.DataFrame(B);print('(B) sıralı ikili koşu',len(B),'| M isabet',int(B.M_hit.sum()),'C1',int(B.C1_hit.sum()),flush=True)
d=B.tarih.values
for ad in ('M','C1'):
    h=B[ad+'_hit'].values.astype(float);pay=B.prize.values*h;lo,hi=ci(pay/3.0,d)
    lo2,hi2=ci(h,d)
    print('  %-3s isabet %.2f%% [%.2f;%.2f]  ROI %.3f %%97,5 GA [%.3f;%.3f] (3 birim/koşu, büyük ödemeler dahil; en büyük ödeme %.0f)'%(ad,100*h.mean(),100*lo2,100*hi2,pay.sum()/(3*len(B)),lo,hi,B.prize.max()))
dif=(B.M_hit-B.C1_hit).values.astype(float);lo,hi=ci(dif,d)
print('(B) ANA: isabet farkı M−C1 = %+.4f  %%97,5 GA [%+.4f;%+.4f]'%(dif.mean(),lo,hi))
print('(B) KARAR:','M kuponu C1\'den fazla tutuyor' if lo>0 else 'fark kanıtlanmadı')
