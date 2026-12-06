"""T225. python3 data/analiz/t225_ulke_deger.py  (ön kayıt: hipotez_defteri.md 'T225')
Ülke bazlı yabancı 'değerli at': havuz modeli (T219, p1) ve ülkeye özel model (pc) ile kural p×ganyan>θ, resmî ödemeli ROI."""
import gzip,json,glob
src=open('data/analiz/t219_yabanci_model.py').read().split("rows=[]\nfor a in")[0]
exec(src)
def grup(y):
    y=str(y)
    for k,v in (('ABD','ABD'),('Afrika','GAF'),('Krallık','UK'),('Fransa','FR'),('Avustralya','AUS')):
        if y.endswith(k): return v
    return 'DIGER'
D['grup']=D.yer.fillna('').map(grup)
ode={}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o=json.load(gzip.open(f,'rt'));t=o['tarih']
    for hid,kos in (o.get('sonuc') or {}).items():
        for k in kos:
            for m in k.get('raceMoneys') or []:
                if m.get('betTypeId')==1 and m.get('prize'):
                    try: ode[(t,hid,int(k['number']))]=(int(str(m['result']).split('/')[0]),float(m['prize']))
                    except Exception: pass
NMIN=2000   # ülkeye özel modelin eğitim koşu alt sınırı; altındaysa havuz modeli kullanılır (pc=p1)
rows=[]
for a in [x for x in sorted(D.ay.unique()) if x>='2025-01']:
    tr=D[D.ay<a];te=D[D.ay==a].copy()
    if te.empty or len(tr)<50000: continue
    bb=fit(tr,[]);b1=fit(tr,COLS)
    te['p0']=probs(te,*bb,[]);te['p1']=probs(te,*b1,COLS);te['pc']=te.p1.values
    for g in te.grup.unique():
        trg=tr[tr.grup==g]
        if trg.gi.nunique()>=NMIN:
            bc=fit(trg,COLS,lam=3.0);m=te.grup==g
            te.loc[m,'pc']=probs(te[m],*bc,COLS)
    rows.append(te);print(a,len(te),'ok',flush=True)
T=pd.concat(rows).reset_index(drop=True);T['kz']=T.kazandi==1
T['yari']=np.where(T.tarih<'2026-02-01','A','B')
def getiri(B):
    out=[]
    for r in B.itertuples():
        if not r.kz: out.append(0.0);continue
        o=ode.get((r.tarih,r.hid,r.kosu));out.append(o[1] if o and o[0]==r.no else r.ganyan)
    return np.array(out)
rng=np.random.default_rng(225)
def ci(g,day,lo,hi):
    u=np.unique(day);gi={d:np.where(day==d)[0] for d in u}
    bs=[g[np.concatenate([gi[u[i]] for i in rng.integers(0,len(u),len(u))])].mean() for _ in range(4000)]
    return np.percentile(bs,[lo,hi])
print('=== log-kayıp kazancı (kazanan log p farkı, nats/koşu) ülke bazlı ===')
W=T[T.kz]
for g in ['TOPLAM','ABD','GAF','UK','FR','AUS','DIGER']:
    S=W if g=='TOPLAM' else W[W.grup==g]
    if len(S)<50: continue
    d1=np.log(S.p1)-np.log(S.p0);dc=np.log(S.pc)-np.log(S.p0);day=S.tarih.values
    print('%-7s koşu %6d  p1−p0 %+.5f  pc−p0 %+.5f  pc−p1 %+.5f'%(g,len(S),d1.mean(),dc.mean(),(dc-d1).mean()))
print('=== değer kuralı ROI (birim bahis, büyük ödemeler DAHİL; %99,6 GA = 12 karşılaştırmalı Bonferroni) ===')
for th in (1.10,1.25):
  for pn in ('p1','pc'):
    for g in ['TOPLAM','ABD','GAF','UK','FR','AUS','DIGER']:
        S=T if g=='TOPLAM' else T[T.grup==g]
        B=S[(S[pn]*S.ganyan>th)&(S.ganyan<100)]
        if len(B)<30: print('θ%.2f %s %-7s bahis %d (az)'%(th,pn,g,len(B)));continue
        r=getiri(B);day=B.tarih.values;lo,hi=ci(r,day,0.2,99.8)
        ra=getiri(B[B.yari=='A']);rb=getiri(B[B.yari=='B'])
        print('θ%.2f %s %-7s bahis %5d kazanan %4d ROI %.3f [%.3f;%.3f]  A(%d) %.3f  B(%d) %.3f  Σp %.1f ↔ gerçek %d  en büyük ödeme %.1f'%(
            th,pn,g,len(B),int(B.kz.sum()),r.mean(),lo,hi,len(ra),ra.mean() if len(ra) else np.nan,len(rb),rb.mean() if len(rb) else np.nan,B[pn].sum(),int(B.kz.sum()),r.max()),flush=True)
print('resmî ödemesi bulunan koşu',len(ode))
# EK (sonuç görüldükten sonra eklendi, ön kayıtlı ölçüt (1) için eksik GA çıktısı; ROI bölümündeki rastgele sayı akışına dokunmaz)
rng2=np.random.default_rng(2250)
print('=== pc−p1 log-kazanç GA (%99,6, gün kümeli; ön kayıtlı ölçüt 1 eksik çıktısı) ===')
for g in ['TOPLAM','ABD','GAF','UK','FR','AUS','DIGER']:
    S=W if g=='TOPLAM' else W[W.grup==g]
    if len(S)<50: continue
    d=(np.log(S.pc)-np.log(S.p1)).values;day=S.tarih.values;u=np.unique(day);gi={x:np.where(day==x)[0] for x in u}
    bs=[d[np.concatenate([gi[u[i]] for i in rng2.integers(0,len(u),len(u))])].mean() for _ in range(4000)]
    print('%-7s pc−p1 %+.5f  %%99,6 GA [%+.5f;%+.5f]'%(g,d.mean(),*np.percentile(bs,[0.2,99.8])),flush=True)
