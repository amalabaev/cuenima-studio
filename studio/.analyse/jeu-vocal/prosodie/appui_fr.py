# SPDX-License-Identifier: Apache-2.0
"""Appui local sur un mot déjà prononcé. Les échantillons gardent leur date."""
from __future__ import annotations
from pathlib import Path
import math,json,re,unicodedata
from functools import lru_cache
import numpy as np
import scipy.signal as sig
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
D=Path(__file__).resolve().parent
@lru_cache(maxsize=1)
def charger():
    return json.loads((D/'profil_focus.json').read_text('utf8'))

def _unaccent(txt):
    return ''.join(c for c in unicodedata.normalize('NFD',txt.casefold().replace('œ','oe')) if c.isalnum())
def bornes(calage,debut_car,fin_car):
    """Trouve les bornes CTC du ou des mots qui couvrent une plage de caractères."""
    source=calage['text'];words=calage['words']
    if not 0<=debut_car<fin_car<=len(source):raise ValueError('Sélection de caractères incorrecte.')
    if not words:raise ValueError('Il manque le calage des mots.')
    start=len(_unaccent(source[:debut_car]));end=len(_unaccent(source[:fin_car]))
    s0=_unaccent(source)
    seq=[_unaccent(w) for w,a,b in words]
    if ''.join(seq)!=s0:raise ValueError('Le texte et les mots du calage ne concordent pas.')
    if start==end:raise ValueError('La sélection ne contient aucun mot.')
    ptr=0;sel=[]
    for token,(word,a,b) in zip(seq,words):
        if ptr<end and ptr+len(token)>start:sel.append((a,b,word))
        ptr+=len(token)
    if not sel:raise ValueError('Aucun mot calé dans cette sélection.')
    return float(sel[0][0]),float(sel[-1][1])

def localiser(calage,mot,occurrence=1):
    """Le numéro d’occurrence commence à 1. La casse est indifférente."""
    if not isinstance(mot,str) or not mot.strip():raise ValueError('Mot ou groupe de mots requis.')
    if not isinstance(occurrence,int) or occurrence<1:raise ValueError('Numéro d’occurrence positif requis.')
    target=mot.strip().replace('’',"'")
    text=calage['text'].replace('’',"'")
    pat=r'(?<!\w)'+r'\s+'.join(re.escape(t) for t in target.split())+r'(?!\w)'
    matches=list(re.finditer(pat,text,re.I))
    if len(matches)<occurrence:raise ValueError('Mot ou occurrence introuvable dans le texte calé.')
    return bornes(calage,*matches[occurrence-1].span())

def _frames(power,sr,edges):
    # 5 ms par case. Fenêtre d'environ 25 ms pour l'évolution des voyelles.
    cs=np.r_[0.,np.cumsum(np.square(power,dtype=np.float64))]
    data=np.diff(cs[edges])/np.maximum(1,np.diff(edges))
    return gaussian_filter1d(np.maximum(0.,data),2.,mode='nearest')
def _bands(x,sr):
    # Filtrage causal court et analyse à 200 points par seconde.
    ns=max(1,int(math.ceil(len(x)/sr*200)))
    edges=np.minimum(len(x),np.round(np.arange(ns+1)*sr/200.).astype(int))
    t=(edges[1:]+edges[:-1])/(2.*sr)
    body=sig.sosfilt(sig.butter(2,[160.,min(2700.,.42*sr)],fs=sr,btype='bandpass',output='sos'),x)
    hi=sig.sosfilt(sig.butter(2,min(3600.,.43*sr),fs=sr,btype='highpass',output='sos'),x)
    eb=_frames(body,sr,edges);eh=_frames(hi,sr,edges);et=_frames(x,sr,edges)
    db=10.*np.log10(eb+1e-14);full=10.*np.log10(et+1e-14)
    hiss=np.clip(eh/(et+1.e-14),0.,1.)
    return t,db,full,hiss

def _levels(t,db,full,hiss,a,b):
    within=(t>=a)&(t<b);outside=(t<a-.045)|(t>b+.045)
    if np.sum(within)<6 or np.sum(outside)<20:return None
    vref=float(np.percentile(db[outside],92))
    speech=outside&(db>=vref-21.)&(hiss<.62)
    if speech.sum()<15:return None
    base=float(np.percentile(db[speech],80))
    peak=float(np.percentile(db[within],80))
    return dict(delta_db=peak-base,base=base,creste=peak,word=within,rest=speech)

def _valider(mono,sr,debut,fin,intensite):
    x=np.asarray(mono)
    if x.ndim!=1 or x.dtype.kind!='f' or x.dtype.itemsize<4:raise ValueError('Signal mono float32 ou float64 requis.')
    if not isinstance(sr,(int,np.integer)) or not 8000<=sr<=192000 or len(x)>24*sr:
        raise ValueError('Fréquence ou durée hors limites.')
    if not np.isfinite(x).all() or not 0<=intensite<=1:raise ValueError('Signal ou intensité hors limites.')
    if not 0<=debut<fin<=len(x)/sr+.0005:raise ValueError('La plage du mot sort du fichier.')
    return x

