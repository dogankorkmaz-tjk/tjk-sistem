"""T218. python3 data/analiz/t218_devir7.py  (ön kayıt: hipotez_defteri.md 'T218')"""
import gzip,json,glob,unicodedata,numpy as np,pandas as pd
asc=lambda s:unicodedata.normalize('NFKD',str(s).replace('İ','I').replace('ı','i')).encode('ascii','ignore').decode().lower().strip()
P=[]
for f in sorted(glob.glob('data/atyarisi/20*.json.gz')):
    t=f.split('/')[-1][:10]
    try: d=json.load(gzip.open(f))
    except Exception: continue
    for hip,rs in (d.get('program') or {}).items():
        for r in rs:
            b=(r.get('bets') or '').replace('İ','I').upper()
            if "7'LI GANYAN BU KOSUDAN" in b.replace('Ş','S').replace('Ö','O').replace('Ü','U'): P.append((t,asc(hip),int(r['number'])+6))
P=pd.DataFrame(P,columns=['tarih','hk','son']).drop_duplicates()
O=pd.concat([pd.read_csv(f) for f in sorted(glob.glob('data/odeme/*.csv.gz'))]);O=O[O.tur.isin(["7'Lİ GANYAN","7'Lİ GANYAN DEVİR"])].copy();O['hk']=O.hipodrom.map(asc)
O=O.sort_values('seq').drop_duplicates(['tarih','hk','kosu','tur'])
T=pd.concat([pd.read_csv(f,usecols=['tarih','hipodrom','kosu','no','kosmadi','p_piyasa']) for f in sorted(glob.glob('data/temiz/*.csv.gz'))])
T['hk']=T.hipodrom.map(asc);T=T[(T.kosmadi!=True)&T.p_piyasa.notna()];T['pm']=T.p_piyasa/T.groupby(['tarih','hk','kosu']).p_piyasa.transform('sum')
PM={(r.tarih,r.hk,r.kosu,r.no):r.pm for r in T[['tarih','hk','kosu','no','pm']].itertuples(index=False)}
P=P[P.tarih>=O.tarih.min()].copy();P=P.merge(O[['tarih','hk','kosu','tur','kombo','tutar']].rename(columns={'kosu':'son'}),on=['tarih','hk','son'],how='left')
P=P.sort_values(['hk','tarih']).reset_index(drop=True)
# devirli: DEVİR satırı VEYA kazanansız ve önceki havuz da kazanansız
prev=P.groupby('hk').tur.shift(1);P['devir']=P.tur.eq("7'Lİ GANYAN DEVİR")|(P.tur.isna()&prev.isna()&P.groupby('hk').cumcount().gt(0))
def Qhesap(r,B=2.0):
    if pd.isna(r.tur): return 0.0
    legs=str(r.kombo).split('/')
    if len(legs)!=7: return np.nan
    a=1.0
    for i,l in enumerate(legs):
        s=0.0;bulundu=False
        for x in l.split(','):
            v=PM.get((r.tarih,r.hk,r.son-6+i,int(x)))
            if v is None: continue   # v2: ekür ortağı ganyan tablosunda ayrı satır değil; bulunanların toplamı
            s+=v;bulundu=True
        if not bulundu: return np.nan
        a*=s
    return r.tutar/B*a
P['Q']=P.apply(Qhesap,axis=1)
print('havuz-günü',len(P),'kazananlı',P.tur.notna().sum(),'kazanansız',P.tur.isna().sum(),'devirli',P.devir.sum(),'eşleşmeyen (atıldı)',P.Q.isna().sum())
S=P[P.Q.notna()].copy();rng=np.random.default_rng(218)
def boot(S,f,n=2000):
    g=S.tarih.values;u=np.unique(g);ix={d:np.where(g==d)[0] for d in u};o=[]
    for _ in range(n): o.append(f(S.iloc[np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))])]))
    return np.percentile(o,[2.5,97.5])
for ad,g in [('devirsiz',S[~S.devir]),('devirli',S[S.devir])]:
    lo,hi=boot(g,lambda x:x.Q.mean());print('%-9s n=%d  kazanan oranı %.3f  ort Q %.3f [%.3f;%.3f]  medyan Q %.3f  en büyük 3 çıkarılınca ort %.3f'%(ad,len(g),g.tur.notna().mean(),g.Q.mean(),lo,hi,g.Q.median(),g.Q.sort_values().iloc[:-3].mean()))
f=lambda x:x[x.devir].Q.mean()-x[~x.devir].Q.mean()
lo,hi=boot(S,f);print('fark (devirli−devirsiz) ort Q: %+.3f  %%95 GA [%+.3f;%+.3f]'%(f(S),lo,hi))
print('B=2 tutarlılık: devirsiz ort Q %.3f (0,55–0,85 aralığında mı: %s)'%(S[~S.devir].Q.mean(),0.55<=S[~S.devir].Q.mean()<=0.85))
