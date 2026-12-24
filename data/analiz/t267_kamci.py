"""T267: fazla kamçı → atın sonraki koşusu. Ön kayıt: hipotez_defteri T267."""
import os, sys, re, json
KOK=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0,KOK)
import numpy as np, pandas as pd
from tjk import ortak as O, komiser_olay as KO, komiser as KM, mesafe as MS
from tjk.ozellik import hazirla
from tjk.golge import _oku
from tjk.calistir import yukle_model
tr=str.maketrans("ÇĞİIÖŞÜÂÎçğıiöşüâî","CGIIOSUAIcgiiosuai")
ad=lambda s: re.sub(r"[^A-Z]","",str(s).translate(tr).upper())
DIS=re.compile(r"düşür|elle\s|gözlükle|vererek|kulvar değişik|dokundurmadan",re.I)
def sinif(c):
    if not re.search("kamçı",c,re.I) or DIS.search(c): return None
    if re.search(r"fazla|gereksiz|usulsüz\s+kamçı",c,re.I): return "DAR"
    if re.search(r"kamçı\s+kullan[ıi]m",c,re.I): return "GENIS"
    return None
R=[x for r in KO.oku_tum() for x in KO.cikar(r) if x["tur"]=="kamci_ceza"]
ol=pd.DataFrame(R); ol["s"]=ol.cumle.map(sinif); ol=ol[ol.s.notna()].copy(); ol["hipodrom"]=ol.hipodrom.map({v:k for k,v in KM.ASCII.items()}).fillna(ol.hipodrom)
ol=ol.sort_values("s").drop_duplicates(["tarih","hipodrom","kosu","no"]); print("olay",ol.s.value_counts().to_dict(),flush=True)
d=hazirla(_oku("temiz"),_oku("program"),yukle_model()); d=d[d.temiz&d.kazandi.notna()&d.p_piyasa.notna()].copy(); d["tarih"]=d.tarih.astype(str)
print([c for c in d.columns if c in("sira","ganyan","at","no")],flush=True)
d=d.sort_values(["tarih","hipodrom","kosu","no"]); d["N"]=d.groupby(O.K).no.transform("size"); d["sira"]=pd.to_numeric(d.sira,errors="coerce")
d["yz"]=((d.N-d.sira)/(d.N-1)).clip(0,1); d["dil"]=pd.qcut(d.p_piyasa,20,labels=False,duplicates="drop"); d["r2"]=d.yz-d.groupby("dil").yz.transform("mean"); d["r1"]=d.kazandi-d.p_piyasa
g=pd.to_numeric(d.ganyan,errors="coerce") if "ganyan" in d else np.nan
d["ro"]=np.where(d.kazandi==1,g,0.0)
d=d.sort_values(["at","tarih","kosu"]); G=d.groupby("at")
for c in("r1","r2","ro","tarih","kazandi","p_piyasa"): d["s_"+c]=G[c].shift(-1)
d["gun"]=(pd.to_datetime(d.s_tarih)-pd.to_datetime(d.tarih)).dt.days
w=d[(d.tarih>="2025-01-01")&d.gun.between(1,90)&d.sira.notna()].copy(); w["b"]=pd.cut(w.sira,[0,1,2,3,6,99],labels=False)
w=w.merge(ol[["tarih","hipodrom","kosu","no","at","s"]].rename(columns={"at":"oat"}),on=["tarih","hipodrom","kosu","no"],how="left")
esl=w.s.isna()|[ad(a)[:6]==ad(b)[:6] for a,b in zip(w["at"],w.oat)]; print("ad uyuşmayan",int((~esl).sum()),flush=True); w.loc[~esl,"s"]=None
rng=np.random.default_rng(2670)
def fark(F,m,q):
    x=F[F[m].notna()]; K=w[w.s.isna()&w[m].notna()]; bt=K.groupby("b")[m].mean(); v=(x[m]-x.b.map(bt)).astype(float)
    a=v.groupby(x.tarih).agg(["sum","count"]).values; i=rng.integers(0,len(a),(10000,len(a))); bs=a[i,0].sum(1)/a[i,1].sum(1)
    return [round(float(z),4) for z in(v.mean(),*np.percentile(bs,[(100-q)/2,(100+q)/2]))]
out={}
for n,F in(("DAR",w[w.s=="DAR"]),("GENIS",w[w.s.notna()]),("DAR_21gun",w[(w.s=="DAR")&(w.gun<=21)]),("DAR_gec22+",w[(w.s=="DAR")&(w.gun>21)])):
    out[n]={"n":len(F),"kazanma":round(F.s_kazandi.mean(),4),"piyasa":round(F.s_p_piyasa.mean(),4),"getiri1TL":round(F.s_ro.mean(),3),"onceki_sira_ort":round(F.sira.mean(),2),"ANA1_%97.5":fark(F,"s_r1",97.5),"ANA2_%97.5":fark(F,"s_r2",97.5)}; print(n,json.dumps(out[n],ensure_ascii=False),flush=True)
print("kontrol n",int(w.s.isna().sum()),"getiri",round(w[w.s.isna()].s_ro.mean(),3))
json.dump(out,open(os.path.join(KOK,"data/analiz/t267.json"),"w"),indent=1,ensure_ascii=False)
