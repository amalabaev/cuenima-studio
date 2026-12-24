"""Durées de référence apprises entre deux appuis voisins."""
from __future__ import annotations

import numpy as np
from ._texte import CODES


def facteurs(texte,sons):
    n=len(sons)
    vecteurs=[]
    for i in range(n+1):
        a=sons[i-1] if i else None
        b=sons[i] if i<n else None
        f=a.code if a else "#"
        g=b.code if b else "#"
        voyelle=f in "aeiuon"
        suite=g in "aeiuon"
        fin=a is not None and a.fin
        debut=b is not None and b.debut
        distance=(b.position if b else len(texte))-(a.position if a else -1)
        x=[1.,int(fin),int(debut),int(voyelle),int(suite),int(voyelle and fin),
           int(suite and debut),int(voyelle and suite),min(distance-1,4),
           int(distance==1),int(distance==2),int(distance>=3),
           b.apres if b else 0,a.avant if a else 0,
           int(a is None),int(b is None),int(a is None and g in "bpk"),
           int(b is None and voyelle),int(a is not None and a.debut),
           int(b is not None and b.fin),int(f==g)]
        x.extend([int(f==s) for s in CODES])
        x.extend([int(g==s) for s in CODES])
        vecteurs.append(x)
    return np.array(vecteurs,dtype="f")


def prevoir(texte,sons,duree,calcul):
    # La parole active varie aussi au cours d'une phrase. Conserver une
    # réserve aux respirations qui n’ont pas déclenché une pause explicite.
    z=facteurs(texte,sons)
    yp=z@calcul
    ref=np.exp(np.clip(yp[:,0],.65,3.1))
    scale=yp[:,1]
    ratio=np.clip(duree/(1.04*ref.sum()),.74,1.26)
    return ref*ratio,np.clip(scale,.33,.87)
