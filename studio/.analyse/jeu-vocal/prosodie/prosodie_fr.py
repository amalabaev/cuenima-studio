# SPDX-License-Identifier: Apache-2.0
"""Entrées publiques du modèle de prosodie française.

Code sous Apache-2.0. Profils et coefficients dérivés des extraits SUMM-RE sous
CC BY-SA 4.0. Voir NOTICE.md pour les crédits, transformations et limites.
"""
from __future__ import annotations
from pathlib import Path
import json,math
from functools import lru_cache
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
import scipy.signal as sig
try:
    from . import mesures_fr as mf
except ImportError:
    import mesures_fr as mf

D=Path(__file__).resolve().parent
@lru_cache(maxsize=4)
def _profil(nom):
    return json.loads((D/nom).read_text('utf8'))
def _zero(x,sr,intensite,raison,m=None):
    out=dict(corrige=False,raison=raison,intensite=float(intensite),echantillons=len(x),frequence=int(sr),
                gain_min_db=0.,gain_max_db=0.,variation_10ms_db=0.,gain_rms_db=0.)
    if m:
        out.update(contraste_avant_db=m['contraste_accents_db'],contraste_apres_db=m['contraste_accents_db'],
            noyaux=m['noyaux'],part_voisee=m['part_voisee'])
    return x.copy(),out

def _appuis(t,m,target,i):
    # Réutilisation exactement des mêmes pics que lors de l'apprentissage.
    smooth=gaussian_filter1d(t['db'],1.65)
    loc=sig.find_peaks(np.r_[-28.,smooth,-28.],height=-15.,distance=9,prominence=3.6)[0]-1
    level=smooth[loc]
    spread=float(m['contraste_accents_db'])
    # L'enveloppe existante prime sur le signal mélodique. La correction ne crée
    # jamais un pic indépendant de l'articulation du locuteur.
    voiced=t['mask'];semis=t['semi']
    melodic=[]
    for k in loc:
        a,b=max(0,k-5),min(len(voiced),k+6)
        z=semis[a:b][voiced[a:b]]
        melodic.append(float(np.clip(np.median(z)/4.,-1.,1.)) if len(z)>=4 else 0.)
    melodic=np.asarray(melodic)
    center=np.median(level)
    # Ne pas traiter à l'unisson les deux groupes de souffle.
    offsets=np.zeros(len(level))
    for k,pk in enumerate(loc):
        near=np.abs(pk-loc)<55
        if np.sum(near)>2:offsets[k]=np.median(level[near])-center
    deviations=(level-center-.44*offsets)/max(1.02,spread*.52)
    strong=np.tanh(1.26*deviations+.13*melodic)
    wanted=np.clip((target-spread)*.61,0,1.87)*i
    wanted*=np.clip((m['part_voisee']-.51)/.20,.33,1.)
    # Courte zone neutre aux extrémités. Évolution au milieu des voyelles.
    x=np.arange(len(smooth))
    y=np.interp(x,loc,strong*float(wanted))
    dist=np.min(abs(x[:,None]-loc[None,:]),axis=1)
    fade=1-np.clip((dist-10)/10,0,1)
    y*=fade
    # Lissage à l'échelle d'une articulation, sans réaction au sample ni à la F0.
    return gaussian_filter1d(y,2.35,mode='nearest')
def _puissance(x):
    return float(np.mean(x.astype(np.float64)**2))
def _db_ratio(x,y):
    return 10.*math.log10(max(1e-15,x)/max(1e-15,y))

