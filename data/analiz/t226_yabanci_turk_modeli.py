"""T226. python3 data/analiz/t226_yabanci_turk_modeli.py  (ön kayıt: hipotez_defteri.md 'T226')
Yabancı model = Türk g1v3 yöntemi (5 adımlı sıralama, Elo, jokey/antrenör, mesafe/pist uyumu). p0 yalnız piyasa, p1 T219, p2 yeni."""
import gzip, json, glob, re, sys, collections
import numpy as np, pandas as pd
from scipy.optimize import minimize
src = open('data/analiz/t219_yabanci_model.py').read().split("rows=[]\nfor a in")[0]
exec(src)          # D, COLS, fit, probs (T219; değişmez)

# ---- ek alanlar (antrenör, yaş, çırak) arşivden; anahtar (tarih,hid,kosu,no) ----
EK = {}
for f in sorted(glob.glob('data/yabanci_at/*.json.gz')):
    o = json.load(gzip.open(f, 'rt')); t = o['tarih']
    for hid, kos in (o.get('sonuc') or {}).items():
        for k in kos or []:
            if k.get('canceledRace'): continue
            for a in k.get('horses') or []:
                m = re.match(r'(\d+)y', str(a.get('age') or ''))
                EK[(t, hid, int(k['number']), int(a['number']))] = ((a.get('coach') or {}).get('name') or '', int(m.group(1)) if m else np.nan,
                                                                    int(bool((a.get('jockey') or {}).get('apprentice') or a.get('apprenticeFLG'))))
ek = [EK.get((r.tarih, r.hid, r.kosu, r.no), ('', np.nan, 0)) for r in D.itertuples()]
D['antr'] = [e[0] for e in ek]; D['yas'] = [e[1] for e in ek]; D['cir'] = [e[2] for e in ek]
D['yas_r'] = (D.yas - D.groupby('gi').yas.transform('mean')).fillna(0.0)
D['nf_'] = D.nf.astype(float)
D['lp2'] = D.lp ** 2
D['mb'] = np.select([D.mesafe < 1200, D.mesafe < 1600, D.mesafe < 2000], [0, 1, 2], 3)
def grup(y):
    y = str(y)
    for k, v in (('ABD', 'ABD'), ('Afrika', 'GAF'), ('Krallık', 'UK'), ('Fransa', 'FR'), ('Avustralya', 'AUS')):
        if y.endswith(k): return v
    return 'DIGER'
D['grup'] = D.yer.fillna('').map(grup)
GR = ['GAF', 'UK', 'FR', 'AUS', 'DIGER']
for g in GR: D['lpx_' + g] = D.lp * (D.grup == g)

# ---- yeni özellikler (yalnız önceki günler) ----
KR = 20.0
n = len(D)
F = {c: np.zeros(n) for c in ['f_elo', 'f_rak3', 'f_jel', 'f_tel', 'aj_res', 'an_res', 'md_res', 'ps_res']}
RH, RJ, RT = {}, {}, {}; HIST = collections.defaultdict(list)
AJ = {}; AN = {}; MD = {}; PS = {}
def sh(d, key):
    v = d.get(key); return v[1] / (v[0] + KR) if v else 0.0
