"""Yabancı model p2 (T226: Türk g1v3 yöntemi). Ön kayıt + sonuç: data/analiz/hipotez_defteri.md 'T226'.
5 adımlı sıralama olabilirliği; özellikler: T219'un 9'u + Elo + jokey/antrenör gücü + at×jokey/antrenör artığı + mesafe/pist uyumu + yaş + çırak + alan + ln(pm)² + ln(pm)×ülke.
Burada deney betiğiyle (data/analiz/t226_yabanci_turk_modeli.py) AYNI mantık; canlıda yalnız durum (state) ile tek koşu hesaplanır."""
import collections
import numpy as np, pandas as pd
from scipy.optimize import minimize

COLS = ['at_n', 'at_res', 'at_pct', 'gap', 'jk_res', 'ba_res', 'kilo_r', 'hnd_r', 'st_r']
GR = ['GAF', 'UK', 'FR', 'AUS', 'DIGER']
BLOK_ELO = ['f_elo', 'f_rak3']; BLOK_JT = ['f_jel', 'f_tel', 'aj_res', 'an_res']; BLOK_MP = ['md_res', 'ps_res', 'yas_r']
FEAT = COLS + BLOK_ELO + BLOK_JT + BLOK_MP + ['cir', 'nf_', 'lp2'] + ['lpx_' + g for g in GR]
KR = 20.0; KH, KJ, KT = 0.6, 0.1, 0.1


def mesafe_kovasi(m):
    m = float(m) if m == m else 1400.0
    return 0 if m < 1200 else 1 if m < 1600 else 2 if m < 2000 else 3


def _sh(d, key):
    v = d.get(key); return v[1] / (v[0] + KR) if v else 0.0


def ozellik_kur(D):
    """D: T219 filtreli tablo (gi, tarih, at, jokey, antr, yas, cir, mesafe, pist, sira, kazandi, pm, lp, nf, grup ... + COLS). Özellik sütunlarını D'ye ekler, son durumu döndürür."""
    D['mb'] = np.select([D.mesafe < 1200, D.mesafe < 1600, D.mesafe < 2000], [0, 1, 2], 3)
    D['yas_r'] = (D.yas - D.groupby('gi').yas.transform('mean')).fillna(0.0); D['nf_'] = D.nf.astype(float); D['lp2'] = D.lp ** 2
    for g in GR: D['lpx_' + g] = D.lp * (D.grup == g)
    n = len(D); F = {c: np.zeros(n) for c in ['f_elo', 'f_rak3', 'f_jel', 'f_tel', 'aj_res', 'an_res', 'md_res', 'ps_res']}
    RH, RJ, RT = {}, {}, {}; HIST = collections.defaultdict(list); AJ = {}; AN = {}; MD = {}; PS = {}
    tar = D.tarih.values; gi = D.gi.values
    gun_idx = pd.Series(np.arange(n)).groupby(tar).apply(lambda x: (x.min(), x.max() + 1))
    at_ = D['at'].astype(str).values; jk_ = D.jokey.astype(str).values; an_ = D.antr.astype(str).values
    sira_ = D.sira.values; kaz_ = D.kazandi.values; pm_ = D.pm.values; mb_ = D.mb.values; ps_ = D.pist.astype(str).values
    for t, (i0, i1) in gun_idx.items():
        g_ = gi[i0:i1]; bas = np.r_[0, np.nonzero(np.diff(g_))[0] + 1, len(g_)]
        kos = [list(range(i0 + a, i0 + b)) for a, b in zip(bas[:-1], bas[1:])]; upd = []
        for idx in kos:
            h = np.array([RH.get(at_[i], 0.0) for i in idx]); j = np.array([RJ.get(jk_[i], 0.0) for i in idx]); tt = np.array([RT.get(an_[i], 0.0) for i in idx])
            for q, i in enumerate(idx):
                F['f_elo'][i] = h[q] - h.mean(); hh = HIST[at_[i]][-3:]; F['f_rak3'][i] = np.mean(hh) if hh else 0.0
                F['f_jel'][i] = j[q] - j.mean(); F['f_tel'][i] = tt[q] - tt.mean()
                F['aj_res'][i] = _sh(AJ, (at_[i], jk_[i])); F['an_res'][i] = _sh(AN, an_[i]); F['md_res'][i] = _sh(MD, (at_[i], mb_[i])); F['ps_res'][i] = _sh(PS, (at_[i], ps_[i]))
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
            dl = (S.sum(1) - E.sum(1)) / (m - 1); hr = h[ok]
            for qq, q in enumerate(ok):
                i = idx[q]; HIST[at_[i]].append((hr.sum() - hr[qq]) / (m - 1))
                RH[at_[i]] = RH.get(at_[i], 0.0) + KH * dl[qq]; RJ[jk_[i]] = RJ.get(jk_[i], 0.0) + KJ * dl[qq]; RT[an_[i]] = RT.get(an_[i], 0.0) + KT * dl[qq]
    for c, v in F.items(): D[c] = v
    return dict(RH=RH, RJ=RJ, RT=RT, HIST={k: v[-3:] for k, v in HIST.items()}, AJ=AJ, AN=AN, MD=MD, PS=PS)


