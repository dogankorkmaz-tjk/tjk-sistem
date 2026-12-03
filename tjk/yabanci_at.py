"""Yurtdışı koşular (TJK'nın atyarisi portalında isForeign=True): yurtiçi toplayıcılarla AYNI biçimde, AYRI klasörlerde (yurtiçi üretim koduna dokunmaz).
 arsiv  : data/yabanci_at/<gün>.json.gz = {tarih, alindi, liste, program, sonuc} (ProgramDetails + RaceResult ham; ödemeler + havuz tutarı raceMoneys'te)
 piyasa : data/yabanci_piyasa/<gün>.csv.gz       (tek atlı: F=sabit ihtimalli, M=muhtemel; yalnız DEĞİŞTİKÇE)
          data/yabanci_piyasa_cift/<gün>.csv.gz  (iki atlı: F değiştikçe; M=havuz, yarış başına SON görüntü)
Nazik: arşivde istek arası 3 sn, piyasada 1,5 sn; tamamlanmış programlar atlanır; hata/429'da durur.
Kullanım: python -m tjk.yabanci_at arsiv GÜN | geri BAS BIT [MAX] | piyasa"""
import os, sys, json, gzip, time, datetime as dt
import pandas as pd
import requests
from . import atyapi as A
from . import ortak as O

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KA = os.path.join(KOK, "data", "yabanci_at")
KP = os.path.join(KOK, "data", "yabanci_piyasa")
KC = os.path.join(KOK, "data", "yabanci_piyasa_cift")
B1 = "https://tjkbulten.atyarisi.com/api/v1/"
H = A._H
SUT1 = ["saat", "kaynak", "prog", "kosu", "tip", "no", "oran"]
SUT2 = ["saat", "kaynak", "prog", "kosu", "tip", "no", "no2", "oran"]


def _get(url, bekle=3.0, **kw):
    r = requests.get(url, headers=H, timeout=30, **kw)
    time.sleep(bekle)
    if r.status_code in (429, 500, 502, 503, 504):
        raise RuntimeError(f"sunucu {r.status_code}")
    return r.json()


def _hid(h):
    return ((h.get("hippodrome") or {}).get("code") or str(h.get("id"))).lower()


def yabancilar(t, bekle=3.0):
    return [h for h in (_get(A.LISTE, bekle, params={"date": t}).get("d") or []) if (h.get("hippodrome") or {}).get("isForeign")]


def yol(t):
    return os.path.join(KA, t + ".json.gz")


def tam_mi(d):
    ko = [k for v in (d.get("sonuc") or {}).values() for k in v]
    return bool(ko) and all(any((a.get("order") or 0) > 0 for a in (k.get("horses") or [])) or k.get("canceledRace") for k in ko)


def arsivle(t, yenile=False):
    os.makedirs(KA, exist_ok=True)
    mevcut = json.load(gzip.open(yol(t), "rt")) if os.path.exists(yol(t)) else None
    if mevcut and tam_mi(mevcut) and not yenile:
        return "var"
    liste, prog, son = [], {}, {}
    for h in yabancilar(t):
        hid = _hid(h)
        liste.append({k: h.get(k) for k in ("id", "totalDay", "hippodrome", "raceCourse", "weather", "openingHour", "closingHour", "isNightRace", "isCompleted")} | {"hid": hid})
        prog[hid] = (_get(A.DETAY, params={"programId": h["id"]}).get("d") or {}).get("races") or []
        son[hid] = (_get(A.RESULT, params={"programId": h["id"]}).get("d") or {}).get("races") or []
    if not liste:
        return "yok"
    with gzip.open(yol(t), "wt") as f:
        json.dump({"tarih": t, "alindi": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "liste": liste, "program": prog, "sonuc": son}, f, ensure_ascii=False, separators=(",", ":"))
    return f"{len(liste)} program"


def _kaydet():
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    import subprocess
    for c in (["git", "config", "user.name", "tjk-bot"], ["git", "config", "user.email", "tjk-bot@users.noreply.github.com"], ["git", "add", "-A", "data/yabanci_at"]):
        subprocess.run(c, check=False)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-qm", "yabancı arşiv geri doldurma"], check=False)
    for _ in range(4):
        if subprocess.run(["git", "pull", "--rebase", "-q"]).returncode == 0 and subprocess.run(["git", "push", "-q"]).returncode == 0:
            return
        subprocess.run(["git", "rebase", "--abort"], check=False); time.sleep(5)


