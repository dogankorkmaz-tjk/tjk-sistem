"""Altılı kupon kurucu: değer = model olasılığı / havuz payı (AGF veya kapanış ganyanı).
Beklenen getiri oranı = (1-kesinti) * Π_ayak Σ_{h∈S} r_h / Π|S|,  r_h = pm_h / pa_h."""
import math, json, glob, os
from . import ortak as _O
import pandas as pd

KESINTI = 0.31


def kur(ayaklar, butce, mod="deger"):
    """ayaklar: [{no: (pm, pa)}]. butce: en çok kombinasyon. mod: 'deger' (r'ye göre) | 'favori' (pm'ye göre).
    Döner: seçilen no listeleri."""
    sec = []
    for a in ayaklar:
        en = max(a, key=lambda h: a[h][0])
        sec.append([en])
    def skor(h, a):
        pm, pa = a[h]
        return pm if mod == "favori" else pm / max(pa, 1e-6)
    while True:
        n = math.prod(len(s) for s in sec)
        en_iyi, en_k = None, 0
        for i, a in enumerate(ayaklar):
            adaylar = [h for h in a if h not in sec[i]]
            if not adaylar or n // len(sec[i]) * (len(sec[i]) + 1) > butce:
                continue
            h = max(adaylar, key=lambda x: skor(x, a))
            R = sum(skor(x, a) for x in sec[i]); r = skor(h, a)
            kazanc = math.log((R + r) / R) / math.log((len(sec[i]) + 1) / len(sec[i]))
            if kazanc > en_k:
                en_iyi, en_k = (i, h), kazanc
        if not en_iyi:
            return sec
        sec[en_iyi[0]].append(en_iyi[1])


def ozet(ayaklar, sec):
    n = math.prod(len(s) for s in sec)
    tut = math.prod(sum(a[h][0] for h in s) for a, s in zip(ayaklar, sec))
    tut_p = math.prod(sum(a[h][1] for h in s) for a, s in zip(ayaklar, sec))
    roi = (1 - KESINTI) * math.prod(sum(a[h][0] / max(a[h][1], 1e-6) for h in s) for a, s in zip(ayaklar, sec)) / n
    return {"kombinasyon": n, "tutma_model": tut, "tutma_piyasa": tut_p, "beklenen_getiri_orani": roi}


TURLER = {"3'LÜ GANYAN": 3, "4'LÜ GANYAN": 4, "5'Lİ GANYAN": 5, "6'LI GANYAN": 6, "7'Lİ GANYAN": 7}


def gecmis_ayaklar(tur="6'LI GANYAN"):
    """{(tarih,hip,son_kosu): (ayaklar, kazananlar)} — docs/data/gun/*.json sonuçlarından."""
    o = pd.read_csv("data/odeme/2026-10.csv.gz")
    a = o[o.tur == tur]; L = TURLER[tur]
    gun = {}
    for y in glob.glob("docs/data/gun/*.json"):
        d = json.load(open(y)); gun[d["tarih"]] = d
    out = []
    for _, r in a.iterrows():
        d = gun.get(r.tarih)
        if not d:
            continue
        h = next((x for x in d["hipodromlar"] if x["id"] == r.hipodrom), None)
        if not h:
            continue
        k = {x["kosu"]: x for x in h["kosular"]}
        ay, kaz, ok = [], [], True
        for i in range(L):
            x = k.get(r.kosu - L + 1 + i)
            if not x or not x.get("sonuc"):
                ok = False; break
            s = x["sonuc"]
            ay.append({int(no): (v["pm"], v["pp"]) for no, v in s.items()})
            kaz.append([int(no) for no, v in s.items() if v["sira"] == 1])
        if ok:
            out.append((r.tarih, r.hipodrom, r.kosu, ay, kaz, float(r.tutar)))
    return out


# ------------------------------------------------------------------ kağıt üstü (paper trading) kayıt
VERI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
SITE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "data")
ESIK_ONERI = 1.20      # modele göre beklenen getiri bu orana ulaşmayan kupon "önerilmez" (kayıtta kalır)
BIRIM_1TL = ("sanliurfa", "elazig", "diyarbakir")      # bu hipodromlarda 6'lı ganyan 1 TL, diğerlerinde 1,25 TL


def birim(hip):
    return 1.0 if hip in BIRIM_1TL else 1.25


