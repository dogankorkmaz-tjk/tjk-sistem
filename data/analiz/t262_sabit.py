"""T262 (ön kayıt: hipotez_defteri 2026-12-23): sabit ihtimalli ganyan, olasılık = canlı ganyan + AGF (PM) ya da + model (B2). Çıktı t262_sonuc.txt"""
import csv, glob, gzip, json, os, sys
KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(KOK); sys.path.insert(0, KOK)
import numpy as np, pandas as pd
from scipy.optimize import minimize
from tjk.ortak import duzelt
tr = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc"); R = []
T = pd.concat([pd.read_csv(p, low_memory=False) for p in sorted(glob.glob("data/temiz/2026-1[0-2].csv.gz"))]); GT = {(str(k[0]), k[1], k[2]): g for k, g in T.groupby(["tarih", "hipodrom", "kosu"])}
sn = lambda s: (lambda p: p[0] * 3600 + p[1] * 60 + (p[2] if len(p) > 2 else 0))([int(x) for x in s.split(":")])
for y in sorted(glob.glob("docs/data/gun/2026-1[0-2]-*.json")):
    o = json.load(open(y)); t = o["tarih"]; m = f"data/muh/{t}.json"; p = f"data/piyasa/{t}.csv.gz"; a = f"data/agf_zaman/{t}.csv.gz"
    if not all(map(os.path.exists, (m, p, a))): continue
    mu = {k.translate(tr).lower().replace(" ", ""): v for k, v in json.load(open(m)).items()}
    F = pd.read_csv(p); F = F[F.tip == 1001]; F["s"] = F.saat.map(sn); F = {k: g for k, g in F.groupby(["hipodrom", "kosu"])}
    A = pd.read_csv(a); A = {k: g for k, g in A.groupby(["hipodrom", "kosu"])}
    for h in o["hipodromlar"]:
        for k in h["kosular"]:
            key = (h["id"], k["kosu"]); g = GT.get((t,) + key); q = mu.get("%s-%s" % key)
            if g is None or g.kazandi.sum() != 1 or not q or key not in A or key not in F: continue
            an = [x for x in q["anlik"] if x.get("durum") == "AÇIK" and x.get("dk") is not None and 1 <= x["dk"] <= 10 and x.get("g")]
            if not an: continue
            x = min(an, key=lambda z: z["dk"]); ns = [str(int(n)) for n in g.no]; ag = A[key]; ag = ag[ag.saat <= x["t"][:5]]
            if not len(ag) or not all((x["g"].get(n) or 0) > 1 for n in ns): continue
            ag = ag.sort_values("saat").groupby("no").agf.last(); ag = np.array([ag.get(int(n), np.nan) for n in ns])
            if not np.isfinite(ag).all(): continue
            f = F[key]; f = f[f.s <= sn(x["t"])].sort_values("s").groupby("no").oran.last(); od = np.array([f.get(int(n), 1.0) for n in ns])
            at = {str(z["no"]): z for z in k["atlar"]}; z = np.array([at.get(n, {}).get("z6b", np.nan) if at.get(n, {}).get("z6b") is not None else np.nan for n in ns], float)
            pd_ = duzelt(pd.DataFrame({"ganyan": [x["g"][n] for n in ns]})); ag = np.log(np.maximum(ag, .05) / np.maximum(ag, .05).sum())
            R.append(dict(t=t, w=int(np.argmax(g.kazandi.values)), l=np.log(pd_.p_piyasa.values), a=ag, z=z, od=od))
print("koşu", len(R), "gün", len({r["t"] for r in R}), "sabit oranı olan at payı", np.mean(np.concatenate([r["od"] for r in R]) > 1).round(3))
q = [1 / r["od"] for r in R if (r["od"] > 1).all()]; print("sabit oran kesintisi (medyan)", round(1 - 1 / np.median([x.sum() for x in q]), 3), "n", len(q))
FX = {"PM": lambda r: np.c_[r["l"], r["a"]], "B2": lambda r: np.c_[r["l"], r["a"], r["z"]]}; B0 = {"PM": np.array([.5, .5]), "B2": np.array([.4, .35, 1.])}
def fit(T, fn, b0):
    def f(b):
        L = ((b - b0) ** 2).sum(); g = 2 * (b - b0)
        for r in T:
            x = fn(r); s = x @ b; s -= s.max(); p = np.exp(s); p /= p.sum(); L -= np.log(p[r["w"]]); g += p @ x - x[r["w"]]
        return L, g
    return minimize(f, b0, jac=True, method="L-BFGS-B").x
gs = sorted({r["t"] for r in R}); BET = []; ALL = []
for i in range(21, len(gs), 7):
    te = [r for r in R if r["t"] in gs[i:i + 7]]
    for ad in FX:
        ok = lambda r: ad == "PM" or np.isfinite(r["z"]).all(); b = fit([r for r in R if r["t"] < gs[i] and ok(r)], FX[ad], B0[ad])
        for r in te:
            if not ok(r): continue
            s = FX[ad](r) @ b; p = np.exp(s - s.max()); p /= p.sum()
            for j in range(len(p)):
                if r["od"][j] > 1: BET.append((ad, r["t"], p[j] * r["od"][j], p[j], r["od"][j] * (j == r["w"]), r["od"][j]))
Q = pd.DataFrame(BET, columns=["kol", "t", "ev", "p", "od", "oran"]); rng = np.random.default_rng(262)
def ci(x, g):
    q = pd.DataFrame({"x": x, "g": g}).groupby("g").x.agg(["sum", "size"]).values; b = rng.integers(0, len(q), (5000, len(q))); z = q[b, 0].sum(1) / q[b, 1].sum(1); return "%.3f [%.3f; %.3f] bahis=%d" % (q[:, 0].sum() / q[:, 1].sum(), *np.percentile(z, [2.5, 97.5]), q[:, 1].sum())
for ad in FX:
    x = Q[Q.kol == ad]; print(ad, "tüm atlar ROI", ci(x.od, x.t))
    for lo, hi in ((0, .5), (.5, .7), (.7, .9), (.9, 1.05)): y = x[(x.ev >= lo) & (x.ev < hi)]; print("   EV", lo, hi, ci(y.od, y.t))
    for e in (1.05, 1.2): y = x[x.ev >= e]; print("  EV>=", e, "ROI", ci(y.od, y.t) if len(y) else "bahis yok", "isabet", int((y.od > 0).sum()), "beklenen", round(y.p.sum(), 1), "medyan oran", y.oran.median())
