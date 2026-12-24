"""Intervention non persistante sur les états de sortie du réseau de parole.

Une commande par ligne, aucune écriture dans les paramètres du modèle.
Le décodage du son final est celui du moteur. La vidéo n'est pas concernée.
"""
from __future__ import annotations
from functools import lru_cache
import numpy as np
import contextlib
from . import FICHIER,SHA,diagnostic,normaliser,secondes,NOMS,DOSAGES
@lru_cache(maxsize=1)
def ouvrir():
    if not diagnostic()['pret']:raise ValueError('Palette absente ou altérée. Restaurer le fichier de nuances.')
    with np.load(FICHIER,allow_pickle=False) as data:
        x=data['suivi']
        noms=[str(n) for n in data['noms']]
        couches=tuple(map(int,data['couches']))
    if set(noms)!=set(NOMS) or couches!=(8,11,14,17,20) or x.shape!=(len(noms),2,5,2048) or not np.isfinite(x).all():
        raise ValueError('Mauvaises dimensions pour le jeu vocal.')
    return {k:v for k,v in zip(noms,x)},couches

def courbe(texte,opt,n,*,dose_fin=None):
    """Courbe temporelle en trames du codec, avec retour progressif vers la voix au repos."""
    duree,centre=secondes(texte,opt)
    pas=np.arange(n,dtype=np.float32)
    s=pas/12.5
    if opt['debut']==opt['fin']:
        t=np.zeros(n,np.float32)
    else:
        # Amorce avant l'impact, sans saut au mot pivot.
        half=max(.16,min(.48,.19*duree))
        t=np.clip((s-centre+half+.10)/(2*half),0.,1.)
        t=t*t*(3-2*t)
    env=np.power(np.float32(.982),np.maximum(0,pas-1))
    # Sur les phrases longues la deuxième intention doit rester présente.
    if opt['debut']!=opt['fin']:
        enve=np.power(np.float32(.983),np.maximum(0,pas-1-centre*12.5))
    else:enve=env
    # Réduire les sons hors texte provoqués par les fins de réplique trop dirigées.
    retour=np.exp(-np.maximum(0,s-max(.85,1.27*duree+.24))*1.85)
    k=float(opt['dose'])/100.
    a,b=opt['debut'],opt['fin']
    u=k*DOSAGES[a]*(1-t)*env*retour
    k2=k if dose_fin is None else float(dose_fin)/100.
    v=k2*DOSAGES[b]*t*enve*retour
    return np.stack([u,v],-1).astype(np.float32)

def preparer(rows,n=184):
    bank,layers=ouvrir()
    v=[];w=[]
    for item in rows:
        tx=item['text']
        opts=normaliser(item.get('expression') or {'debut':'conversation','dose':0},tx)
        if item.get('intensite_interne') is not None:
            opts=normaliser(dict(opts,dose=item['intensite_interne']),tx)
        v.append(np.stack([bank[opts['debut']],bank[opts['fin']]]))
        fin=item.get('intensite_fin')
        if fin is not None:fin=normaliser(dict(opts,dose=fin),tx)['dose']
        w.append(courbe(tx,opts,n,dose_fin=fin))
    # v : lot × 2 intentions × 2 périodes × 5 étages × 2048
    return layers,np.stack(v),np.stack(w)

@contextlib.contextmanager
def activer(api,rows,portraits=None):
    appuyer=bool(portraits and any(r.get('appui_vocal') for r in rows))
    if not appuyer and not any(r.get('inflexions') or r.get('expression') and r['expression'].get('dose',0)>0 for r in rows):
        yield;return
    import torch
    tt=api.model.talker
    layers,v,w=preparer(rows)
    if len(tt.model.layers)!=28 or tt.config.hidden_size!=2048:
        raise ValueError('Ces réglages nécessitent le générateur Qwen3 Base 1.7B.')
    bascule=None
    if any(r.get('inflexions')for r in rows):
        from . import registre
        suivant=registre.preparer(rows,v,w)
        if suivant:bascule=registre.Bascule(tt,rows,suivant,w.shape[1])
    # Conserver l'arrondi des essais au premier pas. Faire les produits une seule fois.
    force=torch.as_tensor(w,device=tt.device,dtype=torch.float32)
    ax=torch.as_tensor(v,device=tt.device,dtype=torch.float32)
    debut=torch.einsum('bi,bijd->jbd',force[:,0],ax[:,:,0]).to(tt.dtype)[:,None]
    suite=torch.einsum('bti,bijd->jtbd',force[:,1:],ax[:,:,1]).to(tt.dtype)
    cibles=torch.cat([debut,suite],1).contiguous()
    suivre=any(r.get('suivi_mot')==1 for r in rows) and portraits
    if suivre:
        from .suivi import Lecture
        lecture=Lecture(api,rows,portraits,ax)
    if appuyer:
        from .appui import Signal
        signal=Signal(api,rows,portraits,ax)
    handles=[]
    actuel=None
    def intervention(indice):
        step=-1
        def agir(module,entrees,sorties):
            nonlocal step,actuel
            step+=1
            h=sorties[0]
            if h.size(0)!=len(rows) or (step and h.size(1)!=1) or step>=cibles.size(1):
                raise RuntimeError('Progression du décodeur incompatible avec la conduite.')
            if indice==0:
                entier=cibles[:,step]
                actuel=lecture.remplacer(step,entier) if suivre else entier
                if bascule is not None:actuel=bascule.appliquer(step,actuel)
                if appuyer:actuel=signal.ajouter(step,actuel)
            v0=h[:,-1:,:]+actuel[indice,:,None,:]
            if h.size(1)>1:v0=torch.cat((h[:,:-1],v0),1)
            return (v0,*sorties[1:])
        return agir
    try:
        from .cadence import installer
        installer(handles,tt,rows,w.shape[1],lecture=lecture if suivre else None)
        for i,n in enumerate(layers):handles.append(tt.model.layers[n].register_forward_hook(intervention(i)))
        with contextlib.ExitStack() as pile:
            if suivre:pile.enter_context(lecture.conduire())
            if appuyer:pile.enter_context(signal.conduire())
            yield
    finally:
        for h in handles:h.remove()
