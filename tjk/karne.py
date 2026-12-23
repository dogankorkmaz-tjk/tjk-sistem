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


if __name__ == "__main__":
    onar()