STRATEJILER = [("favori", 48), ("deger", 48), ("favori", 192), ("deger", 192)]


def _ek_birles(sozlukler, ad, at, rep_i=0):
    """1 Aralık 2026 (Doğan onayı): ekür grubu (atlarda 'ek' aynı sayı) altılı/7'lide TEK giriş sayılır (biri kazanırsa grubun hepsi kazanır;
    ödeme satırlarında kazanan ayak '1,3,9' gibi). Grup tek birim: tuple'ın her bileşeni üyelerin toplamı, temsilci = sozlukler[rep_i]'de en yüksek olan,
    ad = 'A + B (ekür 2/5)'. sozlukler: [{no: tuple}] (birden fazla olabilir, aynı anahtarlarla); ad: {no: isim}."""
    g = {}
    for a in at:
        if a.get("ek") and a["no"] in sozlukler[0]:
            g.setdefault(a["ek"], []).append(a["no"])
    for uy in g.values():
        if len(uy) < 2:
            continue
        rep = max(uy, key=lambda n: sozlukler[rep_i][n][0])
        nolar = "/".join(str(n) for n in sorted(uy))
        isim = " + ".join(str(ad[n]) for n in sorted(uy, key=lambda n: -sozlukler[rep_i][n][0])) + f" (ekür {nolar})"
        for d in sozlukler:
            d[rep] = tuple(sum(d[n][i] for n in uy) for i in range(len(d[rep])))
            for n in uy:
                if n != rep:
                    del d[n]
        for n in uy:
            if n != rep:
                ad.pop(n, None)
        ad[rep] = isim


def _ayaklar_obj(h, son, w0, jason=None):
    """Bir hipodromun altılısı (son koşu = son) için [{no: (pm, pa)}] ve at adları; AGF eksikse None."""
    k = {x["kosu"]: x for x in h["kosular"]}
    ay, ad = [], []
    for kn in range(son - 5, son + 1):
        x = k.get(kn)
        at = [a for a in (x or {}).get("atlar", []) if a.get("agf") and not a.get("kosmaz")]
        if not at:
            return None
        tot = sum(a["agf"] for a in at)
        pp = {a["no"]: a["agf"] / tot for a in at}
        if jason is not None:       # jason = (w0_aday, lp2_aday); tüm atlarda z2 yoksa None döner
            if any(a.get("z2") is None for a in at):
                return None
            ham = {a["no"]: math.exp(jason[0] * math.log(max(pp[a["no"]], 1e-6)) + jason[1] * math.log(max(pp[a["no"]], 1e-6)) ** 2 + a["z2"]) for a in at}
        else:
            ham = {a["no"]: math.exp(w0 * math.log(max(pp[a["no"]], 1e-6)) + (a.get("z") or 0.0)) for a in at}
        Z = sum(ham.values())
        d_ = {no: (ham[no] / Z, pp[no]) for no in pp}; n_ = {a["no"]: a["at"] for a in at}
        _ek_birles([d_], n_, at)
        ay.append(d_)
        ad.append(n_)
    return ay, ad


