"""Décrire des prises. Les signaux de réécoute ne mesurent ni la beauté ni le talent."""
from garde import ROOT as X,env
env()
from pathlib import Path
import sys,re,math,argparse,json
import numpy as np
import soundfile as sf
from scipy import signal
from regie import read,save,safe
from aligner import signature,metadata,bounds,audio
sys.path.insert(0,str(X/'prosodie'))
import mesures_fr as mf,prosodie_fr as pf

def analyses(y,sr,text):
    trace=mf.trace((y,sr))
    if trace is None:return {'alerte':['pas de parole']}
    m,g=mf.decrire(trace,text or '')
    q=pf._quality(m,pf._profil('poids_rythme.json'))
    semi=trace['semi']
    choose=trace['mask'] & np.isfinite(semi)
    tt=np.flatnonzero(choose)
    h=semi[choose]
    d=trace['duration']
    if len(tt)>=7:
        hz=round(float(trace.get('hz') or 0.),1)
        cut=min(len(h)-2,max(8,min(22,len(h)//3)))
        mid,up=np.median(h[-cut:]),np.median(h[:-cut])
        end=round(float(mid-up),2)
        drift=round(float(np.median(h[-6:])-np.median(h[-min(len(h),22):-6])),2)
        contour=[[round(t*mf.DT+trace['offset'],3),round(float(hz*2**(semi[t]/12)),1) if choose[t] else None] for t in range(0,len(semi),3)]
    else:hz=0;end=0;drift=0;contour=[]
    a,b,gaps,_=bounds(y,sr)
    y=y[max(0,round(sr*(a-.03))):round((b+.03)*sr)]
    n=round(sr*.02);y0=np.pad(y,(0,(-len(y))%n))
    rms=(y0.reshape(-1,n)**2).mean(-1)**.5
    active=rms[rms>=np.quantile(rms,.93)*.12]
    ref=20*np.log10(max(1e-6,np.sqrt(np.mean(active**2)))) if active.size else -120.
    def ratio(lo,hi):
        filt=signal.sosfilt(signal.butter(2,(lo,hi),btype='bandpass',fs=sr,output='sos'),y)
        return np.sum(filt*filt)+1.e-9
    tilt=10*np.log10(ratio(2850,7300)/ratio(120,950))
    head=float(abs(y[:96]).max());tail=float(abs(y[-96:]).max())
    return dict(pitch=hz,end=end,drift=drift,contour=contour,tilt=round(float(tilt),2),active=round(float(ref),2),head=head,tail=tail,
        syllables=mf.compter(text),alerte=q['alertes'],indice=q['score'],confiance=q['confiance'],mesures=m,
        duree=round(b-a,3),blancs=gaps)
def calculer(noms,filtre=None):
    for nm in noms:
        dst=X/'performance'/safe(nm);dst.mkdir(exist_ok=True,parents=True)
        n=0
        for key,(path,text) in metadata(X/'takes'/nm).items():
            if filtre and not re.search(filtre,key):continue
            dest=dst/(safe(key)+'.json');sig=signature(path,text+'-p3')
            if dest.exists() and read(dest).get('sig')==sig:continue
            y,s=sf.read(path,dtype='float32')
            if y.ndim==2:y=y.mean(1)
            data=analyses(y,s,text)
            save(dest,dict(sig=sig,**data))
            n+=1
        print(nm,n,'prises mesurées',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lots',nargs='+');p.add_argument('--filtre')
    a=p.parse_args();calculer(a.lots,a.filtre)
