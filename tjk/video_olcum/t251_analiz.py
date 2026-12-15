import json,sys,numpy as np,collections
from scipy.stats import spearmanr
import glob
rows={}
for f in glob.glob('data/analiz/t251_sonuc.jsonl')+glob.glob('data/analiz/t251/*.jsonl'):
    for l in open(f):
        o=json.loads(l); rows[o['video']]=o
rows=list(rows.values())
def ok(o): return (o.get('det',0)>=0.8 and o.get('f_w') and abs(o['f_w']-o['f_cy'])<0.15 and min(o['snr_w'],o['snr_cy'])>=20 and (o['f_w']+o['f_cy'])/2>=1.6)
U=[o for o in rows if 'hata' not in o and ok(o)]
for o in U: o['hz']=(o['f_w']+o['f_cy'])/2; o['v']=400/float(o['p400'])
print('klip',len(rows),'hata',sum('hata' in o for o in rows),'kullanılabilir',len(U),f'oran %{100*len(U)/max(1,len(rows)):.1f}')
rng=np.random.default_rng(251)
if len(U)>=10:
    rho=spearmanr([o['hz'] for o in U],[o['v'] for o in U])[0]
    at=collections.defaultdict(list)
    for o in U: at[o['at_id'] or o['at']].append(o)
    keys=list(at); bs=[]
    for _ in range(2000):
        pick=[at[keys[i]] for i in rng.integers(0,len(keys),len(keys))]
        x=[o['hz'] for g in pick for o in g]; y=[o['v'] for g in pick for o in g]
        if len(set(x))>2: bs.append(spearmanr(x,y)[0])
    print(f'(b) Spearman(hz, 400/p400) = {rho:.3f}  %95 GA [{np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}]  at={len(keys)}')
    # ICC(1) tek yönlü, ≥2 klibi olan atlar
    g=[[o['hz'] for o in v] for v in at.values() if len(v)>=2]
    if len(g)>=5:
        k=np.mean([len(x) for x in g]); allv=np.concatenate(g); gm=allv.mean()
        N=len(g); n_tot=len(allv)
        msb=sum(len(x)*(np.mean(x)-gm)**2 for x in g)/(N-1); msw=sum(((np.array(x)-np.mean(x))**2).sum() for x in g)/(n_tot-N)
        n0=(n_tot-sum(len(x)**2 for x in g)/n_tot)/(N-1)
        icc=(msb-msw)/(msb+(n0-1)*msw)
        print(f'(c) ICC(1) adım sıklığı = {icc:.3f}  (≥2 kullanılabilir klibi olan at: {N}, klip {n_tot})')
        # adım boyu proxy
        L=[[o['v']/o['hz'] for o in v] for v in at.values() if len(v)>=2]
        allL=np.concatenate(L); gm=allL.mean(); msb=sum(len(x)*(np.mean(x)-gm)**2 for x in L)/(N-1); msw=sum(((np.array(x)-np.mean(x))**2).sum() for x in L)/(n_tot-N)
        print(f'bilgi: adım boyu proxy ICC = {(msb-msw)/(msb+(n0-1)*msw):.3f}, ort {allL.mean():.2f} m, sd {allL.std():.2f}')
    else: print('(c) ≥2 kullanılabilir klibi olan at sayısı',len(g),'(<5, hesaplanamadı)')
print('hip kullanılabilir oranı:',{h:f"{sum(1 for o in U if o['hip']==h)}/{sum(1 for o in rows if o['hip']==h)}" for h in sorted({o['hip'] for o in rows})})
