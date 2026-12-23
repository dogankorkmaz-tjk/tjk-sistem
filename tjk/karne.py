"""Karne onarımı (23 Aralık 2026 denetimi): docs/data/gun sonuç kayıtlarında bazı koşularda yalnız ilk 5 at vardı (vhs.tjk.org yedeği),
piyasa ve model olasılıkları eksik alanla normalize ediliyordu. onar(): resmî tam sonuç (data/temiz) gelince kaydı TAM alanla yeniden yazar.
Yarıştan önce dondurulmuş puanlar (z, z2, z4, z6b...) ve ağırlıklar DEĞİŞMEZ; yalnız kapanış piyasası ve alan düzeltilir. Gece işinde skor'dan önce çalışır."""
import glob, json, os
import numpy as np, pandas as pd
from . import ortak as O
from .ozellik import model_olasilik

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUN = os.path.join(KOK, "docs", "data", "gun")
JK_BAS = "2026-12-24"          # bundan önce Jason-K puanı (z3) hatalıydı: pm3 yazılmaz


def _puan(atlar, nolar, alan):
    v = [atlar.get(n, {}).get(alan) for n in nolar]
    return None if any(x is None for x in v) else np.array(v, float)


def _kayit(obj, k, g):
    """Tam alan (g: temiz satırları) ile sonuç sözlüğü."""
    at = {a["no"]: a for a in k["atlar"]}; nolar = [int(n) for n in g.no]; pp = g.p_piyasa.values.astype(float)
    kol = {}
    z = np.array([at.get(n, {}).get("z") or 0.0 for n in nolar], float); kol["pm"] = model_olasilik(pp, z, obj.get("w0", 1.0))
    z2 = _puan(at, nolar, "z2")
    if obj.get("w0_aday") is not None and z2 is not None:
        kol["pm2"] = model_olasilik(pp, z2, obj["w0_aday"], obj.get("lp2_aday", 0.0))
    z3 = _puan(at, nolar, "z3")
    if obj.get("w0_jk") is not None and z3 is not None and obj["tarih"] >= JK_BAS:
        kol["pm3"] = model_olasilik(pp, z3, obj["w0_jk"], obj.get("lp2_jk", 0.0))
    z4 = _puan(at, nolar, "z4")
    if obj.get("w0_s") is not None and z4 is not None:
        kol["pm4"] = model_olasilik(pp, z4, obj["w0_s"], obj.get("lp2_s", 0.0))
    zb = _puan(at, nolar, "z6b")
    if obj.get("w0_g1") is not None and zb is not None:
        kol["pm5"] = model_olasilik(pp, zb, obj["w0_g1"], obj.get("lp2_g1", 0.0))
    return {str(n): {"sira": int(s) if pd.notna(s) and s > 0 else None, "g": float(o), "pp": round(float(p), 5), **{c: round(float(v[i]), 5) for c, v in kol.items()}}
            for i, (n, s, o, p) in enumerate(zip(nolar, g.sira, g.ganyan, pp))}


