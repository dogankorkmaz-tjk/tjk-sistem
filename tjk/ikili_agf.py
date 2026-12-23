"""İkili değer kâğıt testi, AGF'li olasılıkla (ön kayıt: hipotez_defteri 23 Aralık 2026, T266). Kâğıt üstü; para yok, hiçbir kupon/kural değişmez.
Girdi yalnız yarış ÖNCESİ damgalı kayıt: data/muh 'havuz_acik' (son AÇIK ikili / sıralı ikili listesi), aynı andaki canlı ganyan, o ana kadarki son AGF, gün JSON'undaki z6b.
Gece işi koşu bitince günü bir kez yazar (data/ikili_agf/<gün>.json) ve bir daha değiştirmez. Kollar (y = AGF'li formül, e = eski Benter formülü):
  liste12: listedeki her İKİLİ kombinasyonu p×oran ≥ 1,2 → 1 TL (ANA) · liste10: aynı, eşik 1,0
  ik_kombine / si_kombine / si_virgul: Canlı sekmesindeki değer kuponu kurucusu (deger_golge._ikili)."""
import glob, json, os
import numpy as np, pandas as pd
from . import ortak as O, deger_golge as DG, agf_golge as AG

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERI, SITE = os.path.join(KOK, "data", "ikili_agf"), os.path.join(KOK, "docs", "data")
BAS, ILERI, HEDEF, SON_KARAR = "2026-11-07", "2026-12-24", 1000, "2027-04-01"
ADLAR = {"liste12": "İkili · listeden ≥1,2 (ANA)", "liste10": "İkili · listeden ≥1,0", "ik_kombine": "İkili · kombine", "si_kombine": "Sıralı ikili · kombine", "si_virgul": "Sıralı ikili · virgüllü"}


def _p(s):
    e = np.exp(s - s.max()); return e / e.sum()


def _odeme(od, tur):
    """{kombinasyon: 1 TL ödemesi}; ölü yarışta birden çok satır olabilir."""
    out = {}
    for x in od[od.tur == tur].itertuples():
        try:
            a, b = (int(v) for v in str(x.kombo).split("/"))
        except Exception:
            continue
        out[(a, b) if tur == DG.TUR["si"] else (min(a, b), max(a, b))] = float(x.tutar)
    return out


def gun_yaz(t, b):
    yol = os.path.join(VERI, t + ".json"); m = os.path.join(KOK, "data", "muh", t + ".json"); a = os.path.join(KOK, "data", "agf_zaman", t + ".csv.gz"); y = os.path.join(SITE, "gun", t + ".json")
    if os.path.exists(yol) or not all(map(os.path.exists, (m, a, y))):
        return False
    obj = json.load(open(y, encoding="utf-8")); mu = json.load(open(m, encoding="utf-8")); A = {k: g for k, g in pd.read_csv(a).groupby(["hipodrom", "kosu"])}
    try:
        od = pd.read_csv(os.path.join(KOK, "data", "odeme", t[:7] + ".csv.gz")); od = od[od.tarih == t]
    except Exception:
        return False
    if obj.get("w0_g1") is None or not obj.get("a_g1") or od.empty:
        return False
    a5 = obj["a_g1"]; L = []
    for h in obj["hipodromlar"]:
        for k in h["kosular"]:
            v = mu.get(f"{DG.HIPKEY.get(h['id'], h['id'].upper())}-{k['kosu']}") or {}; hv = v.get("havuz_acik") or {}; f = A.get((h["id"], k["kosu"])); o = od[(od.hipodrom == h["id"]) & (od.kosu == k["kosu"])]
            if f is None or o.empty or not hv.get("t") or hv.get("dk") is None or not (-15 <= hv["dk"] <= 15) or hv.get("durum") != "AÇIK":
                continue
            an = [x for x in v.get("anlik") or [] if x.get("durum") == "AÇIK" and x.get("g") and x["t"] <= hv["t"]]
            if not an:
                continue
            g = {int(n): float(q) for n, q in an[-1]["g"].items() if q and float(q) > 1}; at = {x["no"]: x for x in k["atlar"]}
            nos = [n for n in g if n in at and not at[n].get("kosmaz")]; f = f[f.saat.astype(str) <= hv["t"][:5]].sort_values("saat").groupby("no").agf.last()
            ag = np.array([f.get(n, np.nan) for n in nos], float); z = [at[n].get("z6b") for n in nos]
            if len(nos) < 5 or not np.isfinite(ag).all() or ag.sum() < 50 or any(x is None for x in z):
                continue
            l = np.log(O.duzelt(pd.DataFrame({"ganyan": [g[n] for n in nos]})).p_piyasa.values.astype(float)); ag = np.maximum(ag, .05); la = np.log(ag / ag.sum()); z = np.array(z, float)
            P = {"y": _p(np.c_[l, l * l, la, z] @ b), "e": _p(obj["w0_g1"] * l + (obj.get("lp2_g1") or 0) * l * l + z)}; OI, OS = _odeme(o, DG.TUR["ik"]), _odeme(o, DG.TUR["si"]); ix = {n: i for i, n in enumerate(nos)}; B = []
            for kol, p in P.items():
                w1, w2 = p ** a5[0], p ** a5[1]; sp = lambda i, j: w1[i] / w1.sum() * w2[j] / (w2.sum() - w2[i])
                if OI:
                    for ad, es in (("liste12", 1.2), ("liste10", 1.0)):
                        S = []
                        for x in hv.get("ik") or []:
                            i, j, G = ix.get(int(x[0])), ix.get(int(x[1])), float(str(x[2]).replace(",", "."))
                            if i is not None and j is not None and G > 1 and (sp(i, j) + sp(j, i)) * G >= es:
                                S.append((min(int(x[0]), int(x[1])), max(int(x[0]), int(x[1]))))
                        if S:
                            B.append({"kol": kol, "tur": ad, "n": len(S), "bedel": float(len(S)), "kazanc": round(sum(OI.get(c, 0.0) for c in S), 2), "kombo": [list(c) for c in S]})
                for sir, tab in ((False, OI), (True, OS)):
                    for q in (DG._ikili(nos, p, a5, hv.get("si" if sir else "ik"), sir) if tab else []):
                        S = DG._kombolar(q); B.append({"kol": kol, "tur": q["tur"], "n": q["n"], "bedel": float(q["n"] * q["misli"]), "kazanc": round(sum(tab.get(tuple(c), 0.0) for c in S) * q["misli"], 2), "kombo": q.get("atlar") or q.get("sets")})
            L.append({"h": h["id"], "k": k["kosu"], "t": hv["t"], "dk": hv["dk"], "bahis": B})
    if not L:
        return False
    os.makedirs(VERI, exist_ok=True)
    with open(yol, "w", encoding="utf-8") as fp:
        json.dump(L, fp, ensure_ascii=False, separators=(",", ":"))
    return True


