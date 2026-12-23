"""T265 değer kuralı (ön kayıt: hipotez_defteri 2026-12-23). Çıktı: t265_sonuc.txt"""
import sys, glob, os, datetime as dt
KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(KOK); sys.path.insert(0, KOK)
import numpy as np, pandas as pd
from scipy.optimize import minimize
from tjk import golge as GL, elo as EL, g1 as G, g1v3 as V
from tjk.ozellik import hazirla
from tjk.calistir import yukle_model
K3 = ["tarih", "hipodrom", "kosu"]; M = yukle_model(); FE = M["feat"] + GL.EK + GL.LPEK + EL.EXTRA_FEAT; NJ = len(FE)


def rejim_temiz(T):
    """Σ1/g günlük medyanı (tekrarsız koşular, ±3 gün) = o günün oran toplamı R. Ekür ayıklama ve temizlik R'ye göre."""
    T = T.copy(); T["ham"] = 1 / T.ganyan; T["dup"] = T.duplicated(K3 + ["ganyan"], keep=False)
    k = T.groupby(K3).agg(ps=("ham", "sum"), dup=("dup", "any")).reset_index(); q = k[~k.dup]
    gun = pd.to_datetime(q.tarih); med = q.groupby("tarih").ps.median(); idx = pd.to_datetime(med.index); R = {}
    for t in sorted(T.tarih.unique()):
        x = pd.Timestamp(t); y = med.values[np.abs((idx - x).days) == 0]
        w = q.ps.values[np.abs((gun - x).dt.days) <= (0 if len(y) and (q.tarih == t).sum() >= 4 else 3)]
        R[t] = float(np.median(w)) if len(w) else 1.44
    out = []
    for key, g in T.groupby(K3, sort=False):
        r = R[key[0]]; p = g.ham.values.copy(); top = p.sum()
        if top > r + .05 and g.dup.any():
            for o in sorted(g.ganyan[g.dup].unique()):
                ix = np.where(g.ganyan.values == o)[0]; n = len(ix); c = 0
                while n - c > 1 and top > r + .05:
                    top -= 1 / o; c += 1
                if c:
                    p[ix] = (n - c) / n / o
                if top <= r + .05:
                    break
        out.append((g.index.values, p / p.sum(), np.full(len(p), p.sum() / r * 1.45), np.full(len(p), r)))
    ix = np.concatenate([o[0] for o in out])
    for j, c in ((1, "p_piyasa"), (2, "pst"), (3, "R")):
        T.loc[ix, c] = np.concatenate([o[j] for o in out])
    T["p_ham"] = T.p_piyasa * T.pst                       # hazirla süzgeci (1,3–1,6) artık R'ye göre çalışır
    return T.drop(columns=["ham", "dup", "pst"])


def ozd(T):
    d = GL.MS.ekle(hazirla(T, GL._oku("program"), M)); d["f_lp2"] = np.log(d.p_piyasa.clip(lower=1e-6)) ** 2
    d = EL.ekle(d); d["tarih"] = d.tarih.astype(str); return d


T0 = GL._oku("temiz"); T0["tarih"] = T0.tarih.astype(str); T0 = T0.drop_duplicates(K3 + ["no"]).reset_index(drop=True)
T1 = rejim_temiz(T0); d0 = ozd(T0); d1 = ozd(T1)
print("temiz koşu: eski", d0.groupby(K3).ngroups, "yeni", d1.groupby(K3).ngroups, flush=True)
RR = T1.groupby(K3).R.first().to_dict()
Z = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("data/zengin/*.csv.gz"))]).drop_duplicates(K3 + ["no"]); AG = {(str(k[0]), k[1], k[2]): dict(zip(g.no.astype(int), g.agf_son)) for k, g in Z.groupby(K3)}
SAT = {}
for r in G._satirlar():
    SAT.setdefault((r["tarih"], r["hipodrom"], int(r["kosu"])), []).append(r)


