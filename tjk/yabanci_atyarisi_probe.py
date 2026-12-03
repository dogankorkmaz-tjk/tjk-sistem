"""Yurtdışı koşular atyarisi API'sinde var mı? (4 Aralık 2026, kullanıcı: "yurtdışı verilerini de yurtiçi gibi çek")
Nazik: gün başına 1 liste isteği + ilk 2 yabancı program için 4 istek, 1,5 sn arayla. Çıktı: data/analiz/yabanci_atyarisi_probe.txt"""
import json, time, datetime as dt, requests
B = "https://tjkbulten.atyarisi.com/api/"
H = {"User-Agent": "Mozilla/5.0 (kisisel arastirma; dusuk sikli istek)", "Accept": "application/json", "Origin": "https://www.atyarisi.com", "Referer": "https://www.atyarisi.com/"}
out = []
def p(*a): out.append(" ".join(str(x) for x in a)); print(out[-1], flush=True)
def al(yol, **q):
    time.sleep(1.5); r = requests.get(B + yol, params=q, headers=H, timeout=30); r.raise_for_status(); return r.json()
bugun = dt.datetime.utcnow().date()
yab = []
for g in range(0, 6):
    t = (bugun - dt.timedelta(days=g)).isoformat()
    try: L = al("v1/ProgramHippodromes", date=t).get("d") or []
    except Exception as e: p(t, "liste hata", repr(e)[:150]); continue
    for h in L:
        hi = h.get("hippodrome") or {}
        p(t, h.get("id"), hi.get("place"), hi.get("code"), "yabanci" if hi.get("isForeign") else "yurtici", "toplam", h.get("totalDay"), "aktifTote", hi.get("hasActiveToteBet"))
        if hi.get("isForeign"): yab.append((t, h))
p("yabanci program sayisi:", len(yab))
for t, h in yab[:2]:
    pid = h["id"]; p("== ", t, h["hippodrome"].get("place"), pid)
    try:
        d = (al("v2/ProgramDetails", programId=pid).get("d") or {}); R = d.get("races") or []
        p("ProgramDetails koşu:", len(R), "anahtarlar:", sorted(d.keys())[:15])
        if R: p("ilk koşu anahtarları:", sorted(k for k in R[0] if k != "horses"), "| bets:", R[0].get("bets"), "| at sayısı:", len(R[0].get("horses") or []))
    except Exception as e: p("ProgramDetails hata", repr(e)[:150])
    for ad in ("FobProbables", "Probables"):
        try:
            yar = ((al("v1/" + ad, programId=pid).get("d") or {}).get("races")) or []
            tip = {}
            for y in yar:
                for b in y.get("bets", []):
                    for q in b.get("probables", []):
                        k = (b.get("betTypeId"), "cift" if q.get("runner2") not in ("", None) else "tek"); tip[k] = tip.get(k, 0) + 1
            p(ad, "koşu:", len(yar), "betTypeId/satır sayıları:", {str(k): v for k, v in sorted(tip.items(), key=lambda z: str(z))})
        except Exception as e: p(ad, "hata", repr(e)[:150])
    try:
        s = al("v4/RaceResult", programId=pid); d = s.get("d") if isinstance(s, dict) else s
        txt = json.dumps(d, ensure_ascii=False); p("RaceResult uzunluk:", len(txt), "|", txt[:700])
    except Exception as e: p("RaceResult hata", repr(e)[:150])
open("data/analiz/yabanci_atyarisi_probe.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
