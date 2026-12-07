"""T229. PYTHONPATH=. python3 data/analiz/t229_sentez_ve_kapanis.py  (ön kayıt: hipotez_defteri.md T229)"""
import re
src8 = open('data/analiz/t228_oynanabilir_oran.py').read().split("print('=== T228")[0]
exec(src8)      # D, P2, M, Te, snap, softmax_p, ode, getiri, ci, senaryo (T228 ile aynı)
from scipy.optimize import minimize
# ---- yerel oran (T224 ile aynı eşleştirme) ----
def dec(o):
    try:
        if str(o).upper() in ('EVS', 'EVENS'): return 2.0
        return float(o)
    except Exception: return np.nan
L = {}
for f in glob.glob('data/yabanci_sl/*.csv.gz'):
    S = pd.read_csv(f); S = S[S.oran_son.notna()]
    for (t_, sid), g in S.groupby(['tarih', 'sl_id']): L.setdefault(t_, []).append(('sl', dict(zip(g['at'].astype(str).str.upper().str.strip(), g.oran_son.astype(float)))))
for f in glob.glob('data/abd_oto/*.json'):
    t_ = f.split('/')[-1][:-5]
    for k, v in json.load(open(f)).items():
        d = {str(a['ad']).upper().strip(): dec(a.get('oran')) for a in v.get('atlar', []) if a.get('ad')}
        if len(d) >= 3: L.setdefault(t_, []).append(('oto', d))
