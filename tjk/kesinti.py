"""Ganyan havuzunun kesintisi (23 Aralık 2026 denetimi): ekürsüz/tekrarsız koşuda kesinti = 1 − 1/Σ(1/ganyan). Basamak basamak değişiyor (%25,5–%40).
Geçmiş: data/temiz kapanış ganyanları. Bugün: data/muh canlı ganyanları (64 günde kapanışla farkı ort. −0,04 puan). Çıktı docs/data/kesinti.json; site Bugün sekmesinde gösterir."""
import glob, json, os
import numpy as np, pandas as pd
from . import ortak as O

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIKTI = os.path.join(KOK, "docs", "data", "kesinti.json")
HIP = {"ADANA", "ANKARA", "ANTALYA", "BURSA", "DBAKIR", "ELAZIG", "ISTANBUL", "IZMIR", "KOCAELI", "SANLIURFA"}
ESIK, MINK = 0.02, 3            # 2 puandan büyük fark = yeni basamak; gün için en az 3 koşu


def _gunluk(ay=30):
    """{tarih: (kesinti medyanı, koşu)} kapanış ganyanlarından."""
    T = pd.concat([pd.read_csv(p, usecols=["tarih", "hipodrom", "kosu", "ganyan"]) for p in sorted(glob.glob(os.path.join(KOK, "data", "temiz", "*.csv.gz")))[-ay:]], ignore_index=True)
    T = T[T.ganyan > 1]; T["d"] = T.duplicated(O.K + ["ganyan"], keep=False); T["i"] = 1 / T.ganyan
    g = T.groupby(O.K).agg(s=("i", "sum"), d=("d", "any"), n=("i", "size")).reset_index(); g = g[~g.d & (g.n >= 4) & g.s.between(1.1, 2.2)]
    g["k"] = 1 - 1 / g.s; q = g.groupby("tarih").k.agg(["median", "size"])
    return {str(t): (float(r["median"]), int(r["size"])) for t, r in q.iterrows() if r["size"] >= MINK}


def _canli(tarih):
    """Bugünün canlı ganyanlarından (koşu başına son AÇIK görüntü)."""
    y = os.path.join(KOK, "data", "muh", tarih + ".json"); v = []
    if not os.path.exists(y):
        return None
    for a, m in json.load(open(y, encoding="utf-8")).items():
        if a.rsplit("-", 1)[0] not in HIP:
            continue
        an = [x for x in m.get("anlik") or [] if x.get("durum") in ("AÇIK", None) and x.get("g")]
        if an:
            g = [float(q) for q in an[-1]["g"].values() if q and float(q) > 1]
            if len(g) >= 5 and len(set(g)) == len(g) and len(g) >= len(m.get("atlar") or {}) - 3:
                v.append(1 - 1 / sum(1 / q for q in g))
    v = [x for x in v if 0.1 < x < 0.55]
    return (float(np.median(v)), len(v)) if len(v) >= MINK else None


def basamaklar(G):
    """Ardışık 2 gün yeni düzeyde kalınca basamak sayılır; son gün tek başına da 'bugün' olarak bildirilir."""
    t = sorted(G); out = []
    for i, d in enumerate(t):
        k = G[d][0]
        if not out:
            out.append({"bas": d, "v": [k]}); continue
        o = float(np.median(out[-1]["v"][-15:]))
        if abs(k - o) > ESIK and (i + 1 == len(t) or abs(G[t[i + 1]][0] - k) <= ESIK):
            out.append({"bas": d, "v": [k]})
        elif abs(k - o) <= ESIK:
            out[-1]["v"].append(k)
    return [{"bas": b["bas"], "kesinti": round(float(np.median(b["v"])), 3), "gun": len(b["v"])} for b in out]


def guncelle(tarih):
    G = _gunluk(); c = _canli(tarih)
    if c and tarih not in G:
        G[tarih] = c
    B = basamaklar(G)
    if not B:
        return None
    son, onc = B[-1], B[-2] if len(B) > 1 else None; t = sorted(G)[-1]
    out = {"guncelleme": O.tr_simdi().strftime("%Y-%m-%d %H:%M"), "son_gun": t, "kaynak": "canli" if (c and t == tarih) else "kapanis", "kosu": G[t][1], "kesinti": son["kesinti"], "bas": son["bas"],
           "onceki": onc and onc["kesinti"], "basamaklar": B[-8:], "yeni": bool(onc) and (pd.Timestamp(tarih) - pd.Timestamp(son["bas"])).days <= 2}
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":
    print(json.dumps(guncelle(O.tr_simdi().date().isoformat()), ensure_ascii=False, indent=1))
