"""Master stéréo à 48 kHz et contrôle de niveau intégré, sans normaliser les syllabes."""
from pathlib import Path
import math
import numpy as np
import soundfile as sf
from scipy import signal,ndimage
SR=48000
def db(x):return 20*math.log10(max(1e-10,x))
def amp(x):return 10**(x/20.)
def loudness(y):
    # Filtre K (BS.1770, 48 kHz). Deux voies de même poids.
    assert y.ndim==2 and y.shape[1]==2
    sos=np.asarray([[1.53512485958697,-2.69169618940638,1.19839281085285,1.,-1.69065929318241,.73248077421585],
                    [1.,-2.,1.,1.,-1.99004745483398,.99007225036621]])
    n=len(y);a=np.zeros(max(n,19200),dtype='float64')
    for ch in y.T:
        z=signal.sosfilt(sos,ch)
        a[:n]+=z*z
    total=np.cumsum(np.r_[0.,a]);e=(total[19200::4800]-total[:-19200:4800])/19200
    def lu(v):return -.691+10*np.log10(np.maximum(v,1e-14))
    first=e[lu(e)>-70]
    if not len(first):return -120.
    threshold=lu(first.mean())-10
    return float(lu(first[lu(first)>threshold].mean()))
def true_curve(y):
    # Crêtes inter-échantillons, mesure approchée par interpolation ×4.
    n=len(y);pk=np.zeros(n,dtype='float32')
    for i in range(0,n,SR*3):
        left=max(i-48,0);right=min(i+SR*3,n);after=min(n,right+48)
        x=y[left:after].astype('float32')
        peak=np.max(np.abs(signal.resample_poly(x,4,1,axis=0,window=('kaiser',8.0))).reshape(-1,8),axis=1)
        pk[i:right]=peak[i-left:right-left]
    return pk
def limiter(x,pk,limit):
    # Gain lié L/R, anticipation douce, retour sur ~80 ms, aucun déplacement du son.
    ceiling=amp(limit)
    need=np.minimum(1.,ceiling/np.maximum(pk,1e-8))
    if np.min(need)>=1.:return x,0.,0.
    n=round(SR*.005)
    pre=ndimage.minimum_filter1d(need,size=2*n+1,mode='nearest')
    slow=ndimage.minimum_filter1d(pre,size=3*n+1,origin=3*n//2,mode='nearest')
    for dur in (.011,.034,.061):
        cells=int(SR*dur)
        slow=np.minimum(slow,ndimage.uniform_filter1d(slow,size=cells,origin=(cells-1)//2,mode='nearest'))
    smooth=ndimage.uniform_filter1d(slow,size=n*2-1,mode='nearest')
    return x*smooth[:,None],-db(float(smooth.min())),float((smooth<.944).mean())
def master(y,target=-18.5,ceiling=-1.5):
    x=np.asarray(y,dtype='float32')
    if not np.isfinite(x).all() or x.ndim!=2 or x.shape[1]!=2:raise ValueError('signal de mixage invalide')
    lk=loudness(x)
    if lk < -65:raise ValueError('niveau des voix trop faible')
    curve=true_curve(x)
    gain=target-lk
    for _ in range(3):
        tmp,r,prop=limiter(x*amp(gain),curve*amp(gain),ceiling-.06)
        level=loudness(tmp)
        if abs(level-target)<.065:break
        gain+=clipgain(target-level)
    tp=db(float(true_curve(tmp).max()))
    if tp>ceiling:
        delta=ceiling-.025-tp;tmp*=amp(delta);level+=delta;tp+=delta
    meta=dict(lufs=round(level,3),peak_dbfs=round(db(float(abs(tmp).max())),3),true_peak=round(tp,3),
        input_lufs=round(lk,3),static_gain=round(gain,3),max_reduction=round(r,3),limited_s=round(prop*len(x)/SR,3))
    return tmp,meta
def clipgain(x):return max(-.9,min(.9,float(x)))
def wav(path,y,stepped=True):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    sf.write(temp,y,SR,format='WAV',subtype='PCM_24' if stepped else 'FLOAT')
    temp.replace(path)
