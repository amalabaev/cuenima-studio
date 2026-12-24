# SPDX-License-Identifier: Apache-2.0
"""Analyse prosodique légère sur une seule prise vocale sèche.

Les descripteurs sont des approximations acoustiques. Un pic d’enveloppe
n’est ni un mot ni une syllabe certaine. Aucune identification du locuteur.
"""
from __future__ import annotations
import re, math, unicodedata
from pathlib import Path
import numpy as np
import scipy.signal as sig
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.fft import rfft, irfft
import soundfile as sf

FS=8000
DT=.01
HOP=int(FS*DT)
FRAME=384
WINDOW=(np.hanning(FRAME)**.58).astype(np.float32)
VOICE=sig.butter(2,[85,1850],fs=FS,btype='bandpass',output='sos')
BODY=sig.butter(2,[160,2700],fs=FS,btype='bandpass',output='sos')
BROAD=sig.butter(2,92,fs=FS,btype='highpass',output='sos')
MAX_D=24
EPS=1e-9

def lire(wav):
    """Accepte un chemin lisible par libsndfile ou (échantillons, fréquence)."""
    if isinstance(wav,(str,bytes,Path)) or hasattr(wav,'__fspath__'):
        p=str(wav)
        with sf.SoundFile(wav) as f:
            if f.channels>8 or not (4000<=f.samplerate<=192000):
                raise ValueError('Format audio hors limites')
            if f.frames>MAX_D*f.samplerate:
                raise ValueError(f'Une prise doit durer {MAX_D} s au maximum. Découper la scène au préalable.')
            sr=f.samplerate
            x=f.read(dtype='float32')
    elif isinstance(wav,(list,tuple)) and len(wav)==2:
        x,sr=wav
        if not isinstance(sr,(int,np.integer)):raise ValueError('Fréquence entière attendue')
        x=np.asarray(x)
        if x.dtype.kind in 'iu':
            scale=2.**(8*x.dtype.itemsize-1)
            x=x.astype(np.float32)/scale-(1. if x.dtype.kind=='u' else 0.)
        x=np.array(x,dtype=np.float32,copy=True)
        p='<mémoire>'
    else:
        raise TypeError('Passer un fichier WAV ou une paire (signal, fréquence).')
    if x.ndim==2:
        if x.shape[1]<1 or x.shape[1]>8:raise ValueError('Disposition attendue [échantillons, canaux]')
        x=x.mean(axis=1)
    if x.ndim!=1:raise ValueError('Signal mono ou multicanal attendu')
    if not 4000<=sr<=192000 or len(x)>MAX_D*sr:raise ValueError('Fréquence ou durée hors limites')
    if not np.isfinite(x).all():raise ValueError('Échantillons non finis')
    return x,int(sr),p

def _runs(mask):
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    return edges.reshape(-1,2)