def sculpter(mono,sr,intensite=.75):
    """Module l'accentuation par une enveloppe lente, sans modifier l'horloge.

    mono est un tableau mono flottant usuel [-1,1], 24 secondes maximum. La
    plage d'intensité est 0 à 1. Renvoie (signal de même taille, rapport dict).
    Choisir 0 pour un signal déjà traité, un effet voulu ou une prise de souffle.
    Les fichiers doivent être traités avant fond sonore et avant mixage final.
    """
    x=np.asarray(mono)
    if x.ndim!=1 or x.dtype.kind!='f':raise ValueError('Sculpter attend un signal flottant mono.')
    if not isinstance(sr,(int,np.integer)) or not 4000<=sr<=192000 or len(x)>mf.MAX_D*sr:
        raise ValueError('Échantillonnage ou durée de prise hors limites.')
    if not np.isfinite(x).all() or not 0<=float(intensite)<=1:raise ValueError('Signal ou intensité hors limites.')
    i=float(intensite)
    if i==0:return _zero(x,sr,i,'désactivé')
    if len(x)<sr*.80:return _zero(x,sr,i,'trop bref')
    if np.max(abs(x))>1.0001:return _zero(x,sr,i,'crête initiale supérieure à pleine échelle')
    t=mf.trace((x,int(sr)))
    if t is None:return _zero(x,sr,i,'silence ou signal inexploitable')
    m,_=mf.decrire(t)
    if m['noyaux']<4 or m['duree_s']<.85:return _zero(x,sr,i,'trop peu d’appuis',m)
    if m['part_voisee']<=.60 or m['ambitus_demi_tons'] is None:
        return _zero(x,sr,i,'prise peu voisée ou chuchotée',m)
    refs=_profil('profil_appuis.json')['groupes']
    target=next(r['p40_db'] for r in refs if r['min']<=m['noyaux']<=r['max'])
    if m['contraste_accents_db']>=target-.43:return _zero(x,sr,i,'contraste déjà présent',m)
    # Gain calculé à cent trames par seconde. Le limiteur consiste à réduire
    # l'enveloppe entière si sa crête dépasserait le plafond, sans écrêter.
    gain0=_appuis(t,m,target,i)
    n=len(gain0)
    coords=np.arange(n)*mf.DT+t['offset']+.5*mf.DT
    # Protection contre la mise en avant des sifflantes. On mesure le rapport
    # d'énergie des aigus dans chaque trame avant d'appliquer le gain large bande.
    if sr>=12000:
        hf=sig.sosfilt(sig.butter(2,3500,fs=sr,btype='highpass',output='sos'),x)
        edges=np.round(np.r_[coords-.005,coords[-1]+.005]*sr).astype(int)
        edges=np.clip(edges,0,len(x))
        power=np.diff(np.r_[0.,np.cumsum(x.astype(np.float64)**2)][edges])
        high=np.diff(np.r_[0.,np.cumsum(hf**2)][edges])
        pcent=np.clip((high/(power+1e-14)-.18)/.365,0,1)
        # L'application d'un gain constant au-delà de la voyelle finale ne doit
        # pas renforcer une consonne située juste après la fenêtre d'analyse.
        ds=max(1,round(.010*sr))
        for segment,j in [(slice(0,edges[0]),0),(slice(edges[-1],len(x)),-1)]:
            p=x[segment];q=hf[segment]
            size=len(p)//ds*ds
            if size:
                rp=np.mean(np.square(p[:size].reshape(-1,ds)),axis=1)
                rq=np.mean(np.square(q[:size].reshape(-1,ds)),axis=1)
                if np.any((rq>1e-7)&(rq>rp*.45)):pcent[j]=1.
        sibilants=gaussian_filter1d(maximum_filter1d(pcent,7),2.)
    else:
        sibilants=np.zeros(n)
    rawp=_puissance(x)
    ax=np.arange(len(x))/sr
    gain=gain0.copy()
    cap=i*1.89
    active=np.minimum(np.clip((np.maximum(t['db'],t['broad'])+29)/13.,0.,1.),1.)
    presence=gaussian_filter1d(maximum_filter1d(active,9),3.)
    # Recentrer l'énergie sans ajouter de composante de haute fréquence à la courbe.
    intercept=0.
    for _ in range(3):
        gain=gain0+intercept
        gain=np.minimum(gain,gain*(1-.99*sibilants))
        gain=gaussian_filter1d(np.clip(gain,-cap,cap)*presence,1.20)
        gd=np.interp(ax,coords,gain)
        level=_db_ratio(_puissance(x*np.power(10.,gd/20)),rawp)
        intercept-=level
    delta=np.max(abs(np.diff(gain)),initial=0.)
    if delta>.31:gain*=.31/delta
    gd=np.interp(ax,coords,gain)
    out=x*np.power(10.,gd/20)
    top=max(.975,float(np.max(abs(x))))
    maxout=float(np.max(abs(out)))
    if maxout>top:
        # Conserver la marge et éviter tout pompage de limiteur. Les sources sans
        # marge sont renvoyées intactes si le recul de niveau devient audible.
        back=20*math.log10(top/maxout)
        if back<-.65:return _zero(x,sr,i,'marge de crête insuffisante',m)
        out*=top/maxout;gain+=back
    out=out.astype(x.dtype,copy=False)
    if np.ptp(gain)<.20:return _zero(x,sr,i,'gain négligeable',m)
    # Ne pas confondre une variation du nombre de pics avec un gain d'accent.
    tr=mf.trace((out,sr))
    if tr is None:return _zero(x,sr,i,'contrôle final inconclusif',m)
    after,_=mf.decrire(tr)
    c=after['contraste_accents_db']
    if c is None or c<m['contraste_accents_db']+.08 or abs(after['noyaux']-m['noyaux'])>1:
        return _zero(x,sr,i,'contraste final non confirmé',m)
    return out,dict(corrige=True,raison='gain large bande sur les appuis existants',intensite=i,echantillons=len(x),frequence=int(sr),
        gain_min_db=round(float(np.min(gain)),4),gain_max_db=round(float(np.max(gain)),4),
        gain_rms_db=round(_db_ratio(_puissance(out),rawp),4),variation_10ms_db=round(float(np.max(abs(np.diff(gain)))),4),
        cible_db=round(target,3),contraste_avant_db=round(m['contraste_accents_db'],3),contraste_apres_db=round(c,3),
        noyaux=m['noyaux'],part_voisee=m['part_voisee'])

