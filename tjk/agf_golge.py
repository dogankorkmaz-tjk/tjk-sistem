"""Benter-A gölgesi (T259/T263, 23 Aralık 2026): canlı ganyan + AGF + Benter özellik puanı. Kâğıt üstü; ana modele ve kuponlara dokunmaz.
s = a·ln p + b·ln²p + c·ln AGF + d·z6b   (katsayılar ve sıra üsleri DONDURULMUŞ: data/analiz/t263_katsayi.json, "2026-07-01|kap+agf")
Girdiler yarıştan önce zaman damgasıyla zaten kaydediliyor: data/muh (son AÇIK ganyan, 1–10 dk kala), data/agf_zaman, gün JSON'undaki z6b.
Gece işi tam sonuçla karşılaştırır: B0 = sitedeki bugünkü formül (w0_g1, lp2_g1, a_g1) aynı ganyanla. Çıktı docs/data/agf_golge.json.
Karar (ön kayıt): 24 Aralık 2026'dan itibaren ≥300 koşu birikince bir kez: ilk5 farkı gün kümeli %95 GA alt sınırı > 0 → 'ileri doğrulandı'."""
import glob, json, os
import numpy as np, pandas as pd
from . import ortak as O

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KATSAYI = os.path.join(KOK, "data", "analiz", "t263_katsayi.json")
SITE = os.path.join(KOK, "docs", "data")
ILERI, HEDEF = "2026-12-24", 300


def _adim(s, gm):
    """s: bitiş sırasına dizilmiş puanlar. Döner: (kazanan, ilk 5) log-olabilirliği."""
    o = []
    for j in range(5):
        z = gm[j] * s[j:]; z = z - z.max(); o.append(float(z[0] - np.log(np.exp(z).sum())))
    return o[0], sum(o)


def _ci(x, g, rng):
    q = pd.DataFrame({"x": x, "g": g}).groupby("g").x.agg(["sum", "size"]).values
    b = rng.integers(0, len(q), (4000, len(q))); z = q[b, 0].sum(1) / q[b, 1].sum(1)
    return {"ort": round(float(q[:, 0].sum() / q[:, 1].sum()), 5), "alt": round(float(np.percentile(z, 2.5)), 5), "ust": round(float(np.percentile(z, 97.5)), 5), "kosu": int(q[:, 1].sum()), "gun": len(q)}


def kosular(bas="2026-10-24"):
    T = pd.concat([pd.read_csv(p, low_memory=False) for p in sorted(glob.glob(os.path.join(KOK, "data", "temiz", "*.csv.gz"))) if os.path.basename(p)[:7] >= bas[:7]], ignore_index=True)
    T["tarih"] = T.tarih.astype(str); T = T.drop_duplicates(O.K + ["no"]); G = {k: g for k, g in T.groupby(O.K)}; out = []
    for y in sorted(glob.glob(os.path.join(SITE, "gun", "*.json"))):
        t = os.path.basename(y)[:10]; m = os.path.join(KOK, "data", "muh", t + ".json"); a = os.path.join(KOK, "data", "agf_zaman", t + ".csv.gz")
        if t < bas or not os.path.exists(m) or not os.path.exists(a):
            continue
        obj = json.load(open(y, encoding="utf-8"))
        if obj.get("w0_g1") is None or obj.get("lp2_g1") is None or not obj.get("a_g1"):
            continue
        mu = {k.translate(O.TR).lower().replace(" ", ""): v for k, v in json.load(open(m, encoding="utf-8")).items()}
        A = {k: g for k, g in pd.read_csv(a).groupby(["hipodrom", "kosu"])}
        for h in obj["hipodromlar"]:
            for k in h["kosular"]:
                key = (h["id"], k["kosu"]); g = G.get((t,) + key); q = mu.get("%s-%s" % key) or mu.get("%s-%s" % ({"diyarbakir": "dbakir"}.get(key[0]), key[1]))
                if g is None or q is None or key not in A:
                    continue
                g = g[pd.to_numeric(g.sira, errors="coerce") > 0].sort_values("sira")
                if len(g) < 6 or [int(x) for x in g.sira[:5]] != [1, 2, 3, 4, 5]:
                    continue
                an = [x for x in q.get("anlik") or [] if x.get("durum") == "AÇIK" and x.get("dk") is not None and 1 <= x["dk"] <= 10 and x.get("g")]
                if not an:
                    continue
                x = min(an, key=lambda v: v["dk"]); ns = [int(n) for n in g.no]; at = {v["no"]: v for v in k["atlar"]}
                f = A[key]; f = f[f.saat.astype(str) <= x["t"][:5]].sort_values("saat").groupby("no").agf.last()
                od = [x["g"].get(str(n)) or 0 for n in ns]; ag = np.array([f.get(n, np.nan) for n in ns], float); z = [at.get(n, {}).get("z6b") for n in ns]
                if min(od) <= 1 or not np.isfinite(ag).all() or ag.sum() < 50 or any(v is None for v in z):
                    continue
                p = O.duzelt(pd.DataFrame({"ganyan": od})).p_piyasa.values.astype(float); ag = np.maximum(ag, .05)
                out.append(dict(t=t, h=key[0], k=key[1], l=np.log(p), a=np.log(ag / ag.sum()), z=np.array(z, float), w0=obj["w0_g1"], l2=obj["lp2_g1"], gm=np.r_[obj["a_g1"], [obj["a_g1"][-1]] * 5][:5]))
    return out


def hesapla():
    b, gm = json.load(open(KATSAYI))["2026-07-01|kap+agf"]; b, gm = np.array(b), np.array(gm); R = []
    for r in kosular():
        k0, s0 = _adim(r["w0"] * r["l"] + r["l2"] * r["l"] ** 2 + r["z"], r["gm"])
        k1, s1 = _adim(np.c_[r["l"], r["l"] ** 2, r["a"], r["z"]] @ b, gm)
        R.append((r["t"], r["h"], r["k"], k0, k1, s0, s1))
    out = {"guncelleme": O.tr_simdi().strftime("%Y-%m-%d %H:%M"), "katsayi": b.round(4).tolist(), "us": gm.round(4).tolist(), "ileri_bas": ILERI, "hedef": HEDEF}
    if R:
        D = pd.DataFrame(R, columns=["t", "h", "k", "k0", "k1", "s0", "s1"]); rng = np.random.default_rng(263)
        for ad, q in (("gecmis", D[D.t < ILERI]), ("ileri", D[D.t >= ILERI])):
            if len(q):
                out[ad] = {"kazanan": _ci(q.k1 - q.k0, q.t, rng), "ilk5": _ci(q.s1 - q.s0, q.t, rng)}
        i = out.get("ileri", {}).get("ilk5"); out["durum"] = "birikiyor" if not i or i["kosu"] < HEDEF else ("ileri doğrulandı" if i["alt"] > 0 else "doğrulanmadı")
    with open(os.path.join(SITE, "agf_golge.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":
    print(json.dumps(hesapla(), ensure_ascii=False, indent=1))