tar = D.tarih.values; gi = D.gi.values
gun_idx = pd.Series(np.arange(n)).groupby(tar).apply(lambda x: (x.min(), x.max() + 1))
at_ = D['at'].astype(str).values; jk_ = D.jokey.astype(str).values; an_ = D.antr.astype(str).values
sira_ = D.sira.values; kaz_ = D.kazandi.values; pm_ = D.pm.values; mb_ = D.mb.values; ps_ = D.pist.astype(str).values
KH, KJ, KT, TAU = 0.6, 0.1, 0.1, 0.4
for t, (i0, i1) in gun_idx.items():
    g_ = gi[i0:i1]; bas = np.r_[0, np.nonzero(np.diff(g_))[0] + 1, len(g_)]
    kos = [list(range(i0 + a, i0 + b)) for a, b in zip(bas[:-1], bas[1:])]; upd = []
    for idx in kos:
        h = np.array([RH.get(at_[i], 0.0) for i in idx]); j = np.array([RJ.get(jk_[i], 0.0) for i in idx]); tt = np.array([RT.get(an_[i], 0.0) for i in idx])
        for q, i in enumerate(idx):
            F['f_elo'][i] = h[q] - h.mean(); hh = HIST[at_[i]][-3:]; F['f_rak3'][i] = np.mean(hh) if hh else 0.0
            F['f_jel'][i] = j[q] - j.mean(); F['f_tel'][i] = tt[q] - tt.mean()
            F['aj_res'][i] = sh(AJ, (at_[i], jk_[i])); F['an_res'][i] = sh(AN, an_[i]); F['md_res'][i] = sh(MD, (at_[i], mb_[i])); F['ps_res'][i] = sh(PS, (at_[i], ps_[i]))
        upd.append((idx, h, j, tt))
    for idx, h, j, tt in upd:
        ok = [q for q, i in enumerate(idx) if sira_[i] > 0]; m = len(ok)
        for i in idx:
            res = kaz_[i] - pm_[i]
            for dct, key in ((AJ, (at_[i], jk_[i])), (AN, an_[i]), (MD, (at_[i], mb_[i])), (PS, (at_[i], ps_[i]))):
                v = dct.setdefault(key, [0, 0.0]); v[0] += 1; v[1] += res
        if m < 3: continue
        st = (h + j + tt)[ok]; sr = np.array([sira_[idx[q]] for q in ok], float)
        E = 1 / (1 + np.exp(-(st[:, None] - st[None, :]))); np.fill_diagonal(E, 0)
        S = (sr[None, :] > sr[:, None]).astype(float) + 0.5 * (sr[None, :] == sr[:, None]); np.fill_diagonal(S, 0)
        dl = (S.sum(1) - E.sum(1)) / (m - 1)
        hr = h[ok]
        for qq, q in enumerate(ok):
            i = idx[q]; HIST[at_[i]].append((hr.sum() - hr[qq]) / (m - 1))
            RH[at_[i]] = RH.get(at_[i], 0.0) + KH * dl[qq]; RJ[jk_[i]] = RJ.get(jk_[i], 0.0) + KJ * dl[qq]; RT[an_[i]] = RT.get(an_[i], 0.0) + KT * dl[qq]
for c, v in F.items(): D[c] = v
print('özellikler hazır', flush=True)

BLOK_ELO = ['f_elo', 'f_rak3']; BLOK_JT = ['f_jel', 'f_tel', 'aj_res', 'an_res']; BLOK_MP = ['md_res', 'ps_res', 'yas_r']
YENI = BLOK_ELO + BLOK_JT + BLOK_MP + ['cir', 'nf_', 'lp2'] + ['lpx_' + g for g in GR]
FEAT = COLS + YENI

# ---- 5 adımlı sıralama olabilirliği (Türk g1v3._steps ile aynı) ----
def steps(s, gam, nstep):
    N = len(s); idx = np.arange(N); mask = s > -1e8; L = 0.0; ds = np.zeros_like(s); dg = np.zeros(nstep - 1)
    for j in range(nstep):
        z = np.where(mask, gam[j] * s, -1e30); z -= z.max(1, keepdims=True); e = np.exp(z); p = e / e.sum(1, keepdims=True)
        L += -np.log(p[idx, j] + 1e-12).sum(); d = p.copy(); d[idx, j] -= 1; ds += gam[j] * d
        if j: dg[j - 1] = (d * np.where(mask, s, 0)).sum()
        mask[idx, j] = False
    return L, ds, dg
def pad(S, cols, sirali):
    groups = [g for _, g in S.groupby('gi', sort=False)]; Mx = max(len(g) for g in groups); N = len(groups); NJ = len(cols)
    LM = np.full((N, Mx), -1e9); X = np.zeros((N, Mx, NJ)); ID = np.full((N, Mx), -1)
    for k, g in enumerate(groups):
        if sirali: g = g.sort_values('sira')
        m = len(g); LM[k, :m] = g.lp.values; X[k, :m] = g[cols].values; ID[k, :m] = g.index.values
    return LM, X, ID
