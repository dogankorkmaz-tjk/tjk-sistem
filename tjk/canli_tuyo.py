"""Canlı Jason tüyosu ileri kaydı (T269, 25 Aralık 2026). Kâğıt üstü; ekrana ve kuponlara dokunmaz.
Koşuya ≥2 dk kala son AÇIK canlı ganyanla aynı tüyo eşiği (pj ≥ 0,06, pj/piyasa ≥ 1,30) yeniden hesaplanır; girdiler yarıştan önce kaydedilmiştir (data/muh, gün JSON'u).
Karar (ön kayıt): 2026-12-25'ten itibaren canlı ganyanı ≥10 olan 100 canlı tüyo birikince BİR KEZ: kazanma − kapanış piyasası, gün kümeli %95 GA alt > 0 → 'ileri doğrulandı'."""
import os, json, glob, math, collections
import numpy as np, pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ILERI, HEDEF = "2026-12-25", 100


def satirlar(bas=ILERI):
    rows=[]; say=collections.Counter()
    for y in sorted(glob.glob(os.path.join(KOK,"data/muh/*.json"))):
        t=os.path.basename(y)[:-5]; gy=os.path.join(KOK,"docs/data/gun",t+".json"); ty=os.path.join(KOK,"data/tuyo",t+".json")
        if t<bas or not os.path.exists(gy) or not os.path.exists(ty): say["gun_yok"]+=1; continue
        M=json.load(open(y)); G=json.load(open(gy)); T=json.load(open(ty)); w0=G.get("w0_aday"); l2=G.get("lp2_aday") or 0.0
        if w0 is None: say["w0_yok"]+=1; continue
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
    return pd.DataFrame(rows)


def _oz(x):
    if not len(x):
        return {"n": 0}
    o = {"n": int(len(x)), "kazanan": int(x.w.sum()), "piyasa": round(float(x.p.mean()), 4), "fark": round(float((x.w - x.p).mean()), 4), "donus": round(float((x.w * x.g).mean()), 3)}
    v = x.assign(f=x.w - x.p, b=1).groupby("t")[["f", "b"]].sum().values
    if len(v) >= 10:
        i = np.random.default_rng(2690).integers(0, len(v), (10000, len(v))); b = v[i].sum(1); o["ga95"] = [round(float(z), 4) for z in np.percentile(b[:, 0] / b[:, 1], [2.5, 97.5])]
    return o


def yaz():
    y = os.path.join(KOK, "docs", "data", "canli_tuyo.json"); esk = json.load(open(y, encoding="utf-8")) if os.path.exists(y) else {}
    d = satirlar()
    if not len(d):
        o = {k: {"n": 0} for k in ("surpriz", "yeni", "korunan", "dusen")}
    else:
        o = {"surpriz": _oz(d[d.canli & (d.gc >= 10)]), "yeni": _oz(d[d.canli & ~d.sabah]), "korunan": _oz(d[d.canli & d.sabah]), "dusen": _oz(d[~d.canli & d.sabah])}
    kr = esk.get("karar")
    if not kr and o["surpriz"]["n"] >= HEDEF and o["surpriz"].get("ga95"):
        kr = {"n": o["surpriz"]["n"], "ga95": o["surpriz"]["ga95"], "sonuc": "ileri doğrulandı" if o["surpriz"]["ga95"][0] > 0 else "doğrulanmadı"}
    json.dump({"bas": ILERI, "hedef": HEDEF, **o, "karar": kr}, open(y, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return o


if __name__ == "__main__":
    print(yaz())
