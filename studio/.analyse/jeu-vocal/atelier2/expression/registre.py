"""Phrasé local pour les trois portraits de fiction étalonnés.

Les commandes modifient uniquement les états internes du décodeur de parole.
Pas de changement de hauteur, de durée ou de niveau appliqué au fichier audio.
Le zéro est une absence de commande. Les nombres sont des degrés de jeu.
"""
from __future__ import annotations
import hashlib,math
from functools import lru_cache
from pathlib import Path

SHA='57a906ffc97b8f355f94c577a3d2c1b9a3e020d13c141405f9ca57b6575e3190'
FICHIER=Path(__file__).with_name('inflexions.npz')
PORTRAITS=('portraits/essai_I_v1','portraits/essai_L_d1','age/mamie_07_v')
AXES=('hauteur','portee','debit')

def disponible():
    return (FICHIER.is_file() and FICHIER.stat().st_size<340000 and
            hashlib.sha256(FICHIER.read_bytes()).hexdigest()==SHA)

def normaliser(valeurs):
    if valeurs is None:return {}
    if type(valeurs)!=dict or set(valeurs)-set(AXES)-{'debit_fin'}:
        raise ValueError('Choisir la hauteur, la portée et le débit dans le phrasé.')
    out={}
    for k in (*AXES,'debit_fin'):
        if k not in valeurs:continue
        v=valeurs[k]
        if type(v) not in (float,int) or not -100<=v<=100 or not math.isfinite(v):
            raise ValueError('Chaque inflexion de voix va de −100 à +100.')
        v=round(v,2)
        if (k=='debit_fin' and v!=out.get('debit',0)) or (k!='debit_fin' and v):
            # Zéro au second repère rend la main au moteur à la fin de la phrase.
            out[k]=v
    return out

def verifier(ref,ligne):
    if not ligne.get('inflexions'):return
    if ref not in PORTRAITS:
        raise ValueError('Le phrasé demande une voix étalonnée. Choisir Conversation, Proximité ou Mamie.')
    if ligne.get('modele_jeu') or ligne.get('ecoute'):
        raise ValueError('Pour ajuster le phrasé, retirer le modèle de jeu ou la réaction de cette réplique.')
    if 'debit_fin'in ligne['inflexions']:
        z=ligne.get('expression')or{}
        if not z.get('dose')or z.get('debut')==z.get('fin'):
            raise ValueError('Choisir deux émotions et une intensité pour changer le débit au repère.')
    if not disponible():raise ValueError('Restaurer les réglages de phrasé du studio.')

def doser(valeurs,exp,variante=12):
    """Combinaison bornée dans l’espace des contrastes étalonnés.

    La seconde prise orientée garde de la marge pour la bascule et pour
    les mots appuyés. Une portée maximale sur un appel déjà aigu sature.
    """
    result=normaliser(valeurs)
    fort={exp.get('debut'),exp.get('fin')}&{'appel','panique','rire','sanglot'}
    if fort and exp.get('dose',0)>=48:
        for k in ('hauteur','portee'):
            if result.get(k,0)>0:result[k]*=.42
    # Les deux débits s'alternent. Seul le plus poussé entre dans la limite.
    debit=max(abs(result.get('debit',0)),abs(result.get('debit_fin',0)))
    rayon=math.hypot(debit,result.get('hauteur',0),result.get('portee',0))
    k=(.64 if variante==13 else 1.)*100./max(100.,rayon)
    return normaliser({nom:max(-100.,min(100.,v*k))for nom,v in result.items()})

@lru_cache(maxsize=1)
def banque():
    import numpy as np
    if not disponible():raise ValueError('Fichier de phrasé absent ou modifié.')
    with np.load(FICHIER,allow_pickle=False) as z:
        d=z['dosages']
        src=z['contrastes']
        refs=tuple(z['portraits'].tolist())
    if (refs!=PORTRAITS or src.shape!=(4,2,5,2048) or d.shape!=(3,3,3)
         or not all(x.dtype==np.float32 and np.isfinite(x).all() for x in (src,d))):
        raise ValueError('Profil de voix incompatible.')
    v=np.zeros((6,2,5,2048),np.float32)
    v[[0,2,3,4]]=src
    poids=np.zeros((3,6),np.float32)
    poids[0,0]=1.
    poids[1,2:4]=[.29,.37]
    poids[2,4]=1.
    return {p:np.einsum('mn,ni,iklz->mklz',c.T,poids,v) for p,c in zip(refs,d)}

def profil(r):
    import numpy as np
    inf=normaliser(r.get('inflexions'))
    if not inf:return None
    if r.get('ref') not in PORTRAITS:raise ValueError('Portrait sans étalonnage du phrasé.')
    if r.get('cadence_directe')in(1,2):inf.pop('debit',None)
    v=np.array([inf.get(n,0)/100. for n in AXES],np.float32)
    return np.einsum('b,bkjd->kjd',v,banque()[r['ref']])

def enveloppe(n):
    import numpy as np
    t=np.arange(n,dtype=np.float32)
    return .985**np.maximum(0.,t-1.)

def preparer(rows,v,w):
    """Réutiliser la colonne inactive lorsque l’intention ne change pas.

    Pour une bascule les deux colonnes sont occupées. Renvoyer les indices
    correspondants pour appliquer la même inflexion après la lecture du pivot.
    """
    reste=[]
    for j,r in enumerate(rows):
        if not r.get('inflexions'):continue
        exp=r.get('expression') or {}
        if r.get('suivi_mot') or exp.get('fin',exp.get('debut'))!=exp.get('debut'):
            reste.append(j)
        else:
            v[j,1]=profil(r)
            w[j,:,1]=enveloppe(w.shape[1])
    return reste

class Bascule:
    def __init__(self,tt,rows,indices,n=184):
        import numpy as np
        import torch
        v=np.zeros((len(rows),2,5,2048),dtype=np.float32)
        for j in indices:
            if rows[j].get('inflexions'):v[j]=profil(rows[j])
        self.type=tt.dtype
        self.axes=torch.as_tensor(v.transpose(1,2,0,3).copy(),device=tt.device)
        self.poids=torch.as_tensor(enveloppe(n),device=tt.device)
    def appliquer(self,t,action):
        return action+(self.axes[0 if t==0 else 1]*self.poids[t]).to(self.type)