def kur(d, yeni):
    JD = {k: (g.no.astype(int).values, np.nan_to_num(g[FE].values.astype(float)), g.lp.values) for k, g in d.groupby(K3, sort=False)}
    H, J, AJ, R = {}, {}, {}, []
    for key in sorted(SAT):
        ok = [r for r in SAT[key] if r["kosmadi"] != "True" and G._fl(r["ganyan"], 0) > 1 and G._fl(r["sira"], 0) > 0]; n = len(ok)
        if n < 4:
            continue
        ok.sort(key=lambda r: G._fl(r["sira"])); s = [G._fl(r["sira"]) for r in ok]
        tam = n >= 6 and s[:5] == [1., 2., 3., 4., 5.]; tek = s[0] == 1 and s[1] != 1
        inv = np.array([1 / G._fl(r["ganyan"]) for r in ok]); pm = inv / inv.sum(); gun = dt.date.fromisoformat(key[0]).toordinal(); nos = [int(G._fl(r["no"], 0)) for r in ok]; q = JD.get(key)
        o = None
        if q is not None:
            ix = {a: i for i, a in enumerate(q[0])}
            if all(a in ix for a in nos):
                o = [ix[a] for a in nos]
        if o is not None and yeni:
            l = q[2][o]; e = np.exp(l - l.max()); pm = e / e.sum()
        if tam and o is not None:
            a = AG.get(key, {}); ag = np.array([a.get(x, np.nan) for x in nos], float)
            ag = np.log(np.maximum(ag, .05) / np.maximum(ag, .05).sum()) if np.isfinite(ag).all() and ag.sum() > 50 else None
            R.append((key, np.log(pm), G._oz(H, J, AJ, ok, pm, gun), q[1][o], ag, np.array([G._fl(r["ganyan"]) for r in ok])))
        if not (tek if yeni else tam):
            continue
        for i, r in enumerate(ok):
            pct = 1 - (s[i] - 1) / (n - 1); win = float(i == 0)
            H.setdefault(r["at"], []).append((gun, pct, win - pm[i])); j = J.setdefault(r["jokey"], [0, 0.]); j[0] += 1; j[1] += win - pm[i]
            a = AJ.setdefault((r["at"], r["jokey"]), [0, 0.]); a[0] += 1; a[1] += win - pm[i]
    N = len(R); m = max(len(r[1]) for r in R); L = np.full((N, m), -1e9); X = np.zeros((N, m, 9)); XJ = np.zeros((N, m, NJ))
    for k, r in enumerate(R):
        n = len(r[1]); L[k, :n] = r[1]; X[k, :n] = r[2]; XJ[k, :n] = r[3]
    return dict(key=[r[0] for r in R], t=np.array([r[0][0] for r in R]), L=L, X=X, XJ=XJ, ag=[r[4] for r in R], g=[r[5] for r in R])


def fit(S, tr, hl=None, D=None, l2=30., lj=50.):
    LM, X, XJ = S["L"][tr], S["X"][tr], S["XJ"][tr]; k = LM > -1e8; mu = XJ[k].mean(0); sd = XJ[k].std(0) + 1e-9
    P = np.concatenate([np.where(k, LM, 0)[..., None], X, np.where(k[..., None], (XJ - mu) / sd, 0)], 2); Pf = P.reshape(-1, P.shape[2]); reg = np.r_[0, np.full(9, l2), np.full(NJ, lj)]; N = len(LM); ix = np.arange(N)
    w = np.ones(N) if hl is None else .5 ** (((pd.Timestamp(D) - pd.to_datetime(pd.Series(S["t"][tr]))).dt.days.values) / hl)

    def f(t):
        th = t[:-4]; gm = np.r_[1., t[-4:]]; s = np.where(k, (Pf @ th).reshape(k.shape), -1e9); mk = k.copy(); L = 0; ds = np.zeros_like(s); dg = np.zeros(4)
        for j in range(5):
            z = np.where(mk, gm[j] * s, -1e30); z -= z.max(1, keepdims=True); e = np.exp(z); p = e / e.sum(1, keepdims=True); L -= (w * np.log(p[ix, j] + 1e-12)).sum(); p[ix, j] -= 1; p *= w[:, None]; ds += gm[j] * p
            if j:
                dg[j - 1] = (p * np.where(mk, s, 0)).sum()
            mk[ix, j] = False
        return L + reg @ (th * th), np.r_[Pf.T @ ds.ravel() + 2 * reg * th, dg]
    r = minimize(f, np.r_[1., np.zeros(9 + NJ), np.ones(4)], jac=True, method="L-BFGS-B", options={"maxiter": 400}); print("  fit", int(tr.sum()), r.nit, r.message[:12], flush=True); return r.x, mu, sd


def skor(S, c):
    t, mu, sd = c; k = S["L"] > -1e8; zz = np.where(k, S["X"] @ t[1:10] + ((S["XJ"] - mu) / sd) @ t[10:-4], 0); return np.where(k, t[0] * S["L"] + zz, -1e9), zz, np.r_[1., t[-4:]]


def kayip(s, gm):
    mk = s > -1e8; o = []
    for j in range(5):
        z = np.where(mk, gm[j] * s, -1e30); z -= z.max(1, keepdims=True); e = np.exp(z); o.append(np.log(e[:, j] / e.sum(1))); mk[:, j] = False
    return o[0], sum(o)


rng = np.random.default_rng(258)


def ci(x, g, a=5.):
    q = pd.DataFrame({"x": x, "g": g}).groupby("g").x.agg(["sum", "size"]).values; b = rng.integers(0, len(q), (5000, len(q))); z = q[b, 0].sum(1) / q[b, 1].sum(1); return "%+.4f [%+.4f; %+.4f] n=%d" % (q[:, 0].sum() / q[:, 1].sum(), *np.percentile(z, [a / 2, 100 - a / 2]), q[:, 1].sum())


S1 = kur(d1, True); SS = S1
has = np.array([a is not None for a in SS["ag"]])
def sat(i, zz, tip):
    n = len(SS["g"][i]); l = SS["L"][i, :n]; a = SS["ag"][i]; z = zz[i, :n]; return {"kap": np.c_[l, l * l, z], "kap+agf": np.c_[l, l * l, a, z], "agf": np.c_[a, a * a, z], "yalniz kap": np.c_[l, l * l], "yalniz agf": np.c_[a, a * a], "yalniz ikisi": np.c_[l, l * l, a]}[tip]
