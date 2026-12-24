"""Video şeridi EK kapsam (24 Aralık 2026): Antalya (kod 10; hiç istenmemişti), Şanlıurfa (tam şerit Kasım 2026'da geldi) ve ana klasörde eksik kalan koşular.
Çıktı AYRI klasör: data/video_seyir_ek/ — Benter-K'nın 2026-11→2027-01 ileri sınavı data/video_seyir okur, o yüzden ana klasöre YAZILMAZ (sınav bitince birleştirilir).
Kullanım: python3 -m tjk.video_ek 2025-01 [2025-02 ...]   |   python3 -m tjk.video_ek son 10   (son 10 gün; kaçan koşu yeniden denenir)"""
import os, sys, csv, glob, json, time, tempfile, datetime as dt
from multiprocessing import Pool
import pandas as pd
from . import gelen, video_seyir, video_gunluk as G

KOK = gelen.KOK
EK = os.path.join(KOK, "data", "video_seyir_ek")
KOD = {**{v: k for k, v in gelen.KOD.items()}, "antalya": "10"}
BAS = {"antalya": "2024-10-01", "sanliurfa": "2026-11-01"}     # Elazığ / Diyarbakır: yayında yalnız ilk 3 → alınmaz
ANA = ("adana", "izmir", "istanbul", "bursa", "ankara", "kocaeli")
MIN_KARE = 30


def eksikler(aylar, bas=None):
    P = [f for f in (os.path.join(KOK, "data", "temiz", a + ".csv.gz") for a in aylar) if os.path.exists(f)]
    if not P:
        return []
    d = pd.concat([pd.read_csv(f, usecols=["tarih", "hipodrom", "kosu"]) for f in P]).drop_duplicates()
    d["hip"] = d.hipodrom.map(gelen._ascii); out = []
    for t, h, k in d[["tarih", "hip", "kosu"]].drop_duplicates().sort_values(["tarih", "hip", "kosu"]).values:
        if (bas and t < bas) or t < BAS.get(h, "2024-10-01" if h in ANA else "9999"):
            continue
        ad = f"{t}_{h}_{int(k)}.json"
        if not os.path.exists(os.path.join(KOK, "data", "video_seyir", ad)) and not os.path.exists(os.path.join(EK, ad)):
            out.append((t, h, int(k)))
    return out


def isle(a):
    t, h, k = a; t0 = time.time(); ad = f"{t}_{h}_{k}"; bos = [""] * 5
    atlar = gelen._atlar(t, h, k)
    if not atlar:
        return [t, h, k, "at_yok", *bos]
    with tempfile.TemporaryDirectory() as g:
        yol = os.path.join(g, "v.mp4"); url = G.CDN.format(y=t[:4], a=str(int(t[5:7])), g=t[2:4] + t[5:7] + t[8:10], h=KOD[h], k=k)
        try:
            var = G._indir(url, yol) or G._indir(url, yol)
        except Exception:
            var = False
        if not var:
            return [t, h, k, "video_yok", *bos]
        try:
            c = video_seyir.isle(yol, atlar, os.path.join("..", "video_seyir_ek", ad))
        except Exception as e:
            return [t, h, k, "hata:" + str(e)[:60].replace(",", ";"), *bos]
    f = os.path.join(EK, ad + ".json")
    if c["gecerli_kare"] < MIN_KARE:                 # şerit yok ya da okunamadı: kayıt tutulmaz
        os.remove(f); return [t, h, k, "seritsiz", c["kare"], c["gecerli_kare"], "", "", round(time.time() - t0)]
    c["bolum"] = {m: s for m, s in c["bolum"].items() if int(m) <= 3000}
    json.dump(c, open(f, "w", encoding="utf-8"), ensure_ascii=False)
    t1, t3 = G._dogrula(c, t, h, k)
    return [t, h, k, "tamam", c["kare"], c["gecerli_kare"], t1, t3, round(time.time() - t0)]


if __name__ == "__main__":
    os.makedirs(EK, exist_ok=True); a = sys.argv[1:]
    if a[0] == "son":
        b = (dt.date.today() - dt.timedelta(days=int(a[1]))).isoformat(); L = eksikler(sorted({b[:7], dt.date.today().isoformat()[:7]}), b); ad = "gunluk"
    else:
        L = eksikler(a); ad = a[0]
    print("eksik koşu:", len(L), flush=True); say = {}
    r = os.path.join(EK, f"_rapor_{ad}.csv"); yeni = not os.path.exists(r)
    with open(r, "a", newline="") as f, Pool(max(1, os.cpu_count() or 1)) as p:
        w = csv.writer(f)
        if yeni:
            w.writerow(["tarih", "hip", "kosu", "durum", "kare", "gecerli_kare", "son_top1", "son_top3kume", "sn"])
        for x in p.imap_unordered(isle, L):
            w.writerow(x); f.flush(); say[x[3]] = say.get(x[3], 0) + 1
    print(say)
