"""T227. python3 data/analiz/t227_yabanci_supriz.py  (ön kayıt: hipotez_defteri.md 'T227'; girdi: /tmp/t226_T.pkl = t226 betiğinin yürüyen p2 tahminleri)"""
import gzip, json, glob
import numpy as np, pandas as pd
from scipy.optimize import minimize
T = pd.read_pickle('/tmp/t226_T.pkl'); T['kz'] = T.kazandi == 1
LS = T[T.ganyan >= 15].copy(); LS['r'] = LS.p2 / LS.pm
F1 = LS[LS.tarih < '2026-01-01']; F2 = LS[LS.tarih >= '2026-01-01'].copy()
print('uzun oranlı (ganyan≥15): F1 %d at (%d kazanan), F2 %d at (%d kazanan)' % (len(F1), F1.kz.sum(), len(F2), F2.kz.sum()))
def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def kalibre(x, y):
    f = lambda b: -(y * -np.logaddexp(0, -(b[0] + b[1] * x)) + (1 - y) * -np.logaddexp(0, (b[0] + b[1] * x))).sum()
    return minimize(f, [0.0, 1.0], method='L-BFGS-B').x
def tahmin(b, x): return 1 / (1 + np.exp(-(b[0] + b[1] * x)))
bb = kalibre(logit(F1.pm.values), F1.kz.values.astype(float)); bm = kalibre(logit(F1.p2.values), F1.kz.values.astype(float))
F2['q0'] = tahmin(bb, logit(F2.pm.values)); F2['q2'] = tahmin(bm, logit(F2.p2.values))
y = F2.kz.values.astype(float)
ll = lambda q: -(y * np.log(q) + (1 - y) * np.log(1 - q))
rng = np.random.default_rng(227)
def ci(x, day, nb=4000):
    u = np.unique(day); g = {d: np.where(day == d)[0] for d in u}
    bs = [x[np.concatenate([g[u[i]] for i in rng.integers(0, len(u), len(u))])].mean() for _ in range(nb)]
    return np.percentile(bs, [2.5, 97.5])
d = ll(F2.q0.values) - ll(F2.q2.values); lo, hi = ci(d, F2.tarih.values)
print('(a) uzun oranlılarda log-kayıp iyileşmesi (taban−model) F2: %+.6f [%+.6f;%+.6f]  (n=%d)' % (d.mean(), lo, hi, len(F2)))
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
nk = T.gi.nunique(); nk2 = T[T.tarih >= '2026-01-01'].gi.nunique()
for ad, pc, ana in (('ANA %95', 95, True), ('bilgi %90', 90, False), ('bilgi %80', 80, False)):
    th = np.percentile(F1.p2 / F1.pm, pc); B = F2[F2.r >= th]
    print('--- %s: eşik r≥%.3f | F2 bayraklı %d at, kazanan %d, bayraklı koşu %d/%d (%.1f%%), koşu başına %.3f' % (ad, th, len(B), B.kz.sum(), B.gi.nunique(), nk2, 100 * B.gi.nunique() / nk2, len(B) / nk2))
    if len(B) < 30: continue
    e = B.kz.values.astype(float) - B.q0.values; lo, hi = ci(e, B.tarih.values)
    print('(b) kazanma %.4f − taban beklenti %.4f = %+.2f pp [%+.2f;%+.2f]%s' % (B.kz.mean(), B.q0.mean(), 100 * e.mean(), 100 * lo, 100 * hi, '  <-- KARAR ÖLÇÜTÜ' if ana else ''))
    r = getiri(B); lo, hi = ci(r, B.tarih.values); print('(c) ROI %.3f [%.3f;%.3f] en büyük ödeme %.1f' % (r.mean(), lo, hi, r.max()))
    if ana:
        for g in ['ABD', 'GAF', 'UK', 'FR', 'AUS', 'DIGER']:
            S = B[B.grup == g]
            if len(S) >= 20: print('   %-5s bayraklı %4d kazanma %.4f taban %.4f' % (g, len(S), S.kz.mean(), S.q0.mean()))
print('BİTTİ')
