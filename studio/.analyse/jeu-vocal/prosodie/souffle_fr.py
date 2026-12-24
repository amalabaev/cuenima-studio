# SPDX-License-Identifier: Apache-2.0
"""Atténuation facultative d'un souffle saillant à l'intérieur d'une pause.

Fonction prévue pour une réplique mono sèche et son calage CTC avant montage.
La forme des mots, les silences extérieurs et l'horloge restent intacts.
Un calage défectueux reste possible. Réécouter toute décision de correction.
"""
from __future__ import annotations
import math,re,unicodedata
from collections import Counter
import numpy as np
import scipy.signal as sig
if __package__:
    from . import appui_fr as af
    from .reperer_souffles import reperer
else:
    import appui_fr as af
    from reperer_souffles import reperer

def _simple(word):
    return ''.join(z for z in unicodedata.normalize('NFD',word.casefold().replace('ç','s')) if z.isalpha())
def _suspect(prev,nxt):
    # Filtre lexical volontairement conservateur. Une consonne finale muette
    # peut exclure une inspiration, ce qui est préférable à un mot amputé.
    return (re.search(r'(?:[fsvxzj]|ch|ph|sh|[fsvxzgjc]e|che|phe|ss|ss[e]s?)$',_simple(prev))
         or re.match(r'(?:[fsvxzj]|ch|ph|sh|th|[gc][eiy])',_simple(nxt)))
def _db(v):
    return 10.*math.log10(max(1.e-14,float(v)))
def _cosine(x):
    return .5-.5*np.cos(math.pi*np.clip(x,0.,1.))
def _very_high(x,sr,i,j,ref):
    # Mesure de secours non lissée. Une sifflante brève peut être atténuée
    # artificiellement par la fenêtre d'observation habituelle.
    margin=round(.015*sr)
    v=x[max(0,i-margin):j+margin].astype(float)
    filt=sig.sosfilt(sig.butter(2,3600.,fs=sr,btype='highpass',output='sos'),v)
    stride=round(.005*sr);L=len(v)//stride*stride
    p=(v[:L].reshape(-1,stride)**2).mean(axis=1)
    q=(filt[:L].reshape(-1,stride)**2).mean(axis=1)
    return bool(np.any((q>=.48*p)&(p>10.**((ref-22.)/10.))))

