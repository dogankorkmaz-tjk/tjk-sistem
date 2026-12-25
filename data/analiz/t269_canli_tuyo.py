"""T269: canlı oranla Jason tüyosu. Ön kayıt: hipotez_defteri T269."""
import os, json, glob, math, collections
import numpy as np, pandas as pd
KOK=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rows=[]; say=collections.Counter(); gor=[]
for y in sorted(glob.glob(os.path.join(KOK,"data/muh/*.json"))):
    t=os.path.basename(y)[:-5]; gy=os.path.join(KOK,"docs/data/gun",t+".json"); ty=os.path.join(KOK,"data/tuyo",t+".json")
    if t>="2026-12-25" or not os.path.exists(gy) or not os.path.exists(ty): say["gun_yok"]+=1; continue
    M=json.load(open(y)); G=json.load(open(gy)); T=json.load(open(ty)); w0=G.get("w0_aday"); l2=G.get("lp2_aday") or 0.0
    if w0 is None: say["w0_yok"]+=1; continue
    gor+=[c["gor"] for c in T.values() if "gor" in c]
    for h in G["hipodromlar"]:
        for k in h["kosular"]:
            m=M.get(f"{h['id'].upper()}-{k['kosu']}"); s=k.get("sonuc") or {}
            if not m or not s: say["canli/sonuc_yok"]+=1; continue
            A=[a for a in m["anlik"] if a.get("durum")=="AÇIK" and a.get("dk") is not None and a["dk"]>=2]
            if not A: say["anlik_yok"]+=1; continue
            g={int(n):float(v) for n,v in A[-1]["g"].items() if v}
            at=[a for a in k["atlar"] if not a.get("kosmaz") and a["no"] in g]
            if len(at)<4 or any(a.get("z2") is None for a in at): say["z2_yok"]+=1; continue
            Z=sum(1/g[a["no"]] for a in at); pp={a["no"]:1/g[a["no"]]/Z for a in at}
            sk={a["no"]:w0*math.log(pp[a["no"]])+l2*math.log(pp[a["no"]])**2+a["z2"] for a in at}; mx=max(sk.values()); e={n:math.exp(v-mx) for n,v in sk.items()}; E=sum(e.values())
            sg={int(n):v for n,v in s.items() if str(n).isdigit() and v.get("g")}; KZ=sum(1/v["g"] for v in sg.values())
            if len(sg)<len(at)*.8 or not any(v.get("sira")==1 for v in s.values() if isinstance(v,dict)): say["sonuc_eksik"]+=1; continue
            say["kosu"]+=1
            for a in at:
                n=a["no"]
                if n not in sg: continue
                pj=e[n]/E; w=sg[n].get("sira")==1
                rows.append(dict(t=t,sabah=f"{h['id']}|{k['kosu']}|{n}" in T,canli=pj>=.06 and pj/pp[n]>=1.30,gc=g[n],g=sg[n]["g"],p=1/sg[n]["g"]/KZ,w=int(w),dk=A[-1]["dk"],ilk3=(sg[n].get("sira") or 99)<=3))
d=pd.DataFrame(rows); print(dict(say),"gün",d.t.nunique(),d.t.min(),d.t.max(),"ort dk",round(d.dk.mean(),1))
print("tüyo ilk görülme saati payı: <10:",round(np.mean([x<"10:00" for x in gor]),2)," 10-13:",round(np.mean(["10:00"<=x<"13:00" for x in gor]),2)," 13+:",round(np.mean([x>="13:00" for x in gor]),2),"n",len(gor))
rng=np.random.default_rng(2690)
def oz(ad,x,q=95):
    if len(x)<5: print(ad,"n",len(x)); return
    v=x.assign(f=x.w-x.p,r=x.w*x.g).groupby("t").agg(f=("f","sum"),r=("r","sum"),n=("w","size")).values; i=rng.integers(0,len(v),(10000,len(v))); b=v[i].sum(1); c=lambda j:np.percentile(b[:,j]/b[:,2],[(100-q)/2,(100+q)/2]).round(3).tolist()
    print(f"{ad}: n {len(x)} kazanan {x.w.sum()} (%{100*x.w.mean():.1f}, piyasa %{100*x.p.mean():.1f}) fark {x.w.mean()-x.p.mean():+.3f} {c(0)} | 1TL {(x.w*x.g).mean():.2f} {c(1)} | ilk3 %{100*x.ilk3.mean():.0f} | en büyük ödeme {(x.w*x.g).max()} (GA %{q})")
oz("YENİ [birincil]",d[d.canli&~d.sabah],97.5); oz("SÜRPRİZ canlı g>=10 [birincil]",d[d.canli&(d.gc>=10)],97.5)
oz("SABAH",d[d.sabah]); oz("KORUNAN",d[d.sabah&d.canli]); oz("DÜŞEN",d[d.sabah&~d.canli]); oz("CANLI tümü",d[d.canli]); oz("SÜRPRİZ yalnız yeni",d[d.canli&~d.sabah&(d.gc>=10)]); oz("Bütün atlar g>=10",d[d.gc>=10]); oz("Bütün atlar",d)
