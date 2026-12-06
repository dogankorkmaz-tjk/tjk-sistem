"""T228. PYTHONPATH=. python3 data/analiz/t228_oynanabilir_oran.py  (ön kayıt: hipotez_defteri.md T228)
p2 (T226) 2026-10-15 öncesiyle eğitilir; muh serisindeki görüntü oranıyla (dk≥2) bayrak, resmî ganyanla getiri."""
import gzip, json, glob, sys, datetime as dt
TAZE = len(sys.argv) > 1 and sys.argv[1] == 'taze'   # EK (sonuç görüldükten sonra eklendi, ön kayıt dışı): görüntü karardan en çok 1,5 dk eski olsun
import numpy as np, pandas as pd
src = open('data/analiz/t219_yabanci_model.py').read().split("rows=[]\nfor a in")[0]
exec(src)
from tjk import yabanci_p2 as P2
def grup(y):
    y = str(y)
    for k, v in (('ABD', 'ABD'), ('Afrika', 'GAF'), ('Krallık', 'UK'), ('Fransa', 'FR'), ('Avustralya', 'AUS')):
        if y.endswith(k): return v
    return 'DIGER'
D['grup'] = D.yer.fillna('').map(grup)
P2.ozellik_kur(D)
CUT = '2026-10-15'
M = P2.egit(D[D.tarih < CUT]); t, mu, sd, cols = M['t'], M['mu'], M['sd'], M['cols']; NJ = len(cols)
print('p2 eğitildi: koşu', M['n_kosu'], 'α=%.3f' % t[0], flush=True)
Te = D[D.tarih >= CUT].copy().reset_index(drop=True)
MUH = {}
for f in sorted(glob.glob('data/muh/2026-*.json')):
    MUH[f[-15:-5]] = json.load(open(f))
def snap(tarih, hid, kosu, thr):
    for gun in (tarih, (dt.date.fromisoformat(tarih) + dt.timedelta(days=1)).isoformat()):
        v = (MUH.get(gun) or {}).get('%s-%d' % (hid.upper(), kosu))
        if v and v.get('anlik') and v.get('sonuc'):
            c = [a for a in v['anlik'] if a.get('dk') is not None and a['dk'] >= thr and a.get('g') and a.get('durum', 'AÇIK') != 'KAPALI']
            if TAZE: c = [a for a in c if a["dk"] <= thr + 1.5]
            if c: return min(c, key=lambda a: a["dk"])   # dk en küçük (≥thr) = karara en yakın
    return None
def softmax_p(Q):
    s = ((Q[cols].values - mu) / sd) @ t[1:1 + NJ] + t[0] * Q.lp.values
    gg = Q.gi.values; st = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; cnt = np.diff(np.r_[st, len(s)])
    m = np.maximum.reduceat(s, st); e = np.exp(s - np.repeat(m, cnt)); return e / np.repeat(np.add.reduceat(e, st), cnt)
ode = {}
for f in glob.glob('data/yabanci_at/*.json.gz'):
    o = json.load(gzip.open(f, 'rt')); t_ = o['tarih']
    for hid, kos in (o.get('sonuc') or {}).items():
        for k in kos or []:
            for m in k.get('raceMoneys') or []:
                if m.get('betTypeId') == 1 and m.get('prize'):
                    try: ode[(t_, hid, int(k['number']))] = (int(str(m['result']).split('/')[0]), float(m['prize']))
                    except Exception: pass
def getiri(B):
    out = []
    for r in B.itertuples():
        if not r.kz: out.append(0.0); continue
        o = ode.get((r.tarih, r.hid, r.kosu)); out.append(o[1] if o and o[0] == r.no else r.ganyan)
    return np.array(out)
rng = np.random.default_rng(228)
def ci(x, day, nb=4000):
    u = np.unique(day); g = {d: np.where(day == d)[0] for d in u}
    bs = [x[np.concatenate([g[u[i]] for i in rng.integers(0, len(u), len(u))])].mean() for _ in range(nb)]
    return np.percentile(bs, [2.5, 97.5])
def senaryo(thr):
    rows = []
    for (tarih, hid, kosu), R in Te.groupby(['tarih', 'hid', 'kosu'], sort=False):
        sn = snap(tarih, hid, kosu, thr)
        if sn is None: continue
        g = {int(k): float(v) for k, v in sn['g'].items() if v}
        if not all(int(n) in g and g[int(n)] > 1 for n in R.no): continue
        Q = R.copy(); Q['gs'] = [g[int(n)] for n in Q.no]; Q['pms'] = (1 / Q.gs) / (1 / Q.gs).sum(); Q['dk'] = sn['dk']
        rows.append(Q)
    Q = pd.concat(rows).reset_index(drop=True)
    Q['lp'] = np.log(Q.pms); Q['lp2'] = Q.lp ** 2
    for g_ in P2.GR: Q['lpx_' + g_] = Q.lp * (Q.grup == g_)
    Q['ps'] = softmax_p(Q); Q['kz'] = Q.kazandi == 1
    K = Q.copy(); K['lp'] = np.log(K.pm); K['lp2'] = K.lp ** 2
    for g_ in P2.GR: K['lpx_' + g_] = K.lp * (K.grup == g_)
    K['pk'] = softmax_p(K); Q['pk'] = K.pk.values
    return Q
print('=== T228 ' + ('EK: taze görüntü (≤1,5 dk eski) ===' if TAZE else '==='))
for thr, ana in (((2.0, True),) if TAZE else ((2.0, True), (5.0, False), (1.0, False))):
    Q = senaryo(thr); nk = Q.gi.nunique()
    print('\n--- karar anı dk≥%.1f %s: %d koşu, %d at, %d gün; ortalama dk %.2f ---' % (thr, '(ANA)' if ana else '(bilgi)', nk, len(Q), Q.tarih.nunique(), Q.dk.mean()))
    d = np.log(Q.ganyan / Q.gs); print('görüntü→kapanış ganyan değişimi: medyan |log| %.3f, ort log yön %+.3f (negatif = kapanışta kısalma)' % (d.abs().median(), d.mean()))
    for ad, kural in (('DEĞER', lambda g, p, pm: (p * g > 1.10) & (g < 100)), ('SÜPRİZ', lambda g, p, pm: (g >= 15) & (p / pm >= 1.5))):
        # oynanabilir: görüntü oranıyla bayrak (p = ps, g = gs), getiri resmî
        Bs = Q[kural(Q.gs, Q.ps, Q.pms)]; Bk = Q[kural(Q.ganyan, Q.pk, Q.pm)]
        for et, B in (('oynanabilir (görüntü oranıyla bayrak)', Bs), ('kapanış oranıyla bayrak (T226 yöntemi)', Bk)):
            if len(B) < 20: print('%s %s: bahis %d (az)' % (ad, et, len(B))); continue
            r = getiri(B); lo, hi = ci(r, B.tarih.values); dd = np.log(B.ganyan / B.gs)
            print('%s %s: bahis %d kazanan %d ROI %.3f [%.3f;%.3f] en büyük %.1f | bayraklılarda görüntü→kapanış log yön %+.3f' % (ad, et, len(B), B.kz.sum(), r.mean(), lo, hi, r.max(), dd.mean()), flush=True)
print('BİTTİ')