# Transformation des métriques avant classement. Aucun spectre brut ni hauteur
# absolue ne sont utilisés. Les termes « bas » / « haut » sont des drapeaux de
# réécoute, pas des consignes automatiques de correction.
_FEATURES=(
    # nom, décalage pour logarithme (None = linéaire), bas, haut
    ('noyaux_s',.5,'appuis espacés','appuis rapprochés'),
    ('intervalle_ms',30.,'intervalles très courts','intervalles longs'),
    ('variabilite_npvi',6.,'intervalles réguliers','intervalles contrastés'),
    ('contraste_accents_db',.7,'accents uniformes','écarts de niveau marqués'),
    ('ecart_accents_db',.6,'appuis voisins de même force','dynamique locale marquée'),
    ('diversite_enveloppe',None,'enveloppe répétitive','enveloppe irrégulière'),
    ('pause_max_ms',140.,None,'pause intérieure longue'),
    ('part_pause',.12,None,'silences intérieurs nombreux'),
    ('ambitus_demi_tons',1.,'intonation peu étendue','intonation très étendue'),
    ('mouvement_70ms',.2,'intonation peu mobile','intonation mobile'),
    ('elan_70ms',.35,'élans mélodiques faibles','grands élans mélodiques'),
    ('pas_accents_demi_tons',.35,'mélodie peu contrastée','mélodie contrastée'),
    ('debit_texte_estime',1.,'densité de mots basse','densité de mots haute'),
)
_F0=(8,9,10,11)
def _trans(m,i):
    name,a,*_=_FEATURES[i]
    v=m.get(name)
    if v is None or not np.isfinite(v):return np.nan
    if i in _F0 and m['part_voisee']<.48:return np.nan
    return math.log(a+v) if a is not None else v
def _predictors(m):
    t=math.log(max(.9,min(5.,m['duree_s']))/2.)
    return np.array([1.,t])