def adoucir_souffles(mono,sr,calage,intensite=.8,*,apres_mots=None):
    """Retourne (signal de même taille, rapport), sans modifier le signal d'entrée.

    mono est un vecteur float32 ou float64 dans la plage -1 à 1.
    sr est la fréquence d'échantillonnage en Hz. Le calage complet contient
    text, words, marks, cer et d dans le repère temporel de la prise sèche.
    L'intensité va de 0 à 1. Les valeurs supérieures à 0 restent plafonnées
    à une atténuation locale de 4,5 dB. Une liste apres_mots, numérotée à
    partir de 1, limite le traitement aux intervalles indiqués.
    """
    x=np.asarray(mono)
    if x.ndim!=1 or x.dtype.kind!='f' or x.dtype.itemsize<4:raise ValueError('Signal mono float32 ou float64 requis.')
    if not isinstance(sr,(int,np.integer)) or not 8000<=sr<=192000 or len(x)>24*sr:raise ValueError('Fréquence ou durée hors limites.')
    if not np.isfinite(x).all() or not 0<=intensite<=1:raise ValueError('Signal ou intensité invalides.')
    report=dict(corrige=False,nombre=0,interventions=[],ecart_max_db=0.,gain_rms_db=0.,variation_10ms_db=0.,
                intensite=float(intensite),echantillons=len(x),frequence=int(sr))
    def skip(why):
        report['raison']=why
        return x.copy(),report
    if intensite==0:return skip('désactivé')
    if sr<16000:return skip('aigus hors bande de contrôle')
    if len(x)<.5*sr or np.max(abs(x))>1.00001:return skip('prise trop courte ou hors échelle')
    if not isinstance(calage,dict):raise TypeError('Dictionnaire de calage requis.')
    words=calage.get('words') or []
    marks=calage.get('marks') or []
    cer=calage.get('cer')
    if not words or not marks or not calage.get('text') or cer is None or 'd' not in calage:
        return skip('calage CTC incomplet')
    if not 0.<=float(cer)<=.12:return skip('transcription trop incertaine')
    if abs(float(calage['d'])-len(x)/sr)>.005:return skip('durée du calage incompatible')
    if ''.join(af._unaccent(w) for w,_,_ in words)!=af._unaccent(calage['text']):
        return skip('calage lexical incompatible')
    if any(a<0 or b<=a or b>len(x)/sr+.002 for _,a,b in words):
        return skip('bornes de mots incorrectes')
    if any(q[2]>r[1]+.001 for q,r in zip(words,words[1:])):
        return skip('mots superposés dans le calage')
    allowed=None if apres_mots is None else {int(k) for k in apres_mots}
    proposals=reperer(x,sr,calage)
    if not proposals:return skip('aucun intervalle saillant')
    t,db,full,hiss=af._bands(x,sr)
    speech=np.zeros(len(t),dtype=bool)
    for w,a,b in words:speech|=(t>=a)&(t<b)
    if speech.sum()<15:return skip('contexte trop court')
    ref=float(np.percentile(full[speech],80))
    y=x.copy();decisions=[];reasons=Counter();taken=set()
    for c in sorted(proposals,key=lambda z:-z['niveau_relatif_db']):
        k=c['apres_mot']
        if k in taken or allowed is not None and k not in allowed:
            reasons['hors sélection']+=1;continue
        prev,_,u=words[k-1];nxt,v,_=words[k]
        a,b=c['debut_s'],c['fin_s']
        level=c['niveau_relatif_db']
        if level < -8.5:
            reasons['souffle déjà discret']+=1;continue
        if level > -2 or c['part_voisee']>.08:
            reasons['son possiblement articulé']+=1;continue
        if v-u<.205 or a-u<.052 or b-a<.105:
            reasons['marge de parole insuffisante']+=1;continue
        if _suspect(prev,nxt):
            reasons['consonne voisine protégée']+=1;continue
        if any(ch.isalnum() and u<at<v for ch,at in marks):
            reasons['lettre calée dans la pause']+=1;continue
        before=(t>=u-.005)&(t<=a-.012)
        after=(t>=b-.010)&(t<=v+.044)
        zone=(t>=a-.0002)&(t<=b+.0002)
        if not (before.any() and after.any() and zone.any()):continue
        # Exiger une délimitation acoustique des deux côtés. L'observation de
        # l'après peut dépasser le repère CTC, l'atténuation s'arrête avant.
        if min(full[before])>ref-24 or min(full[after])>ref-21:
            reasons['absence de creux séparateur']+=1;continue
        lo,med,hi=np.percentile(hiss[zone],[10,50,90])
        if med<.09 or hi>.42 or hi-lo>.25:
            reasons['spectre de parole ou sifflante possible']+=1;continue
        left=max(u+.020,a-.020)
        right=min(v-.004,b+.023)
        i=max(0,math.ceil(left*sr));j=min(len(y),math.floor(right*sr))
        if j-i<.12*sr:
            reasons['plage protégée trop courte']+=1;continue
        if _very_high(x,sr,i,j,ref):
            reasons['trame sifflante protégée']+=1;continue
        depth=min(4.5,10.6+level)*float(intensite)
        if depth<.20:
            reasons['correction négligeable']+=1;continue
        span=(j-i)/sr
        ramp_out=min(.051,.32*span)
        ramp_in=min(.061,.36*span)
        tt=np.arange(j-i)/sr
        gain=-depth*_cosine(tt/ramp_in)*_cosine((tt[-1]-tt)/ramp_out)
        step=round(.010*sr)
        variation=float(np.max(abs(gain[step:]-gain[:-step]),initial=0.))
        local=x[i:j].astype(float)*10.**(gain/20.)
        attenuation=_db(local@local)-_db(x[i:j].astype(float)@x[i:j].astype(float))
        if attenuation>-.25 or variation>1.55:
            reasons['enveloppe non retenue']+=1;continue
        y[i:j]=local.astype(x.dtype)
        taken.add(k)
        decisions.append(dict(apres_mot=k,debut_s=round(i/sr,6),fin_s=round(j/sr,6),
            niveau_initial_relatif_db=level,attenuation_max_db=round(depth,4),
            gain_rms_local_db=round(attenuation,4),variation_10ms_db=round(variation,4)))
    report['ignores']=dict(reasons)
    if not decisions:return skip('aucun souffle à réduire avec suffisamment de certitude')
    # Contrôle final au sample près. Une mauvaise borne ne doit agir sur aucun mot.
    for word,a,b in words:
        sl=slice(math.floor(a*sr),math.ceil(b*sr))
        if not np.array_equal(x[sl],y[sl]):return skip('protection finale des mots')
    diff=_db(np.sum(np.square(y,dtype=float)))-_db(np.sum(np.square(x,dtype=float)))
    if diff<-.65:return skip('atténuation globale excessive')
    report.update(corrige=True,nombre=len(decisions),interventions=sorted(decisions,key=lambda z:z['debut_s']),
       raison='atténuation localisée hors mots',ecart_max_db=max(z['attenuation_max_db'] for z in decisions),
       gain_rms_db=round(diff,4),variation_10ms_db=max(z['variation_10ms_db'] for z in decisions))
    return y,report
