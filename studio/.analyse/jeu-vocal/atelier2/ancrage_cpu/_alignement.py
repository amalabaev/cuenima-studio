"""Alignement monotone des appuis. Toute heure demeure sur la durée mesurée."""
from __future__ import annotations

import numpy as np
from ._texte import CODES
from ._debit import prevoir


def _melange():
    n=len(CODES)
    m=np.eye(n,dtype="f")
    # Les couples visuellement voisins tolèrent les erreurs sur le voisement.
    for groupe,gain in (("mpb",.18),("bp",.42),("fv",.52),("tdk",.25),("Nm",.20),
                        ("sj",.16),("ie",.09),("uo",.14),("namo",.055)):
        for a in groupe:
            for b in groupe:
                if a!=b:
                    ia,ib=CODES.index(a),CODES.index(b)
                    m[ia,ib]=max(m[ia,ib],gain)
    return m


VOISINS=_melange()


def energie(logits,temperature=1.18):
    z=(logits-logits.max(axis=1,keepdims=True))/temperature
    p=np.exp(z)
    p/=p.sum(axis=1,keepdims=True)
    return p[:,:-1]@VOISINS


def _tarif(d,ref,scale):
    ecart=np.abs(np.log((d+.3)/(ref+.3)))/scale
    return .5*np.minimum(ecart,2.)**2 + .95*np.maximum(ecart-2.,0.)


def _remonter(scores,ref,scale,force,regularite,grille,sons,respect,rupture):
    m,n=scores.shape
    d=np.arange(n,dtype="f")
    # Un saut long peut être un souffle, pas nécessairement une erreur.
    rayon=min(56,n-1)
    decalages=np.arange(1,rayon+1,dtype="f")
    attentes=np.cumsum(ref[:-1])*((n-1)/ref.sum())
    ecarts=np.clip(np.minimum(attentes,n-1-attentes)*.23+7.,8.,28.)
    rectif=np.minimum(((d[None,:]-attentes[:,None])/ecarts[:,None])**2,9.)
    penalite=regularite*rectif
    transition=force*_tarif(decalages[None,:],ref[:,None],scale[:,None])
    pauses=np.array([son.pause for son in sons],dtype="f")
    compte=np.cumsum(np.r_[0,np.diff(grille)>.04],dtype="f")
    # Quand un silence coupe la parole, préserver le début de la syllabe
    # qui suit. Une hésitation est plus vraisemblable entre deux mots.
    saut_pause=respect*(.36-pauses)
    # Une ponctuation forte peut aussi accueillir un rire ou une aspiration.
    fort=np.maximum(0.,(pauses-.40)/.60)
    long=np.clip((decalages-17.)/29.,0.,1.)
    transition[:m]-=np.minimum(.81*transition[:m],rupture*fort[:,None]*long[None,:])
    trace=np.zeros((m,n),dtype=np.int32)
    precedent=scores[0]-penalite[0]-force*_tarif(d+.7,ref[0],scale[0])
    # Fenêtre courte, mémoire bornée. Le maximum cumulatif autorise également
    # les intervalles plus longs que la fenêtre sans propagation quadratique.
    cache=np.full(n+rayon,-1.e7,dtype="f")
    saut=np.lib.stride_tricks.sliding_window_view(cache,rayon)[:n,::-1]
    indices=np.arange(n)
    for i in range(1,m):
        correction=saut_pause[i]*compte
        precedent=precedent+correction
        cache[rayon:]=precedent
        bilan=saut-transition[i]
        choix=bilan.argmax(axis=1)
        valeur=bilan[indices,choix]
        pred=indices-choix-1
        if n>rayon+1:
            p=np.maximum.accumulate(precedent)
            ancien=np.maximum.accumulate(np.where(precedent==p,indices,0))
            e=np.arange(rayon+1,n)
            lointain=e-rayon-1
            total=p[lointain]-transition[i,-1]-.7-.004*(lointain-ancien[lointain])
            ok=total>valeur[e]
            valeur[e[ok]]=total[ok]
            pred[e[ok]]=ancien[lointain[ok]]
        trace[i]=pred
        precedent=valeur+scores[i]-penalite[i]-correction
    point=int(np.argmax(precedent-force*_tarif(d[::-1]+.7,ref[-1],scale[-1])))
    chemin=np.empty(m,dtype=np.int32)
    for i in range(m-1,-1,-1):
        chemin[i]=point
        point=trace[i,point]
    return chemin


