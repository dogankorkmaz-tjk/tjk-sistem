"""T222. python3 data/analiz/t222_yabanci_ikili.py  (ön kayıt: hipotez_defteri.md 'T222')."""
import sys; sys.path.insert(0,".")
import gzip,json,glob
src=open('data/analiz/t219_yabanci_model.py').read().split("W=T[T.kz]")[0]
exec(src)
from scipy.optimize import minimize_scalar
T=T.reset_index(drop=True);T['no']=T.no.astype(int)
R={}
for (t,hid,kosu),g in T.groupby(['tarih','hid','kosu']): R[(t,hid,int(kosu))]=g
# ---- Adım 1: Harville üstelleri (ROI'ye bakmadan) ----
def nll2(gm,rs,pos):
    s=0.0
    for g in rs:
        o=g.sort_values('sira');o=o[o.sira>0]
        if len(o)<pos or (o.sira.values[:pos]!=np.arange(1,pos+1)).any(): continue
        p=g.set_index('no').p1;ch=o.no.values[:pos];rest=p.drop(ch[:pos-1]);w=rest.values**gm;s-=np.log(rest[ch[pos-1]]**gm/w.sum())
    return s
tr=[g for (t,h,k),g in R.items() if t<'2026-10-15']
G2=minimize_scalar(lambda x:nll2(x,tr,2),bounds=(0.4,1.5),method='bounded').x
G3=minimize_scalar(lambda x:nll2(x,tr,3),bounds=(0.4,1.5),method='bounded').x
print('Harville γ2=%.3f γ3=%.3f (ayar koşu %d); γ=1 için nll2=%.1f, uydurulan=%.1f'%(G2,G3,len(tr),nll2(1.0,tr,2),nll2(G2,tr,2)),flush=True)
# ---- ödemeler ----
SIR={};IKI={}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o=json.load(gzip.open(f,'rt'));t=o['tarih']
    for hid,kos in o['sonuc'].items():
        for k in kos:
            for m in k.get('raceMoneys') or []:
                bid=m.get('betTypeId')
                if not m.get('prize') or not m.get('result'): continue
                key=(t,hid,int(k['number']))
                if bid==8: SIR[key]=float(m['prize'])
                elif bid==10: IKI[key]=float(m['prize'])
print('ödeme kaydı sıralı',len(SIR),'ikili',len(IKI),flush=True)
# ---- muh havuz görüntüleri ----
rows=[];st={'muh_koşu':0,'havuzsuz':0,'T yok':0,'kazanan uyuşmuyor':0,'ödeme yok':0,'kullanılan':0}
def harv(p,a,b):
    pa=p[a]**1.0;tot=sum(v for v in p.values());q=sum(v**G2 for k,v in p.items() if k!=a)
    return (p[a]/tot)*(p[b]**G2/q) if tot>0 and q>0 else 0.0
for f in sorted(glob.glob('data/muh/*.json')):
    d=f.split('/')[-1][:-5]
    if d<'2026-10-15': continue
    dp=(pd.Timestamp(d)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    for k in json.load(open(f)).values():
        st['muh_koşu']+=1;hv=k.get('havuz_acik');
        if not hv or not (hv.get('si') or hv.get('ik')) or hv.get('dk') is None or float(hv['dk'])<-1: st['havuzsuz']+=1;continue
        hid=k['hipodrom'].lower();kn=int(k['kosu']);g=None;tt=None
        for tx in (d,dp):
            if (tx,hid,kn) in R: g=R[(tx,hid,kn)];tt=tx;break
        if g is None: st['T yok']+=1;continue
        w=g[g.sira==1].no.values
        ms=(k.get('sonuc') or {}).get('sira') or {}
        mw=[int(n) for n,s in ms.items() if s==1]
        if len(w)!=1 or (mw and mw[0]!=w[0]): st['kazanan uyuşmuyor']+=1;continue
        sec=g[g.sira==2].no.values
        if len(sec)!=1: st['kazanan uyuşmuyor']+=1;continue
        p=dict(zip(g.no.values,g.p1.values));key=(tt,hid,kn)
        for tur,lst in (('si',hv.get('si') or []),('ik',hv.get('ik') or [])):
            prz=(SIR if tur=='si' else IKI).get(key)
            if prz is None: st['ödeme yok']+=1;continue
            for a,b,G in lst:
                try:a=int(a);b=int(b);G=float(G)
                except Exception: continue
                if a not in p or b not in p or not (1<G<100000): continue
                mp=harv(p,a,b) if tur=='si' else harv(p,a,b)+harv(p,b,a)
                hit=int((a==w[0] and b==sec[0]) if tur=='si' else {a,b}=={w[0],sec[0]})
                rows.append(dict(gun=d,tur=tur,mp=mp,G=G,hit=hit,pay=prz*hit,ev=mp*G*0.96))
        st['kullanılan']+=1
print(st,flush=True)
X=pd.DataFrame(rows);rng=np.random.default_rng(222)
def rapor(x,ad):
    if x.empty: print('  ',ad,'veri yok');return
    u=x.gun.unique();ix={d:np.where(x.gun.values==d)[0] for d in u};pay=x.pay.values;n=len(x)
    bs=[];
    for _ in range(2000):
        s=np.concatenate([ix[u[i]] for i in rng.integers(0,len(u),len(u))]);bs.append(pay[s].sum()/len(s))
    lo,hi=np.percentile(bs,[1.25,98.75])
    print('  %-34s bahis %6d gün %3d isabet %4d  ROI %.3f %%97,5 GA [%.3f;%.3f]  en büyük ödeme %.0f  Σmodel %.1f gerçek %d'%(ad,n,len(u),x.hit.sum(),pay.sum()/n,lo,hi,x.pay.max(),x.mp.sum(),x.hit.sum()),flush=True)
for tur,ad in (('si','Sıralı ikili'),('ik','İkili')):
    S=X[X.tur==tur]
    print(ad,'— listelenen tüm kombinasyonlar (referans) ve kural (EV≥1,2):')
    for per,m in (('tümü',S.gun>='0'),('ayar 15 Eki–15 Kas',S.gun<='2026-11-15'),('SINAMA 16 Kas–',S.gun>'2026-11-15')):
        rapor(S[m],'hepsi · '+per);rapor(S[m&(S.ev>=1.2)],'KURAL ev≥1,2 · '+per)
print('KARAR: yalnız SINAMA satırlarında KURAL ROI GA alt sınırı > 1 ise aday; aksi halde kapalı kalır.')