def yerel_q(X):
    X = X.copy(); X['ad'] = X['at'].astype(str).str.replace(r'\s*\([A-Z]{2,3}\)\s*$', '', regex=True).str.strip().str.upper(); rows = []
    for gi_, g in X.groupby('gi', sort=False):
        t_ = g.tarih.iloc[0]; A = set(g.ad)
        if len(A) < 5: continue
        best = None
        for dd in (t_, (pd.Timestamp(t_) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), (pd.Timestamp(t_) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')):
            for sr, Bq in L.get(dd, []):
                ov = len(A & set(Bq)) / len(A)
                if ov >= 0.9 and (best is None or ov > best[0]): best = (ov, Bq)
        if not best: continue
        if any(not (best[1].get(a, np.nan) > 1) for a in g.ad): continue
        o = np.array([best[1][a] for a in g.ad]); rows.append(g.assign(q=(1 / o) / (1 / o).sum()))
    return pd.concat(rows).reset_index(drop=True)
def fit_ab(S, c1, c2):
    gg = S.gi.values; st = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; cnt = np.diff(np.r_[st, len(gg)]); x1 = np.log(S[c1].values); x2 = np.log(S[c2].values); w = S.kz.values
    def nll(ab):
        s = ab[0] * x1 + ab[1] * x2; m = np.repeat(np.maximum.reduceat(s, st), cnt); e = np.exp(s - m); lse = np.log(np.add.reduceat(e, st)) + np.maximum.reduceat(s, st)
        return -(s[w].sum() - lse.sum())
    return minimize(nll, [0.5, 0.5], method='Nelder-Mead').x
def blend(S, ab, c1, c2):
    gg = S.gi.values; st = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; cnt = np.diff(np.r_[st, len(gg)]); s = ab[0] * np.log(S[c1].values) + ab[1] * np.log(S[c2].values)
    e = np.exp(s - np.repeat(np.maximum.reduceat(s, st), cnt)); return e / np.repeat(np.add.reduceat(e, st), cnt)
# ================= A =================
TT = pd.read_pickle('/tmp/t226_T.pkl'); TT = TT[TT.tarih >= '2025-10-01'].reset_index(drop=True); TT['kz'] = TT.kazandi == 1
A = yerel_q(TT); A['kz'] = A.kazandi == 1
print('=== T229 A: eşleşen koşu %d, at %d, %s' % (A.gi.nunique(), len(A), A.groupby('grup').gi.nunique().to_dict()), flush=True)
gun = sorted(A.tarih.unique()); kes = A[['tarih', 'gi']].drop_duplicates().sort_values('tarih'); orta = kes.tarih.iloc[len(kes) // 2]
Aa, As = A[A.tarih < orta].copy(), A[A.tarih >= orta].copy()
ab = fit_ab(Aa, 'p2', 'q'); print('bölme günü %s; ayar koşu %d, sınama koşu %d; a(ln p2)=%.3f b(ln q)=%.3f' % (orta, Aa.gi.nunique(), As.gi.nunique(), ab[0], ab[1]))
As['pb'] = blend(As, ab, 'p2', 'q'); W = As[As.kz]
for ad, x in (('S2(karışım)−S0(q)', np.log(W.pb) - np.log(W.q)), ('S2(karışım)−S1(p2)', np.log(W.pb) - np.log(W.p2)), ('S0(q)−S1(p2)', np.log(W.q) - np.log(W.p2))):
    x = x.values; lo, hi = ci(x, W.tarih.values); print('%-22s %+.5f [%+.5f;%+.5f]  koşu %d' % (ad, x.mean(), lo, hi, len(x)))
for g_ in ['ABD', 'GAF', 'UK', 'FR', 'AUS', 'DIGER']:
    S = W[W.grup == g_]
    if len(S) >= 40: print('  %-5s koşu %4d  karışım−q %+.5f  karışım−p2 %+.5f' % (g_, len(S), (np.log(S.pb) - np.log(S.q)).mean(), (np.log(S.pb) - np.log(S.p2)).mean()))
# ================= B =================
Q = senaryo(2.0); Q = yerel_q(Q); Q['kz'] = Q.kazandi == 1; Q['lq'] = np.log(Q.q)
print('\n=== T229 B: görüntü(dk≥2)+yerel q eşleşen koşu %d, at %d, gün %d' % (Q.gi.nunique(), len(Q), Q.tarih.nunique()), flush=True)
gl = sorted(Q.tarih.unique()); cut = gl[int(len(gl) * 0.6)]; Qa, Qs = Q[Q.tarih < cut].copy(), Q[Q.tarih >= cut].copy()
print('ayar: %d gün/%d koşu; sınama (≥%s): %d gün/%d koşu' % (Qa.tarih.nunique(), Qa.gi.nunique(), cut, Qs.tarih.nunique(), Qs.gi.nunique()))
Xa = np.c_[np.ones(len(Qa)), np.log(Qa.gs), -Qa.lq]; ya = np.log(Qa.ganyan.values); beta = np.linalg.lstsq(Xa, ya, rcond=None)[0]; s2 = np.var(ya - Xa @ beta)
Xs = np.c_[np.ones(len(Qs)), np.log(Qs.gs), -Qs.lq]; ys = np.log(Qs.ganyan.values)
print('kapanış regresyonu: ln g_kap = %.3f + %.3f·ln g_görüntü + %.3f·ln(1/q); artık sd %.3f' % (beta[0], beta[1], beta[2], np.sqrt(s2)))
print('sınama |log hata|: naif (g_kap=g_görüntü) %.3f ; regresyon %.3f' % (np.abs(ys - np.log(Qs.gs)).mean(), np.abs(ys - Xs @ beta).mean()))
sst = ((ys - ys.mean()) ** 2).sum(); print('sınama R²: naif %.3f ; regresyon %.3f' % (1 - ((ys - np.log(Qs.gs)) ** 2).sum() / sst, 1 - ((ys - Xs @ beta) ** 2).sum() / sst))
Qa['pq'] = Qa.ps; Qs['pq'] = Qs.ps
ab2 = fit_ab(Qa, 'ps', 'q'); print('p_hat = softmax(%.3f·ln ps + %.3f·ln q)' % tuple(ab2))
Qs['ph'] = blend(Qs, ab2, 'ps', 'q'); Qs['Eg'] = np.exp(Xs @ beta + s2 / 2)
KURAL = {'T228 kuralı (ps × görüntü g > 1,10)': (Qs.ps * Qs.gs > 1.10) & (Qs.gs < 100),
         'karışım p_hat × görüntü g > 1,10': (Qs.ph * Qs.gs > 1.10) & (Qs.gs < 100),
         'ps × tahmini E[g_kap] > 1,10': (Qs.ps * Qs.Eg > 1.10) & (Qs.gs < 100),
         'ANA: p_hat × E[g_kap] > 1,10': (Qs.ph * Qs.Eg > 1.10) & (Qs.gs < 100)}
for ad, mk in KURAL.items():
    B = Qs[mk]
    if len(B) < 20: print('%-40s bahis %d (az)' % (ad, len(B))); continue
    r = getiri(B); lo, hi = ci(r, B.tarih.values); print('%-40s bahis %4d kazanan %3d ROI %.3f [%.3f;%.3f] en büyük %.1f | görüntü→kapanış log yön %+.3f' % (ad, len(B), B.kz.sum(), r.mean(), lo, hi, r.max(), np.log(B.ganyan / B.gs).mean()), flush=True)
print('BİTTİ')
