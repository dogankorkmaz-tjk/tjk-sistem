"""T143-F (ön kayıt: hipotez_defteri 2026-12-01 20:30): padok karelerinde eyer örtüsü numarasını okuma.
Girdi: /tmp/kare/<run_id>/<gün>/<dosya>.jpg (padok_kare artifact'leri) + data/padok_ocr/<gün>_<run>.csv.gz (alt yazı OCR) + data/atyarisi program.
Alt yazıdan kimliği bilinen kareler (t143b_kapsam.eslesen) 'doğru cevap'tır; örtüden okunan numara aynı koşunun koşan atlarından biri olmalı.
Betik sonuca bakılarak ayarlanmaz. Çıktı: data/cv_padok/ozet.txt, ornek/*.jpg"""
import os, sys, glob, re, json, random
import numpy as np, pandas as pd, cv2, pytesseract
from ultralytics import YOLO
sys.path.insert(0, "data/analiz"); import t143b_kapsam as T
M = YOLO("yolov8s.pt"); os.makedirs("data/cv_padok/ornek", exist_ok=True)
CFG = ["--psm 7 -c tessedit_char_whitelist=0123456789", "--psm 8 -c tessedit_char_whitelist=0123456789"]
KARE_GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 400      # günde en çok kare
rng = random.Random(143)
def oku(crop, gecerli):
    if crop.size == 0 or crop.shape[0] < 6 or crop.shape[1] < 10: return None
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY); g = cv2.resize(g, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC); oy = {}
    for im in (cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1], cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]):
        for c in CFG:
            t = re.sub(r"\D", "", pytesseract.image_to_string(im, config=c))
            if t and int(t) in gecerli: oy[int(t)] = oy.get(int(t), 0) + 1
    return max(oy, key=oy.get) if oy else None
S = dict(kare=0, kutu=0, okunan=0, dogru_kare=0, okunan_kare=0); gunler = []; ornek = 0
for rdir in sorted(glob.glob("/tmp/kare/*")):
    run = os.path.basename(rdir)
    for gdir in sorted(glob.glob(f"{rdir}/20*")):
        gun = os.path.basename(gdir); fo = glob.glob(f"data/padok_ocr/{gun}_{run}.csv.gz")
        if not fo: continue
        P = T.program(gun); O = pd.read_csv(fo[0]); adaylar = []
        for dosya, metin in zip(O.dosya, O.metin):
            e = T.eslesen(metin, P)
            if len(e) == 1: adaylar.append((dosya, list(e)[0]))
        rng.shuffle(adaylar); adaylar = adaylar[:KARE_GUN]; gs = dict(kare=0, kutu=0, okunan=0, dogru=0)
        for dosya, (h, k, no) in adaylar:
            f = f"{gdir}/{dosya}.jpg"
            if not os.path.exists(f): continue
            im = cv2.imread(f); gec = {x[2] for x in P if x[0] == h and x[1] == k}
            res = M.predict(im, classes=[17], conf=0.15, imgsz=960, verbose=False)[0]; okunan = set(); kutu = 0
            for b in res.boxes.xyxy:
                x0, y0, x1, y1 = [float(v) for v in b]; w, hh = x1 - x0, y1 - y0; kutu += 1
                n = oku(im[int(y0 + 0.15 * hh):int(y0 + 0.65 * hh), int(x0 + 0.2 * w):int(x1 - 0.2 * w)], gec)
                if n is not None: okunan.add(n)
            gs["kare"] += 1; gs["kutu"] += kutu; gs["okunan"] += len(okunan); gs["dogru"] += int(no in okunan)
            if ornek < 12 and kutu:
                o = im.copy()
                for b in res.boxes.xyxy: cv2.rectangle(o, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (0, 255, 255), 2)
                cv2.imwrite(f"data/cv_padok/ornek/{gun}_{dosya}_{h}{k}_{no}.jpg", o, [cv2.IMWRITE_JPEG_QUALITY, 70]); ornek += 1
        gunler.append((gun, gs)); print(gun, gs, flush=True)
        for kk in ("kare", "kutu", "okunan"): S[kk] += gs[kk]
        S["dogru_kare"] += gs["dogru"]
dk = S["dogru_kare"] / max(S["kare"], 1); ok = S["okunan"] / max(S["kutu"], 1)
s = f"T143-F: gün {len(gunler)} | kimlikli (alt yazı) kare {S['kare']} | at kutusu {S['kutu']} | örtüden numara okunan kutu oranı %{100*ok:.0f} | alt yazıdaki atın numarası örtüden de okunan kare oranı %{100*dk:.0f} (eşik %80)"
print(s); open("data/cv_padok/ozet.txt", "w").write(s + "\n" + "\n".join(f"{g} {json.dumps(x)}" for g, x in gunler) + "\n")