def fit2(Xs):
    def f(b):
        L = (b @ b) * .5; g = b.copy()
        for x in Xs:
            s = x @ b; s -= s.max(); p = np.exp(s); p /= p.sum(); L -= np.log(p[0]); g += p @ x - x[0]
        return L, g
    return minimize(f, np.r_[1., np.zeros(Xs[0].shape[1] - 1)], jac=True, method="L-BFGS-B").x


import json, itertools, heapq
KT = json.load(open("data/analiz/t263_katsayi.json"))

MUH = {}
for f in glob.glob("data/muh_gecmis/2026*.json"):
    t = os.path.basename(f)[:10]
    for k, v in json.load(open(f)).items():
        h, kn = k.rsplit("-", 1); MUH[(t, {"DBAKIR": "diyarbakir"}.get(h, h.lower()), int(kn))] = v
R = []
for D, D2 in (("2026-01-01", "2026-07-01"), ("2026-07-01", "2027-01-01")):
    zz = skor(SS, fit(SS, SS["t"] < D))[1]
    for i in np.where(has & (SS["t"] >= D) & (SS["t"] < D2))[0]:
        key = SS["key"][i]; m = MUH.get(key)
        if not m: continue
        nos = [int(G._fl(r["no"], 0)) for r in sorted([r for r in SAT[key] if r["kosmadi"] != "True" and G._fl(r["ganyan"], 0) > 1 and G._fl(r["sira"], 0) > 0], key=lambda r: G._fl(r["sira"]))]
        ix = {n: j for j, n in enumerate(nos)}; P = {}
        for ad in ("kap", "kap+agf"):
            b, g = KT[f"{D}|{ad}"]; q = sat(i, zz, ad) @ np.array(b); q = q - q.max(); p = np.exp(q); w = np.exp(g[1] * q); M2 = (p / p.sum())[:, None] * w[None, :] / (w.sum() - w)[:, None]; np.fill_diagonal(M2, 0); P[ad] = M2
        for tur in ("si", "ik"):
            for x in m.get(tur) or []:
                try: a, b, o = ix[int(x[0])], ix[int(x[1])], float(str(x[2]).replace(",", "."))
                except Exception: continue
                if o <= 1: continue
                hit = (a, b) == (0, 1) if tur == "si" else {a, b} == {0, 1}
                R.append((key[0], tur, o, hit * o) + tuple(P[ad][a, b] + (P[ad][b, a] if tur == "ik" else 0) for ad in ("kap", "kap+agf")))
D = pd.DataFrame(R, columns=["t", "tur", "o", "get", "kap", "agf"]); rng = np.random.default_rng(265)
print("kombinasyon", len(D), "gün", D.t.nunique())
def roi(q, a): return ci(q.get_ if False else q["get"], q.t, a).replace("+", "")
for tur, ad in (("si", "SIRALI İKİLİ"), ("ik", "İKİLİ")):
    x = D[D.tur == tur]; print("\n", ad, "| hepsi", roi(x, 5.)); print("   taban ay ay", x.groupby(x.t.str[:7])["get"].mean().round(3).to_dict()); print("   log-skor kazanan komb. (agf − kap)", ci(np.log(x.agf[x["get"] > 0]) - np.log(x.kap[x["get"] > 0]), x.t[x["get"] > 0]))
    for e in (1.0, 1.2, 1.5):
        A = x[x.kap * x.o >= e]; B = x[x.agf * x.o >= e]; al = 2.5 if e == 1.2 else 5.
        gr = pd.concat([A.groupby("t")["get"].agg(["sum", "size"]), B.groupby("t")["get"].agg(["sum", "size"])], axis=1).fillna(0).values; bb = rng.integers(0, len(gr), (5000, len(gr))); z = gr[bb].sum(1); f = z[:, 2] / z[:, 3] - z[:, 0] / z[:, 1]
        print("   EV>=", e, "| kap", roi(A, al), "| kap+agf", roi(B, al), "| fark %+.3f [%+.3f; %+.3f]" % (B["get"].mean() - A["get"].mean(), *np.percentile(f, [al / 2, 100 - al / 2])))
        if e == 1.2: print("      agf yarılar", B.groupby(B.t < "2026-07-01")["get"].agg(["mean", "size"]).round(3).to_dict(), "isabet", int((B["get"] > 0).sum()), "en büyük çıkarılınca (bilgi)", round((B["get"].sum() - B["get"].max()) / len(B), 3)); print("      yalnız agf seçti", round(x[(x.agf * x.o >= e) & (x.kap * x.o < e)]["get"].mean(), 3), "yalnız kap seçti", round(x[(x.agf * x.o < e) & (x.kap * x.o >= e)]["get"].mean(), 3), "ikisi de", round(x[(x.agf * x.o >= e) & (x.kap * x.o >= e)]["get"].mean(), 3))