def _pitch(x,energy,return_hz=False):
    """F0 par autocorrélation normalisée et suivi de candidats, 70 à 440 Hz."""
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,(FRAME//2,FRAME//2)),FRAME)[::HOP][:len(energy)]
    fr=np.asarray(frames*WINDOW[None,:],dtype=np.float32)
    f=rfft(fr,n=512,axis=1,workers=1)
    power=f.real*f.real+f.imag*f.imag
    ac=irfft(power,n=512,axis=1,workers=1)[:,:119]
    seq=np.cumsum(np.c_[np.zeros(len(fr),dtype='float32'),fr*fr],axis=1)
    aa=seq[:,FRAME-118:FRAME+1][:,::-1]
    bb=seq[:,-1,None]-seq[:,:119]
    ac/=np.maximum(np.float32(1e-8),.5*(aa+bb))
    # Meilleurs maxima locaux avec pénalité douce sur les multiples du décalage.
    middle=ac[:,18:116]
    lag=np.arange(18,116)
    cand=(ac[:,17:115]<middle)&(ac[:,19:117]<=middle)&(middle>.44)
    scores=np.where(cand,middle-.035*np.log2(lag/36.),-10.)
    basepeak=scores.argmax(axis=1)+18
    locs=np.arange(len(fr))
    best=ac[locs,basepeak]
    support=cand.any(axis=1)&(energy>-24)
    # Éviter un changement d'octave très local quand un second maximum est plausible.
    neigh=median_filter(basepeak,size=7,mode='nearest')
    delta=np.abs(np.log2(lag/np.maximum(neigh[:,None],1)))
    choice=(scores-.16*np.minimum(1,delta**1.2)).argmax(axis=1)+18
    basepeak=np.where(support & (np.abs(neigh-basepeak)>6) & (neigh>18),choice,basepeak)
    z=ac[locs,basepeak]
    l=ac[locs,basepeak-1];r=ac[locs,basepeak+1]
    adj=.5*(r-l)/np.maximum(2*z-l-r,1e-5)
    freq=FS/(basepeak+np.clip(adj,-.49,.49))
    usable=support & (z>.61) & (freq<422)
    semis=12*np.log2(freq)
    reference=np.median(semis[usable]) if usable.any() else 0.
    semis-=reference
    usable &= np.abs(semis)<10.8
    mask=np.zeros_like(usable)
    for a,b in _runs(usable):
        if b-a>=4:mask[a:b]=True
    semis[~mask]=np.nan
    if mask.sum()>1:
        ip=np.interp(locs,locs[mask],semis[mask])
        semis[mask]=gaussian_filter1d(median_filter(ip,size=3),1.2)[mask]
    if return_hz:
        hz=float(2.**(reference/12.)) if mask.any() else 0.
        return semis,mask,hz
    return semis,mask

def _dB(y):
    # Moyenne quadratique sur des blocs de 10 ms puis lissage énergique court.
    a=np.square(y[:len(y)//HOP*HOP].reshape(-1,HOP)).mean(axis=1)
    z=10.*np.log10(gaussian_filter1d(a,.74)+1e-12)
    return z-np.percentile(z,93)

def trace(wav):
    x,sr,path=lire(wav)
    total=len(x)/sr
    if total<.145 or not len(x):return None
    x=x-np.mean(x)
    level=np.max(abs(x))
    if level<1e-6:return None
    x/=level
    if sr!=FS:
        g=math.gcd(FS,sr)
        x=sig.resample_poly(x,FS//g,sr//g)
    x=sig.sosfilt(BROAD,x)
    full=_dB(x)
    env=_dB(sig.sosfilt(BODY,x))
    main=np.maximum(full-2,env)
    keep=np.flatnonzero(main>max(-22,float(main.max())-35))
    if len(keep)<8:return None
    a,b=keep[0],keep[-1]+1
    if (b-a)<12:return None
    fund,voiced,hz=_pitch(sig.sosfilt(VOICE,x),main,return_hz=True)
    # Décibel relatif et saturation de la zone très faible. Pas d'amplitude absolue.
    db=np.clip(env[a:b],-29.,7.)
    broad=np.clip(full[a:b],-30.,7.)
    return dict(db=db,broad=broad,semi=fund[a:b],mask=voiced[a:b],offset=round(a*DT,3),
                duration=round((b-a)*DT,3),total=total,wav=path,hz=hz)

def compter(texte):
    """Proxy grossier de densité textuelle pour le français, hors chiffres/abréviations."""
    if not texte or re.search(r'\d|\b[A-Z]{2,}\b',texte):return None
    s=unicodedata.normalize('NFC',texte.casefold()).replace('œ','oe')
    units=0
    for block in re.findall(r"[a-zàâéèêëîïôùûüÿç]+",s):
        expr=re.sub(r"(?:qu|gu(?=[eiéè]))","k",block)
        if not re.search('[aàâeéèêëiîïoôuùûüyÿ]',expr):continue
        if len(expr)>3 and expr.endswith(('e','es')):
            expr=re.sub('es?$','',expr)
        units+=max(1,len(re.findall('[aàâeéèêiîoôuùûy]+|[ïëüÿ]',expr)))
    return units if units else None

def _npvi(intervals):
    # Mesure de variabilité locale sur les intervalles entre pics d'énergie.
    if len(intervals)<2:return None
    u,v=intervals[1:],intervals[:-1]
    return float(np.mean(200*np.abs(u-v)/(u+v+EPS)))

def _range(x,q=(10,90)):
    if len(x)<2:return None
    lo,hi=np.percentile(x,q)
    return float(hi-lo)

def _med(x):
    return float(np.median(x)) if len(x) else None

def decrire(t,texte=''):
    """Résume la dynamique. Tous les temps internes sont en secondes ou millisecondes."""
    dt=DT
    env=t['db'];broad=t['broad'];semi=t['semi'];voice=t['mask']
    d=len(env)*dt
    # Compléter les tout petits creux d'énergie au sein des consonnes.
    silent=np.maximum(env,broad-2)<-19.
    pauses=[(a,b) for a,b in _runs(silent) if b-a>=9 and a>1 and b<len(env)-1]
    pause=max([(b-a)*dt for a,b in pauses],default=0.)
    empty=sum((b-a)*dt for a,b in pauses)
    bridge=env.copy()
    sm=gaussian_filter1d(bridge,1.65)
    padded=np.r_[-28.,sm,-28.]
    peaks,pinfo=sig.find_peaks(padded,height=-15.,distance=9,prominence=3.6)
    peaks=peaks-1
    spaces=np.diff(peaks).astype(float)*dt
    short=spaces[(spaces>=.08)&(spaces<.43)]
    # L'écart relatif de durée ne doit pas réagir à un silence voulu de 500 ms.
    adj=_npvi(short)
    strengths=sm[peaks]
    rate=(len(peaks)-1)/max(.05,spaces.sum()) if len(peaks)>=3 else None
    width=_med(short)
    cratio=None
    if len(spaces)>=3:
        cratio=np.median(np.abs(np.diff(strengths)))
    ampvar=_range(strengths,(15,85)) if len(strengths)>3 else None
    # Modulation temporelle de l'enveloppe entre 1 et 13 Hz.
    clean=sm.copy()
    clean-=np.mean(clean)
    psd=np.abs(rfft(clean*np.hanning(len(clean)),n=max(256,len(clean)),workers=1))**2
    freq=np.fft.rfftfreq(max(256,len(clean)),dt)
    band=(freq>=1)&(freq<=13)
    norm=psd[band]/(np.sum(psd[band])+EPS)
    entropy=float(-np.sum(norm*np.log(norm+1e-12))/np.log(len(norm)))
    # Déplacements de la fondamentale dans les parties voisées proches uniquement.
    mask=voice.copy()
    hit=semi[mask]
    amb=_range(hit) if len(hit)>16 else None
    win=7
    ok=mask[win:]&mask[:-win]
    jump=abs(semi[win:]-semi[:-win])[ok]
    speed=_med(jump) if len(jump)>9 else None
    j90=float(np.percentile(jump,88)) if len(jump)>12 else None
    swing=None
    if len(peaks)>3:
        accented=[_med(semi[max(0,i-4):i+5][mask[max(0,i-4):i+5]]) for i in peaks]
        accents=np.array([q for q in accented if q is not None])
        if len(accents)>3:swing=_med(abs(np.diff(accents)))
    changed=voice.sum()/max(1,np.sum(~silent))
    syll=compter(texte)
    # Le débit textuel est une aide de lecture et non un jugement sur la diction.
    speech=syll/max(.09,d-empty) if syll and syll>1 else None
    gaps=[{'debut':round(t['offset']+a*dt,3),'fin':round(t['offset']+b*dt,3)} for a,b in pauses]
    values={
        'duree_s':d,'pauses_s':empty,'pause_max_ms':pause*1000,'part_pause':empty/d,
        'noyaux':int(len(peaks)),'noyaux_s':rate,'intervalle_ms':None if width is None else 1000*width,
        'variabilite_npvi':adj,'contraste_accents_db':ampvar,'ecart_accents_db':cratio,
        'diversite_enveloppe':entropy,'ambitus_demi_tons':amb,'mouvement_70ms':speed,'elan_70ms':j90,
        'pas_accents_demi_tons':swing,'part_voisee':min(1.,changed),
        'debit_texte_estime':speech,
        'debut_parole_s':t['offset'],'fin_parole_s':t['offset']+d,
    }
    # Convert to JSON-native numbers and exclude any curve of source identity.
    out={k:(None if v is None or not np.isfinite(v) else round(float(v),5)) for k,v in values.items()}
    out['noyaux']=int(len(peaks))
    return out, gaps