def egit_pl(tr, cols, adim=5, lam=30.0, t0=None):
    ok = []
    for gk, g in tr.groupby('gi', sort=False):
        if len(g) < 6: continue
        if sorted(g.sira.values)[:adim] != list(range(1, adim + 1)): continue
        ok.append(gk)
    S = tr[tr.gi.isin(ok)]; LM, X, _ = pad(S, cols, True); NJ = len(cols); msk = LM > -1e8
    mu = X[msk].mean(0); sd = X[msk].std(0) + 1e-9; Z = np.where(msk[..., None], (X - mu) / sd, 0.0)
    def f(t):
        s = np.where(msk, t[0] * LM + Z @ t[1:1 + NJ], -1e9); L, ds, dg = steps(s, np.r_[1.0, t[1 + NJ:]], adim)
        g = np.r_[(ds * LM.clip(-50, 0)).sum(), np.einsum('nm,nmk->k', ds, Z) + 2 * lam * t[1:1 + NJ], dg]
        return L + lam * (t[1:1 + NJ] @ t[1:1 + NJ]), g
    if t0 is None: t0 = np.r_[1.0, np.zeros(NJ), np.ones(adim - 1)]
    r = minimize(f, t0, jac=True, method='L-BFGS-B', options={'maxiter': 300})
    return r.x, mu, sd
def p_pl(te, cols, t, mu, sd):
    NJ = len(cols); s = ((te[cols].values - mu) / sd) @ t[1:1 + NJ] + t[0] * te.lp.values
    gg = te.gi.values; st = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; cnt = np.diff(np.r_[st, len(s)])
    m = np.maximum.reduceat(s, st); e = np.exp(s - np.repeat(m, cnt)); return e / np.repeat(np.add.reduceat(e, st), cnt)

ANA = ['lp'] + FEAT   # fit() ilk sütun lp'yi kendisi ekler → cols=FEAT
rows = []; ALFA = {}; tprev = None
AB = {'tüm': FEAT, '-Elo': [c for c in FEAT if c not in BLOK_ELO], '-jokey/antr': [c for c in FEAT if c not in BLOK_JT], '-mesafe/pist/yaş': [c for c in FEAT if c not in BLOK_MP]}
for a in [x for x in sorted(D.ay.unique()) if x >= '2025-01']:
    tr = D[D.ay < a]; te = D[D.ay == a].copy()
    if te.empty or len(tr) < 50000: continue
    bb = fit(tr, []); b1 = fit(tr, COLS)
    te['p0'] = probs(te, *bb, []); te['p1'] = probs(te, *b1, COLS)
    t, mu, sd = egit_pl(tr, FEAT, t0=tprev); tprev = t
    te['p2'] = p_pl(te, FEAT, t, mu, sd); ALFA[a] = t[0]
    for ad, cols in AB.items():
        bw = fit(tr, cols); te['pw_' + ad] = probs(te, *bw, cols)
    rows.append(te); print(a, len(te), 'ok α=%.3f γ=%s' % (t[0], np.round(t[1 + len(FEAT):], 3)), flush=True)
T = pd.concat(rows).reset_index(drop=True); T['kz'] = T.kazandi == 1; T['yari'] = np.where(T.tarih < '2026-02-01', 'A', 'B')
T.to_pickle('/tmp/t226_T.pkl')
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
rng = np.random.default_rng(226)
def ci(x, day, lo, hi, nb=4000):
    u = np.unique(day); g = {d: np.where(day == d)[0] for d in u}
    bs = [x[np.concatenate([g[u[i]] for i in rng.integers(0, len(u), len(u))])].mean() for _ in range(nb)]
    return np.percentile(bs, [lo, hi])
W = T[T.kz].copy(); GL = ['TOPLAM', 'ABD', 'GAF', 'UK', 'FR', 'AUS', 'DIGER']
print('=== (1) p2−p1 TOPLAM (kazanan log p, nats/koşu), %95 GA ve yarılar ===')
d = (np.log(W.p2) - np.log(W.p1)).values; lo, hi = ci(d, W.tarih.values, 2.5, 97.5)
print('TOPLAM koşu %d  p2−p1 %+.5f [%+.5f;%+.5f]' % (len(W), d.mean(), lo, hi))
for y in 'AB':
    m = (W.yari == y).values; print('yarı %s koşu %d  p2−p1 %+.5f' % (y, m.sum(), d[m].mean()))
