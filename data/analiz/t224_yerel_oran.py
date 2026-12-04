"""T224. python3 data/analiz/t224_yerel_oran.py  (ön kayıt: hipotez_defteri.md 'T224')."""
import sys; sys.path.insert(0,".")
import glob,json,re
src=open('data/analiz/t219_yabanci_model.py').read().split("W=T[T.kz]")[0]
exec(src)
from scipy.optimize import minimize_scalar
T=T[T.tarih>='2025-10-01'].reset_index(drop=True)
T['ad']=T['at'].astype(str).str.replace(r'\s*\([A-Z]{2,3}\)\s*$','',regex=True).str.strip().str.upper()
def dec(o):
    try:
        if str(o).upper() in('EVS','EVENS'):return 2.0
        return float(o)
    except Exception:return np.nan
L={}   # gün -> [(ad->oran)]
for f in glob.glob('data/yabanci_sl/*.csv.gz'):
    S=pd.read_csv(f);S=S[S.oran_son.notna()]
    for (t,sid),g in S.groupby(['tarih','sl_id']): L.setdefault(t,[]).append(('sl',dict(zip(g['at'].astype(str).str.upper().str.strip(),g.oran_son.astype(float)))))
for f in glob.glob('data/abd_oto/*.json'):
    t=f.split('/')[-1][:-5]
    for k,v in json.load(open(f)).items():
        d={str(a['ad']).upper().strip():dec(a.get('oran')) for a in v.get('atlar',[]) if a.get('ad')}
        if len(d)>=3: L.setdefault(t,[]).append(('oto',d))
print('yerel koşu',sum(len(v) for v in L.values()),flush=True)
rows=[];nm=0
for gi,g in T.groupby('gi'):
    t=g.tarih.iloc[0];A=set(g.ad)
    if len(A)<5: continue
    best=None
    for dd in (t,(pd.Timestamp(t)+pd.Timedelta(days=1)).strftime('%Y-%m-%d'),(pd.Timestamp(t)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')):
        for src_,B in L.get(dd,[]):
            ov=len(A&set(B))/len(A)
            if ov>=0.9 and (best is None or ov>best[0]): best=(ov,B,src_)
    if not best: continue
    B=best[1]
    if any(not(B.get(a,np.nan)>1) for a in g.ad): continue
    o=np.array([B[a] for a in g.ad]);q=(1/o)/(1/o).sum()
    x=g.assign(q=q,kaynak=best[2]);rows.append(x)
D=pd.concat(rows).reset_index(drop=True);print('eşleşen koşu',D.gi.nunique(),'at',len(D),'kaynak',D.groupby('kaynak').gi.nunique().to_dict(),flush=True)
D['lq']=np.log(D.q);D['lp1']=np.log(D.p1)
# --- ayar/sınama: tarihe göre koşuların ilk yarısı ---
gk=D.groupby('gi').tarih.first().sort_values();yar=gk.iloc[len(gk)//2];print('bölme tarihi',yar,flush=True)
tr=D[D.tarih<yar];te=D[D.tarih>=yar]
def ll(S,c):
    s=S.lp1.values+c*S.lq.values;gg=S.gi.values;st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(s)])
    m=np.maximum.reduceat(s,st);e=np.exp(s-np.repeat(m,cnt));Z=np.add.reduceat(e,st);lp=s-np.repeat(m,cnt)-np.repeat(np.log(Z),cnt)
    return lp[S.kz.values]
C=minimize_scalar(lambda c:-ll(tr,c).sum(),bounds=(0,5),method='bounded').x
print('c (ayar yarısı) = %.3f'%C,flush=True)
rng=np.random.default_rng(224)
def ci(x,days,q=(1.25,98.75)):
    u=np.unique(days);ix={d:np.where(days==d)[0] for d in u};bs=[np.mean(x[np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))])]) for _ in range(2000)];return np.percentile(bs,q)
W=te[te.kz];days=W.tarih.values
for ad,c in (('ANA blend(c=%.2f)−p1'%C,C),('yalnız yerel q (c=50)−p1',50.0)):
    d=ll(te,c)-ll(te,0.0);lo,hi=ci(d,days);print('%-28s %+.4f %%97,5 GA [%+.4f;%+.4f]  sınama koşu %d'%(ad,d.mean(),lo,hi,len(d)),flush=True)
d0=ll(te,C)-ll(te,0.0);te2=te[te.kz].assign(d=d0)
te2['ulke']=te2.hid
print('KARAR:','canlıda z6 += c·ln q' if ci(d0,days)[0]>0 else 'yalnız gösterim sütunu')
print('p1 sınama ort log-olasılık %.4f ; blend %.4f'%(ll(te,0).mean(),ll(te,C).mean()))