def _roi(R, rng):
    if not R:
        return None
    g = pd.DataFrame(R, columns=["t", "b", "k"]).groupby("t")[["b", "k"]].sum().values; i = rng.integers(0, len(g), (4000, len(g))); z = g[i].sum(1); q = np.percentile(z[:, 1] / z[:, 0], [2.5, 97.5])
    return {"kosu": len(R), "bedel": round(float(g[:, 0].sum()), 2), "kazanc": round(float(g[:, 1].sum()), 2), "isabet": sum(1 for x in R if x[2] > 0), "geri_donus": round(float(g[:, 1].sum() / g[:, 0].sum()), 3), "alt": round(float(q[0]), 3), "ust": round(float(q[1]), 3)}


def guncelle(bugun=None):
    bugun = bugun or O.tr_simdi().date().isoformat(); b = np.array(json.load(open(AG.KATSAYI))["2026-07-01|kap+agf"][0]); n = 0
    for y in sorted(glob.glob(os.path.join(SITE, "gun", "*.json"))):
        t = os.path.basename(y)[:10]
        if BAS <= t < bugun:
            n += gun_yaz(t, b)
    R = {}
    for y in sorted(glob.glob(os.path.join(VERI, "20*.json"))):
        t = os.path.basename(y)[:10]
        for r in json.load(open(y, encoding="utf-8")):
            for q in r["bahis"]:
                R.setdefault(("ileri" if t >= ILERI else "geriye", q["tur"], q["kol"]), []).append((t, q["bedel"], q["kazanc"]))
    rng = np.random.default_rng(266); out = {"guncelleme": O.tr_simdi().strftime("%Y-%m-%d %H:%M"), "ileri_bas": ILERI, "hedef": HEDEF, "son_karar": SON_KARAR}
    for d in ("ileri", "geriye"):
        out[d] = [{"tur": tur, "ad": ad, "yeni": _roi(R.get((d, tur, "y")), rng), "eski": _roi(R.get((d, tur, "e")), rng)} for tur, ad in ADLAR.items()]
    a = out["ileri"][0]["yeni"]; nb = a["bedel"] if a else 0
    out["durum"] = "birikiyor" if nb < HEDEF and bugun < SON_KARAR else ("kârlı aday" if a and a["alt"] > 1 else "kanıtlanmadı")
    with open(os.path.join(SITE, "ikili_agf.json"), "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, separators=(",", ":"))
    return n, out


if __name__ == "__main__":
    n, o = guncelle(); print("yazılan gün", n)
    for d in ("ileri", "geriye"):
        for r in o[d]: print(d, r["ad"], "| yeni", r["yeni"], "| eski", r["eski"])