print('=== (2) p2−p0 ; p1−p0 TOPLAM ===')
for nm, x in (('p2−p0', np.log(W.p2) - np.log(W.p0)), ('p1−p0', np.log(W.p1) - np.log(W.p0))):
    x = x.values; lo, hi = ci(x, W.tarih.values, 2.5, 97.5); print('%s %+.5f [%+.5f;%+.5f]' % (nm, x.mean(), lo, hi))
print('=== (3) ülke grubu p2−p1 (%99 GA) ===')
for g in GL[1:]:
    S = W[W.grup == g]
    if len(S) < 50: continue
    x = (np.log(S.p2) - np.log(S.p1)).values; lo, hi = ci(x, S.tarih.values, 0.5, 99.5); print('%-6s koşu %5d  p2−p1 %+.5f [%+.5f;%+.5f]   p2−p0 %+.5f' % (g, len(S), x.mean(), lo, hi, (np.log(S.p2) - np.log(S.p0)).mean()))
print('=== (4) DEĞER KURALI ROI p2×ganyan>1,10, ganyan<100 (büyük ödemeler DAHİL; %99,3 GA) ===')
for pn in ('p2', 'p1'):
    for g in GL:
        S = T if g == 'TOPLAM' else T[T.grup == g]; B = S[(S[pn] * S.ganyan > 1.10) & (S.ganyan < 100)]
        if len(B) < 30: print('%s %-6s bahis %d (az)' % (pn, g, len(B))); continue
        r = getiri(B); lo, hi = ci(r, B.tarih.values, 0.35, 99.65); ra = getiri(B[B.yari == 'A']); rb = getiri(B[B.yari == 'B'])
        print('%s %-6s bahis %5d kazanan %4d ROI %.3f [%.3f;%.3f]  A(%d) %.3f  B(%d) %.3f  en büyük ödeme %.1f' % (pn, g, len(B), int(B.kz.sum()), r.mean(), lo, hi, len(ra), ra.mean() if len(ra) else np.nan, len(rb), rb.mean() if len(rb) else np.nan, r.max()), flush=True)
print('=== (5) blok ablasyonu: tek adımlı logit, kazanan log p − p0 (bilgi) ===')
for ad in AB:
    x = (np.log(W['pw_' + ad]) - np.log(W.p0)).values; lo, hi = ci(x, W.tarih.values, 2.5, 97.5); print('%-18s %+.5f [%+.5f;%+.5f]' % (ad, x.mean(), lo, hi))
print('=== (6) piyasa güvenilirliği (bilgi) ===')
print('aylık α (p2 piyasa ağırlığı): ort %.3f min %.3f maks %.3f' % (np.mean(list(ALFA.values())), min(ALFA.values()), max(ALFA.values())))
for g in GL[1:]:
    S = T[T.grup == g]
    if len(S) < 500: continue
    print('%-6s pm kovası: ' % g + ' | '.join('%s: pm %.3f ger %.3f p2 %.3f' % (q, B.pm.mean(), B.kz.mean(), B.p2.mean()) for q, B in S.groupby(pd.cut(S.pm, [0, .05, .1, .2, .35, 1], labels=['<5', '5-10', '10-20', '20-35', '>35']), observed=True)))
T['oran'] = T.p2 / T.pm; T['dk'] = pd.qcut(T.oran, 10, labels=False, duplicates='drop')
print('p2/pm onluğu (0=model piyasadan en düşük, 9=en yüksek): piyasa %, p2 %, gerçekleşen %')
for k, B in T.groupby('dk'): print(k, 'oran %.2f  pm %.4f  p2 %.4f  gerçek %.4f  n %d' % (B.oran.mean(), B.pm.mean(), B.p2.mean(), B.kz.mean(), len(B)))
print('BİTTİ')
