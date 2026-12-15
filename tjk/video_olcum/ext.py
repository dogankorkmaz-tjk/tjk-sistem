import sys,json,numpy as np,cv2
from ultralytics import YOLO
M=YOLO('yolov8s.pt')
def iou(a,b):
    x1=max(a[0],b[0]);y1=max(a[1],b[1]);x2=min(a[2],b[2]);y2=min(a[3],b[3])
    i=max(0,x2-x1)*max(0,y2-y1); u=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i
    return i/u if u>0 else 0
def clip(path):
    cap=cv2.VideoCapture(path); fps=cap.get(cv2.CAP_PROP_FPS) or 25; W=cap.get(3); H=cap.get(4)
    N=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); SON=int(14*fps)
    if N>SON: cap.set(cv2.CAP_PROP_POS_FRAMES,N-SON)
    fr=[]; 
    while True:
        ok,f=cap.read()
        if not ok: break
        fr.append(cv2.resize(f,(640,int(640*H/W))))
    res=[]
    for i in range(0,len(fr),8): res+=M.predict(fr[i:i+8],classes=[0,17],conf=0.1,imgsz=640,verbose=False,batch=8)
    tr=[];prev=None
    for r in res:
        best=None;bs=-1
        for b,c,k in zip(r.boxes.xyxy.cpu().numpy(),r.boxes.conf.cpu().numpy(),r.boxes.cls.cpu().numpy()):
            if int(k)!=17: continue
            area=(b[2]-b[0])*(b[3]-b[1]); s=c*(1+3*(iou(b,prev) if prev is not None else 0))*np.sqrt(area)
            if s>bs: bs=s;best=b
        if best is None:
            pj=None;pb=-1
            for b,c,k in zip(r.boxes.xyxy.cpu().numpy(),r.boxes.conf.cpu().numpy(),r.boxes.cls.cpu().numpy()):
                if int(k)!=0: continue
                sc=c*(1+3*(iou(b,prev) if prev is not None else 0))*np.sqrt((b[2]-b[0])*(b[3]-b[1]))
                if sc>pb: pb=sc;pj=b
            if pj is not None:
                tr.append((np.array([pj[0],pj[1]-0.0,pj[2],pj[3]+0.6*(pj[3]-pj[1])]),pj)); prev=tr[-1][0]; continue
        if best is not None:
            # jokey: horse kutusuyla en çok örtüşen person
            pj=None;pb=0
            for b,c,k in zip(r.boxes.xyxy.cpu().numpy(),r.boxes.conf.cpu().numpy(),r.boxes.cls.cpu().numpy()):
                if int(k)!=0: continue
                ov=max(0,min(b[2],best[2])-max(b[0],best[0]))/max(1e-6,b[2]-b[0])
                if ov>0.5 and b[3]<best[3] and c>pb: pb=c;pj=b
            tr.append((best.copy(),pj)); prev=best
        else: tr.append((None,None)); prev=None
    return tr,fps
def feat(tr,fps):
    n=len(tr); det=[t[0] is not None for t in tr]
    out={'n':n,'det_orani':float(np.mean(det))}
    # en uzun kesintisiz parça
    best=(0,0);s=None;gap=0
    for i,d in enumerate(det+[False]*8):
        if d:
            if s is None: s=i
            gap=0;e=i+1
        elif s is not None:
            gap+=1
            if gap>6:
                if e-s>best[1]-best[0]: best=(s,e)
                s=None;gap=0
    L=best[1]-best[0]; out['uzun_parca_sn']=L/fps
    if L<fps*3: out['stride_hz']=None; out['tepe_orani']=None; return out
    seg=tr[best[0]:best[1]]
    last=None;seg2=[]
    for t in seg:
        if t[0] is None: t=last if last is not None else t
        else: last=t
        seg2.append(t)
    seg=[t for t in seg2 if t[0] is not None]
    hb=np.array([t[0] for t in seg]); w=hb[:,2]-hb[:,0]; h=hb[:,3]-hb[:,1]
    out['at_genislik_px']=float(np.median(w))
    sig=[]
    for (b,pj) in seg:
        sig.append((pj[1] if pj is not None else np.nan, b[1], b[3]-b[1]))
    sig=np.array(sig,float)
    cands={}
    for name,s in (('jokey_y',sig[:,0]-0*sig[:,2]),('at_ust_y',sig[:,1]),('at_h',sig[:,2])):
        s=s.copy(); ok=~np.isnan(s)
        if ok.mean()<0.7: continue
        s[~ok]=np.interp(np.where(~ok)[0],np.where(ok)[0],s[ok])
        # trend çıkar (kamera kayması): hareketli ortalama 1 sn
        k=int(fps); tr_=np.convolve(s,np.ones(k)/k,mode='same'); x=(s-tr_)[k//2:-k//2] if len(s)>2*k else s-tr_
        x=x*np.hanning(len(x)); F=np.abs(np.fft.rfft(x,n=1024))**2; fr=np.fft.rfftfreq(1024,1/fps)
        band=(fr>=1.3)&(fr<=3.2); tot=F[(fr>=0.5)&(fr<=6)].sum()+1e-9
        i=np.argmax(F*band); cands[name]=(float(fr[i]),float(F[i]/tot))
    if cands:
        nm=max(cands,key=lambda k:cands[k][1]); out['stride_hz']=cands[nm][0]; out['tepe_orani']=cands[nm][1]; out['kaynak']=nm
    else: out['stride_hz']=None; out['tepe_orani']=None
    return out
if __name__=='__main__':
    p=sys.argv[1]; tr,fps=clip(p); print(json.dumps(feat(tr,fps)))
