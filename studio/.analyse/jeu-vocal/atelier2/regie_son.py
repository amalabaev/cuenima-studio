"""Niveaux relatifs à l'acoustique de chaque décor, sans toucher aux pistes de voix."""
from __future__ import annotations
import math
CANAUX=('fond','details','salle','gestes')
def normaliser(v):
    if not isinstance(v,dict) or not set(v)<=set(CANAUX):
        raise ValueError('Réglage de décor sonore inconnu.')
    res={}
    for k in CANAUX:
        val=v.get(k,0)
        if type(val) not in (float,int) or not -36<=val<=8 or not math.isfinite(val):
            raise ValueError('Chaque niveau du décor doit être compris entre −36 et +8 dB.')
        if round(val,2)!=0:res[k]=round(val,2)
    return res

def regler(scene):
    nom=scene['scene'];v=normaliser(scene.get('son',{}))
    fx={'gare':dict(late_db=-5.,early_db=-3.,ambience_db=-1.5),
        'bureau':dict(detail_db=-4.)}.get(nom,{})
    for canal,dests in [('fond',('ambience_db',)),('salle',('early_db','late_db')),
                       ('details',('detail_db',)),('gestes',('gestes_db',))]:
        if canal not in v:continue
        for cle in dests:
            # Le silence est enregistré par une valeur JSON finie, jamais Infinity.
            fx[cle]=-120 if v[canal]==-36 else v[canal]+fx.get(cle,0.)
    return fx

def separer(fx):
    options=dict(fx or {})
    gestes=options.pop('gestes_db',0.)
    return ({k:(-math.inf if v==-120 else v) for k,v in options.items()},gestes)
def parametres(doc,scene):
    if 'son' in doc:
        niveau=normaliser(doc['son'])
        if niveau:scene['son']=niveau
        else:scene.pop('son',None)
