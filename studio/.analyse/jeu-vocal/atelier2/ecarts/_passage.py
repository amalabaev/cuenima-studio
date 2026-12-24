"""Suivi du rôle autour d'un mot pivot. Exclusivement sur des prises vérifiées.

Une comparaison sur la phrase entière peut masquer un changement de timbre
au milieu. Ces indices restent des motifs de réécoute, jamais une preuve.
Aucun vecteur de voix ni extrait de signal n'est exporté.
"""
from __future__ import annotations

import json
import math
from ._origine import X, _etat, lire
from ..expression import repere_jeu

SOUPLE=frozenset(('confidence','secret','rire','sanglot'))


def cible(option):
    jeu=option.get('expression') or {}
    if (option.get('modele')!='qwen' or not jeu.get('dose') or not jeu.get('pivot')
            or jeu.get('debut')==jeu.get('fin') or not jeu.get('fin')):
        return None
    return jeu


def cle(son,option):
    g=cible(option)
    if not g:return None
    try:
        root=X/'qualite'
        f=root/(son.cle+'.json')
        _etat(root,True)
        _etat(f.parent,True)
        version=_etat(f)
        if version[2]>1024**2:return None
        return g,version
    except (OSError,ValueError):return None


def periodes(q,jeu,duree):
    """Deux intervalles autour du pivot. Écarter le silence de transition."""
    if not jeu or not isinstance(q,dict) or abs(q.get('d',0)-duree)>.035:return None
    words=q.get('words')
    if not words or len(words)<4 or len(words)>200:return None
    fin=0.
    for m,a,b in words:
        if not isinstance(m,str) or not (fin-.015<=a<b<=duree+.03):return None
        fin=b
    rep=repere_jeu(dict(start=0.,end=duree,expression=jeu,words=words))
    if not rep or rep.get('source')!='mot':return None
    t=rep['t']
    j=next((i for i,r in enumerate(words) if abs(r[1]-t)<.002),-1)
    if not 2<=j<=len(words)-2:return None
    a,b,c,d=words[0][1],words[j-1][2],words[j][1],words[-1][2]
    if min(b-a,d-c)<.59:return None
    milieu=(b+c)/2.
    return (max(0.,a-.045),min(milieu,b+.045)),(max(milieu,c-.045),min(duree,d+.045)),t


def mesurer(y,sr,table,role,externe=None):
    from ..indices._signal import extraire
    from ..timbre_externe.analyse import _mesure,SR
    from scipy.signal import resample_poly
    rapport={}
    voix=[]
    for nom,(a,b)in zip(('avant','apres'),table[:2]):
        x=y[round(sr*a):round(sr*b)]
        m=extraire((x,sr)).mesures
        r=dict(hz=m.get('f0_hz'),voise=m.get('voise_s'),noyaux=m.get('noyaux'),
               marge=None,accord=None,activite=None)
        if externe is not None and role in externe._refs:
            k=math.gcd(sr,SR)
            s=_mesure(externe._session,resample_poly(x,SR//k,sr//k))
            r['activite']=round(float(s.voix_s),3)
            if s.vecteur is not None:
                z={c:float(s.vecteur@rep) for c,rep in externe._refs.items()}
                r['accord']=round(z[role],4)
                r['marge']=round(z[role]-max(v for p,v in z.items()if p!=role),4)
                voix.append(s.vecteur)
        rapport[nom]=r
    rapport['continuite']=round(float(voix[0]@voix[1]),4) if len(voix)==2 else None
    rapport['t']=round(table[-1],3)
    return rapport


def analyser(son,option,externe):
    sig=cle(son,option)
    if not sig:return None
    jeu,_=sig
    f=X/'qualite'/(son.cle+'.json')
    table=periodes(json.loads(f.read_text(encoding='utf-8-sig')),jeu,son.duree)
    if not table or cle(son,option)!=sig:return None
    y,sr=lire(son)
    return mesurer(y,sr,table,son.role,externe)

def signaler(r,base,jeu):
    """Alerte uniquement sur un écart durable, jamais sur une note isolée."""
    if not r or not base or not jeu:return None
    a,b=r['avant'],r['apres']
    if not all((q['voise']or 0)>=.39 and(q['noyaux']or 0)>=2 and q['hz'] for q in (a,b)):return None
    if {jeu.get('debut'),jeu.get('fin')}&SOUPLE:return None
    variation=12.*math.log2(b['hz']/a['hz'])
    absolu=[12.*math.log2(z['hz']/base)for z in (a,b)]
    haut=max(absolu)
    # Autoriser les grands élans cohérents avec le portrait. Un écart
    # isolé de similarité ne permet pas d'écarter la prise d'un acteur.
    voix=all(z['marge'] is not None and z['activite']>=.8 for z in (a,b))
    conflit=voix and abs(a['marge']-b['marge'])>=.29 and min(a['marge'],b['marge'])<-.025
    suspect=voix and min(a['accord'],b['accord'])<.27 and r['continuite']<.30
    fort=abs(variation)>=10.5 and haut>10.5 and (conflit or suspect)
    serie=voix and min(absolu)>12. and max(a['marge'],b['marge'])<-.04
    if not(fort or serie or (abs(variation)>16. and haut>14.)):return None
    type_alerte='ensemble' if serie else 'cassure'
    revoir='Le registre s’écarte du personnage sur les deux parties de la réplique.' if serie else (
        'Le timbre semble changer au milieu de la réplique.' if fort else
        'Grand saut de hauteur. Vérifie la continuité de la voix au changement de jeu.')
    return dict(type=type_alerte,avis=revoir,solide=bool(fort or serie),instant=r['t'],
                avant_hz=round(a['hz'],1),apres_hz=round(b['hz'],1),ecart_dt=round(variation,1))


def completer(ctrl,ligne,option,rapport):
    if (not rapport or not cible(option)or ctrl._arrete or not ctrl._reserve(43)or
            any(m.startswith('Contrôle déjà')or m.startswith('Mesure indisponible')
                for m in rapport.get('motifs',[]))):return
    from . import _LOCK
    if not _LOCK.acquire(blocking=False):return
    try:
        paire=ctrl._piste(ligne,option)
        if not paire:return
        son,_=paire
        vers=analyser(son,option,ctrl._externe)
        alerte=signaler(vers,ctrl.voix[son.role][1],cible(option))
        if not alerte:return
        rapport.update(passage=alerte,etat='a_ecouter',decalage='a_ecouter')
        rapport['alertes'].append(alerte['avis'])
        if alerte['solide']:rapport['timbre']='a_ecouter'
    finally:_LOCK.release()