def onar(bas="2026-10-08"):
    """Tarihi >= bas olan gün dosyalarında resmî tam sonuçtan farklı kayıtları düzeltir. Döner: (düzeltilen koşu, atlanan koşu)."""
    T = pd.concat([pd.read_csv(p, low_memory=False) for p in sorted(glob.glob(os.path.join(KOK, "data", "temiz", "*.csv.gz"))) if os.path.basename(p)[:7] >= bas[:7]], ignore_index=True)
    T["tarih"] = T.tarih.astype(str); T = T.drop_duplicates(O.K + ["no"]); G = {k: g for k, g in T.groupby(O.K)}
    n = atla = 0
    for y in sorted(glob.glob(os.path.join(GUN, "*.json"))):
        t = os.path.basename(y)[:10]
        if t < bas:
            continue
        obj = json.load(open(y, encoding="utf-8")); deg = False
        for h in obj["hipodromlar"]:
            for k in h["kosular"]:
                s = k.get("sonuc"); g = G.get((t, h["id"], k["kosu"]))
                if not s or g is None:
                    continue
                ad = {a["no"]: str(a.get("at") or "").strip() for a in k["atlar"]}
                ayni = np.mean([ad.get(int(r.no)) == str(r.at).strip() for r in g[["no", "at"]].rename(columns={"at": "at"}).itertuples()])
                if ayni < 0.8:                       # koşu numarası kaymış olabilir: dokunma
                    atla += 1; continue
                tam = {str(int(x)): float(o) for x, o in zip(g.no, g.ganyan)}
                kfark = t < JK_BAS and any("pm3" in v for v in s.values())
                if set(tam) == set(s) and all(abs(tam[a] - (s[a].get("g") or 0)) < 0.051 for a in tam) and not kfark:
                    continue
                k["sonuc"] = _kayit(obj, k, g); deg = True; n += 1
        if deg:
            tmp = y + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, y)
    print("karne onarımı: düzeltilen koşu", n, "| at adları uyuşmadığı için atlanan", atla)
    return n, atla


def kagit_kapat(bugun=None):
    """Açık kalmış kâğıt kayıtları resmî tam sonuçla kapatır (tüyo, tüyo son durum, sabit ihtimalli tek at türleri). 23 Aralık 2026:
    sonuç kaydında yalnız ilk 5 at olduğunda 6. ve sonrası biten seçimler hiç sayılmıyordu → geri dönüş şişiyordu. Seçim kuralı ve dondurulmuş değerler DEĞİŞMEZ."""
    from . import sabit_golge as SG, tuyo as TY
    bugun = bugun or O.tr_simdi().date().isoformat(); S = {}
    for p in sorted(glob.glob(os.path.join(KOK, "data", "sonuclar", "*.csv.gz"))):
        if os.path.basename(p)[:7] >= "2026-10":
            for r in pd.read_csv(p, low_memory=False).itertuples():
                S.setdefault((str(r.tarih), r.hipodrom, int(r.kosu)), {})[int(r.no)] = r
    say = {}
    for kl in ("tuyo", "tuyo_son", "sabit_golge"):
        for y in sorted(glob.glob(os.path.join(KOK, "data", kl, "20*.json"))):
            t = os.path.basename(y)[:10]
            if t >= bugun:
                continue
            kay = json.load(open(y, encoding="utf-8")); deg = 0
            for key, c in kay.items():
                if key.startswith("_") or "no2" in c or c.get("iptal"):
                    continue
                p4 = kl == "sabit_golge" and SG._taban(c.get("tur", "G")) == "P4"
                if "sira" in c and not p4:
                    continue
                R = S.get((t, c["hipodrom"], c["kosu"])); r = (R or {}).get(int(c["no"]))
                if r is None or str(r.at).strip() != str(c["at"]).strip() or not any(x.sira == 1 for x in R.values()):
                    continue
                if str(r.kosmadi) == "True" or not (r.ganyan == r.ganyan and r.ganyan > 0):
                    c["iptal"] = True; deg += 1; continue            # koşmadı: iade
                ns = int(r.sira) if r.sira == r.sira and r.sira > 0 else 99; eski = (c.get("sira"), c.get("k"))
                c["sira"] = ns; c["g"] = float(r.ganyan)
                if kl == "sabit_golge":
                    c["k"] = SG._kazandi(c, {str(n): {"sira": int(x.sira)} for n, x in R.items() if x.sira == x.sira and x.sira > 0})
                deg += eski != (c["sira"], c.get("k"))
            if deg:
                say[kl] = say.get(kl, 0) + deg
                with open(y, "w", encoding="utf-8") as f:
                    json.dump(kay, f, ensure_ascii=False, separators=(",", ":"))
    TY.ozet_yaz(bugun); SG.ozet_yaz(bugun)
    print("kâğıt kayıt kapatma:", say or "eksik yok")
    return say


if __name__ == "__main__":
    onar(); kagit_kapat()