def _impulsion(x):
    # Hausse rapide d’énergie aiguë après une fermeture.
    db=(x[:,-1]*4.-3.)*(10./np.log(10))
    v=np.lib.stride_tricks.sliding_window_view(np.pad(db,(6,9),mode="edge"),16)
    # Contraste sur au moins deux trames. Écarter le bruit et les voyelles stables.
    bord=np.minimum(v[:,0:2].mean(1),np.minimum(v[:,1:3].mean(1),v[:,2:4].mean(1)))
    souffle=np.max(v[:,5:8],axis=1)
    suite=np.max(v[:,7:15],axis=1)
    croissance=np.clip((souffle-bord-5.)/12.,0.,1.)
    creux=np.clip((-bord-11.)/16.,0.,1.)
    noyau=np.clip((suite+20.)/15.,0.,1.)
    avance=np.clip((souffle-v[:,3:5].mean(1)-1.)/12.,0.,1.)
    return (croissance*creux*noyau*(.4+.6*avance)).astype("f")

def _reexaminer(sons,chemin,p,signal,grille):
    """Un P incertain peut être retrouvé par la détente qui suit l’occlusion."""
    nouveau=None
    courbe=None
    for i,son in enumerate(sons):
        j=int(chemin[i])
        if son.code!="p" or p[i,j]>=.02 or j<3:
            continue
        a,b=np.searchsorted(grille,[grille[j]-.145,grille[j]+.145])
        # Une reprise après silence peut masquer la fermeture initiale.
        if np.any(np.diff(grille[a:b])>.04):
            continue
        if courbe is None:
            spectre,trames=signal
            courbe=_impulsion(spectre)[trames]
        niveau=courbe[a:b]
        soutien=p[i,a:b]
        if not np.any((niveau>=.40)&(soutien>=.01)):
            continue
        if nouveau is None:
            nouveau=p.copy()
        nouveau[i,a:b]+=.25*niveau*np.clip((soutien+.006)/.04,.17,1.)
    return nouveau


def viser(t,sons,grille,post,duree,force=.95,regularite=.061,plancher=.022,respect=3.6,rupture=3.65,signal=None,controle=None):
    if len(grille)<len(sons) or len(grille)<6 or not sons:
        raise ValueError("Marge temporelle insuffisante.")
    ref,scale=prevoir(t,sons,len(grille)-1,duree)
    classes=[CODES.index(s.code) for s in sons]
    p=post[:,classes].T
    scores=np.log(p+plancher)
    chemin=_remonter(scores,ref,scale,force,regularite,grille,sons,respect,rupture)
    if signal is not None:
        corrige=_reexaminer(sons,chemin,p,signal,grille)
        if corrige is not None:
            autre=_remonter(np.log(corrige+plancher),ref,scale,force,regularite,grille,sons,respect,rupture)
            delta=float(np.max(np.abs(grille[chemin]-grille[autre])))
            if controle is not None:
                controle["decalage_ms"]=round(delta*1000)
            # Éviter qu’un indice faible puisse déplacer une phrase voisine.
            if delta<=.16:
                chemin=autre
    indice=p[np.arange(len(sons)),chemin]
    return grille[chemin],indice


def axe(n,t0,start,end,pauses):
    temps=np.arange(n)*.01+t0
    utile=(temps>=start)&(temps<=end)
    for a,b in pauses:
        utile&=(temps<a)|(temps>=b)
    return temps,utile


def completer(t,sons,cibles,grille):
    """Répartir les lettres muettes et séparateurs localement, hors des pauses."""
    borne=[-1,*[s.position for s in sons],len(t)]
    ix=np.searchsorted(grille,cibles).clip(0,len(grille)-1)
    valeurs=np.interp(np.arange(len(t)),borne,[0,*ix,len(grille)-1])
    # Ne pas étaler une fin de mot muette durant un geste ou un silence.
    for a,b in zip(borne[1:-2],borne[2:-1]):
        sep=t.find("|",a,b)
        if sep>=0 and grille[round(valeurs[b])]-grille[round(valeurs[a])]>.15:
            for j in range(a+1,sep):
                valeurs[j]=min(valeurs[j],valeurs[a]+4.5*(j-a))
            for j in range(sep,b):
                valeurs[j]=max(valeurs[j],valeurs[b]-4.*(b-j))
    temps=np.interp(valeurs,np.arange(len(grille)),grille)
    for j,v in enumerate(valeurs):
        a=int(v)
        if a+1<len(grille) and grille[a+1]-grille[a]>.015:
            temps[j]=grille[int(v+.5)]
    return [[c,round(float(w),6)] for c,w in zip(t,temps)]
