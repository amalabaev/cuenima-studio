"""Indice de préférence relatif sur les voix de fiction du studio.

Les valeurs ne représentent ni des probabilités ni une mesure de naturel.
La durée et le texte n'entrent pas dans la prédiction. Le jeu voulu sert
ensuite à comparer les prises d'une même ligne.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import math,hashlib,io
POIDS=Path(__file__).with_name('interprete.npz')
SHA='a06ff74fa236ebb589dedf775f6f27197310407f4acdcf1cb3e4bda856f21903'
ACTEURS={'I':'portraits/essai_I_v1','L':'portraits/essai_L_d1','M':'age/mamie_07_v'}
VOIX='?JACTP'
def disponible():
    return POIDS.is_file() and not POIDS.is_symlink() and POIDS.stat().st_size==503916

@lru_cache(maxsize=2)
def ouvrir(nom):
    import numpy as np
    if nom not in ('avec','sans') or not disponible():raise ValueError('Indice de jeu absent.')
    buf=POIDS.read_bytes()
    if hashlib.sha256(buf).hexdigest()!=SHA:raise ValueError('Indice de jeu modifié.')
    n=184 if nom=='avec' else 123
    tailles={'mu':(n,), 'sig':(n,), 'beta':(), 'biais':(6,), 'coef':(822,6),'prototypes':(822,n)}
    info={}
    with np.load(io.BytesIO(buf),allow_pickle=False) as doc:
        for cle,forme in tailles.items():
            q=doc[nom+'_'+cle].astype('f4')
            if q.shape!=forme or not np.isfinite(q).all():raise ValueError('Forme de l’indice de jeu incorrecte.')
            q.flags.writeable=False;info[cle]=q
    if not (info['sig']>0).all():raise ValueError('Échelle incorrecte.')
    return info

def calculer(prise,zones,role):
    from .acoustique import dessiner
    import numpy as np
    z=dessiner(prise,zones,role)
    if z is None:return {}
    mode='avec' if 'ced' in z else 'sans'
    noms=('ac','mel','sp','mf','ced') if mode=='avec' else ('ac','mel','sp','mf')
    x=np.concatenate([z[k] for k in noms])
    m=ouvrir(mode)
    q=np.clip((x-m['mu'])/m['sig'],-3.,3.)
    d=np.square(m['prototypes']-q).mean(axis=1)
    if not np.isfinite(d).all() or np.min(d)>2.5:return {}
    out=np.exp(-m['beta']*d)@m['coef']+m['biais']
    if not np.isfinite(out).all():return {}
    return dict(mode=mode,indices={c:round(float(v),4) for c,v in zip(VOIX,out)})

# Aucune étiquette de peur ou de naturel n'est assez fiable pour pondérer le montage.
CIBLES={'sourire':'J','rire':'J','agacement':'A','sanglot':'T','fragile':'T','confidence':'C','secret':'C'}
def appuyer(ligne,prise,controle):
    """Avantager quelques lectures intelligibles et sans alerte, sans aucun veto."""
    exp=prise.get('expression') or {}
    debut=exp.get('debut')
    if (debut not in CIBLES or exp.get('fin')!=debut or exp.get('dose',0)<48 or
        prise.get('modele')!='qwen' or prise.get('ref')!=ACTEURS.get(ligne.get('p')) or
        prise.get('continuite') or ligne.get('modele_jeu') or ligne.get('ecoute') or
        prise.get('parasite',{}).get('niveau') or prise.get('revoir') or
        prise.get('cer_choix',1.)>.09 or prise.get('duree',0)<.60 or
        (prise.get('couleur') is not None and prise['couleur']<-.025) or
        controle.get('decalage')=='a_ecouter' or controle.get('souffle')=='present' or
        not prise.get('motifs',{}).get('jeu demandé')):return 0.
    v=controle.get('perception') or {}
    q=v.get('indices') or {}
    if not all(type(q.get(k)) in (int,float) and math.isfinite(q[k]) for k in VOIX):return 0.
    code=CIBLES[debut]
    # Un rire est parfois pris pour un sanglot. N'arbitrer que les cas francs.
    marge=q[code]-max(q[z] for z in VOIX if z!=code)
    if marge<.07:return 0.
    seuil=.38 if code in 'JA' else .29
    if q[code]<=seuil:return 0.
    avantage=min(1.,.83*(q[code]-seuil)+.92*marge)
    limite={'rire':7.,'sourire':4.,'agacement':5.,'sanglot':6.,'fragile':3.,'confidence':3.,'secret':3.}[debut]
    if v.get('mode')=='sans':limite*=.62
    return round(avantage*limite*min(1.,exp['dose']/68.),3)
