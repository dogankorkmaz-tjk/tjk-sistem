# EK (sonuç görüldükten sonra, ön kayıt dışı, yalnız atıf için): karışımın kazancı q'nun tek parametreli kalibrasyonundan mı geliyor?
import re
s=open('data/analiz/t229_sentez_ve_kapanis.py').read().split("# ================= A =================")[0]
exec(s)
TT=pd.read_pickle('/tmp/t226_T.pkl');TT=TT[TT.tarih>='2025-10-01'].reset_index(drop=True);TT['kz']=TT.kazandi==1
A=yerel_q(TT);A['kz']=A.kazandi==1
kes=A[['tarih','gi']].drop_duplicates().sort_values('tarih');orta=kes.tarih.iloc[len(kes)//2]
Aa,As=A[A.tarih<orta].copy(),A[A.tarih>=orta].copy()
A1=Aa.copy();A1['one']=1.0
def fit1(S):
    gg=S.gi.values;st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(gg)]);x=np.log(S.q.values);w=S.kz.values
    def nll(b):
        z=b[0]*x;m=np.maximum.reduceat(z,st);e=np.exp(z-np.repeat(m,cnt));return -(z[w].sum()-(np.log(np.add.reduceat(e,st))+m).sum())
    return minimize(nll,[1.0],method='Nelder-Mead').x[0]
b=fit1(Aa);gg=As.gi.values;st=np.r_[0,np.flatnonzero(np.diff(gg))+1];cnt=np.diff(np.r_[st,len(gg)]);z=b*np.log(As.q.values);e=np.exp(z-np.repeat(np.maximum.reduceat(z,st),cnt));As['pq']=e/np.repeat(np.add.reduceat(e,st),cnt)
W=As[As.kz];x=(np.log(W.pq)-np.log(W.q)).values;lo,hi=ci(x,W.tarih.values);print('yalnız q^b (b=%.3f) − q: %+.5f [%+.5f;%+.5f]'%(b,x.mean(),lo,hi))
ab=fit_ab(Aa,'p2','q');As['pb']=blend(As,ab,'p2','q');W=As[As.kz];x=(np.log(W.pb)-np.log(W.pq)).values;lo,hi=ci(x,W.tarih.values);print('karışım(p2,q) − q^b: %+.5f [%+.5f;%+.5f]'%(x.mean(),lo,hi))
