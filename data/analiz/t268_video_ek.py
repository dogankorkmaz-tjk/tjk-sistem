"""T268: ek video kapsamı (Antalya, Urfa, eksik koşular) tahmine katkı veriyor mu? Ön kayıt: hipotez_defteri T268."""
import os, sys, glob, json
KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, KOK)
import numpy as np, pandas as pd
from scipy.optimize import minimize
from tjk import g1k as K
from tjk.golge import _oku
from tjk.gelen import _ascii
V1 = K._video()
_g = K.glob.glob
class _G:                                   # aynı okuyucu kod, ek klasörle
    @staticmethod
    def glob(p): return [f for f in _g(p.replace("video_seyir", "video_seyir_ek"))] if "video_seyir" in p else _g(p)
K.glob = _G; VE = K._video(); K.glob = glob
V2 = pd.concat([V1, VE], ignore_index=True).drop_duplicates(["tarih", "hipodrom", "kosu", "no"]); print("at-koşu ana", len(V1), "ek", len(VE), flush=True)
d = _oku("temiz"); d["tarih"] = d.tarih.astype(str); d["hipodrom"] = d.hipodrom.map(_ascii); d = d[~d.kosmadi.fillna(False).astype(bool) & d.p_piyasa.notna()].copy(); d["no"] = d.no.astype(int)
d = d[d.tarih >= "2024-10-01"].drop_duplicates(["tarih", "hipodrom", "kosu", "no"]).sort_values(["tarih", "hipodrom", "kosu", "no"]).reset_index(drop=True)
F = K.OZ["OV"] + K.OZ["V2"]
def oz(V):
    o = d[["tarih", "hipodrom", "kosu", "no"]].copy()
    for g in ("OV", "V2"):
        x = K._grup(d, g, V=V); o = o.merge(x[["tarih", "hipodrom", "kosu", "no"] + K.OZ[g]], on=["tarih", "hipodrom", "kosu", "no"], how="left")
    assert (o[["tarih", "hipodrom", "kosu", "no"]].values == d[["tarih", "hipodrom", "kosu", "no"]].values).all(); return o[F].astype(float).values
XB, XC = oz(V1), oz(V2)
lp = np.log(d.p_piyasa.clip(1e-6)).values; T = np.c_[lp, lp ** 2]
d["rid"] = d.groupby(["tarih", "hipodrom", "kosu"], sort=False).ngroup(); d["s"] = pd.to_numeric(d.sira, errors="coerce")
g = d.groupby("rid"); n = g.size(); ok = [r for r, x in g.s if len(x) >= 5 and set(range(1, 6)) <= set(x.dropna().astype(int)) and (x.dropna().isin(range(1, 6))).sum() == 5]
m = int(n.max()); R = {r: i for i, r in enumerate(ok)}; q = d[d.rid.isin(R)]; ri = q.rid.map(R).values; ci = q.groupby("rid").cumcount().values
def paket(X):
    A = np.zeros((len(ok), m, X.shape[1])); A[ri, ci] = X[q.index]; return A
M = np.zeros((len(ok), m), bool); M[ri, ci] = True; S = np.full((len(ok), m), 99); S[ri, ci] = q.s.fillna(99).astype(int)
IL = np.stack([(S == j).argmax(1) for j in range(1, 6)], 1); gun = q.groupby("rid").tarih.first().values; hip = q.groupby("rid").hipodrom.first().values; ay = np.array([x[:7] for x in gun])
def kay(t, A, il, mk, p, grad=True):
    s = np.where(mk, A @ t[:p], -1e9); mk = mk.copy(); ix = np.arange(len(A)); L = []; ds = np.zeros_like(s); dg = np.zeros(4)
    for j in range(5):
        gm = 1. if j == 0 else t[p + j - 1]; z = np.where(mk, gm * s, -1e30); z -= z.max(1, keepdims=True); e = np.exp(z); P = e / e.sum(1, keepdims=True); L.append(-np.log(P[ix, il[:, j]] + 1e-12))
        if grad:
            D = P; D[ix, il[:, j]] -= 1; ds += gm * D
            if j: dg[j - 1] = (D * np.where(mk, s, 0)).sum()
        mk[ix, il[:, j]] = False
    return np.array(L).T, ds, dg
def kol(X):
    A = paket(X); p = X.shape[1]; out = np.full((len(ok), 5), np.nan)
    for a in sorted(set(ay)):
        if a < "2025-10": continue
        tr, te = ay < a, ay == a; mu = A[tr][M[tr]].mean(0); sd = A[tr][M[tr]].std(0) + 1e-9; mu[:2] = 0; sd[:2] = 1; Z = np.where(M[..., None], (A - mu) / sd, 0); ce = np.r_[0, 0, np.full(p - 2, 50.), np.zeros(4)]
        def f(t):
            L, ds, dg = kay(t, Z[tr], IL[tr], M[tr], p); return L.sum() + (ce * t * t).sum(), np.r_[np.einsum("nm,nmk->k", ds, Z[tr]), dg] + 2 * ce * t
        t0 = np.zeros(p + 4); t0[0] = 1; t0[p:] = 1; t = minimize(f, t0, jac=True, method="L-BFGS-B", options={"maxiter": 300}).x; out[te] = kay(t, Z[te], IL[te], M[te], p, False)[0]
    return out
LA, LB, LC = kol(T), kol(np.c_[T, XB]), kol(np.c_[T, XC])
deg = pd.Series((np.abs(XB - XC) > 1e-12).any(1)).groupby(d.rid).any().reindex(ok).values; tes = ay >= "2025-10"
rng = np.random.default_rng(2680)
def ga(v, mk):
    if mk.sum() < 30: return {"n": int(mk.sum())}
    x = pd.Series(v[mk]).groupby(gun[mk]).agg(["sum", "count"]).values; i = rng.integers(0, len(x), (5000, len(x))); b = x[i, 0].sum(1) / x[i, 1].sum(1)
    return {"n": int(mk.sum()), "ort": round(float(v[mk].mean()), 5), "ga95": [round(float(z), 5) for z in np.percentile(b, [2.5, 97.5])]}
r = {}
for ad, u, v in (("C-B", LC, LB), ("B-A", LB, LA), ("C-A", LC, LA)):
    for o, fn in (("ilk5", lambda z: z.sum(1)), ("kazanan", lambda z: z[:, 0])):
        for k, mk in (("degisen", tes & deg), ("tum", tes), ("antalya", tes & (hip == "antalya"))): r[f"{ad} {o} {k}"] = ga(fn(u) - fn(v), mk)
r["kapsam_%"] = {"ana": round(100 * XB[(d.tarih >= "2025-10").values][:, F.index("v2_var")].mean(), 1), "ana+ek": round(100 * XC[(d.tarih >= "2025-10").values][:, F.index("v2_var")].mean(), 1)}; r["ek_kosu"] = int(VE.groupby(["tarih", "hipodrom", "kosu"]).ngroups) if len(VE) else 0
p = r["C-B ilk5 degisen"]; r["KARAR"] = "ek kapsam işe yarıyor" if p.get("ga95", [0, 1])[1] < 0 else "tahmine katkısı kanıtlanmadı"
for k, v in r.items(): print(k, v)
if "deneme" not in sys.argv: json.dump(r, open(os.path.join(KOK, "data/analiz/t268.json"), "w"), indent=1, ensure_ascii=False)
