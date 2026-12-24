"""Pilotage du débit par rétroaction dans Qwen3-TTS Base 1,7B.

Les axes sont propres au modèle, les points de repos propres aux trois voix.
Ils proviennent des statistiques de phrases prononcées plus lentement ou plus
vite. À la lecture on agit pendant la synthèse, avant la production du son.
Aucun étirement d'un enregistrement, aucune écriture dans les poids du moteur.

Débit par projection, voir https://arxiv.org/abs/2609.33810. Mesure,
étalonnage et implémentation sur le corpus de fiction français du studio.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import hashlib, io
from .registre import PORTRAITS

FICHIER=Path(__file__).with_name('cadence.npz')
SHA='3668a5b1994cf51aec86be201b1ed682dab6153caf20a9eac7ad2b67d30e1df2'
COUCHES=(17,14,17)


@lru_cache(maxsize=1)
def banque():
    import numpy as np
    data=FICHIER.read_bytes()
    if len(data)>30000 or hashlib.sha256(data).hexdigest()!=SHA:
        raise ValueError('Restaurer les réglages de débit des voix.')
    with np.load(io.BytesIO(data),allow_pickle=False)as f:
        a,c,s=(f[k]for k in ('axes','centres','echelles'))
        ok=tuple(f['portraits'])==PORTRAITS
    if not ok or a.shape!=(3,2048) or c.shape!=(3,3) or s.shape!=(3,):
        raise ValueError('Axes de commande du débit incomplets.')
    return a,c,s


def reglages(ligne):
    if ligne.get('cadence_directe')in(1,2):
        v=ligne.get('inflexions',{}).get('debit',0.)
        if v:
            if type(v)not in (int,float) or not -100.<=v<=100.:
                raise ValueError('Débit demandé hors limites.')
            dose=abs(v)/100.
            if ligne['cadence_directe']==2:
                # Réserve de diction dans les deux personnages les plus
                # sensibles aux ralentissements et aux accélérations extrêmes.
                i=PORTRAITS.index(ligne['ref'])
                dose*=((.75,1.,.70)if v<0 else (.9,1.,.72))[i]
            yield 0, (-1.25 if v<0 else 1.35), dose, 1, False


def table(rows,n):
    """Un axe unitaire, un centre, une cible et un gain par pas et par voix."""
    import numpy as np
    par_axe={}
    for i,ligne in enumerate(rows):
        for dim,cible,gain,debut,plafond in reglages(ligne):
            rang=PORTRAITS.index(ligne['ref'])
            a,c,s=banque()
            if dim not in par_axe:
                par_axe[dim]=(a[dim],s[dim],np.zeros(len(rows),dtype='f4'),
                     np.zeros((n,len(rows),3),dtype='f4'))
            _,_,centres,commandes=par_axe[dim]
            centres[i]=c[dim,rang]
            commandes[:,i,0]=cible
            commandes[debut:,i,1]=gain
            commandes[:,i,2]=0. if plafond else 3.6
    return par_axe


def croiser(rows,n,lecture):
    """Construire une seconde commande si le débit change avec l'intention.

    La même lecture causale que celle de la bascule suit le texte généré.
    Si le mot n'est pas repérable on garde l'estimation selon la phrase.
    Le délai de secours des autres voix du lot n'écrase jamais un vrai repère.
    """
    import numpy as np
    from . import secondes
    attente=np.zeros((n,len(rows)),dtype='f4')
    suivi=np.zeros(len(rows),dtype='bool')
    fin=[]
    selection=getattr(lecture,'reperes',{})
    for i,r in enumerate(rows):
        v=r.get('cadence_fin')
        if v is None:
            fin.append(r)
            continue
        exp=r['expression']
        assert exp['debut']!=exp['fin']
        fin.append(dict(r,inflexions={**r.get('inflexions',{}),'debit':v}))
        if i in selection:suivi[i]=True
        else:
            _,t=secondes(r['text'],exp)
            u=np.clip(.5+(.08*np.arange(n)-t+.065)/.32,0.,1.)
            attente[:,i]=u*u*(3.-2.*u)
    return fin,suivi,attente


def installer(pile,tt,rows,n=184,*,lecture=None):
    """Appeler avant les gestes d'interprétation. L'appelant retire les hooks."""
    if not any(r.get('cadence_directe') for r in rows):return
    import torch
    depart=table(rows,n)
    virage=any(r.get('cadence_fin') is not None for r in rows)
    if virage:
        autres,choix,grille=croiser(rows,n,lecture)
        avec_lecture=bool(choix.any())
        suivi=torch.as_tensor(choix,device=tt.device)
        temps=torch.as_tensor(grille,device=tt.device)
        arrivee=table(autres,n)
        # Un zéro au départ ou à l'arrivée signifie "laisser faire la voix".
        import numpy as np
        for cle in depart.keys()|arrivee.keys():
            a,b=(q.get(cle)for q in (depart,arrivee))
            axe,unite,_,forme=a or b
            bases=np.where(a[3][:,:,1].max(0)>0,a[2],b[2]) if a and b else (a or b)[2]
            depart[cle]=axe,unite,bases,a[3]if a else np.zeros_like(forme)
            arrivee[cle]=b[3]if b else np.zeros_like(forme)
    def intervention(dim,axe,unite,bases,regles):
        u=torch.as_tensor(axe,device=tt.device)
        delta=torch.as_tensor(unite,device=tt.device)
        centre=torch.as_tensor(bases,device=tt.device)
        consignes=torch.as_tensor(regles,device=tt.device)
        if virage:finale=torch.as_tensor(arrivee[dim],device=tt.device)
        pas=-1
        def appliquer(module,args,sortie):
            nonlocal pas
            pas+=1
            h=sortie[0]
            if h.size(0)!=len(rows) or (pas and h.size(1)!=1) or pas>=n:
                raise RuntimeError('Décodage hors des repères de débit.')
            x=h[:,-1].float()
            t=consignes[pas]
            valeur=((x*u).sum(-1)-centre)/delta
            correction=torch.minimum((t[:,0]-valeur).clamp_min(-3.6),t[:,2])
            effort=delta*correction*t[:,1]
            if virage:
                ratio=temps[pas]
                if avec_lecture:
                    if lecture.stamp!=pas:raise RuntimeError('Le débit a perdu le repère de lecture.')
                    ratio=torch.where(suivi,lecture.avant,ratio)
                fin=finale[pas]
                action=torch.minimum((fin[:,0]-valeur).clamp_min(-3.6),fin[:,2])
                effort=effort*(1.-ratio)+delta*action*fin[:,1]*ratio
            y=(x+u*effort[:,None])[:,None].to(h.dtype)
            if h.size(1)>1:y=torch.cat((h[:,:-1],y),1)
            return (y,*sortie[1:])
        return appliquer
    for dim,params in depart.items():
        cible=tt.model.layers[COUCHES[dim]]
        pile.append(cible.register_forward_hook(intervention(dim,*params)))
