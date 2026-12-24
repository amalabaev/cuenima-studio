"""Inférence NumPy des appuis de parole. Les poids sont fusionnés à l’export."""
from __future__ import annotations

import numpy as np


def _silu(x):
    return x/(1.+np.exp(np.clip(-x,-60,60)))


def _couche(x,params,cle,d=1):
    poids=params[cle+"w"]
    taille=len(poids)
    if taille==1:
        v=x@poids[0]
    else:
        bord=d*(taille//2)
        p=np.pad(x,((bord,bord),(0,0)))
        v=p[:len(x)]@poids[0]
        for j in range(1,taille):
            v+=p[d*j:d*j+len(x)]@poids[j]
    return v+params[cle+"b"]


def estimer(x,params):
    y=_silu(_couche(x,params,"e"))
    for j,d in enumerate(params["d"]):
        z=_silu(_couche(y,params,"c"+str(j),int(d)))
        y=_silu(y+_couche(z,params,"f"+str(j)))
    return y@params["tw"]+params["tb"]