def geri(bas, bit, mx=60):
    """bitten başa doğru, en çok mx gün (var olanlar sayılmaz)"""
    d, b, n = dt.date.fromisoformat(bit), dt.date.fromisoformat(bas), 0
    while d >= b and n < mx:
        t = d.isoformat()
        try:
            r = arsivle(t)
        except Exception as e:
            print(t, "HATA", repr(e)[:120]); break
        print(t, r, flush=True)
        if r != "var":
            n += 1
            if n % 10 == 0: _kaydet()
        d -= dt.timedelta(days=1)
    _kaydet()


def _oku(yol_, sut):
    return pd.read_csv(yol_) if os.path.exists(yol_) else pd.DataFrame(columns=sut)


def piyasa_gun(t, saat):
    """tek gün için F/M toplar; (yeni1, yeni2) satır sayısı"""
    y1, y2 = os.path.join(KP, t + ".csv.gz"), os.path.join(KC, t + ".csv.gz")
    e1, e2 = _oku(y1, SUT1), _oku(y2, SUT2)
    son1 = {(r.kaynak, r.prog, r.kosu, r.tip, r.no): r.oran for r in e1.itertuples()}
    sonF = {(r.prog, r.kosu, r.tip, r.no, r.no2): r.oran for r in e2[e2.kaynak == "F"].itertuples()}
    yeni1, yeniF, M2 = [], [], {}
    for h in yabancilar(t, 1.5):
        if h.get("isCompleted"):
            continue
        hid = _hid(h)
        for kaynak, ad in (("F", "FobProbables"), ("M", "Probables")):
            try:
                yar = ((_get(B1 + ad, 1.5, params={"programId": h["id"]}).get("d") or {}).get("races")) or []
            except Exception as ex:
                print("piyasa", hid, ad, "hata:", repr(ex)[:100]); continue
            for y in yar:
                kn = int(y["raceNo"])
                for b in y.get("bets", []):
                    tp = int(b["betTypeId"])
                    for p in b.get("probables", []):
                        try: o = float(p["ganyan"]); n1 = int(p["runner1"])
                        except Exception: continue
                        if not o: continue
                        if p.get("runner2") in ("", None):
                            a = (kaynak, hid, kn, tp, n1)
                            if son1.get(a) != o: son1[a] = o; yeni1.append(dict(saat=saat, kaynak=kaynak, prog=hid, kosu=kn, tip=tp, no=n1, oran=o))
                        else:
                            try: n2 = int(p["runner2"])
                            except Exception: continue
                            if kaynak == "F":
                                a = (hid, kn, tp, n1, n2)
                                if sonF.get(a) != o: sonF[a] = o; yeniF.append(dict(saat=saat, kaynak="F", prog=hid, kosu=kn, tip=tp, no=n1, no2=n2, oran=o))
                            elif tp in (8, 10):   # havuz (muhtemel) iki atlı: sıralı ikili / ikili; yarış başına SON görüntü
                                M2.setdefault((hid, kn), []).append(dict(saat=saat, kaynak="M", prog=hid, kosu=kn, tip=tp, no=n1, no2=n2, oran=o))
    if yeni1:
        os.makedirs(KP, exist_ok=True); pd.concat([e1, pd.DataFrame(yeni1)], ignore_index=True).to_csv(y1, index=False, compression="gzip")
    if yeniF or M2:
        os.makedirs(KC, exist_ok=True)
        ek = e2
        for (hid, kn), rows in M2.items():
            ek = ek[~((ek.kaynak == "M") & (ek.prog == hid) & (ek.kosu == kn))]
        yeniM = [r for rows in M2.values() for r in rows]
        pd.concat([ek, pd.DataFrame(yeniF + yeniM, columns=SUT2)], ignore_index=True).to_csv(y2, index=False, compression="gzip")
    return len(yeni1), len(yeniF) + sum(len(v) for v in M2.values())


def piyasa():
    saat = dt.datetime.utcnow().strftime("%H:%M:%S") + "Z"
    bugun = dt.datetime.utcnow().date()
    for g in (0, 1):
        t = (bugun - dt.timedelta(days=g)).isoformat()
        print(t, piyasa_gun(t, saat), flush=True)


if __name__ == "__main__":
    m = sys.argv[1] if len(sys.argv) > 1 else ""
    if m == "arsiv": print(arsivle(sys.argv[2], yenile=True))
    elif m == "geri": geri(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 60)
    elif m == "piyasa": piyasa()
