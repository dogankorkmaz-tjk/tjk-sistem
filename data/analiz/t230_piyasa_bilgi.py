"""T230. PYTHONPATH=. python3 data/analiz/t230_piyasa_bilgi.py  (ön kayıt: hipotez_defteri.md T230)"""
src = open('data/analiz/t229_sentez_ve_kapanis.py').read().split('# ================= A =================')[0]
exec(src)   # D, P2, ode, getiri, ci, yerel_q, fit_ab, blend, senaryo ...
from tjk import yabanci_p2 as P
from scipy.special import logsumexp
NM = P.COLS + P.BLOK_ELO + P.BLOK_JT + P.BLOK_MP + ['cir', 'nf_']
BL = {'tüm': NM, '-Elo': [c for c in NM if c not in P.BLOK_ELO], '-jokey/antr': [c for c in NM if c not in P.BLOK_JT], '-mesafe/pist/yaş': [c for c in NM if c not in P.BLOK_MP]}
TT = pd.read_pickle('/tmp/t226_T.pkl'); TT = TT[TT.tarih >= '2025-10-01'].reset_index(drop=True)
A = yerel_q(TT); A['kz'] = A.kazandi == 1; A['lp'] = np.log(A.q)      # ofset = ln q (egit 'lp' sütununu ofset alır)
kes = A[['tarih', 'gi']].drop_duplicates().sort_values('tarih'); orta = kes.tarih.iloc[len(kes) // 2]
Aa, As = A[A.tarih < orta].copy(), A[A.tarih >= orta].copy()
print('=== T230 A: eşleşen koşu %d; ayar %d, sınama %d (bölme %s)' % (A.gi.nunique(), Aa.gi.nunique(), As.gi.nunique(), orta), flush=True)
def skor(M, S):
    out = np.zeros(len(S)); S = S.reset_index(drop=True); pos = 0
    Z = (S[M['cols']].values - M['mu']) / M['sd']; s = M['t'][0] * S.lp.values + Z @ M['t'][1:1 + len(M['cols'])]
    for _, ix in S.groupby('gi', sort=False).indices.items(): out[ix] = np.exp(s[ix] - logsumexp(s[ix]))
    return out
b0 = fit_ab(Aa.assign(q2=Aa.q), 'q', 'q2')[0] + fit_ab(Aa.assign(q2=Aa.q), 'q', 'q2')[1]
As['p0'] = 0.0
for _, ix in As.reset_index(drop=True).groupby('gi', sort=False).indices.items(): pass
def qb(S, b):
    S = S.reset_index(drop=True); out = np.zeros(len(S))
    for _, ix in S.groupby('gi', sort=False).indices.items(): v = b * np.log(S.q.values[ix]); out[ix] = np.exp(v - logsumexp(v))
    return out
As = As.reset_index(drop=True); As['p0'] = qb(As, b0); print('S0: b(q^b) ayarda = %.3f' % b0)
RES = {}
for ad, cols in BL.items():
    M = P.egit(Aa, cols=cols, lam=30.0); As['p3_' + ad] = skor(M, As); RES[ad] = M
    print('  model %-16s α(ln q)=%.3f n_koşu_eğitim %d' % (ad, M['t'][0], M['n_kosu']), flush=True)
W = As[As.kz]
print('\n--- S3−S0 (sınama, kazanan log p, nats/koşu) ---')
for ad in BL:
    x = (np.log(W['p3_' + ad]) - np.log(W.p0)).values; lo, hi = ci(x, W.tarih.values); print('%-18s %+.5f [%+.5f;%+.5f] koşu %d%s' % (ad, x.mean(), lo, hi, len(x), '   <-- ANA' if ad == 'tüm' else ''))
for g_ in ['ABD', 'GAF', 'UK', 'FR', 'DIGER']:
    S = W[W.grup == g_]
    if len(S) >= 40: print('  %-5s koşu %4d  S3−S0 %+.5f' % (g_, len(S), (np.log(S['p3_tüm']) - np.log(S.p0)).mean()))
M = RES['tüm']; print('özellik katsayıları (z başına):', {c: round(float(v), 3) for c, v in zip(M['cols'], M['t'][1:1 + len(M['cols'])])})
# ---- B (betimsel) ----
try:
    Q = senaryo(2.0); Q = yerel_q(Q); Q['kz'] = Q.kazandi == 1; Q['lq'] = np.log(Q.q); Q['lp'] = Q.lq
    gl = sorted(Q.tarih.unique()); cut = gl[int(len(gl) * 0.6)]; Qa, Qs = Q[Q.tarih < cut].copy(), Q[Q.tarih >= cut].reset_index(drop=True)
    Xa = np.c_[np.ones(len(Qa)), np.log(Qa.gs), -Qa.lq]; ya = np.log(Qa.ganyan.values); beta = np.linalg.lstsq(Xa, ya, rcond=None)[0]; s2 = np.var(ya - Xa @ beta)
    Qs['Eg'] = np.exp(np.c_[np.ones(len(Qs)), np.log(Qs.gs), -Qs.lq] @ beta + s2 / 2); Qs['p0'] = qb(Qs, b0); Qs['p3'] = skor(RES['tüm'], Qs)
    print('\n=== B (betimsel): sınama %d koşu' % Qs.gi.nunique())
    for ad, p in (('S0 q^b', Qs.p0), ('S3 q+bilgi', Qs.p3)):
        B = Qs[(p * Qs.Eg > 1.10) & (Qs.gs < 100)]
        if len(B) < 20: print(ad, 'bahis', len(B), '(az)'); continue
        r = getiri(B); lo, hi = ci(r, B.tarih.values); print('%-12s bahis %4d kazanan %3d ROI %.3f [%.3f;%.3f]' % (ad, len(B), B.kz.sum(), r.mean(), lo, hi))
except Exception as e: print('B hata:', repr(e))
print('BİTTİ')
