"""T223. python3 data/analiz/t223_piyasasiz.py  (ön kayıt: hipotez_defteri.md 'T223')."""
import sys; sys.path.insert(0,".")
import gzip,json,glob
src=open('data/analiz/t219_yabanci_model.py').read().split("rows=[]\nfor a in")[0]
exec(src)
from tjk.kupon import kur
rows=[]
D0=D.copy();D0['lp']=0.0   # piyasa çıkarıldı
for a in [x for x in sorted(D.ay.unique()) if x>='2025-01']:
    tr=D0[D0.ay<a];te=D0[D0.ay==a].copy()
    if te.empty or len(tr)<50000: continue
    b=fit(tr,COLS);te['pn']=probs(te,*b,COLS);rows.append(te);print(a,len(te),'ok',flush=True)
T=pd.concat(rows).reset_index(drop=True);T['no']=T.no.astype(int);T['nos']=T.no.astype(str);T['kz']=T.kazandi==1
rng=np.random.default_rng(223)
def ci(x,days,q=(1.25,98.75)):
    u=np.unique(days);ix={d:np.where(days==d)[0] for d in u};bs=[np.mean(x[np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))])]) for _ in range(2000)];return np.percentile(bs,q)
# ---- Ölçüt 1: kazanan log-olasılığı ----
W=T[T.kz].copy();W['n']=T.groupby('gi').no.transform('size')[W.index]
W['ll']=np.log(W.pn)+np.log(W.n)
m=W.tarih>='2026-01-01';lo,hi=ci(W.ll[m].values,W.tarih[m].values)
print('(1) 2026: kazanan log(p_np·n) ort %+.4f %%97,5 GA [%+.4f;%+.4f] (0 = rastgele); koşu %d'%(W.ll[m].mean(),lo,hi,m.sum()),flush=True)
top=T.loc[T.groupby('gi').pn.idxmax()];tm=top.tarih>='2026-01-01'
print('    en yüksek p_np atın isabeti %.3f (rastgele %.3f)'%(top.kz[tm].mean(),(1/T.groupby('gi').no.transform('size')[top.index][tm]).mean()),flush=True)
# ---- Ölçüt 2: altılı ----
ALT={}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o=json.load(gzip.open(f,'rt'));t=o['tarih']
    for hid,kos in o['sonuc'].items():
        for k in kos:
            for mm in k.get('raceMoneys') or []:
                nm=(mm.get('betTypeName') or '').upper()
                if mm.get('betTypeId')==18 and "6'LI" in nm and mm.get('prize') and mm.get('result'): ALT[(t,hid,int(k['number']))]=(float(mm['prize']),str(mm['result']))
R={}
for (t,hid,kosu),g in T.groupby(['tarih','hid','kosu']): R[(t,hid,int(kosu))]=g
rows=[];atla=0
for (t,hid,end),(prize,res) in ALT.items():
    gr=res.split('/')
    if len(gr)!=6: atla+=1;continue
    ayk=[R.get((t,hid,k)) for k in range(end-5,end+1)]
    if any(a is None for a in ayk): atla+=1;continue
    Wi=[set(x.strip() for x in g.split(',')) for g in gr]
    ay=[{r.nos:(float(r.pn),float(r.pn)) for r in a.itertuples()} for a in ayk]
    sec=kur(ay,48,'favori');hit=int(all(any(w in set(s) for w in wi) for s,wi in zip(sec,Wi)))
    base=float(np.prod([len(s)/len(a) for s,a in zip(sec,ayk)]));k=int(np.prod([len(s) for s in sec]))
    rows.append(dict(tarih=t,hit=hit,base=base,k=k,prize=prize))
A=pd.DataFrame(rows);print('(2) altılı',len(A),'atlanan',atla,'isabet',int(A.hit.sum()),'rastgele beklenen %.1f'%A.base.sum(),flush=True)
if len(A):
    d=A.tarih.values;dif=(A.hit-A.base).values;lo,hi=ci(dif,d)
    print('(2) ANA: isabet − rastgele beklenti (altılı başına) = %+.5f %%97,5 GA [%+.5f;%+.5f]; oran isabet/beklenen = %.2f'%(dif.mean(),lo,hi,A.hit.sum()/A.base.sum()))
    pay=(A.prize*A.hit).values;u=np.unique(d);ix={x:np.where(d==x)[0] for x in u};bs=[]
    for _ in range(2000):
        s=np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))]);bs.append(pay[s].sum()/A.k.values[s].sum())
    print('    ROI (bilgi) %.3f %%97,5 GA [%.3f;%.3f]  ort kombinasyon %.1f  en büyük ödeme %.0f'%(pay.sum()/A.k.sum(),*np.percentile(bs,[1.25,98.75]),A.k.mean(),A.prize.max()))
    print('(2) KARAR:','altılı kuponu piyasasız etiketiyle gösterilir' if lo>0 else 'fark kanıtlanmadı: gösterilmez')
