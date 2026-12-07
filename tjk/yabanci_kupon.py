"""Yabancı koşular: kâğıt üstü kupon üretici (hipotez defteri T219/T220). KANIT DEĞİL, bahis önerisi DEĞİL.
durum  : python -m tjk.yabanci_kupon durum   -> arşivden geçmiş durumu + model katsayıları (data/yabanci_model/durum.pkl, commit EDİLMEZ; Actions cache)
tahmin : python -m tjk.yabanci_kupon tahmin  -> bugünün yabancı koşuları için docs/data/yabanci_kupon.json + data/yabanci_kupon_log/<gün>.csv.gz
Özellik/formül t219_yabanci_model.py ile BİREBİR aynı (K=20, aynı sütunlar, lam=1)."""
import re
import os, sys, json, gzip, pickle, datetime as dt, itertools
import numpy as np, pandas as pd
from scipy.optimize import minimize

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DURUM = os.path.join(KOK, "data", "yabanci_model", "durum.pkl")
CIK = os.path.join(KOK, "docs", "data", "yabanci_kupon.json")
LOG = os.path.join(KOK, "data", "yabanci_kupon_log")
COLS = ['at_n', 'at_res', 'at_pct', 'gap', 'jk_res', 'ba_res', 'kilo_r', 'hnd_r', 'st_r']
K = 20.0
B_YEREL = 1.171   # T229: yerel keskin piyasa varken olasılık = q^b / Σ q^b (ayarda uydurulan b; sınamada q'ya göre +0,0074 nat [+0,0040; +0,0110]); model p2 bu koşularda q'ya bilgi eklemedi
C_YEREL = 0.376   # T224 (ayar yarısında uydurulan; sınama yarısında +0,033 nat [+0,024; +0,042])


def grup_of(yer):
    y = str(yer or '')
    for k, v in (('ABD', 'ABD'), ('Afrika', 'GAF'), ('Krallık', 'UK'), ('Fransa', 'FR'), ('Avustralya', 'AUS')):
        if y.endswith(k): return v
    return 'DIGER'


def _fit(X, gg, y, lam=1.0):
    st = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; cnt = np.diff(np.r_[st, len(gg)])
    mu = X.mean(0); sd = X.std(0) + 1e-9; mu[0] = 0; sd[0] = 1; Z = (X - mu) / sd
    def nll(b):
        s = Z @ b; m = np.maximum.reduceat(s, st); e = np.exp(s - np.repeat(m, cnt)); p = e / np.repeat(np.add.reduceat(e, st), cnt)
        return -(np.log(p[y == 1] + 1e-15)).sum() + lam * (b[1:] ** 2).sum(), -(Z[y == 1].sum(0)) + (Z * p[:, None]).sum(0) + 2 * lam * np.r_[0, b[1:]]
    r = minimize(nll, np.r_[1.0, np.zeros(X.shape[1] - 1)], jac=True, method='L-BFGS-B')
    return r.x, mu, sd


