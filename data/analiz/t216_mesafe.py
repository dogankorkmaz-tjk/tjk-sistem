"""T216. python3 data/analiz/t216_mesafe.py  (betimleyici; hipotez_defteri.md 2026-12-03 21:45 ön kaydı)"""
import gzip,json,glob,unicodedata,numpy as np,pandas as pd
asc=lambda s:unicodedata.normalize('NFKD',str(s).replace('İ','I').replace('ı','i')).encode('ascii','ignore').decode().lower().strip()
M=[]
for f in sorted(glob.glob('data/atyarisi/20*.json.gz')):
    t=f.split('/')[-1][:10]
    try: d=json.load(gzip.open(f))
    except Exception: continue
    for hip,rs in (d.get('program') or {}).items():
        for r in rs:
            try: M.append((t,asc(hip),int(r['number']),int(r['distance'])))
            except Exception: pass
M=pd.DataFrame(M,columns=['tarih','hk','kosu','mesafe']).drop_duplicates(['tarih','hk','kosu'])
T=pd.concat([pd.read_csv(f,usecols=['tarih','hipodrom','kosu','no','kosmadi','ganyan','p_piyasa','kazandi','getiri']) for f in sorted(glob.glob('data/temiz/*.csv.gz'))])
T['hk']=T.hipodrom.map(asc);T=T[(T.kosmadi!=True)&T.p_piyasa.notna()].merge(M,on=['tarih','hk','kosu'],how='inner')
T['g']=T.groupby(['tarih','hk','kosu']).ngroup();T['n']=T.groupby('g').no.transform('size');T=T[T.n>=5]
T['pm']=T.p_piyasa/T.groupby('g').p_piyasa.transform('sum')
W=T[T.kazandi==1].drop_duplicates('g').set_index('g');F=T.loc[T.groupby('g').pm.idxmax()].drop_duplicates('g').set_index('g')
R=pd.DataFrame({'tarih':F.tarih,'mesafe':F.mesafe,'n':F.n,'pf':F.pm,'fkaz':F.kazandi.astype(float),'froi':F.getiri+1})
R['wg']=W.ganyan.reindex(R.index);R=R[R.wg.notna()].copy();R['spr']=(R.wg>=10).astype(float)
R['mb']=pd.cut(R.mesafe,[0,1399,1799,2199,9999],labels=['<1400','1400-1799','1800-2199','>=2200']);R['ab']=pd.cut(R.n,[0,8,11,99],labels=['<=8','9-11','>=12'])
print('koşu',len(R),R.tarih.min(),R.tarih.max())
rng=np.random.default_rng(216)
def boot(S,f,n=2000):
    days=S.tarih.values;u=np.unique(days);ix={d:np.where(days==d)[0] for d in u};o=[]
    for _ in range(n):
        s=rng.integers(0,len(u),len(u));o.append(f(S.iloc[np.concatenate([ix[u[i]] for i in s])]))
    return np.percentile(o,[2.5,97.5])
def satir(S):
    f={'spr%':lambda x:x.spr.mean()*100,'fav_kaz%':lambda x:x.fkaz.mean()*100,'fav_p%':lambda x:x.pf.mean()*100,'O/E':lambda x:x.fkaz.mean()/x.pf.mean(),'favROI':lambda x:x.froi.mean()}
    o=[len(S)]
    for k,g in f.items():
        a=g(S);lo,hi=boot(S,g,500);o.append('%.2f [%.2f;%.2f]'%(a,lo,hi))
    return o
cols=['n_kosu','sürpriz%(ganyan>=10)','favori kazanır%','favori p%','favori O/E','favori ROI']
print('\n== mesafe bandı (ham)');print(pd.DataFrame({b:satir(g) for b,g in R.groupby('mb',observed=True)},index=cols).T.to_string())
print('\n== alan bandı (ham)');print(pd.DataFrame({b:satir(g) for b,g in R.groupby('ab',observed=True)},index=cols).T.to_string())
print('\n== mesafe x alan: sürpriz% ve n')
tb=R.pivot_table(index='mb',columns='ab',values='spr',aggfunc=['mean','size'],observed=True);print((tb['mean']*100).round(1).to_string());print(tb['size'].to_string())
# alan bandı içi ağırlıklı kısa - uzun sürpriz farkı
def fark(S):
    t=0;w=0
    for b,g in S.groupby('ab',observed=True):
        k=g[g.mesafe<1400];u=g[g.mesafe>=1800]
        if len(k)<30 or len(u)<30: continue
        t+=(k.spr.mean()-u.spr.mean())*len(g);w+=len(g)
    return t/w*100 if w else np.nan
print('\nHam kısa(<1400) - uzun(>=1800) sürpriz farkı (puan): %.2f'%((R[R.mesafe<1400].spr.mean()-R[R.mesafe>=1800].spr.mean())*100))
print('Alan-içi ağırlıklı fark (puan): %.2f GA95 [%.2f; %.2f]'%((fark(R),)+tuple(boot(R,fark))))
print('Favori O/E her mesafe bandında GA 1\'i kapsıyor mu: yukarıdaki tabloya bak (karar bu girdideki kurala göre)')
