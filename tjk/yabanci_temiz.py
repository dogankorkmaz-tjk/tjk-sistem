"""Yurtdışı arşivden (data/yabanci_at) düz tablo: data/yabanci_temiz/yarislar.csv.gz.
Yalnız SIZINTI GÜVENLİ alanlar (hipotez defteri T219 düzeltmesi): sonuç satırından sıra/ganyan/kilo/handikap/start/jokey/baba, koşu bilgisi."""
import re, os, glob, gzip, json
import pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KA = os.path.join(KOK, "data", "yabanci_at")
CIK = os.path.join(KOK, "data", "yabanci_temiz", "yarislar.csv.gz")


def _s(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def yap():
    R = []
    for f in sorted(glob.glob(os.path.join(KA, "*.json.gz"))):
        o = json.load(gzip.open(f, "rt")); t = o["tarih"]
        ulke = {l["hid"]: ((l.get("hippodrome") or {}).get("place") or "") for l in o.get("liste") or []}
        for hid, kos in (o.get("sonuc") or {}).items():
            if not kos or not all(any((a.get("order") or 0) > 0 for a in (k.get("horses") or [])) or k.get("canceledRace") for k in kos):
                continue
            for k in kos:
                if k.get("canceledRace"):
                    continue
                for a in k.get("horses") or []:
                    j = a.get("jockey") or {}
                    _m = re.match(r'(\d+)y', str(a.get('age') or ''))   # T226 ek alanlar: antrenör, yaş, çırak bayrağı (program verisinde de var)
                    kosmadi = (not a.get("status", True))
                    R.append(dict(tarih=t, hid=hid, yer=ulke.get(hid, ""), kosu=int(k["number"]), no=int(a["number"]), at=(a.get("name") or "").strip(),
                                  sira=int(a.get("order") or 0), ganyan=_s(a.get("ganyan")) if a.get("ganyan") and not kosmadi else float("nan"),
                                  kilo=_s(a.get("weight")), hnd=_s(a.get("handicap")), start=_s(a.get("start")), jokey=(j.get("name") or "").strip(),
                                  baba=((a.get("parents") or {}).get("father") or {}).get("name", ""), kosmadi=kosmadi,
                                  mesafe=_s(k.get("distance")), pist=k.get("raceCourseType") or "", grup=k.get("groupNameAbbreviation") or "",
                                  cins=k.get("typeDescription") or "", saat=k.get("hour") or "",
                                  antr=((a.get("coach") or {}).get("name") or "").strip(), yas=int(_m.group(1)) if _m else float("nan"), cir=int(bool(j.get("apprentice") or a.get("apprenticeFLG")))))
    D = pd.DataFrame(R)
    os.makedirs(os.path.dirname(CIK), exist_ok=True)
    D.to_csv(CIK, index=False)
    return D


if __name__ == "__main__":
    D = yap()
    K = D.groupby(["tarih", "hid", "kosu"])
    print("satır", len(D), "gün", D.tarih.nunique(), "koşu", K.ngroups, "at", D["at"].nunique())
    print("ganyanlı oran", round(D.ganyan.notna().mean(), 3), "| kazananı olan koşu", int(K.sira.apply(lambda s: (s == 1).any()).sum()))
    print(D.groupby(D.tarih.str[:4]).apply(lambda g: g.groupby(["tarih", "hid", "kosu"]).ngroups).to_string())
    print(D.yer.str.split().str[-1].value_counts().head(12).to_string())