def _steps(s, gam, nstep):
    N = len(s); idx = np.arange(N); mask = s > -1e8; L = 0.0; ds = np.zeros_like(s); dg = np.zeros(nstep - 1)
    for j in range(nstep):
        z = np.where(mask, gam[j] * s, -1e30); z -= z.max(1, keepdims=True); e = np.exp(z); p = e / e.sum(1, keepdims=True)
        L += -np.log(p[idx, j] + 1e-12).sum(); d = p.copy(); d[idx, j] -= 1; ds += gam[j] * d
        if j: dg[j - 1] = (d * np.where(mask, s, 0)).sum()
        mask[idx, j] = False
    return L, ds, dg


def _pad(S, cols):
    groups = [g.sort_values('sira') for _, g in S.groupby('gi', sort=False)]; Mx = max(len(g) for g in groups); N = len(groups)
    LM = np.full((N, Mx), -1e9); X = np.zeros((N, Mx, len(cols)))
    for k, g in enumerate(groups):
        m = len(g); LM[k, :m] = g.lp.values; X[k, :m] = g[cols].values
    return LM, X


def egit(tr, cols=FEAT, adim=5, lam=30.0, t0=None):
    ok = [gk for gk, g in tr.groupby('gi', sort=False) if len(g) >= 6 and sorted(g.sira.values)[:adim] == list(range(1, adim + 1))]
    LM, X = _pad(tr[tr.gi.isin(ok)], cols); NJ = len(cols); msk = LM > -1e8
    mu = X[msk].mean(0); sd = X[msk].std(0) + 1e-9; Z = np.where(msk[..., None], (X - mu) / sd, 0.0)

    def f(t):
        s = np.where(msk, t[0] * LM + Z @ t[1:1 + NJ], -1e9); L, ds, dg = _steps(s, np.r_[1.0, t[1 + NJ:]], adim)
        g = np.r_[(ds * LM.clip(-50, 0)).sum(), np.einsum('nm,nmk->k', ds, Z) + 2 * lam * t[1:1 + NJ], dg]
        return L + lam * (t[1:1 + NJ] @ t[1:1 + NJ]), g
    if t0 is None: t0 = np.r_[1.0, np.zeros(NJ), np.ones(adim - 1)]
    r = minimize(f, t0, jac=True, method='L-BFGS-B', options={'maxiter': 300})
    return dict(t=r.x, mu=mu, sd=sd, cols=list(cols), n_kosu=len(ok))


def kur(D):
    """D üzerinde özellikleri hesaplar, modeli tüm veriyle eğitir; canlı durumu döndürür."""
    S = ozellik_kur(D); M = egit(D); M['S'] = S; return M


def canli(M, X, prog, grup):
    """X: oyun() tablosu (COLS ve lp, pm dahil); prog: {no:{ad,jokey,antr,yas,cir,mesafe,pist}}. -> p2 (X.no sırasıyla)."""
    S = M['S']; nf = len(X)
    ad = [prog[n]['ad'] for n in X.no]; jk = [prog[n]['jokey'] for n in X.no]; an = [str(prog[n].get('antr') or '') for n in X.no]
    ps = [str(prog[n].get('pist') or '') for n in X.no]; mb = [mesafe_kovasi(prog[n].get('mesafe')) for n in X.no]
    h = np.array([S['RH'].get(a, 0.0) for a in ad]); j = np.array([S['RJ'].get(a, 0.0) for a in jk]); tt = np.array([S['RT'].get(a, 0.0) for a in an])
    yas = np.array([float(prog[n].get('yas') or np.nan) for n in X.no], float)
    Q = X.copy()
    Q['f_elo'] = h - h.mean(); Q['f_rak3'] = [np.mean(S['HIST'][a]) if S['HIST'].get(a) else 0.0 for a in ad]
    Q['f_jel'] = j - j.mean(); Q['f_tel'] = tt - tt.mean()
    Q['aj_res'] = [_sh(S['AJ'], (a, b)) for a, b in zip(ad, jk)]; Q['an_res'] = [_sh(S['AN'], a) for a in an]
    Q['md_res'] = [_sh(S['MD'], (a, b)) for a, b in zip(ad, mb)]; Q['ps_res'] = [_sh(S['PS'], (a, b)) for a, b in zip(ad, ps)]
    Q['yas_r'] = np.nan_to_num(yas - np.nanmean(yas)) if np.isfinite(yas).any() else 0.0
    Q['cir'] = [int(bool(prog[n].get('cir'))) for n in X.no]; Q['nf_'] = float(nf); Q['lp2'] = Q.lp ** 2
    for g in GR: Q['lpx_' + g] = Q.lp * (1.0 if grup == g else 0.0)
    t = M['t']; cols = M['cols']; NJ = len(cols)
    s0 = ((Q[cols].values - M['mu']) / M['sd']) @ t[1:1 + NJ]
    s = t[0] * Q.lp.values + s0; e = np.exp(s - s.max())
    return e / e.sum(), s0
