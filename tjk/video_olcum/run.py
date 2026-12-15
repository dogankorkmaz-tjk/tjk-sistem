import sys,json,numpy as np,ext
def spec_pk(sig,idx,n,fps=25):
    s=np.interp(range(n),idx,sig); k=int(fps); s=s-np.convolve(np.pad(s,(k//2,k//2),mode='edge'),np.ones(k)/k,'valid')[:n]
    x=s[10:-10]*np.hanning(n-20);F=np.abs(np.fft.rfft(x,n=2048))**2;fq=np.fft.rfftfreq(2048,1/fps)
    band=(fq>=1.4)&(fq<=3.0);full=(fq>=0.5)&(fq<=8);i=np.argmax(F*band)
    return float(fq[i]),float(F[i]/(np.median(F[full])+1e-12))
def run(path):
    tr,fps=ext.clip(path); n=len(tr)
    idx=[i for i,t in enumerate(tr) if t[0] is not None]
    o={'n':n,'det':len(idx)/max(1,n)}
    if len(idx)<fps*4: o['hz']=None; return o
    B=np.array([tr[i][0] for i in idx]); w=B[:,2]-B[:,0]; cy=(B[:,1]+B[:,3])/2
    f1,s1=spec_pk(w,idx,n,fps); f2,s2=spec_pk(cy,idx,n,fps)
    o.update(f_w=f1,snr_w=s1,f_cy=f2,snr_cy=s2,uyum=abs(f1-f2)<0.15,hz=(f1+f2)/2 if abs(f1-f2)<0.15 else None,
             boy_px=float(np.median(w)),hiz_px=float(abs(np.polyfit(range(len(idx)),B[:,0],1)[0])*fps))
    return o
if __name__=='__main__':
    out=open(sys.argv[2],'a')
    for p in sys.argv[3:]:
        try: o=run(p)
        except Exception as e: o={'hata':str(e)[:80]}
        o['dosya']=p; out.write(json.dumps(o)+'\n'); out.flush()