def _standard(m,model):
    names=[x[0] for x in _FEATURES]
    assert model['variables']==names,'Les poids et les descripteurs doivent avoir la même version.'
    x=np.array([_trans(m,i) for i in range(len(_FEATURES))])
    return (x-np.asarray(model['centres'])@_predictors(m))/np.asarray(model['echelles'])
def _pen(z):
    # Zone de tolérance centrale, pénalisation douce jusqu’aux valeurs atypiques.
    a=np.maximum(0.,np.minimum(4.,abs(z))-.57)**1.25
    a=np.where(np.isfinite(z),a,0.)
    return np.r_[np.where(z<0,a,0.),np.where(z>0,a,0.)]
def _pressure(m,model):
    z=_standard(m,model)
    w=np.asarray(model['poids'],dtype=float)
    p=_pen(z)*w
    # Normalisation partielle en fonction des informations réellement présentes.
    present=np.r_[np.isfinite(z),np.isfinite(z)]
    fraction=float(w[present].sum()/max(w.sum(),1e-9))
    return float(p.sum()/max(.62,fraction)),z,p,fraction

def _quality(m,model):
    pressure,z,p,avail=_pressure(m,model)
    # Indice de confiance de mesure, sans prétention probabiliste.
    nr=m['noyaux'];d=m['duree_s'];v=m['part_voisee']
    dur=np.clip((d-.24)/1.30,0,1)
    count=np.clip((nr-1.3)/5.5,0,1)
    conf=float((.47*dur+.53*count)*(.39+.61*np.clip(v/.74,0,1))*np.sqrt(max(.1,avail)))
    if d<.85 or nr<4:conf=min(conf,.24)
    if d>6.4:conf*=max(.5,6.4/d)
    if v<.48:conf=min(conf,.22)
    if d<.36 or nr<2:conf=0.
    center=model['serie']['centre'];span=max(model['serie']['largeur'],1e-6)
    norm=(center-pressure)/span
    raw=50+49*math.tanh(norm)
    score=50+conf*(raw-50)
    notes=[]
    if d<.85 or nr<4:notes.append('peu d’appuis observables')
    if v<.48:notes.append('hauteur peu fiable, souffle ou chuchotement possible')
    if d>6.4:notes.append('durée supérieure aux extraits d’apprentissage')
    n=len(_FEATURES)
    details=[]
    for k in np.argsort(-p):
        i=int(k%n)
        alert=_FEATURES[i][2 if k<n else 3]
        if p[k]<=0 or abs(z[i])<1.4 or not alert:continue
        details.append({'mesure':_FEATURES[i][0],'ecart_relatif':round(float(z[i]),2),'indice':alert})
        if len(details)>=3:break
    if conf>=.25:notes.extend(q['indice'] for q in details)
    return dict(score=round(score,3),confiance=round(conf,4),alertes=notes,ecarts=details)

def analyser(wav,texte='',*,modele=None):
    """Mesures et indice de proximité rythmique pour une prise mono ou stéréo.

    wav = chemin ou paire (signal, fréquence). Le score (0–100) est un indice
    de proximité aux rythmes observés, non une probabilité de voix humaine.
    Pour comparer des prises, garder le même texte et la même intention.
    modele accepte un dictionnaire de coefficients renvoyé par reentrainer.fit().
    """
    path=str(wav) if not isinstance(wav,(tuple,list)) else '<mémoire>'
    tr=mf.trace(wav)
    if tr is None:
        return dict(wav=path,score=0.,confiance=0.,alertes=['aucune parole mesurable'],ecarts=[],mesures={},pauses=[])
    m,gaps=mf.decrire(tr,texte or '')
    metrics=_quality(m,_profil('poids_rythme.json') if modele is None else modele)
    return dict(wav=path,mesures=m,pauses=gaps,**metrics)

def classer(wavs,texte='',*,modele=None):
    """Classe des prises d'une seule réplique. Une égalité conserve l'ordre initial."""
    notes=[]
    for i,w in enumerate(wavs):
        r=analyser(w,texte,modele=modele)
        r['index']=i
        notes.append(r)
    return sorted(notes,key=lambda x:-x['score'])