def accentuer(mono,sr,debut,fin,intensite=1.,*,modele=None):
    """Renforce l'énergie d'un mot, aux mêmes instants et sans changer la hauteur.

    Le signal fourni est la prise mono sèche, dans le repère temporel du calage.
    debut et fin sont exprimés en secondes. intensite varie de 0 à 1. Le retour
    est (signal mono de même taille, rapport). L'option modele permet de valider
    d'autres profils appris sur des paires de prises.
    """
    x=_valider(mono,sr,debut,fin,intensite)
    a,b=float(debut),float(fin)
    report=dict(debut=a,fin=b,intensite=float(intensite),echantillons=len(x),frequence=int(sr),
                corrige=False,gain_max_db=0.,gain_rms_db=0.,variation_10ms_db=0.)
    def reject(why):
        report['raison']=why
        return x.copy(),report
    if intensite==0:return reject('désactivé')
    if b-a<.056 or b-a>1.9:return reject('groupe trop bref ou trop long')
    if b-a>.65*len(x)/sr:return reject('trop peu de contexte voisin')
    if np.max(abs(x))>1.00001:return reject('signal initial hors échelle')
    t,db,full,hiss=_bands(x,sr)
    z=_levels(t,db,full,hiss,a,b)
    if z is None or z['creste']<-82. or z['delta_db']<-19.:
        return reject('niveau local trop faible ou calage à revoir')
    model=charger() if modele is None else modele
    rise=model['variation_mediane_db']+model['pente']*(z['delta_db']-model['reference_db'])
    report.update(relief_avant_db=round(z['delta_db'],4),cible_apprise_db=round(rise,4))
    wanted=float(np.clip(rise,0.,3.55)*intensite)
    if wanted<.28:return reject('appui déjà présent')
    u=(t-a)/(b-a)
    g=np.interp(u,model['contour_t'],model['contour_g'])
    # Un fondu entre syllabes évite un changement de niveau dans une consonne.
    edge=min(.056,.019+(b-a)*.16)
    phase=np.minimum((t-(a-.018))/edge,(b+.018-t)/edge)
    envelope=.5-.5*np.cos(math.pi*np.clip(phase,0.,1.))
    # Conserver la transition vers les syllabes faibles. La protection des
    # consonnes très aiguës est strictement atténuatrice pour le gain ajouté.
    guarded=np.clip((hiss-.33)/.30,0.,1.)
    hiss_guard=gaussian_filter1d(maximum_filter1d(guarded,5),2.25)
    # Compléter l'indice lissé par un contrôle indépendant sur les consonnes
    # de 10 ms très aiguës. Un sifflement bref peut disparaître par lissage.
    if sr>=12000:
        stride=sr//100;nb=len(x)//stride
        sig_hi=sig.sosfilt(sig.butter(2,3600.,fs=sr,btype='highpass',output='sos'),x)
        raw=np.square(x[:nb*stride].reshape(-1,stride),dtype=float).mean(axis=1)
        high=np.square(sig_hi[:nb*stride].reshape(-1,stride),dtype=float).mean(axis=1)
        excess=(high>raw*.50)&(high>2e-7)
        if excess.any():
            indices=np.minimum(nb-1,np.floor(t*sr/stride).astype(int))
            safety=gaussian_filter1d(maximum_filter1d(excess[indices].astype(float),11),1.9)
            hiss_guard=np.maximum(hiss_guard,safety)
    present=gaussian_filter1d(np.clip((db-z['creste']+21)/12,0,1),2.5)
    g=g*envelope*(1.-.99*hiss_guard)*(.60+.40*present)
    gain=gaussian_filter1d(g,1.85,mode='nearest')*(wanted*1.06)
    # Limite de pente pour éviter un coup de volume sur « me », « y », « pas ».
    step=float(np.max(np.abs(np.diff(gain)),initial=0.))
    if step>.46:gain*=.46/step
    start=max(0,int((a-.08)*sr));end=min(len(x),math.ceil((b+.08)*sr))
    sl=slice(start,end);axis=np.arange(start,end)/sr
    gd=np.interp(axis,t,gain)
    xp=x[sl].astype(float,copy=False)
    # Réduire le geste entier à la marge de crête disponible. Aucun limiteur
    # dynamique par échantillon, aucun déplacement ou retrait d’échantillon.
    active=gd>.002
    if not np.any(active):return reject('gain nul')
    possible=20.*np.log10(.975/np.maximum(1e-14,np.abs(xp[active])))
    limit=float(np.clip(np.min(possible/gd[active]),0,1))
    if limit<1.:gain*=limit;gd*=limit
    if np.max(gd)<.22:return reject('marge de crête insuffisante ou sifflante protégée')
    source_power=float(np.sum(np.square(x,dtype=float)))
    extra=float(np.sum(xp**2*(10.**(gd/10.)-1.)))
    boost_db=10.*math.log10(1.+extra/max(source_power,1.e-14))
    if boost_db>.60:
        adjust=.60/boost_db;gain*=adjust;gd*=adjust
    y=x.copy();y[sl]=xp*10.**(gd/20.)
    after=_levels(*_bands(y,sr),a,b)
    if after is None or after['delta_db']<z['delta_db']+.12:return reject('effet trop faible')
    diff=10.*np.log10(np.sum(np.square(y,dtype=float))/np.sum(np.square(x,dtype=float)))
    report.update(raison='appui vocal local',corrige=True,relief_apres_db=round(after['delta_db'],4),
                  variation_appui_db=round(after['delta_db']-z['delta_db'],4),
                  gain_max_db=round(float(np.max(gd)),4),gain_rms_db=round(float(diff),4),
                  variation_10ms_db=round(float(np.max(abs(gain[2:]-gain[:-2]),initial=0.)),4))
    return y,report

def accentuer_mot(mono,sr,calage,mot,occurrence=1,intensite=1.):
    """Raccourci pour un mot contenu dans le dictionnaire de calage du projet."""
    start,end=localiser(calage,mot,occurrence)
    y,r=accentuer(mono,sr,start,end,intensite)
    r.update(mot=mot,occurrence=int(occurrence))
    return y,r
