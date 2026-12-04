"""T220(A): python3 data/analiz/t220_roi.py  (ön kayıt hipotez_defteri 'T220'). T219 ile aynı tahminler."""
import gzip,json,glob
src=open('data/analiz/t219_yabanci_model.py').read().split("W=T[T.kz]")[0]
exec(src)
ode={}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o=json.load(gzip.open(f,'rt'));t=o['tarih']
    for hid,kos in o['sonuc'].items():
        for k in kos:
            for m in k.get('raceMoneys') or []:
                if m.get('betTypeId')==1 and m.get('prize'):
                    try: ode[(t,hid,int(k['number']))]=(int(str(m['result']).split('/')[0]),float(m['prize']))
                    except Exception: pass
T=T.reset_index(drop=True)
def getiri(B):
    out=[]
    for r in B.itertuples():
        if not r.kz: out.append(0.0);continue
        o=ode.get((r.tarih,r.hid,r.kosu));out.append(o[1] if o and o[0]==r.no else r.ganyan)
    return np.array(out)
rng=np.random.default_rng(220);yar=T.tarih.values
orta=np.median(np.arange(len(T)))
T['yari']=np.where(T.gi<T.gi.quantile(.5),'A','B')
for ad,pc in (('MODEL p1','p1'),('PİYASA-only p0','p0')):
    for yr in ('TOPLAM','A','B'):
        S=T if yr=='TOPLAM' else T[T.yari==yr]
        B=S[(S[pc]*S.ganyan>1.10)&(S.ganyan<100)];g=getiri(B);day=B.tarih.values
        if len(B)==0: print(ad,yr,'bahis yok');continue
        u=np.unique(day);gi={d:np.where(day==d)[0] for d in u}
        bs=[g[np.concatenate([gi[u[i]] for i in rng.integers(0,len(u),len(u))])].mean() for _ in range(2000)]
        print('%-15s %-7s bahis %5d kazanan %4d  ROI %.3f  %%95 GA [%.3f;%.3f]  (en büyük ödeme %.1f)'%(ad,yr,len(B),int(B.kz.sum()),g.mean(),*np.percentile(bs,[2.5,97.5]),g.max()))
print('resmî ödemesi bulunan koşu',len(ode))