def guncelle(obj):
    """Günün altılıları için kuponları üretir (ilk ayak başlayana dek günceller, sonra dondurur),
    biten altılıları değerlendirir. data/kupon/<tarih>.json ve docs/data/kupon.json yazar."""
    from datetime import datetime
    import datetime as _dt
    tarih = obj["tarih"]
    yol = os.path.join(VERI, "kupon", tarih + ".json")
    kay = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    simdi = None
    try:
        from . import ortak as O
        simdi = O.tr_simdi().strftime("%H:%M")
    except Exception:
        pass
    od = None
    for h in obj["hipodromlar"]:
        if h["id"] in _O.MODEL_DISI:
            continue
        k = {x["kosu"]: x for x in h["kosular"]}
        for alt, son in (h.get("altili") or {}).items():
            anahtar = f"{h['id']}|{son}"
            ilk_saat = (k.get(son - 5) or {}).get("saat") or "99:99"
            c = kay.get(anahtar)
            if c is None or (not c.get("dondu") and simdi and simdi < ilk_saat):
                r = _ayaklar_obj(h, son, obj.get("w0", 1.0))
                if r:
                    ay, ad = r
                    c = {"hipodrom": h["id"], "ad": h.get("ad"), "altili": int(alt), "son": son, "ilk_saat": ilk_saat,
                         "uretim": simdi, "dondu": False, "esik": ESIK_ONERI, "kuponlar": []}
                    for mod, B in STRATEJILER:
                        s = kur(ay, B, mod); o = ozet(ay, s)
                        c["kuponlar"].append({"mod": mod, "butce": B, "birim": birim(h["id"]), "bedel": round(o["kombinasyon"] * birim(h["id"]), 2), "ayaklar": [sorted(x) for x in s],
                                              "isimler": [{str(no): ad[i][no] for no in sorted(x)} for i, x in enumerate(s)],
                                              **{kk: round(v, 4) if isinstance(v, float) else v for kk, v in o.items()}})
                    kay[anahtar] = c
            # T178 (7 Kas 2026, gölge; 'butce' alanı burada kapsama hedefi %): son ayakları genişlet — ilk ayak öncesi AGF'nin kapanışa uzaklığı ayak ilerledikçe artıyor (T177: KL 0,077→0,099);
            # j. ayakta model olasılığı pm^τ_j ile yassılaştırılarak kurulur (τ = 1, 1, 0,95, 0,90, 0,85, 0,80); tutma/değerlendirme özgün olasılıkla.
            if c and not c.get("dondu") and not any(q["mod"].startswith("gen_") for q in c["kuponlar"]):
                try:
                    r0 = _ayaklar_obj(h, son, obj.get("w0", 1.0))
                    if r0:
                        ay0, ad0 = r0; TAU = [1.0, 1.0, 0.95, 0.90, 0.85, 0.80]
                        ayg = []
                        for j, a_ in enumerate(ay0):
                            t_ = TAU[min(j, 5)]; z = sum(v[0] ** t_ for v in a_.values()) or 1.0
                            ayg.append({no: ((v[0] ** t_) / z, v[1]) for no, v in a_.items()})
                        for HED in (0.50, 0.65):     # 7 Kas 2026 (Doğan): genişlik bütçeye göre değil ayağın zorluğuna göre — her ayakta kapsama hedefine ulaşana kadar at
                            s_ = []
                            for a_ in ayg:
                                sira = sorted(a_, key=lambda no: -a_[no][0]); cum = 0.0; sec = []
                                for no in sira[:10]:
                                    if cum >= HED: break
                                    sec.append(no); cum += a_[no][0]
                                s_.append(sec or sira[:1])
                            o = ozet(ay0, s_); B = int(round(HED * 100))
                            c["kuponlar"].append({"mod": "gen_kapsama", "butce": B, "birim": birim(h["id"]), "bedel": round(o["kombinasyon"] * birim(h["id"]), 2), "ayaklar": [sorted(x) for x in s_],
                                                  "isimler": [{str(no): ad0[i][no] for no in sorted(x)} for i, x in enumerate(s_)],
                                                  **{kk: round(v, 4) if isinstance(v, float) else v for kk, v in o.items()}})
                except Exception as e:
                    print("gen_favori hatası:", repr(e))
            # Jason kolu (gölge, kağıt üstü): Bolton kuponlarına dokunmadan j_favori / j_deger eklenir
            if c and not c.get("dondu") and obj.get("w0_aday") is not None and not any(q["mod"].startswith("j_") for q in c["kuponlar"]):
                rj = _ayaklar_obj(h, son, obj.get("w0", 1.0), (obj["w0_aday"], obj.get("lp2_aday", 0.0)))
                if rj:
                    ayj, adj = rj
                    for mod, B in STRATEJILER:
                        s = kur(ayj, B, mod); o = ozet(ayj, s)
                        c["kuponlar"].append({"mod": "j_" + mod, "butce": B, "birim": birim(h["id"]), "bedel": round(o["kombinasyon"] * birim(h["id"]), 2), "ayaklar": [sorted(x) for x in s],
                                              "isimler": [{str(no): adj[i][no] for no in sorted(x)} for i, x in enumerate(s)],
                                              **{kk: round(v, 4) if isinstance(v, float) else v for kk, v in o.items()}})
            if c and not c.get("dondu") and simdi and simdi >= ilk_saat:
                c["dondu"] = True
            # değerlendirme
            if c and "sonuc" not in c:
                kaz = []
                for kn in range(son - 5, son + 1):
                    s = (k.get(kn) or {}).get("sonuc")
                    if not s:
                        break
                    kaz.append([int(no) for no, v in s.items() if v["sira"] == 1])
                if len(kaz) == 6:
                    if od is None:
                        try:
                            import pandas as pd
                            od = pd.read_csv(os.path.join(VERI, "odeme", tarih[:7] + ".csv.gz"))
                            od = od[(od.tarih == tarih) & (od.tur == "6'LI GANYAN")]
                        except Exception:
                            od = pd.DataFrame()
                    odeme = od[(od.hipodrom == h["id"]) & (od.kosu == son)].tutar.max() if len(od) else float("nan")
                    c["kazananlar"] = kaz
                    c["odeme"] = None if odeme != odeme else float(odeme)
                    # ödeme dosyası henüz yoksa sonuc yazma (gece koşusu tamamlar)
                    if c["odeme"] is not None:
                        c["sonuc"] = True
                        for q in c["kuponlar"]:
                            isabet_ayak = sum(1 for i in range(6) if set(kaz[i]) & set(q["ayaklar"][i]))
                            q["ayak_isabet"] = isabet_ayak
                            q["isabet"] = isabet_ayak == 6
                            q["kazanc"] = c["odeme"] if q["isabet"] else 0.0
    if kay:
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        json.dump(kay, open(yol, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ozet_yaz(tarih)


def ozet_yaz(tarih):
    """Tüm günlerin toplamı + bugünün kuponları -> docs/data/kupon.json"""
    gunler = sorted(glob.glob(os.path.join(VERI, "kupon", "*.json")))
    top = {}
    for y in gunler:
        for c in json.load(open(y, encoding="utf-8")).values():
            if not c.get("sonuc"):
                continue
            for q in c["kuponlar"]:
                for grup in ("hepsi", "onerilen"):
                    if grup == "onerilen" and q["beklenen_getiri_orani"] < ESIK_ONERI:
                        continue
                    t = top.setdefault(f"{grup}-{q['mod']}-{q['butce']}", {"grup": grup, "mod": q["mod"], "butce": q["butce"], "altili": 0,
                                                                          "harcama": 0, "isabet": 0, "kazanc": 0.0, "beklenen": 0.0})
                    bed = q.get("bedel", q["kombinasyon"] * 1.25)
                    t["altili"] += 1; t["harcama"] += bed
                    t["isabet"] += int(q["isabet"]); t["kazanc"] += q["kazanc"]
                    t["beklenen"] += q["beklenen_getiri_orani"] * bed
    for t in top.values():
        t["geri_donus"] = round(t["kazanc"] / t["harcama"], 3) if t["harcama"] else None
        t["model_beklenen"] = round(t["beklenen"] / t["harcama"], 3) if t["harcama"] else None
        t["kazanc"] = round(t["kazanc"], 2); t["harcama"] = round(t["harcama"], 2); t.pop("beklenen")
    yol = os.path.join(VERI, "kupon", tarih + ".json")
    bugun = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    os.makedirs(SITE, exist_ok=True)
    json.dump({"tarih": tarih, "bugun": list(bugun.values()), "toplam": list(top.values())},
              open(os.path.join(SITE, "kupon.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


# ------------------------------------------------------------------ AGF + piyasasız model (PM0) karışımı, gölge (T200, 11 Kasım 2026)
W_PM0 = 0.15          # T200: q ∝ AGF^(1-w) · PM0^w ; w yalnız 2025 altılılarında fit edildi, DONDURULDU (değişirse ayrı deftere kayıt + onay)
STRAT_PM0 = [("agf_favori", 64), ("agf_favori", 256), ("pm0_favori", 64), ("pm0_favori", 256)]    # agf_favori = kontrol (yalnız AGF), pm0_favori = karışım


def _ayaklar_pm0(h, son, w=W_PM0):
    """Altılının 6 ayağı için ([{no:(agf,agf)}], [{no:(karışım,agf)}], adlar); AGF veya z7 (piyasasız puan) eksikse None."""
    k = {x["kosu"]: x for x in h["kosular"]}
    ay_a, ay_b, ad = [], [], []
    for kn in range(son - 5, son + 1):
        at = [a for a in (k.get(kn) or {}).get("atlar", []) if a.get("agf") and not a.get("kosmaz")]
        if not at or any(a.get("z7") is None for a in at):
            return None
        tot = sum(a["agf"] for a in at); pa = {a["no"]: max(a["agf"] / tot, 1e-4) for a in at}
        zs = {a["no"]: a["z7"] for a in at}; mz = max(zs.values()); e = {no: math.exp(v - mz) for no, v in zs.items()}; ez = sum(e.values())
        raw = {no: math.exp((1 - w) * math.log(pa[no]) + w * math.log(max(e[no] / ez, 1e-9))) for no in pa}; rz = sum(raw.values())
        da_ = {no: (pa[no], pa[no]) for no in pa}; db_ = {no: (raw[no] / rz, pa[no]) for no in pa}; n_ = {a["no"]: a["at"] for a in at}
        _ek_birles([da_, db_], n_, at, rep_i=1)
        ay_a.append(da_); ay_b.append(db_); ad.append(n_)
    return ay_a, ay_b, ad


def guncelle_pm0(obj):
    """AGF + PM0 karışımı kuponları (gölge). Ana kupon kayıtlarına dokunmaz: data/kupon_pm0/<tarih>.json ve docs/data/kupon_pm0.json."""
    tarih = obj["tarih"]
    yol = os.path.join(VERI, "kupon_pm0", tarih + ".json")
    kay = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    try:
        from . import ortak as O
        simdi = O.tr_simdi().strftime("%H:%M")
    except Exception:
        simdi = None
    od = None
    for h in obj["hipodromlar"]:
        if h["id"] in _O.MODEL_DISI:
            continue
        k = {x["kosu"]: x for x in h["kosular"]}
        for alt, son in (h.get("altili") or {}).items():
            anahtar = f"{h['id']}|{son}"
            ilk_saat = (k.get(son - 5) or {}).get("saat") or "99:99"
            c = kay.get(anahtar)
            if c is None or (not c.get("dondu") and simdi and simdi < ilk_saat):
                r = _ayaklar_pm0(h, son)
                if r:
                    ay_a, ay_b, ad = r
                    c = {"hipodrom": h["id"], "ad": h.get("ad"), "altili": int(alt), "son": son, "ilk_saat": ilk_saat, "uretim": simdi, "dondu": False, "w": W_PM0, "kuponlar": []}
                    for mod, B in STRAT_PM0:
                        ay = ay_a if mod.startswith("agf") else ay_b
                        s = kur(ay, B, "favori"); o = ozet(ay, s)
                        c["kuponlar"].append({"mod": mod, "butce": B, "birim": birim(h["id"]), "bedel": round(o["kombinasyon"] * birim(h["id"]), 2), "ayaklar": [sorted(x) for x in s],
                                              "isimler": [{str(no): ad[i][no] for no in sorted(x)} for i, x in enumerate(s)],
                                              **{kk: round(v, 4) if isinstance(v, float) else v for kk, v in o.items()}})
                    kay[anahtar] = c
            if c and not c.get("dondu") and simdi and simdi >= ilk_saat:
                c["dondu"] = True
            if c and "sonuc" not in c:
                kaz = []
                for kn in range(son - 5, son + 1):
                    sn = (k.get(kn) or {}).get("sonuc")
                    if not sn:
                        break
                    kaz.append([int(no) for no, v in sn.items() if v["sira"] == 1])
                if len(kaz) == 6:
                    if od is None:
                        try:
                            od = pd.read_csv(os.path.join(VERI, "odeme", tarih[:7] + ".csv.gz"))
                            od = od[(od.tarih == tarih) & (od.tur == "6'LI GANYAN")]
                        except Exception:
                            od = pd.DataFrame()
                    odeme = od[(od.hipodrom == h["id"]) & (od.kosu == son)].tutar.max() if len(od) else float("nan")
                    c["kazananlar"] = kaz; c["odeme"] = None if odeme != odeme else float(odeme)
                    if c["odeme"] is not None:
                        c["sonuc"] = True
                        for q in c["kuponlar"]:
                            ayak = sum(1 for i in range(6) if set(kaz[i]) & set(q["ayaklar"][i]))
                            q["ayak_isabet"] = ayak; q["isabet"] = ayak == 6; q["kazanc"] = c["odeme"] if q["isabet"] else 0.0
    if kay:
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        json.dump(kay, open(yol, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    top = {}
    for y in sorted(glob.glob(os.path.join(VERI, "kupon_pm0", "*.json"))):
        for c in json.load(open(y, encoding="utf-8")).values():
            if not c.get("sonuc"):
                continue
            for q in c["kuponlar"]:
                t = top.setdefault(f"{q['mod']}-{q['butce']}", {"mod": q["mod"], "butce": q["butce"], "altili": 0, "harcama": 0.0, "ayak": 0, "isabet": 0, "kazanc": 0.0})
                t["altili"] += 1; t["harcama"] += q.get("bedel", q["kombinasyon"] * 1.25); t["ayak"] += q["ayak_isabet"]; t["isabet"] += int(q["isabet"]); t["kazanc"] += q["kazanc"]
    for t in top.values():
        t["ort_ayak"] = round(t["ayak"] / t["altili"], 3) if t["altili"] else None
        t["geri_donus"] = round(t["kazanc"] / t["harcama"], 3) if t["harcama"] else None
        t["harcama"] = round(t["harcama"], 2); t["kazanc"] = round(t["kazanc"], 2)
    bugun = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    os.makedirs(SITE, exist_ok=True)
    json.dump({"tarih": tarih, "w": W_PM0, "bugun": list(bugun.values()), "toplam": list(top.values())}, open(os.path.join(SITE, "kupon_pm0.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    for tur, L in TURLER.items():
        veri = gecmis_ayaklar(tur)
        print(f"== {tur}: {len(veri)} oyun")
        for B in (12, 48, 192):
            for mod in ("favori", "deger"):
                harc = kaz = isabet = 0
                for t, hp, k, ay, kz, tutar in veri:
                    s = kur(ay, B, mod)
                    harc += math.prod(len(x) for x in s)
                    if all(set(kz[i]) & set(s[i]) for i in range(L)):
                        isabet += 1; kaz += tutar
                if harc:
                    print(f"  B={B:4d} {mod:7s} harcama={harc:6d} isabet={isabet:2d}/{len(veri)} geri dönüş={kaz/harc:.2f}")


# ------------------------------------------------------------------ 7'li ganyan (devir testi) kağıt üstü kayıt
BIRIM_7G = 2.0                      # TJK/MBS birim fiyatı (Ocak 2026'dan beri); bayi levhasında yok ama 7'li ganyan satılıyor
BUTCE7 = (250, 500)                 # en çok kombinasyon: 500 TL ve 1000 TL
MOD7 = ("agf", "favori", "deger")      # agf = modelsiz kontrol (kalabalığın seçimi)


# Hipodromun "taze para" medyanı (TL, 2023-2026 havuz verisi): devir büyüklüğünü buna oranlarız.
TAZE7 = {"adana": 302e3, "ankara": 393e3, "bursa": 391e3, "elazig": 215e3, "istanbul": 436e3,
         "izmir": 346e3, "kocaeli": 230e3, "sanliurfa": 147e3}
TAZE7_GENEL = 346e3


def oner7(hip, devir):
    """Devir oranı b = devir / hipodromun medyan taze parası. Önerilen bütçe (kombinasyon): 0 = oynama.
    Eşikler sezgisel (b<0.5 atla, 0.5-1.5 -> 250, >=1.5 -> 500); veri biriktikçe gözden geçirilecek."""
    if not devir:
        return None, 0
    b = devir / TAZE7.get(hip, TAZE7_GENEL)
    return round(b, 2), (0 if b < 0.5 else 250 if b < 1.5 else 500)


def _onceki_devir7(hip, tarih):
    """Aynı hipodromda 7'li ganyanın en son oynandığı oyun devrettiyse devreden tutar (TL), değilse None."""
    parca = []
    for y in glob.glob(os.path.join(VERI, "odeme", "*.csv.gz")):
        try:
            o = pd.read_csv(y)
        except Exception:
            continue
        o = o[(o.hipodrom == hip) & o.tur.isin(["7'Lİ GANYAN", "7'Lİ GANYAN DEVİR"]) & (o.tarih < tarih)]
        if len(o):
            parca.append(o)
    if not parca:
        return None
    o = pd.concat(parca).sort_values("tarih")
    son = o[o.tarih == o.tarih.max()]
    if (son.tur == "7'Lİ GANYAN DEVİR").any() and not (son.tur == "7'Lİ GANYAN").any():
        return float(son[son.tur == "7'Lİ GANYAN DEVİR"].tutar.iloc[0])
    return None


def guncelle7(obj, zorla=False):
    """Her hipodromun son 7 koşusu (7'li ganyan) için kuponlar; devir sonrası günler işaretlenir.
    data/kupon7/<tarih>.json ve docs/data/kupon7.json yazar."""
    tarih = obj["tarih"]
    yol = os.path.join(VERI, "kupon7", tarih + ".json")
    kay = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    simdi = None
    try:
        from . import ortak as O
        simdi = O.tr_simdi().strftime("%H:%M")
    except Exception:
        pass
    od = None
    for h in obj["hipodromlar"]:
        if h["id"] in _O.MODEL_DISI:
            continue
        k = {x["kosu"]: x for x in h["kosular"]}
        if len(k) < 7:
            continue
        son = max(k)
        ilk = k.get(son - 6)
        if ilk is None:
            continue
        anahtar = f"{h['id']}|{son}"
        ilk_saat = ilk.get("saat") or "99:99"
        basladi = any((k.get(kn) or {}).get("sonuc") for kn in range(son - 6, son + 1)) or (simdi is not None and ilk.get("saat") and simdi >= ilk_saat)
        c = kay.get(anahtar)
        if c is None and (zorla or not basladi):
            r = _ayaklar_obj7(h, son, obj.get("w0", 1.0))
            if r:
                ay, ad = r
                dv = _onceki_devir7(h["id"], tarih)
                c = {"hipodrom": h["id"], "ad": h.get("ad"), "son": son, "ilk_saat": ilk.get("saat"), "uretim": simdi,
                     "devir": dv, "dondu": False, "kuponlar": []}
                c["devir_orani"], c["onerilen"] = oner7(h["id"], dv)
                c["kuponlar"] = _kuponlar7(ay, ad)
                kay[anahtar] = c
        elif c is not None and not c.get("dondu") and not zorla:
            # ilk ayak başlayana dek güncelle; başladıysa dondur
            if basladi:
                c["dondu"] = True
            else:
                r = _ayaklar_obj7(h, son, obj.get("w0", 1.0))
                if r:
                    ay, ad = r
                    c["uretim"] = simdi; c["kuponlar"] = _kuponlar7(ay, ad)
        # değerlendirme
        if c and "sonuc" not in c:
            kaz = []
            for kn in range(son - 6, son + 1):
                s = (k.get(kn) or {}).get("sonuc")
                if not s:
                    break
                kaz.append([int(no) for no, v in s.items() if v["sira"] == 1])
            if len(kaz) == 7:
                if od is None:
                    try:
                        od = pd.read_csv(os.path.join(VERI, "odeme", tarih[:7] + ".csv.gz"))
                        od = od[(od.tarih == tarih) & od.tur.isin(["7'Lİ GANYAN", "7'Lİ GANYAN DEVİR"])]
                    except Exception:
                        od = pd.DataFrame()
                x = od[(od.hipodrom == h["id"])] if len(od) else od
                if len(x):                         # ödeme dosyası gelmeden değerlendirme yapma
                    hit = x[x.tur == "7'Lİ GANYAN"]
                    odeme = float(hit.tutar.max()) if len(hit) else 0.0
                    c["kazananlar"] = kaz; c["odeme"] = odeme; c["tutan_var"] = bool(len(hit)); c["sonuc"] = True
                    for q in c["kuponlar"]:
                        ia = sum(1 for i in range(7) if set(kaz[i]) & set(q["ayaklar"][i]))
                        q["ayak_isabet"] = ia; q["isabet"] = ia == 7
                        q["kazanc"] = odeme if (q["isabet"] and c["tutan_var"]) else 0.0
    if kay:
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        json.dump(kay, open(yol, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ozet_yaz7(tarih)


def _kuponlar7(ay, ad):
    """ay: [{no:(pm,pp)}]. 'agf' modu kontrol grubu: model yok, olasılık = AGF payı."""
    ay_agf = [{no: (pp, pp) for no, (pm, pp) in a.items()} for a in ay]
    out = []
    for mod in MOD7:
        for B in BUTCE7:
            if mod == "agf":
                s = kur(ay_agf, B, "favori")
            else:
                s = kur(ay, B, mod)
            o = ozet(ay, s)
            out.append({"mod": mod, "butce": B, "birim": BIRIM_7G, "bedel": round(o["kombinasyon"] * BIRIM_7G, 2),
                        "ayaklar": [sorted(x) for x in s],
                        "isimler": [{str(no): ad[i][no] for no in sorted(x)} for i, x in enumerate(s)],
                        **{kk: round(v, 4) if isinstance(v, float) else v for kk, v in o.items()}})
    return out


def _ayaklar_obj7(h, son, w0, jason=None):
    """_ayaklar_obj'in 7 ayaklı hali: son-6 .. son. AGF eksikse None."""
    k = {x["kosu"]: x for x in h["kosular"]}
    ay, ad = [], []
    for kn in range(son - 6, son + 1):
        x = k.get(kn)
        at = [a for a in (x or {}).get("atlar", []) if a.get("agf") and not a.get("kosmaz")]
        if not at:
            return None
        tot = sum(a["agf"] for a in at)
        pp = {a["no"]: a["agf"] / tot for a in at}
        if jason is not None:       # jason = (w0_aday, lp2_aday); tüm atlarda z2 yoksa None döner
            if any(a.get("z2") is None for a in at):
                return None
            ham = {a["no"]: math.exp(jason[0] * math.log(max(pp[a["no"]], 1e-6)) + jason[1] * math.log(max(pp[a["no"]], 1e-6)) ** 2 + a["z2"]) for a in at}
        else:
            ham = {a["no"]: math.exp(w0 * math.log(max(pp[a["no"]], 1e-6)) + (a.get("z") or 0.0)) for a in at}
        Z = sum(ham.values())
        d_ = {no: (ham[no] / Z, pp[no]) for no in pp}; n_ = {a["no"]: a["at"] for a in at}
        _ek_birles([d_], n_, at)
        ay.append(d_)
        ad.append(n_)
    return ay, ad


def ozet_yaz7(tarih):
    top = {}
    for y in sorted(glob.glob(os.path.join(VERI, "kupon7", "*.json"))):
        for c in json.load(open(y, encoding="utf-8")).values():
            if not c.get("sonuc"):
                continue
            grup = "devir sonrası" if c.get("devir") else "normal"
            b, on = oner7(c.get("hipodrom"), c.get("devir"))
            for q in c["kuponlar"]:
                if on and q["butce"] == on:
                    t = top.setdefault(f"onerilen-{q['mod']}", {"grup": "önerilen (devir büyüklüğüne göre)", "mod": q["mod"], "butce": on,
                                                               "oyun": 0, "harcama": 0.0, "isabet": 0, "kazanc": 0.0, "beklenen": 0.0})
                    t["oyun"] += 1; t["harcama"] += q["bedel"]
                    t["isabet"] += int(q["isabet"]); t["kazanc"] += q["kazanc"]
                    t["beklenen"] += q["beklenen_getiri_orani"] * q["bedel"]
                t = top.setdefault(f"{grup}-{q['mod']}-{q['butce']}", {"grup": grup, "mod": q["mod"], "butce": q["butce"], "oyun": 0,
                                                                      "harcama": 0.0, "isabet": 0, "kazanc": 0.0, "beklenen": 0.0})
                t["oyun"] += 1; t["harcama"] += q["bedel"]
                t["isabet"] += int(q["isabet"]); t["kazanc"] += q["kazanc"]
                t["beklenen"] += q["beklenen_getiri_orani"] * q["bedel"]
    for t in top.values():
        t["geri_donus"] = round(t["kazanc"] / t["harcama"], 3) if t["harcama"] else None
        t["model_beklenen"] = round(t["beklenen"] / t["harcama"], 3) if t["harcama"] else None
        t["kazanc"] = round(t["kazanc"], 2); t["harcama"] = round(t["harcama"], 2); t.pop("beklenen")
    yol = os.path.join(VERI, "kupon7", tarih + ".json")
    bugun = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    os.makedirs(SITE, exist_ok=True)
    json.dump({"tarih": tarih, "birim": BIRIM_7G, "bugun": list(bugun.values()), "toplam": list(top.values())},
              open(os.path.join(SITE, "kupon7.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