def durum_kur():
    from . import yabanci_temiz as YT
    D = YT.yap()   # arşiv her gün büyür: her kuruluşta taze oku
    D = D[(~D.kosmadi.astype(bool)) & D.ganyan.notna() & (D.ganyan > 1)].copy()
    D['g'] = D.groupby(['tarih', 'hid', 'kosu']).ngroup(); n = D.groupby('g').no.transform('size'); D['kazandi'] = (D.sira == 1).astype(int); w = D.groupby('g').kazandi.transform('sum')
    D = D[(n >= 5) & (w == 1)].copy()
    D['pm'] = (1 / D.ganyan) / D.groupby('g').ganyan.transform(lambda s: (1 / s).sum()); D['lp'] = np.log(D.pm)
    D = D.sort_values(['tarih', 'hid', 'kosu', 'no']).reset_index(drop=True); D['gi'] = D.groupby(['tarih', 'hid', 'kosu']).ngroup(); D['nf'] = D.groupby('gi').no.transform('size')
    at, jk, ba = {}, {}, {}
    F = {c: np.zeros(len(D)) for c in ['at_n', 'at_res', 'at_pct', 'gap', 'jk_res', 'ba_res']}
    for t, S in D.groupby('tarih', sort=True):
        for i, r in zip(S.index, S.itertuples()):
            a = at.get(r.at); j = jk.get(r.jokey); b = ba.get(r.baba)
            if a: F['at_n'][i] = np.log1p(a[0]); F['at_res'][i] = a[1] / (a[0] + K); F['at_pct'][i] = (a[2] + 0.5 * K) / (a[0] + K) - 0.5; F['gap'][i] = min((pd.Timestamp(r.tarih) - pd.Timestamp(a[3])).days, 180) / 30
            else: F['gap'][i] = 6.0
            if j: F['jk_res'][i] = j[1] / (j[0] + K)
            if b and r.baba: F['ba_res'][i] = b[1] / (b[0] + K)
        for r in S.itertuples():
            res = r.kazandi - r.pm; pct = (r.sira - 1) / (r.nf - 1) if r.sira > 0 else 0.5
            for dct, key in ((at, r.at), (jk, r.jokey), (ba, r.baba)):
                if not key: continue
                v = dct.setdefault(key, [0, 0.0, 0.0, r.tarih]); v[0] += 1; v[1] += res; v[2] += pct; v[3] = r.tarih
    for c, v in F.items(): D[c] = v
    D['kilo_r'] = D.kilo - D.groupby('gi').kilo.transform('mean'); D['hnd_r'] = D.hnd - D.groupby('gi').hnd.transform('mean'); D['st_r'] = (D.start / D.nf).fillna(0.5) - 0.5
    D[['kilo_r', 'hnd_r']] = D[['kilo_r', 'hnd_r']].fillna(0)
    b, mu, sd = _fit(D[['lp'] + COLS].values.copy(), D.gi.values, D.kazandi.values.astype(float))
    X0 = D[['lp'] + COLS].values.copy(); X0[:, 0] = 0.0   # piyasasız model (T223): ln(piyasa) çıkarıldı
    bn, mun, sdn = _fit(X0, D.gi.values, D.kazandi.values.astype(float))
    D['grup'] = D.yer.fillna('').map(grup_of); GRP = {}
    for g_, S_ in D.groupby('grup'):   # T225: ülkeye özel model (yalnız ≥2000 koşu; L2 λ=3)
        if S_.gi.nunique() >= 2000: GRP[g_] = _fit(S_[['lp'] + COLS].values.copy(), S_.gi.values, S_.kazandi.values.astype(float), lam=3.0)
    from . import yabanci_p2 as P2
    P2D = P2.kur(D)   # T226: Elo/jokey/antrenör/mesafe-pist özellikleri + 5 adımlı sıralama modeli (tüm veriyle)
    d = {'p2': P2D, 'grp': GRP, 'at': at, 'jk': jk, 'ba': ba, 'b': b, 'mu': mu, 'sd': sd, 'b_np': bn, 'mu_np': mun, 'sd_np': sdn, 'son_gun': D.tarih.max(), 'koşu': int(D.gi.nunique()), 'kuruldu': dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M')}
    os.makedirs(os.path.dirname(DURUM), exist_ok=True); pickle.dump(d, open(DURUM, 'wb'))
    print('durum kuruldu: koşu', d['koşu'], 'son gün', d['son_gun'], 'katsayılar', np.round(b, 3)); return d


def oyun(ST, t, kosu_prog, g, grup=None):
    """kosu_prog: {no:{ad,jokey,baba,kilo,hnd,start}}, g: {no:ganyan}. -> DataFrame (no, g, pm, p1)"""
    nos = [n for n in kosu_prog if g.get(n) and g[n] > 1]
    if len(nos) < 5: return None
    nf = len(nos); R = []
    for n in nos:
        h = kosu_prog[n]; a = ST['at'].get(h['ad']); j = ST['jk'].get(h['jokey']); b = ST['ba'].get(h['baba'])
        R.append(dict(no=n, ad=h['ad'], jokey=h['jokey'], g=g[n],
                      at_n=np.log1p(a[0]) if a else 0.0, at_res=a[1] / (a[0] + K) if a else 0.0, at_pct=(a[2] + 0.5 * K) / (a[0] + K) - 0.5 if a else 0.0,
                      gap=min((pd.Timestamp(t) - pd.Timestamp(a[3])).days, 180) / 30 if a else 6.0, jk_res=j[1] / (j[0] + K) if j else 0.0, ba_res=b[1] / (b[0] + K) if (b and h['baba']) else 0.0,
                      kilo=h['kilo'], hnd=h['hnd'], st=h['start']))
    X = pd.DataFrame(R); X['pm'] = (1 / X.g) / (1 / X.g).sum(); X['lp'] = np.log(X.pm)
    X['kilo_r'] = (X.kilo - X.kilo.mean()).fillna(0); X['hnd_r'] = (X.hnd - X.hnd.mean()).fillna(0); X['st_r'] = (X.st / nf).fillna(0.5) - 0.5
    Z = (X[['lp'] + COLS].values - ST['mu']) / ST['sd']; X['z6'] = Z[:, 1:] @ ST['b'][1:]   # piyasa dışı doğrusal puan (Türk Canlı'daki z6 ile aynı rol)
    s = Z @ ST['b']; e = np.exp(s - s.max()); X['p1'] = e / e.sum()
    X['pc'] = X['p1']   # ülkeye özel model yoksa havuz modeli
    gm = (ST.get('grp') or {}).get(grup)
    if gm is not None:
        bc, muc, sdc = gm; sc = ((X[['lp'] + COLS].values - muc) / sdc) @ bc; ec = np.exp(sc - sc.max()); X['pc'] = ec / ec.sum()
    if 'p2' in ST:   # T226: Türk yöntemli yabancı model (p2) ana model olur; eski T219 p1 'po' olarak kalır (ileriye dönük karşılaştırma)
        try:
            from . import yabanci_p2 as P2
            X['po'] = X['p1']; _p2, _s0 = P2.canli(ST['p2'], X, kosu_prog, grup); X['p1'] = _p2; X['pc'] = _p2; X['z6'] = _s0
        except Exception as ex:
            print('p2 hata (p1 ile devam):', repr(ex)[:120])
    if 'b_np' in ST:
        X0 = X[['lp'] + COLS].values.copy(); X0[:, 0] = 0.0; sn = ((X0 - ST['mu_np']) / ST['sd_np']) @ ST['b_np']; en = np.exp(sn - sn.max()); X['pn'] = en / en.sum()
    return X


def kuponlar(X, M8=None, M10=None):
    """M8: {(a,b): canlı sıralı ikili ödemesi}; M10: {(min,max): canlı ikili ödemesi} (havuz/muhtemel; 12 Aralık'ta kontrol: ödeme = M oranı birebir)."""
    M8 = M8 or {}; M10 = M10 or {}
    p = dict(zip(X.no, X.p1)); nos = list(X.no)
    gan = [dict(no=int(r.no), ad=r.ad, g=float(r.g), p=round(float(r.p1), 4), pm=round(float(r.pm), 4), deger=round(float(r.p1 * r.g), 2), oyna=bool(r.p1 * r.g > 1.10 and r.g < 100), pc=round(float(r.pc), 4), oynac=bool(r.pc * r.g > 1.10 and r.g < 100)) for r in X.itertuples()]
    gan.sort(key=lambda x: -x['p'])
    S = sorted(((i, j, p[i] * p[j] / (1 - p[i])) for i in nos for j in nos if i != j), key=lambda z: -z[2])[:6]
    sirali = []
    for i, j, q in S:
        o = M8.get((int(i), int(j))); sirali.append(dict(a=int(i), b=int(j), p=round(float(q), 4), oran=o, ev=round(float(q * o), 2) if o else None))
    U = {}
    for i, j in itertools.combinations(nos, 2): U[(i, j)] = p[i] * p[j] / (1 - p[i]) + p[j] * p[i] / (1 - p[j])
    ikili = []
    for (i, j), q in sorted(U.items(), key=lambda z: -z[1])[:6]:
        o = M10.get((min(int(i), int(j)), max(int(i), int(j)))); ikili.append(dict(a=int(i), b=int(j), p=round(float(q), 4), oran=o, ev=round(float(q * o), 2) if o else None))
    return gan, sirali, ikili


def _yerel_yukle():
    """docs/data/abd.json (abd_canli, ~4 dk): yerel piyasa (Sporting Life/PMU) oranları; 20 dk'dan eskiyse kullanılmaz."""
    try:
        d = json.load(open(os.path.join(KOK, 'docs', 'data', 'abd.json')))
        g = dt.datetime.strptime(d['guncel'].replace(' UTC', ''), '%Y-%m-%d %H:%M:%S')
        if (dt.datetime.utcnow() - g).total_seconds() > 1200: return []
        return d.get('kosular') or []
    except Exception: return []


def _ad(n): 
    import re
    return re.sub(r'\s*\([A-Za-z]{2,3}\)\s*$', '', str(n or '')).upper().strip()


def _yerel_q(prog, YL):
    """prog: {no:{ad,...}} -> {no: (q, oran)} yerel koşu bulunursa (TJK atlarının ≥%90'ı örtüşür ve hepsinin oranı var)."""
    A = {n: _ad(v['ad']) for n, v in prog.items()}
    if len(A) < 5: return {}
    best = None
    for k in YL:
        B = {_ad(a.get('ad')): a.get('oran') for a in k.get('atlar', [])}
        ov = len(set(A.values()) & set(B)) / len(A)
        if ov >= 0.9 and (best is None or ov > best[0]): best = (ov, B)
    if not best: return {}
    B = best[1]
    try: o = {n: float(B[a]) for n, a in A.items() if B.get(a)}
    except Exception: return {}
    if len(o) != len(A) or any(v <= 1 for v in o.values()): return {}
    z = sum(1 / v for v in o.values()); return {n: (round((1 / v) / z, 4), v) for n, v in o.items()}


def _yerel_uygula(Xd, YQ):
    """T229: yerel oran (q) varsa ve tüm atlar kapsanıyorsa p1/pc = q^b normalize; model p2 'pmod' sütununda kalır (log/ileriye dönük karşılaştırma)."""
    if Xd is None or not YQ: return Xd
    q = {int(n): float(v[0]) for n, v in YQ.items()}
    try:
        if any(int(n) not in q for n in Xd.no): return Xd
        Xd['pmod'] = Xd['p1']; w = np.array([q[int(n)] ** B_YEREL for n in Xd.no]); w = w / w.sum(); Xd['p1'] = w; Xd['pc'] = w
    except Exception as ex: print('yerel uygula hata', repr(ex)[:80])
    return Xd


def _bt(txt):
    """programdaki bahis metninden (üçlü, tabela, sıralı 5'li) oynanıyor mu. Metin boşsa None (bilinmiyor → kupon gösterilir); metin varsa anahtar sözcük aranır."""
    if not (txt or '').strip(): return None, None, None
    u = txt.replace('İ', 'I').replace('ı', 'I').replace('Ü', 'U').replace('ü', 'U').replace('Ç', 'C').replace('ç', 'C').upper()
    # 7 Ara 2026: TJK bahis adı "SIRALI 5 Lİ BAHİS" (betTypeId 61); eski "5'LI" araması bunu bulamayıp sıralı 5'liyi yanlışlıkla 'oynanmıyor' işaretliyordu ("5'Lİ GANYAN" ise başka havuz)
    return ('UCLU' in u), ('TABELA' in u), bool(re.search(r"SIRALI\s*5|5\s*'?\s*LI\s*BAHIS", u))


def _saat_tahmin(T, kn):
    """TJK gün dosyasında saati olmayan koşu: komşu koşu saatleri arasında doğrusal tahmin (gece yarısını aşar)."""
    def dk(x): return int(x[:2]) * 60 + int(x[3:5])
    ks = sorted(T); on = [x for x in ks if x < kn]; so = [x for x in ks if x > kn]
    if not on or not so: return None
    a, b = on[-1], so[0]; ta, tb = dk(T[a]), dk(T[b])
    if tb < ta: tb += 1440
    v = int(round(ta + (tb - ta) * (kn - a) / (b - a))) % 1440
    return '%02d:%02d' % (v // 60, v % 60)


def tahmin():
    from . import yabanci_at as YA, atyapi as A
    ST = pickle.load(open(DURUM, 'rb')) if os.path.exists(DURUM) else None
    if ST is None or 'b_np' not in ST or 'grp' not in ST or 'p2' not in ST: ST = durum_kur()
    _tr = dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(dt.timedelta(hours=3)))
    TJK_GUN = (_tr - dt.timedelta(days=1) if _tr.hour < 6 else _tr).strftime('%Y-%m-%d')   # gece yarısından sonraki ABD koşuları önceki TJK gününe aittir
    t = TJK_GUN
    muh = {}
    try: muh = json.load(open(os.path.join(KOK, 'docs', 'data', 'muh_canli.json')))
    except Exception: pass
    cikti = []; log = []; RX = {}; STARTS = {}; YER = {}
    YB = {}; YLIVE = {}; YBETS = {}; YL = _yerel_yukle(); DIAG = []
    try:
        from .muhtemeller import yurtdisi_saatleri
        YSAAT = yurtdisi_saatleri(TJK_GUN) or {}
    except Exception as ex:
        YSAAT = {}; print('saat hata', repr(ex)[:80])
    F1 = {}
    fy = os.path.join(KOK, 'data', 'yabanci_piyasa', t + '.csv.gz')
    if os.path.exists(fy):
        E = pd.read_csv(fy); E = E[(E.kaynak == 'F') & (E.tip == 1001)].drop_duplicates(['prog', 'kosu', 'no'], keep='last')
        for r in E.itertuples(): F1.setdefault((r.prog, int(r.kosu)), {})[str(int(r.no))] = float(r.oran)
    for h in YA.yabancilar(t, 1.5):
        hid = YA._hid(h)
        PM = {}; PM_ok = False
        try: yar = (YA._get(A.DETAY, 1.5, params={"programId": h["id"]}).get("d") or {}).get("races") or []
        except Exception as ex: print('program hata', hid, repr(ex)[:80]); continue
        for k in yar:
            kn = int(k['number']); m = muh.get(f"{hid.upper()}-{kn}") or {}
            prog = {}
            for a in k.get('horses') or []:
                if not a.get('status', True): continue
                prog[str(a['number'])] = dict(ad=(a.get('name') or '').strip(), jokey=((a.get('jockey') or {}).get('name') or '').strip(),
                                              baba=(((a.get('parents') or {}).get('father') or {}).get('name') or ''), kilo=float(a.get('weight') or np.nan) if a.get('weight') else np.nan,
                                              hnd=float(a.get('handicap') or 0) if str(a.get('handicap') or '').replace('.', '', 1).isdigit() else np.nan, start=float(a.get('start') or np.nan) if a.get('start') else np.nan,
                                              antr=((a.get('coach') or {}).get('name') or '').strip(), yas=(int(__import__('re').match(r'(\d+)y', str(a.get('age') or '')).group(1)) if __import__('re').match(r'(\d+)y', str(a.get('age') or '')) else np.nan),
                                              cir=int(bool((a.get('jockey') or {}).get('apprentice') or a.get('apprenticeFLG'))), mesafe=float(k.get('distance') or np.nan) if str(k.get('distance') or '').replace('.', '', 1).isdigit() else np.nan, pist=k.get('raceCourseType') or '')
            g = {n: v for n, v in (m.get('g') or {}).items() if v}
            try:   # bayat muhtemel (15 dk'dan eski) kullanılmaz: biten koşular listede kalmasın
                if m and (dt.datetime.utcnow() - dt.datetime.strptime(m['utc'], '%Y-%m-%dT%H:%M:%SZ')).total_seconds() > 900: g = {}
            except Exception: pass
            GR = grup_of(h['hippodrome'].get('place'))
            X = oyun(ST, t, prog, g, GR) if m and g else None
            YQ0 = _yerel_q(prog, YL) if YL else {}
            Xf = oyun(ST, t, prog, F1.get((hid, kn), {}), GR) if X is None else None
            Xy = oyun(ST, t, prog, {n_: float(o_) for n_, (q_, o_) in YQ0.items()}, GR) if (X is None and Xf is None and YQ0) else None
            X, Xf, Xy = _yerel_uygula(X, YQ0), _yerel_uygula(Xf, YQ0), _yerel_uygula(Xy, YQ0)   # T229   # 6 Ara 2026: havuz yokken yerel oran (Sporting Life/PMU) ile erken tahmin
            _Xs = None
            try:   # Canlı sekmesi için: oranlardan bağımsız model puanı (z6) + koşu saati + bahis türleri
                Xz = oyun(ST, t, prog, {n: 2.0 for n in prog})
                saat = (YSAAT.get(hid.upper()) or {}).get(kn) or m.get('saat_tr') or k.get('hour')   # 6 Ara 2026: gün dosyasında saati olmayan koşu (Fair Grounds 5) listeden düşüyordu; programın 'hour' alanı TR saatidir
                saat_tah = False
                if not saat: saat = _saat_tahmin(YSAAT.get(hid.upper()) or {}, kn); saat_tah = bool(saat)
                bt = _bt(k.get('bets') or ''); YQ = _yerel_q(prog, YL) if YL else {}
                if Xz is None or not saat: DIAG.append(f'{hid}|{kn} atlandı: model={Xz is not None} saat={saat} at={len(prog)}')
                if Xz is not None and saat:
                    zz = {int(r.no): round(float(r.z6), 4) for r in Xz.itertuples()}
                    z7 = {int(r.no): round(float(np.log(max(r.pn, 1e-9))), 4) for r in Xz.itertuples()} if 'pn' in Xz else {}   # piyasasız puan: oran gelmeden altılı ayağı (T223)
                    if YQ:   # T229 (T224'ün yerine): yerel piyasa varsa puan yalnız yerel orandan
                        for n_, (q_, o_) in YQ.items(): zz[int(n_)] = round(B_YEREL * float(np.log(q_)), 4)   # T229: yerel piyasa varken puan = b·ln q (model puanının yerini alır)
                    YB.setdefault(hid, dict(id=hid, ad=h['hippodrome'].get('place'), kosular=[]))['kosular'].append(dict(
                        kosu=kn, saat=saat, saat_tahmin=saat_tah, mesafe=k.get('distance'), pist=k.get('raceCourseType'), uclu=bt[0], tabela=bt[1], besli=bt[2], bahis=(k.get('bets') or '')[:160],
                        atlar=[dict(no=int(n), at=v['ad'], jokey=v['jokey'], z6=zz.get(int(n), 0.0), z7=z7.get(int(n)), agf=0, kosmaz=False, **({'yq': YQ[n][0], 'yo': YQ[n][1]} if n in YQ else {})) for n, v in sorted(prog.items(), key=lambda z: int(z[0]))]))
                    _Xs, _ks = (X, 'havuz') if X is not None else ((Xf, 'sabit') if Xf is not None else ((Xy, 'yerel') if Xy is not None else (None, None)))
                    if _Xs is not None: YB[hid]['kosular'][-1]['sup'] = [dict(no=int(r.no), at=r.ad, g=float(r.g), p1=round(float(r.p1), 4), pc=round(float(r.pc), 4), grup=GR, kaynak=_ks, m1=bool(r.p1 * r.g > 1.10 and r.g < 100), mc=bool(r.pc * r.g > 1.10 and r.g < 100), ts=bool(r.g >= 15 and r.p1 / r.pm >= 1.5), tg=bool(r.g >= 15 and r.p1 / r.pm >= 1.363)) for r in _Xs.itertuples() if ((r.p1 * r.g > 1.10 or r.pc * r.g > 1.10) and r.g < 100) or (r.g >= 15 and r.p1 / r.pm >= 1.363)]   # T227: ts = Türk tarzı süpriz adayı (ganyan≥15 ve p2/pm≥1,5; F1 %95), tg = geniş (≥1,363; F1 %90)
                    YBETS[f'{hid}|{kn}'] = (k.get('bets') or '')[:300]
                if m and g and Xz is not None:
                    YLIVE[f'{hid}|{kn}'] = dict(g={str(n): float(v) for n, v in g.items()}, utc=m.get('utc'), durum='AÇIK', hv=dict(si=[], ik=[]))
                elif _Xs is not None and Xz is not None:   # erken oran (havuz öncesi): sabit veya yerel oran; istemci 'erken' etiketiyle gösterir
                    YLIVE[f'{hid}|{kn}'] = dict(g={str(int(r.no)): float(r.g) for r in _Xs.itertuples()}, utc=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), durum='AÇIK', hv=dict(si=[], ik=[]), erken=_ks)
            except Exception as ex: print('canlı yapı hata', hid, kn, repr(ex)[:80]); DIAG.append(f'{hid}|{kn} hata {repr(ex)[:120]}')
            Xn = None
            if X is None and Xf is None and Xy is None:   # oran yok: piyasasız model (T223) — yalnız altılı bacağı için
                try:
                    Xn = oyun(ST, t, prog, {n: 2.0 for n in prog})
                    if Xn is not None: Xn['p1'] = Xn['pn']; Xn['pm'] = Xn['pn']
                except Exception: Xn = None
            RX.setdefault(hid, {})[kn] = (X, 'havuz') if X is not None else ((Xf, 'sabit') if Xf is not None else ((Xy, 'yerel') if Xy is not None else ((Xn, 'piyasasız') if Xn is not None else None)))
            YER[hid] = h['hippodrome'].get('place')
            import re as _re
            _b = k.get('bets') or ''   # "2. 6'LI GANYAN bu koşudan başlar": baştaki sayı ALTILININ sırasıdır, koşu numarası bu koşunun kendisi (6 Ara 2026 düzeltme; 903/903 arşiv ödemesiyle doğrulandı)
            if 'bu ko' in _b and "6'LI GANYAN" in _b.split('bu ko')[0]: STARTS.setdefault(hid, set()).add(kn)
            e = dict(yer=h['hippodrome'].get('place'), kosu=kn, saat_tr=m.get('saat_tr'), dk=m.get('dk'), mesafe=k.get('distance'), pist=k.get('raceCourseType'), ad=k.get('groupName') or k.get('typeDescription'))
            if X is None: e['durum'] = 'oran bekleniyor (havuz ganyanı başlamasına ≤12 dk kala gelir)'
            else:
                if not PM_ok:
                    PM_ok = True
                    try:
                        for y in ((YA._get(YA.B1 + 'Probables', 1.5, params={"programId": h["id"]}).get("d") or {}).get("races")) or []:
                            for bb in y.get("bets", []):
                                if int(bb["betTypeId"]) not in (8, 10): continue
                                for pp in bb.get("probables", []):
                                    try: o = float(pp["ganyan"]); n1 = int(pp["runner1"]); n2 = int(pp["runner2"])
                                    except Exception: continue
                                    if o: PM.setdefault((int(y["raceNo"]), int(bb["betTypeId"])), {})[(n1, n2) if int(bb["betTypeId"]) == 8 else (min(n1, n2), max(n1, n2))] = o
                    except Exception as ex: print('Probables hata', hid, repr(ex)[:80])
                if f'{hid}|{kn}' in YLIVE:
                    YLIVE[f'{hid}|{kn}']['hv'] = dict(si=[[a, b, o] for (a, b), o in (PM.get((kn, 8)) or {}).items()], ik=[[a, b, o] for (a, b), o in (PM.get((kn, 10)) or {}).items()])
                e['durum'] = 'hazır'; e['gan'], e['sirali'], e['ikili'] = kuponlar(X, PM.get((kn, 8)), PM.get((kn, 10)))
                for _g in e['gan']: _g['grup'] = GR
                e['atlar'] = [dict(no=int(r.no), ad=r.ad, jokey=r.jokey, g=float(r.g), pm=round(float(r.pm), 4), p=round(float(r.p1), 4), pc=round(float(r.pc), 4), grup=GR) for r in X.sort_values('no').itertuples()]
                e['havuz_cift'] = bool(PM.get((kn, 8)))
                if m.get('dk') is not None and m['dk'] > -3:
                    for r in X.itertuples(): log.append((m.get('utc'), hid, kn, int(r.no), r.ad, float(r.g), float(r.pm), float(r.p1), float(r.pc), GR, float(getattr(r, 'po', r.p1)), float(getattr(r, 'pmod', r.p1))))
            cikti.append(e)
    altili = []
    try:
        from .kupon import kur, ozet
    except Exception as ex:
        kur = None; print('kupon.kur yok', repr(ex)[:80])
    for hid, bs in STARTS.items():
        for b0 in sorted(bs):
            ay = []; ok = True
            for kn in range(b0, b0 + 6):
                v = (RX.get(hid) or {}).get(kn)
                if v is None: ok = False; ay.append(dict(kosu=kn, kaynak=None, sec=[])); continue
                X, kay = v; ay.append(dict(kosu=kn, kaynak=kay, X=X))
            e = dict(yer=YER.get(hid), basla=b0, durum='hazır' if ok and kur else 'oran bekleniyor')
            if ok and kur:
                vs = any(a['kaynak'] == 'piyasasız' for a in ay)   # piyasasız bacak varsa tüm kupon 'favori' modunda (T223 sınamasındaki gibi)
                sec = kur([{str(int(r.no)): (float(r.p1), float(r.pm)) for r in a['X'].itertuples()} for a in ay], 48, 'favori')   # 6 Ara 2026: T221'de C2 (model favori) 111 isabet, M (değer) 23 → yabancı altılı HER ZAMAN 'favori'
                tut = 1.0; leg = []
                for a, ss in zip(ay, sec):
                    X = a['X'].set_index(X_NO := a['X'].no.astype(str)); q = float(sum(X.loc[n, 'p1'] for n in ss)); tut *= q
                    leg.append(dict(kosu=a['kosu'], kaynak=a['kaynak'], sec=[dict(no=int(n), ad=X.loc[n, 'ad'], p=round(float(X.loc[n, 'p1']), 3)) for n in ss]))
                e.update(ayaklar=leg, kombin=int(np.prod([len(x) for x in sec])), tutma=round(tut, 4), piyasasiz=vs)
                STR = []   # Türk otomatik kupon: favori/değer × bütçe 48/192; beklenen getiri ≥ 1,20 → 'önerilir' (modelin kendi tahmini)
                for mod_, B_ in (('favori', 48), ('deger', 48), ('favori', 192), ('deger', 192)):
                    ayd = [{str(int(r.no)): (float(r.p1), float(r.pm)) for r in a_['X'].itertuples()} for a_ in ay]
                    sc_ = kur(ayd, B_, mod_); oz = ozet(ayd, sc_); lg = []
                    for a_, ss_ in zip(ay, sc_):
                        Xi = a_['X'].set_index(a_['X'].no.astype(str))
                        lg.append(dict(kosu=a_['kosu'], kaynak=a_['kaynak'], sec=[dict(no=int(n_), ad=Xi.loc[n_, 'ad'], p=round(float(Xi.loc[n_, 'p1']), 3), g=round(float(Xi.loc[n_, 'g']), 2)) for n_ in sorted(ss_, key=lambda z: -float(Xi.loc[z, 'p1']))]))
                    STR.append(dict(mod=mod_, butce=B_, kombinasyon=int(oz['kombinasyon']), tutma_model=round(oz['tutma_model'], 5), tutma_piyasa=round(oz['tutma_piyasa'], 5), beklenen=round(oz['beklenen_getiri_orani'], 3), oner=bool(oz['beklenen_getiri_orani'] >= 1.20 and not vs), ayaklar=lg))
                e['strat'] = STR
                # Türk 'gen_kapsama' mantığı (7 Kas 2026, Doğan): genişlik ayağın zorluğuna göre — her ayakta kapsama hedefine (HED) ulaşana kadar at, en çok 10; ayak j'de olasılık p^τ_j ile yassılanır
                TAU = [1.0, 1.0, 0.95, 0.90, 0.85, 0.80]; KP = []
                for HED in (0.50, 0.65):
                    ly = []; kb = 1; tb = 1.0; ks = 1; ts = 1.0
                    for j, a_ in enumerate(ay):
                        Xa = a_['X'].copy(); Xa['no'] = Xa.no.astype(int); tj = TAU[min(j, 5)]; w_ = Xa.p1 ** tj; Xa['w'] = w_ / w_.sum()
                        sira = Xa.sort_values('w', ascending=False); cum = 0.0; sc = []
                        for r in sira.head(10).itertuples():
                            if cum >= HED: break
                            sc.append(r); cum += r.w
                        sc = sc or [next(sira.itertuples())]
                        nos = {r.no for r in sc}
                        sup = [r for r in Xa.itertuples() if r.no not in nos and a_['kaynak'] != 'piyasasız' and (r.p1 * r.g > 1.10 or r.pc * r.g > 1.10) and r.g < 100] if 'g' in Xa else []
                        kb *= len(sc); tb *= float(sum(r.p1 for r in sc)); ks *= len(sc) + len(sup); ts *= float(sum(r.p1 for r in sc) + sum(r.p1 for r in sup))
                        ly.append(dict(kosu=a_['kosu'], kaynak=a_['kaynak'], sec=[dict(no=int(r.no), ad=r.ad, p=round(float(r.p1), 3)) for r in sc],
                                       sup=[dict(no=int(r.no), ad=r.ad, p=round(float(r.p1), 3), g=float(r.g), m1=bool(r.p1 * r.g > 1.10), mc=bool(r.pc * r.g > 1.10)) for r in sup]))
                    KP.append(dict(mod='kapsama', hed=HED, ayaklar=ly, kombin=int(kb), tutma=round(tb, 5), kombin_sup=int(ks), tutma_sup=round(ts, 5)))
                e['kuponlar'] = KP
            else:
                e['ayaklar'] = [dict(kosu=a['kosu'], kaynak=a['kaynak'], sec=[]) for a in ay]
            altili.append(e)
    try:   # İLERİYE DÖNÜK ÖLÇÜM: ilk ayak başlamadan önceki SON altılı kuponu dondurulur (data/yabanci_altili_log/<gün>.json); sonuçla değerlendirme ayrı betikte
        _trn = _tr.replace(tzinfo=None); AL = os.path.join(KOK, 'data', 'yabanci_altili_log'); os.makedirs(AL, exist_ok=True); fa = os.path.join(AL, t + '.json')
        old = json.load(open(fa)) if os.path.exists(fa) else {}
        for e in altili:
            if e.get('durum') != 'hazır' or not e.get('kuponlar'): continue
            sa = next((z['saat'] for z in (YB.get(next((h_ for h_, v_ in YER.items() if v_ == e['yer']), None), {}).get('kosular') or []) if z['kosu'] == e['basla']), None)
            if not sa: continue
            hh, mm = int(sa[:2]), int(sa[3:5]); dl = dt.datetime.strptime(t, '%Y-%m-%d').replace(hour=hh, minute=mm) + (dt.timedelta(days=1) if hh < 6 else dt.timedelta())
            key = f"{e['yer']}|{e['basla']}"
            if old.get(key, {}).get('donuk'): continue
            old[key] = dict(yer=e['yer'], basla=e['basla'], ilk_saat=sa, donuk=bool(_trn >= dl - dt.timedelta(minutes=1)), uretim=_trn.strftime('%H:%M'), kuponlar=e['kuponlar'], strat=e.get('strat'), favori48=dict(ayaklar=e.get('ayaklar'), kombin=e.get('kombin'), tutma=e.get('tutma')))
        json.dump(old, open(fa, 'w'), ensure_ascii=False, separators=(',', ':'))
    except Exception as ex: print('altılı log hata', repr(ex)[:120])
    for _h, _v in YB.items(): _v['altili'] = sorted(STARTS.get(_h, []))
    hazir = sum(1 for e in cikti if e['durum'] == 'hazır')
    os.makedirs(os.path.dirname(CIK), exist_ok=True)
    json.dump(dict(guncel=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), tarih=t, model_gunu=ST['son_gun'], kosular=cikti, altili=altili,
                   not_='KÂĞIT ÜSTÜ gözlem: kanıt değildir, bahis önerisi değildir (hipotez defteri T219/T220).'), open(CIK, 'w'), ensure_ascii=False, separators=(',', ':'))
    try:
        b0 = float(ST['b'][0] / ST['sd'][0])
        json.dump(dict(tarih=t, guncel=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), w0=round(b0, 4), hipodromlar=[dict(v, kosular=sorted(v['kosular'], key=lambda z: z['kosu'])) for v in YB.values()], live=YLIVE, bets=YBETS, tani=DIAG[:40]),
                  open(os.path.join(os.path.dirname(CIK), 'yabanci_bugun.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    except Exception as ex: print('yabanci_bugun yazılamadı', repr(ex)[:100])
    if log:
        os.makedirs(LOG, exist_ok=True); y = os.path.join(LOG, t + '.csv.gz')
        N = pd.DataFrame(log, columns=['utc', 'hid', 'kosu', 'no', 'ad', 'g', 'pm', 'p1', 'pc', 'grup', 'po', 'pmod'])
        if os.path.exists(y):
            E = pd.read_csv(y); k = set(zip(N.hid, N.kosu)); E = E[[(a, b) not in k for a, b in zip(E.hid, E.kosu)]]; N = pd.concat([E, N])   # yarış başına SON görüntü
        N.to_csv(y, index=False)
    print('koşu', len(cikti), 'kupon hazır', hazir, 'log satır', len(log))


if __name__ == '__main__':
    {'durum': durum_kur, 'tahmin': tahmin}[sys.argv[1]]()
